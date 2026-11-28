"""Stage B (Schloss Burg): turn the raw voxel grid into an artistic LEGO voxel model of the castle on its hill.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, cobbles, wall walks, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, flagpole, statue)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone (turret tips)
mat: 1 terrain 2 roof 3 facade 4 flat castle top 5 vegetation 6 plinth 7 cut 8 letter 9 glass/door 10 turret roof

Geometry: LoD2 building parts (roofs and walls), raised to the laser scan where the scan shows turrets, dormers
and chimneys above the generalised LoD2 roofs; curtain and ring walls that are not in LoD2 come from the photo
mesh inside the OSM castle outline; the hill from DGM1; trees from the laser scan. Colours from the photo mesh,
mapped to Grauwacke rubble stone, slate, Bergisch half-timbering (black/white/green) and slate-clad houses.
Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from palette import LEGO
from frame import Frame

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER, CONE = range(8)
M_TERR, M_ROOF, M_FAC, M_FLAT, M_VEG, M_PLINTH, M_CUT, M_LET, M_GLASS, M_SPIRE = range(1, 11)

cfg = json.load(open(sys.argv[1])); out = sys.argv[3]
v = np.load(sys.argv[2])
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg["z_cut"]
CM = 1.0 / S
odd = lambda x: int(2 * round((x - 1) / 2) + 1)
rng = np.random.default_rng(7)
FR = Frame(cfg)
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

G, RGB, NS, NZS = v["G"], v["rgb"], v["n"], v["nz"].astype(np.float32)
MESH = v["mesh"]
LD = np.load(cfg["lod2_raster"])
LOCC, LPART, LEAVE, LZG, LRT, LROOF = LD["occ"], LD["part"], LD["eave"], LD["zg"], LD["rtype"], LD["roof"]
PARTS = json.load(open(os.path.join(os.path.dirname(cfg["lod2_raster"]), "lod2_parts.json")))
lodcol = LPART >= 0
VEG, BLD, DSM, LOWVEG = v["veg"], v["bld"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
UC, VC = XA + (I2 + 0.5) * S, YA + (J2 + 0.5) * S
noise = rng.random((NX, NY, NZ)); noise2d = rng.random((NX, NY))

def blotch(shape, sigma):
    f = ndi.gaussian_filter(rng.random(shape), sigma)
    r = np.empty(f.size); r[np.argsort(f, axis=None)] = np.arange(f.size) / f.size
    return r.reshape(shape)
blot2 = blotch((NX, NY), 1.3 * CM)
blot2f = blotch((NX, NY), 0.9)
blot3 = blotch((NX, NY, NZ), (1.2 * CM, 1.2 * CM, 2.0 * CM))
blot3f = blotch((NX, NY, NZ), (0.9, 0.9, 1.6))

def pick(choices, weights, u):
    cw = np.cumsum(weights) / np.sum(weights)
    return np.asarray(choices)[np.minimum(np.searchsorted(cw, u), len(choices) - 1)]

def srgb2lab(c):
    c = np.asarray(c, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    M = np.array([[0.4124, 0.3576, 0.1805], [0.2126, 0.7152, 0.0722], [0.0193, 0.1192, 0.9505]])
    xyz = c @ M.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)

def hsv(c):
    c = np.asarray(c, float) / 255.0; mx = c.max(-1); mn = c.min(-1); d = mx - mn + 1e-9
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    h = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, d / (mx + 1e-9), mx

def top_of(a):
    return np.where(a.any(2), NZ - 1 - np.argmax(a[:, :, ::-1], 2), -1)

# ------------------------------------------------------------------ OSM rasters (model frame)
tr = pyproj.Transformer.from_crs(4326, 25832, always_xy=True)
def to_cell(geom):
    xs, ys = tr.transform([p["lon"] for p in geom], [p["lat"] for p in geom])
    u, w = FR.to_local(xs, ys)
    return [((a - XA) / S, NY - (b - YA) / S) for a, b in zip(u, w)]
def raster(draw_fn):
    im = Image.new("L", (NX, NY), 0); d = ImageDraw.Draw(im); draw_fn(d)
    return np.asarray(im)[::-1].T > 0
def cell_of(lon, lat):
    x, y = tr.transform(lon, lat); u, w = FR.to_local(x, y)
    return int(np.floor((u - XA) / S)), int(np.floor((w - YA) / S))
osm_c = json.load(open(cfg["osm_castle"]))["elements"]
osm_p = json.load(open(cfg["osm_paths"]))["elements"]
osm_x = json.load(open(os.path.join(ROOT, "data/osm/extras.json")))["elements"]
rel = [e for e in osm_c if e["type"] == "relation" and e["id"] == cfg["castle_osm_rel"]][0]
member_ids = {m["ref"] for m in rel["members"]}
castle2d = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_c
                             if e["type"] == "way" and e["id"] in member_ids])
church2d = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_c
                             if e.get("tags", {}).get("building") == "church"])
walls2d = raster(lambda d: [d.line(to_cell(e["geometry"]), fill=1, width=2) for e in osm_c
                            if e.get("tags", {}).get("barrier") == "wall" and e.get("geometry")])
WIDTH = {"footway": 2.5, "path": 2.0, "steps": 2.5, "track": 3.0, "service": 4.5, "residential": 6.0,
         "secondary": 7.0, "tertiary": 7.0, "unclassified": 5.0, "pedestrian": 5.0, "living_street": 5.5}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("geometry"):
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
road = lines({"service", "residential", "secondary", "tertiary", "unclassified", "living_street"})
foot = lines({"footway", "path", "track", "pedestrian"})
steps = lines({"steps"})
grass_osm = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                              if e.get("tags", {}).get("landuse") in ("grass", "meadow") and len(e.get("geometry", [])) > 2])
parking = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_x
                            if e.get("tags", {}).get("amenity") == "parking" and len(e.get("geometry", [])) > 2])
statue = [cell_of(e["lon"], e["lat"]) for e in osm_x if e["type"] == "node"
          and "Engelbert" in e.get("tags", {}).get("name", "")]
well = [cell_of(e["lon"], e["lat"]) for e in osm_x if e["type"] == "node"
        and e.get("tags", {}).get("man_made") == "water_well"]

# ------------------------------------------------------------------ LiDAR per column
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
Vc = VEG.sum(2).astype(float); Bc = BLD.sum(2).astype(float)
# robust top of solid surfaces (single-return class-20 points): third-highest point per column
isb = (L[:, 3] == 20) & (L[:, 5] == 1)
colb = (li * NY + lj)[isb]; zb = L[isb, 2]
o = np.lexsort((zb, colb)); colb, zb = colb[o], zb[o]
cntb = np.bincount(colb, minlength=NX * NY); endb = np.cumsum(cntb)
btop = np.where(cntb >= 5, zb[np.maximum(endb - 3, 0)], np.nan).reshape(NX, NY)
del colb, zb, o

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
kzg = np.where(lodcol, kof(np.nan_to_num(LZG, nan=1e4)), NZ)
lod = lodcol[..., None] & (LOCC >= 110) & (K >= kzg[..., None] - 1)
lod |= lodcol[..., None] & (K >= kG[..., None]) & (K < kzg[..., None])             # foundations on the slope
# laser-scan roof lift: turrets, the Batterieturm cone, dormers and chimneys stick out of the LoD2 roofs
ktop_l = top_of(lod)
vegcol = (Vc >= 4) & (Vc > 1.5 * Bc)
klift = np.where(np.isfinite(btop), kof(np.nan_to_num(btop, nan=0)), -1)
dl = (klift - ktop_l) * H
lift_ok = lodcol & ~vegcol & (dl > 1.6) & (dl < 16.0) & (ktop_l > 0)
lab_, nl_ = ndi.label(lift_ok, structure=np.ones((3, 3)))
turrets = []                                   # (i, j) of the peak of every larger raised cluster
for t, sl in enumerate(ndi.find_objects(lab_), 1):
    cells = np.argwhere(lab_[sl] == t) + [sl[0].start, sl[1].start]
    dmax = dl[cells[:, 0], cells[:, 1]].max()
    if len(cells) >= 4:
        if dmax >= 3.0:
            pk = cells[np.argmax(klift[cells[:, 0], cells[:, 1]])]
            turrets.append((int(pk[0]), int(pk[1])))
    elif dmax < 3.0:
        lift_ok[cells[:, 0], cells[:, 1]] = False          # small bumps (ridge tiles, eaves): keep LoD2
lifted = lift_ok[..., None] & (K > ktop_l[..., None]) & (K <= klift[..., None])
lod |= lifted
print("roof lift columns", int(lift_ok.sum()), "voxels", int(lifted.sum()), "turret peaks", len(turrets))
# curtain walls, ring walls and terraces that are not in LoD2: photo mesh inside the castle outline
zone = ndi.binary_dilation(castle2d, iterations=int(3 * CM)) | ndi.binary_dilation(walls2d, iterations=1)
meshocc = MESH >= 115
mtop = top_of(meshocc)
hm = Z0 + (mtop + 1) * H - G
wallcol = zone & ~lodcol & ~vegcol & (hm >= 1.2) & (Bc >= 2)
lab_, nl_ = ndi.label(wallcol)
if nl_:
    sz = ndi.sum(wallcol, lab_, range(1, nl_ + 1))
    wallcol &= np.isin(lab_, 1 + np.nonzero(sz >= 4)[0])
cap = np.where(np.isfinite(btop), btop, DSM)
walls = meshocc & wallcol[..., None] & (K >= kG[..., None]) & (ZC <= cap[..., None] + 0.3)
print("mesh wall columns", int(wallcol.sum()), "voxels", int(walls.sum()))
struct = (lod | walls) & ~terrain
build2d = lodcol | wallcol
solid = struct | terrain

# ------------------------------------------------------------------ footprint & cut (the hill above z_cut)
foot2d = (G >= ZCUT) | build2d
foot2d = ndi.binary_closing(ndi.binary_opening(foot2d, iterations=2), iterations=2)
lab_, nl_ = ndi.label(foot2d)
if nl_ > 1:
    sz = ndi.sum(foot2d, lab_, range(1, nl_ + 1)); foot2d = lab_ == (1 + np.argmax(sz))
kB = kof(ZCUT)
solid &= foot2d[..., None]; solid[:, :, :kB] = False; struct &= solid
need = foot2d & (top_of(solid) < kB)
solid[need, kB] = True
surf_k = top_of(solid & ~struct)
surf_k = np.where(surf_k < 0, kB, surf_k)
ground_z = Z0 + (surf_k + 1) * H
edge_d = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1]
edge_m = edge_d / CM

# ------------------------------------------------------------------ photo colours
w = NS.astype(np.float32)
acc = RGB.astype(np.float32) * w[..., None]
have = w > 0
frgb = np.zeros_like(acc)
frgb[have] = acc[have] / w[have][..., None]
del acc
kern = np.ones((3, 3, 3), np.float32)
for it in range(6):
    a2 = np.stack([ndi.convolve(frgb[..., c] * have, kern, mode="constant") for c in range(3)], -1)
    w2 = ndi.convolve(have.astype(np.float32), kern, mode="constant")
    newly = (~have) & (w2 > 0)
    frgb[newly] = a2[newly] / w2[newly][..., None]
    have |= newly
del a2, w2
sm_w = ndi.gaussian_filter(have.astype(np.float32), 0.8 * CM)
frgb_s = np.stack([ndi.gaussian_filter(frgb[..., c] * have, 0.8 * CM) for c in range(3)], -1) / np.maximum(sm_w, 1e-3)[..., None]
del frgb, sm_w
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
h_t, s_t, v_t = hsv(topcol)

# ------------------------------------------------------------------ trees (laser scan)
chm = ndi.median_filter(DSM - G, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=int(2 * CM)), iterations=int(CM))
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(build2d, iterations=1)
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.7 * CM)
mfa = ndi.maximum_filter(chs, size=odd(5 * CM)); mfb = ndi.maximum_filter(chs, size=odd(7 * CM))
tops = vegmask & (chs == mfa) & (chs > 3.0) & ((chs < 16) | (chs == mfb))
markers, ntree = ndi.label(tops)
_, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
seg = np.where(vegmask, markers[ni, nj], 0)
bnd = np.zeros_like(seg, bool)
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    bnd |= np.roll(seg, (dx, dy), (0, 1)) != seg
dist_b = ndi.distance_transform_edt(~bnd) / CM
crown = np.zeros((NX, NY, NZ), bool); tree_id = np.zeros((NX, NY, NZ), np.int32)
trunk = np.zeros((NX, NY, NZ), bool); trunk_id = np.zeros((NX, NY, NZ), np.int32)
isv = (L[:, 3] == 1) & (L[:, 2] > G[li, lj] + 1.0)
segv = seg[li[isv], lj[isv]]; zv = L[isv, 2]
FOLIAGE = {"green": (10, 2, 288), "deep": (2, 288, 288), "olive": (115, 330, 288),
           "yellow": (14, 115, 330), "orange": (191, 25, 484), "rust": (25, 484, 320)}
tree_fam = {}; why = {}
objs = ndi.find_objects(seg); mobjs = ndi.find_objects(markers)
for t in range(1, ntree + 1):
    sl = objs[t - 1] if t - 1 < len(objs) else None
    if sl is None:
        continue
    cells = np.argwhere(seg[sl] == t) + [sl[0].start, sl[1].start]
    if len(cells) < 3 * CM * CM:
        why["small"] = why.get("small", 0) + 1; continue
    mc = np.argwhere(markers[mobjs[t - 1]] == t) + [mobjs[t - 1][0].start, mobjs[t - 1][1].start]
    ti, tj = np.round(mc.mean(0)).astype(int)
    if not foot2d[ti, tj] or edge_m[ti, tj] < 2.0:
        why["edge"] = why.get("edge", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = DSM[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < 2.5:
        why["low"] = why.get("low", 0) + 1; continue
    Rm = np.clip(np.sqrt(len(cells) / np.pi) / CM * 1.15, 1.5, 0.42 * hgt + 1.8)
    zz = zv[segv == t]
    base = np.percentile(zz, 8) if len(zz) > 20 else gt + 0.4 * hgt
    base = np.clip(base, gt + max(1.6, 0.2 * hgt), zt - max(2.0, 0.52 * hgt))
    cc = np.median(topcol[cells[:, 0], cells[:, 1]], 0)
    hh, ss, vv = hsv(cc)
    if ss < 0.15 or vv < 0.2:
        fam = "deep"
    elif hh < 22:
        fam = "rust"
    elif hh < 42:
        fam = "orange"
    elif hh < 58:
        fam = "yellow" if vv > 0.45 else "olive"
    elif hh < 85:
        fam = "olive" if vv < 0.40 else "green"
    else:
        fam = "green" if vv > 0.36 else "deep"
    tree_fam[t] = fam
    zm = 0.5 * (base + zt); a = zt - zm
    for (ci, cj) in cells:
        rr = np.hypot(ci - ti, cj - tj) / CM / Rm
        if rr >= 1.0 or edge_m[ci, cj] < 0.75 or not foot2d[ci, cj]:
            continue
        f = (1 - rr ** 2.4) ** (1 / 2.4)
        top_c = min(DSM[ci, cj] + 0.4, zm + a * f)
        top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci, cj] / 2.0)
        top_c -= 1.2 * max(0.0, 1.0 - (edge_m[ci, cj] - 0.5) / 3.0)
        bot_c = max(zm - a * f * 0.9, ground_z[ci, cj] + 1.0)
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci, cj] + 1), min(kof(top_c), NZ - 1)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
    kb = surf_k[ti, tj] + 1; kt = min(kof(zm - a * 0.5) + 1, NZ - 1)
    if kt > kb:
        cols = [(ti, tj)] + ([(ti + 1, tj), (ti, tj + 1), (ti + 1, tj + 1)] if hgt > 14 else [])
        for (a_, b_) in cols:
            if a_ < NX and b_ < NY:
                trunk[a_, b_, surf_k[a_, b_] + 1:kt] = True; trunk_id[a_, b_, surf_k[a_, b_] + 1:kt] = t
        nb = 2 + int(Rm > 3) + int(Rm > 5)
        for b in range(nb):
            ang = rng.uniform(0, 2 * np.pi) if b == 0 else ang + 2 * np.pi / nb + rng.uniform(-0.4, 0.4)
            ln = int(min(Rm * 0.45, 3) * CM) + 1
            kk = kt - 2 - rng.integers(0, 3)
            for s_ in range(1, ln + 1):
                bi, bj = int(round(ti + np.cos(ang) * s_)), int(round(tj + np.sin(ang) * s_))
                kz = min(kk + int(s_ * 1.2), NZ - 1)
                if 0 <= bi < NX and 0 <= bj < NY:
                    trunk[bi, bj, kz] = True; trunk_id[bi, bj, kz] = t
crown &= ~solid; trunk &= ~solid; crown &= ~trunk
fp_id = np.where(crown, tree_id, 0).max(2)
near_masonry = ndi.binary_dilation(build2d, iterations=int(2 * CM))
for t in list(tree_fam):
    fp = fp_id == t
    n = int(fp.sum())
    thin = not ndi.binary_erosion(fp, structure=np.ones((2, 2)), border_value=0).any()
    ks_ = np.nonzero((tree_id == t).any((0, 1)))[0]
    hemmed = (fp & near_masonry).sum() > 0.3 * max(n, 1)
    narrow = hemmed and n > 4 and not ndi.binary_erosion(fp, structure=np.ones((3, 3)), border_value=0).any()
    columnar = hemmed and len(ks_) and (ks_.max() - ks_.min() + 1) * H > 2.2 * 2 * np.sqrt(max(n, 1) / np.pi) / CM
    if (n >= 3 and thin) or narrow or columnar:
        key = "thin" if (n >= 3 and thin) else ("narrow" if narrow else "columnar")
        why[key] = why.get(key, 0) + 1
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t)
tree_id[~crown] = 0
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        trunk[trunk_id == t] = False; tree_fam.pop(t); why["stick"] = why.get("stick", 0) + 1
print(why)
print("trees", len(tree_fam), "of", ntree, {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE})

bushcol = (~(seg > 0)) & ~build2d & ~road & ~parking & foot2d & (LOWVEG >= 2) & (chm > 0.5) & (edge_m >= 1.5)
bushcol |= (~(seg > 0)) & ~build2d & ~road & ~parking & foot2d & (chm > 0.8) & (chm <= 2.5) & (Vc >= 2) & (edge_m >= 1.5)
bushcol &= ~ndi.binary_dilation(build2d, iterations=1)
bushcol = ndi.binary_opening(bushcol, iterations=1) | (bushcol & (noise2d < 0.1))
bh = np.clip(chm, 0.8, 2.6)
bush = bushcol[..., None] & (K > surf_k[..., None]) & (K <= (surf_k + np.round(bh / H)).astype(int)[..., None])
bush &= ~crown & ~trunk & ~solid

# ------------------------------------------------------------------ colouring setup
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8)
mat = np.zeros((NX, NY, NZ), np.uint8)
occ = solid | crown | trunk | bush
def airmap(o):
    pad = np.pad(o, 1)
    return {nm: ~pad[1 + dx:1 + dx + NX, 1 + dy:1 + dy + NY, 1 + dz:1 + dz + NZ]
            for nm, (dx, dy, dz) in {"xp": (1, 0, 0), "xm": (-1, 0, 0), "yp": (0, 1, 0), "ym": (0, -1, 0),
                                     "zp": (0, 0, 1)}.items()}
air = airmap(occ)
exp_side = air["xp"] | air["xm"] | air["yp"] | air["ym"]
exp_top = air["zp"]
exposed = exp_side | exp_top
sk = surf_k[..., None]

# ------------------------------------------------------------------ terrain
ter = solid & ~struct
under = ndi.binary_dilation(seg > 0, iterations=1) | vegmask
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.10)) | ((v_t < 0.25) & under)
paved_any = road | parking | foot | steps
grass = (green | grass_osm) & ~road & ~parking & ~steps & ~(foot & ~under)
yard = castle2d | ndi.binary_dilation(build2d, iterations=2)
cob_blot = blotch((NX, NY), 0.7)
sett = pick([71, 72, 28, 151], [5, 4, 1.2, 0.4], np.clip(cob_blot * 0.8 + noise2d * 0.2, 0, 0.999))   # cobbles
asph = np.where(noise2d < 0.05, 71, np.where(noise2d > 0.97, 0, 72))                                   # asphalt
gravel = pick([19, 28, 71], [5, 2, 1], blot2f)                                                         # footpaths
forest_floor = pick([28, 70, 330, 484, 308, 2, 288], [5, 3, 2, 2, 1, 2, 2], blot2)
meadow = pick([2, 10, 330, 288], [6, 5, 2, 1], blot2)
meadow = np.where(under, forest_floor, meadow)
meadow = np.where(~under & (noise2d < 0.02), 14, np.where(~under & (noise2d > 0.987), 15, meadow))   # flowers
gcol = np.where(grass, meadow, np.where(road | parking, asph, np.where(foot & ~yard, gravel, sett)))
gcol = np.where(steps & ~grass, 71, gcol)
# parking bays: light lines every 3 studs across the larger lots
lots = parking & ~road & (noise2d >= 0)
gcol = np.where(lots & ndi.binary_erosion(parking, iterations=2) & ((I2 + J2 * 0) % 3 == 0) & ((J2 % 6) != 0), 71, gcol)
gkind = np.where(grass, SOLID, TILE).astype(np.uint8)
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
# cut faces: soil band, then folded Devonian greywacke and slate of the Bergisches Land
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.09 + J2 * 0.05) * 2.2 + np.sin(J2 * 0.031) * 3.0)[..., None]
band = np.floor(K + wave).astype(int) % 23
strata = np.select([band < 2, band < 9, band < 10, band < 17, band < 19], [308, 72, 0, 72, 28], 0)
strata = np.where((band >= 2) & (band < 9) & (noise < 0.12), 71, strata)
strata = np.where((band >= 10) & (band < 17) & (noise < 0.10), 0, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ castle and houses: roofs vs walls
st = struct & exposed
lab_v = srgb2lab(frgb_s); Lv = lab_v[..., 0]; bv = lab_v[..., 2]
del lab_v
keave = np.where(lodcol, kof(np.nan_to_num(LEAVE, nan=1e4)), NZ)
colTop = top_of(struct)
pitched = lodcol & (LRT != 1000)
roof = st & ((pitched[..., None] & (K >= keave[..., None]) & (K >= colTop[..., None] - 5)) |
             (lifted & (K >= colTop[..., None] - 5)))
flat_top = st & exp_top & ~roof
facade = st & ~roof & ~flat_top
orient = np.full((NX, NY, NZ), 4, np.int8)
for o_i, nm in enumerate(["xp", "xm", "yp", "ym"]):
    orient[facade & air[nm] & (orient == 4)] = o_i
Lrel = np.ones_like(Lv)
for o_i in range(5):
    sel = facade & (orient == o_i)
    if sel.sum() > 50:
        Lrel[sel] = Lv[sel] / max(np.median(Lv[sel]), 1)

# per LoD2 part: castle stone, Bergisch half-timbering, slate cladding or white plaster
CASTLE, TIMBER, SLATE, PLASTER = 0, 1, 2, 3
PALAS = set(cfg.get("stone_parts", []))
ptype = {}
for pn in np.unique(LPART[LPART >= 0]):
    cells = LPART == pn
    sel = facade & cells[..., None]
    lr = float(np.median(Lrel[sel])) if sel.sum() > 20 else 1.0
    in_castle = (castle2d & cells).sum() > 0.5 * cells.sum()
    if (church2d & cells).sum() > 0.5 * cells.sum():
        ptype[pn] = PLASTER
    elif in_castle:
        ptype[pn] = TIMBER if (lr > 1.28 and pn not in PALAS) else CASTLE
    else:
        ptype[pn] = TIMBER if lr > 1.0 else (SLATE if lr < 0.72 else (TIMBER if pn % 2 == 0 else SLATE))
    print("  part %2d at (%3d,%3d) facade Lrel %.2f castle %d -> %s" % (pn, *np.argwhere(cells).mean(0), lr, in_castle,
          ["castle", "timber", "slate", "plaster"][ptype[pn]]))
PT = np.full((NX, NY), -1, np.int8)
for pn, t in ptype.items():
    PT[LPART == pn] = t
PT = np.where(wallcol, CASTLE, PT)
print("parts by type", {n: sum(1 for t in ptype.values() if t == k) for n, k in
                        (("castle", CASTLE), ("timber", TIMBER), ("slate", SLATE), ("plaster", PLASTER))})

# Grauwacke rubble: grey-brown, darker where weathered, light where sunlit, tan sandstone accents
# Grauwacke rubble masonry: a fine-grained grey-brown mix; the photo only darkens weathered / shaded areas
mix = np.clip(blot3f * 0.7 + noise * 0.3, 0, 0.999)
stone = pick([28, 72, 71, 84, 19], [44, 30, 16, 5, 5], mix).astype(np.int16)
stone = np.where((Lrel < 0.6) & (blot3 < 0.6), 72, stone)
stone = np.where((Lrel > 1.5) & (stone == 72) & (blot3 < 0.5), 71, stone)
hgz = ZC - np.nan_to_num(LZG, nan=Z0)[..., None]
code[facade] = stone[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
# quoins: sandstone corner blocks on castle buildings, alternating every two plates
corner = facade & ((air["xp"] | air["xm"]) & (air["yp"] | air["ym"]))
corner2d = corner.any(2)
lonely = ndi.convolve(corner2d.astype(np.int16), np.ones((3, 3), np.int16), mode="constant") <= 2
quoin = corner & (lonely & (PT == CASTLE) & lodcol)[..., None] & ((K // 2) % 2 == 0)
code[quoin] = 19
roofc = np.where(ndi.uniform_filter(noise, size=(2, 1, 1)) < 0.15, 0, 72)
code[roof] = roofc[roof]; kind[roof] = SOLID; mat[roof] = M_ROOF
kind[roof & exp_top] = TILE
flatc = np.where(PT[..., None] == CASTLE, np.where(blot3f < 0.55, 71, 72), np.where(blot3f < 0.7, 72, 71))
code[flat_top] = flatc[flat_top]; kind[flat_top] = TILE; mat[flat_top] = M_FLAT

# ------------------------------------------------------------------ facades: windows, half-timbering, slate cladding
GLASS = lambda u: pick([0, 272, 0, 72], [5, 3, 1, 0.6], u)
cont_up = np.pad(facade[:, :, 3:], ((0, 0), (0, 0), (0, 3)))
zr = K - kzg[..., None]                                                  # plates above the building's ground line
stats = {"castle": 0, "timber": 0, "slate": 0, "plaster": 0}
for nm, (dx, dy) in {"xp": (1, 0), "xm": (-1, 0), "yp": (0, 1), "ym": (0, -1)}.items():
    s = (J2 if dx != 0 else I2)[..., None] + np.zeros_like(K)
    fa = facade & air[nm] & lodcol[..., None]
    if dx != 0:
        flat = np.pad(fa[:, 1:], ((0, 0), (0, 1), (0, 0))) & np.pad(fa[:, :-1], ((0, 0), (1, 0), (0, 0)))
    else:
        flat = np.pad(fa[1:], ((0, 1), (0, 0), (0, 0))) & np.pad(fa[:-1], ((1, 0), (0, 0), (0, 0)))
    def recess(sel, col, label):
        """cut the window one stud deep: the voxel goes, the one behind becomes glass"""
        n = 0
        for i, j, k in np.argwhere(sel):
            bi, bj, b2i, b2j = i - dx, j - dy, i - 2 * dx, j - 2 * dy
            if 0 <= b2i < NX and 0 <= b2j < NY and struct[bi, bj, k] and struct[b2i, b2j, k]:
                solid[i, j, k] = False; occ[i, j, k] = False; struct[i, j, k] = False
                code[i, j, k] = -1; kind[i, j, k] = AIR; mat[i, j, k] = 0
                code[bi, bj, k] = col[i, j, k] if hasattr(col, "shape") else col
                kind[bi, bj, k] = SOLID; mat[bi, bj, k] = M_GLASS
                n += 1
        stats[label] += n
    # --- castle stone: storeys of 9 plates (3.6 m), windows 4 plates tall every 3 studs, sandstone lintel + sill
    cz = (zr % 9)
    wrow = (cz >= 3) & (cz <= 6) & (zr >= 3) & (K < keave[..., None] - 1)
    wsel = fa & flat & cont_up & (PT == CASTLE)[..., None] & wrow & ((s % 4) == 1)
    code[fa & flat & (PT == CASTLE)[..., None] & ((s % 4) == 1) & (cz == 7) & (zr >= 3)
         & (K < keave[..., None] - 1)] = 19
    recess(wsel, GLASS(blot3f), "castle")
    # --- Bergisch half-timbering: stone base, black timber frame, white infill, windows with green shutters
    ht = fa & (PT == TIMBER)[..., None]
    base_pl = np.where(np.isin(LPART, [pn for pn, t in ptype.items() if t == TIMBER]) & castle2d, 7, 2)[..., None]
    zt = zr - base_pl
    sz7 = zt % 7
    bay = s // 4; sp = s % 4
    timber = (sz7 == 0) | (sp == 0) | (K == keave[..., None] - 1) | (corner & lonely[..., None])
    brace = ((bay % 2) == 1) & (sp == np.where((bay % 4) == 1, 1 + (sz7 - 1) // 2, 3 - (sz7 - 1) // 2)) & (sz7 >= 1)
    win = ((bay % 2) == 0) & (sp == 2) & (sz7 >= 2) & (sz7 <= 4)
    shut = ((bay % 2) == 0) & ((sp == 1) | (sp == 3)) & (sz7 >= 2) & (sz7 <= 4)
    upper = ht & (zt >= 0)
    infill = np.where(blot3f < 0.08, 151, 15)
    htcol = np.where(timber | brace, 0, np.where(shut, 2, infill))
    code[upper] = htcol[upper]
    code[ht & (zt < 0)] = np.where(blot3f < 0.5, 72, 28)[ht & (zt < 0)]
    recess(upper & win & flat & ~timber & ~brace, 272, "timber")
    # --- slate-clad houses: dark slate walls, white window frames, green shutters
    sl_ = fa & (PT == SLATE)[..., None]
    code[sl_] = np.where(blot3f < 0.12, 0, 72)[sl_]
    code[sl_ & (zr < 2)] = 28
    sz8 = zr % 7
    srow = (sz8 >= 2) & (sz8 <= 4) & (zr >= 2) & (K < keave[..., None] - 1)
    sw = sl_ & flat & ((s % 5) == 2) & srow
    code[sl_ & ((s % 5) == 2) & ((sz8 == 1) | (sz8 == 5)) & (zr >= 2) & (K < keave[..., None] - 1)] = 15
    code[sl_ & (((s % 5) == 1) | ((s % 5) == 3)) & srow] = 2
    recess(sw, 272, "slate")
    # --- white plaster (St. Martinus): stone plinth, tall round-arched windows
    pl_ = fa & (PT == PLASTER)[..., None]
    code[pl_] = np.where(blot3f < 0.15, 151, 15)[pl_]
    code[pl_ & (zr < 2)] = 72
    pw = pl_ & flat & ((s % 4) == 2) & (zr >= 4) & (zr <= 11) & (K < keave[..., None] - 1)
    recess(pw, 272, "plaster")
print("window/recess voxels", stats)

# ------------------------------------------------------------------ towers: laser-measured tips, Bergfried details
# turret tips: a 1x1 cone on the peak of every laser-measured turret / pointed roof
colTop = top_of(struct)
ncone = 0
for (i, j) in turrets:
    k = colTop[i, j] + 1
    if k + 3 >= NZ or occ[i, j, k:k + 3].any():
        continue
    occ[i, j, k:k + 3] = True; code[i, j, k:k + 3] = 72; kind[i, j, k:k + 3] = CONE; mat[i, j, k:k + 3] = M_SPIRE
    ncone += 1
print("turret cones", ncone)

def column(i, j, k0, n, color, cone=False, ccol=None):
    if not (0 <= i < NX and 0 <= j < NY):
        return
    k1 = min(NZ - 4, k0 + n)
    occ[i, j, k0:k1] = True; code[i, j, k0:k1] = color; kind[i, j, k0:k1] = TRUNK; mat[i, j, k0:k1] = M_FAC
    if cone:
        occ[i, j, k1:k1 + 3] = True; code[i, j, k1:k1 + 3] = ccol or color; kind[i, j, k1:k1 + 3] = CONE; mat[i, j, k1:k1 + 3] = M_FAC

# Bergfried = the LoD2 part with the highest ridge
berg = max(range(len(PARTS)), key=lambda n: PARTS[n]["ridge"])
bc = np.argwhere(LPART == berg)
if len(bc):
    be = PARTS[berg]["eave"]; kbe = kof(be)
    cells = LPART == berg
    # wooden gallery (Wehrgang) under the eaves: reddish-brown boards with dark openings on all four faces
    gal = facade & cells[..., None] & (K >= kbe - 6) & (K < kbe)
    gcol_ = np.where(((I2 + J2)[..., None] % 2 == 0) & (K >= kbe - 4) & (K < kbe - 1), 0, 70)
    code[gal] = gcol_[gal]; mat[gal] = M_FAC
    # small arrow-slit windows in the shaft
    slit = facade & cells[..., None] & (K < kbe - 8) & ((K - kof(PARTS[berg]["zg"])) % 10 >= 4) & \
        ((K - kof(PARTS[berg]["zg"])) % 10 <= 6) & (((I2 + J2) % 4)[..., None] == 1) & (K > kof(PARTS[berg]["zg"]) + 12)
    code[slit] = 0
    # flagpole with the red-white flag of the Duchy of Berg on the roof top
    ztopb = np.where(cells, colTop, -1)
    i, j = np.unravel_index(np.argmax(ztopb), ztopb.shape)
    kp = colTop[i, j] + 1; npole = 16
    if kp + npole + 2 < NZ and i + 2 < NX:
        column(i, j, kp, npole, 71)
        ktopp = kp + npole
        for q in range(3):                           # cap plate spanning pole + flag
            occ[i + q, j, ktopp] = True; code[i + q, j, ktopp] = 71; kind[i + q, j, ktopp] = SOLID; mat[i + q, j, ktopp] = M_FAC
        for q in (1, 2):
            for dk, c_ in ((1, 4), (2, 4), (3, 15), (4, 15)):
                occ[i + q, j, ktopp - dk] = True; code[i + q, j, ktopp - dk] = c_; kind[i + q, j, ktopp - dk] = SOLID
                mat[i + q, j, ktopp - dk] = M_FAC
    print("Bergfried part", berg, "eave %.1f ridge %.1f" % (be, PARTS[berg]["ridge"]))

# Engelbert equestrian statue (bronze, 1925) on its stone pedestal
for (i, j) in statue:
    if 1 <= i < NX - 2 and 1 <= j < NY - 2 and not build2d[i:i + 2, j:j + 2].any():
        k = surf_k[i:i + 2, j:j + 2].max() + 1
        blk = (slice(i, i + 2), slice(j, j + 2), slice(k, k + 6))
        occ[blk] = True; code[blk] = np.where(blot3f[blk] < 0.5, 71, 72); kind[blk] = SOLID; mat[blk] = M_FAC
        code[i:i + 2, j:j + 2, k + 5] = 72
        # horse: 1x2 body two plates thick, rider as a round column, all sand green bronze
        for q in (0, 1):
            occ[i, j + q, k + 6:k + 8] = True; code[i, j + q, k + 6:k + 8] = 378; kind[i, j + q, k + 6:k + 8] = SOLID
            mat[i, j + q, k + 6:k + 8] = M_FAC
        column(i, j + 1, k + 8, 3, 378, cone=True, ccol=378)
        print("statue at", i, j)

# ------------------------------------------------------------------ vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
cvis = crown & exposed
for t, fam in tree_fam.items():
    l1, l2, l3 = FOLIAGE[fam]
    sel = cvis & (tree_id == t)
    c_top = np.where(blot3 < 0.6, l1, l2); c_side = np.where(blot3 < 0.55, l2, l3)
    code[sel] = np.where(exp_top, c_top, c_side)[sel]
kind[crown] = LEAF
cin = crown & ~exposed
code[cin] = 288; kind[cin] = HIDDEN
bc_ = pick([288, 2, 330, 10], [4, 4, 2, 1], blot3)
code[bush] = bc_[bush]; kind[bush] = LEAF

# ------------------------------------------------------------------ interior
kind[occ & ~exposed & (kind == AIR)] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID
code[~occ] = -1; kind[~occ] = AIR

# ------------------------------------------------------------------ plinth + nameplate (west side, read from the west)
MW, ME, MS, MN, PL = 10, 2, 2, 2, 6
NX2, NY2 = NX + MW + ME, NY + MS + MN
kmin = kB - PL; NZ2 = NZ - kmin
code2 = np.full((NX2, NY2, NZ2), -1, np.int16); kind2 = np.zeros((NX2, NY2, NZ2), np.uint8)
mat2 = np.zeros((NX2, NY2, NZ2), np.uint8)
mat2[MW:MW + NX, MS:MS + NY, PL:] = mat[:, :, kB:]
mat2[:, :, :PL] = M_PLINTH
code2[MW:MW + NX, MS:MS + NY, PL:] = code[:, :, kB:]
kind2[MW:MW + NX, MS:MS + NY, PL:] = kind[:, :, kB:]
code2[:, :, :PL] = 0; kind2[:, :, :PL] = HIDDEN
kind2[:, :, PL - 1] = TILE
kind2[[0, -1], :, :PL] = SOLID; kind2[:, [0, -1], :PL] = SOLID
inside = np.zeros((NX2, NY2), bool); inside[MW:MW + NX, MS:MS + NY] = foot2d
kind2[inside, PL - 1] = HIDDEN
FONT = {
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
    "O": [".111.", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "B": ["1111.", "1...1", "1...1", "1111.", "1...1", "1...1", "1111."],
    "U": ["1...1", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "G": [".111.", "1...1", "1....", "1.111", "1...1", "1...1", ".111."],
    " ": ["..."] * 7,
}
text = cfg.get("title", cfg["name"]).upper()
glyphs = [FONT.get(ch, FONT[" "]) for ch in text]
total = sum(len(g[0]) for g in glyphs) + len(glyphs) - 1
jcur = MS + NY // 2 + total // 2
i_top = MW - 2
letters = np.zeros((NX2, NY2), bool)
for g in glyphs:
    for r in range(7):
        for c_ in range(len(g[r])):
            if g[r][c_] == "1":
                letters[i_top - r, jcur - c_] = True
    jcur -= len(g[0]) + 1
code2[letters, PL - 1] = 297; kind2[letters, PL - 1] = LETTER; mat2[letters, PL - 1] = M_LET

np.savez_compressed(out, code=code2, kind=kind2, mat=mat2, plinth=PL, seg=seg, foot=foot2d, origin=np.array([MW, MS, kmin]),
                    cfg=json.dumps(cfg), z_cut=ZCUT)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

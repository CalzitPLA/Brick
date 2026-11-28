"""Stage B (Sparrenburg): turn the raw voxel grid into an artistic LEGO voxel model of the castle on its hill.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, paving, wall walks, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, flag pole)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone (roof tips)
mat: 1 terrain 2 roof 3 facade/masonry 4 flat castle top 5 vegetation 6 plinth 7 cut 8 letter 9 window/door 10 tower
Geometry:
  terrain        DGM1 (bare earth) - it already contains the fortress platform, the four round bastions (Rondelle) and the
                 Scherpentiner as steep steps; inside the fortress those steps are faced with masonry
  masonry        photo mesh above the bare earth inside the fortress (parapets, ruins of the palace, gate, bridge, BIZ),
                 tree canopies removed with the laser scan
  buildings      LoD2 (restaurant with its hipped roofs, small garage); the tower is rebuilt from laser-scan measurements
  trees          laser scan canopy model, one stylised tree per crown
Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from palette import LEGO
from frame import Frame

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER, CONE = 0, 1, 2, 3, 4, 5, 6, 7
M_TERR, M_ROOF, M_FAC, M_FLAT, M_VEG, M_PLINTH, M_CUT, M_LET, M_GLASS, M_TOWER = range(1, 11)

cfg = json.load(open(sys.argv[1])); out = sys.argv[3]
v = np.load(sys.argv[2])
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg["z_cut"]
CM = 1.0 / S
rng = np.random.default_rng(7)
FR = Frame(cfg)

G, mesh, RGB, NS, NZS = v["G"], v["mesh"], v["rgb"], v["n"], v["nz"].astype(np.float32)
LD = np.load(cfg["lod2_raster"])
LOCC, LPART, LEAVE, LZG, LRT = LD["occ"], LD["part"], LD["eave"], LD["zg"], LD["rtype"]
PARTS = json.load(open(os.path.join(os.path.dirname(cfg["lod2_raster"]), "lod2_parts.json")))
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
blot2 = blotch((NX, NY), 2.2)
blot2f = blotch((NX, NY), 0.7)
blot3 = blotch((NX, NY, NZ), (1.2, 1.2, 2.0))
blot3f = blotch((NX, NY, NZ), (0.8, 0.8, 1.4))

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
osm_c = json.load(open(cfg["osm_castle"]))["elements"]
osm_p = json.load(open(cfg["osm_paths"]))["elements"]
castle_el = [e for e in osm_c if e.get("id") == cfg["castle_osm_id"]][0]
castle = raster(lambda d: d.polygon(to_cell(castle_el["geometry"]), fill=1))
castle_rim = raster(lambda d: d.line(to_cell(castle_el["geometry"]), fill=1, width=3))
inner_walls = raster(lambda d: [d.line(to_cell(e["geometry"]), fill=1, width=2) for e in osm_c + osm_p
                                if e.get("geometry") and (e.get("tags", {}).get("barrier") in ("wall", "retaining_wall")
                                                          or e.get("tags", {}).get("historic") == "yes")])
in_castle_bld = lambda e: (e.get("tags", {}).get("historic") in ("building", "yes") or e.get("id") in (306263687, 27738751))
houses = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_c
                           if "building" in e.get("tags", {}) and len(e.get("geometry", [])) > 2 and not in_castle_bld(e)
                           and e.get("id") != 27686019])
WIDTH = {"footway": 2.2, "path": 1.8, "steps": 2.0, "track": 3.0, "service": 3.5, "residential": 6.0, "tertiary": 7.5,
         "pedestrian": 4.0, "living_street": 5.0, "cycleway": 2.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("geometry") and e.get("tags", {}).get("area") != "yes":
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
road = lines({"service", "residential", "tertiary", "living_street"})
foot = lines({"footway", "path", "track", "pedestrian", "cycleway"})
steps = lines({"steps"})
grass_osm = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                              if (e.get("tags", {}).get("landuse") in ("grass", "meadow") or e.get("tags", {}).get("leisure") == "park")
                              and len(e.get("geometry", [])) > 2])
zone = ndi.binary_dilation(castle, iterations=4)
houses &= ~zone

# ------------------------------------------------------------------ LiDAR per column
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
col = li * NY + lj
o = np.lexsort((L[:, 2], col)); cs = col[o]; zs = L[o, 2]
start = np.searchsorted(cs, np.arange(NX * NY)); cnt = np.bincount(cs, minlength=NX * NY)
zlow = np.where(cnt > 0, zs[np.minimum(start + np.minimum(1, np.maximum(cnt - 1, 0)), len(zs) - 1)], np.nan)
zlow = np.where(np.isnan(zlow), G.ravel(), zlow).reshape(NX, NY)
Vc = VEG.sum(2).astype(float); Bc = BLD.sum(2).astype(float)

# ------------------------------------------------------------------ tower parameters (laser scan)
TW = cfg["tower"]
tpart = [n for n, p in enumerate(PARTS) if p["id"].endswith(TW["lod2_id"])][0]
TWW = np.concatenate([np.asarray(w) for w in PARTS[tpart]["walls"]])
tc = TWW[:, :2].mean(0)                                       # tower axis, model metres
rT = np.hypot(UC - tc[0], VC - tc[1])                          # distance of every column centre from the axis
tower_zone = rT <= TW["r_base"] + 1.6

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
lodcol = (LPART >= 0) & (LPART != tpart)
occm = mesh >= 115
veg_col = zone & (Vc >= 4) & (Vc > 1.5 * Bc) & ~lodcol
kLow = np.clip(np.round((zlow - Z0) / H).astype(int), 0, NZ)
struct = occm & zone[..., None] & ~terrain
struct &= ~(veg_col[..., None] & (K >= np.maximum(kLow, kG)[..., None] + 1))
# only keep masonry that clearly stands above the bare earth (>= 2 plates) - drops mesh noise on the lawns
hgt = top_of(struct) - kG + 1
struct &= (hgt >= 2)[..., None]
# LoD2 buildings (restaurant, garage) replace the mesh above their ground height
kzg = np.where(lodcol, kof(np.nan_to_num(LZG, nan=0)), NZ)
struct = np.where(lodcol[..., None] & (K >= kzg[..., None]), LOCC >= 110, struct)
struct |= lodcol[..., None] & (LOCC >= 110) & ~terrain
struct[tower_zone] = False                                     # the tower is rebuilt below
# isolated tall pillars are tree trunks / canopy remnants in the photo mesh, not masonry
tallm = (top_of(struct) - kG > 10) & ~lodcol
iso = tallm & (ndi.uniform_filter(tallm.astype(np.float32), size=5) * 25 <= 4.5) & ndi.binary_dilation(Vc >= 2, iterations=2)
struct &= ~(iso[..., None] & (K > kG[..., None] + 2))
print("isolated pillars removed", int(iso.sum()))
# small loose blobs (mesh artefacts, shrubs on the wall crowns): drop components that are tiny
lab, nl = ndi.label(struct | terrain)
if nl > 1:
    sizes = ndi.sum(np.ones_like(lab), lab, range(1, nl + 1))
    keep_l = np.zeros(nl + 1, bool); keep_l[1:] = sizes >= 30
    struct &= keep_l[lab]
solid = struct | terrain
kB = kof(ZCUT)
solid[:, :, :kB] = False; struct &= solid
need = top_of(solid) < kB
solid[need, kB] = True
foot2d = np.ones((NX, NY), bool)
surf_k = top_of(solid & ~struct)                               # terrain surface (under buildings too)
surf_k = np.maximum(surf_k, kB)
ground_z = Z0 + (surf_k + 1) * H
edge_d = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1]

# ------------------------------------------------------------------ the tower (rebuilt from the laser scan)
# round base with a parapet to 188.5 m, shaft r 4.7 m, corbelled crenellated parapet to 207.8 m,
# platform at 206.0 m with a small stair hatch, flag pole to 221.65 m (45.2 m above the courtyard)
tower = np.zeros((NX, NY, NZ), bool); tower_kind = np.zeros((NX, NY, NZ), np.uint8)
kgT = int(np.median(surf_k[rT <= TW["r_base"]])) + 1
k_base = kof(TW["z_base_top"]); k_plat = kof(TW["z_platform"]); k_par = kof(TW["z_parapet"])
r_s = TW["r_shaft"]; r_b = TW["r_base"]
base = (rT <= r_b)[..., None] & (K >= kgT - 3) & (K <= k_base)
base_par = ((rT <= r_b) & (rT > r_b - 1.0))[..., None] & (K > k_base) & (K <= k_base + 2)
ang = np.arctan2(VC - tc[1], UC - tc[0])
merlon_b = (np.floor((ang + np.pi) / (2 * np.pi) * 18).astype(int) % 2 == 0)
base_par &= ~((~merlon_b)[..., None] & (K == k_base + 2))
shaft = (rT <= r_s)[..., None] & (K >= kgT - 3) & (K < k_plat - 2)
corbel = (rT <= r_s + 0.75)[..., None] & (K >= k_plat - 2) & (K < k_plat)
platform = (rT <= r_s + 0.75)[..., None] & (K == k_plat)
parapet = ((rT <= r_s + 0.75) & (rT > r_s - 0.55))[..., None] & (K > k_plat) & (K <= k_par)
merlon = (np.floor((ang + np.pi) / (2 * np.pi) * 14).astype(int) % 2 == 0)
parapet &= ~((~merlon)[..., None] & (K > k_par - 2))
tower = base | base_par | shaft | corbel | platform | parapet
tower &= K >= kB
# stair hatch on the platform (copper roof)
pi_, pj_ = int((TW["pole_uv"][0] - XA) / S), int((TW["pole_uv"][1] - YA) / S)
hu = tc - 1.6 * (tc - np.array(TW["pole_uv"])) / max(np.linalg.norm(tc - np.array(TW["pole_uv"])), 1e-6)
hatch_c = (int(round((tc[0] + (tc[0] - TW["pole_uv"][0]) * 0.9 - XA) / S - 0.5)),
           int(round((tc[1] + (tc[1] - TW["pole_uv"][1]) * 0.9 - YA) / S - 0.5)))
hatch = np.zeros_like(tower)
hatch[hatch_c[0]:hatch_c[0] + 2, hatch_c[1]:hatch_c[1] + 2, k_plat + 1:k_plat + 5] = True
hatch_roof = np.zeros_like(tower)
hatch_roof[hatch_c[0]:hatch_c[0] + 2, hatch_c[1]:hatch_c[1] + 2, k_plat + 5] = True
tower |= hatch
struct |= tower; solid |= tower
print("tower axis", tc.round(2), "base plates", kgT, "->", k_base, "platform", k_plat, "parapet", k_par)

# ------------------------------------------------------------------ photo colours
w = NS.astype(np.float32)
acc = RGB.astype(np.float32) * w[..., None]; ws = w.copy()
have = ws > 0
frgb = np.zeros_like(acc)
frgb[have] = acc[have] / ws[have][..., None]
kern = np.ones((3, 3, 3), np.float32)
for it in range(6):
    a2 = np.stack([ndi.convolve(frgb[..., c] * have, kern, mode="constant") for c in range(3)], -1)
    w2 = ndi.convolve(have.astype(np.float32), kern, mode="constant")
    newly = (~have) & (w2 > 0)
    frgb[newly] = a2[newly] / w2[newly][..., None]
    have |= newly
sm_w = ndi.gaussian_filter(have.astype(np.float32), 0.8)
frgb_s = np.stack([ndi.gaussian_filter(frgb[..., c] * have, 0.8) for c in range(3)], -1) / np.maximum(sm_w, 1e-3)[..., None]
del acc, a2
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
# colour of the bare-earth surface: the texture at ground level (under the canopy the mesh shows the crowns)
kg_tex = np.clip(surf_k, 0, NZ - 1)
gtex = frgb[I2, J2, kg_tex]
h_t, s_t, v_t = hsv(topcol)
h_g, s_g, v_g = hsv(gtex)

# ------------------------------------------------------------------ trees
chm_ground = np.where(veg_col, np.maximum(zlow, G), G)
chm = ndi.median_filter(DSM - chm_ground, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=2), iterations=1)
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(lodcol | tower_zone, iterations=1) & ~houses
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.7)
mf5 = ndi.maximum_filter(chs, size=5); mf7 = ndi.maximum_filter(chs, size=7)
tops = vegmask & (chs == mf5) & (chs > 3.0) & ((chs < 16) | (chs == mf7))
markers, ntree = ndi.label(tops)
_, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
seg = np.where(vegmask, markers[ni, nj], 0)
bnd = np.zeros_like(seg, bool)
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    bnd |= np.roll(seg, (dx, dy), (0, 1)) != seg
dist_b = ndi.distance_transform_edt(~bnd)
crown = np.zeros((NX, NY, NZ), bool); tree_id = np.zeros((NX, NY, NZ), np.int32)
trunk = np.zeros((NX, NY, NZ), bool); trunk_id = np.zeros((NX, NY, NZ), np.int32)
isv = (L[:, 3] == 1) & (L[:, 2] > chm_ground[li, lj] + 1.0)
segv = seg[li[isv], lj[isv]]; zv = L[isv, 2]
FOLIAGE = {"green": (10, 2, 288), "deep": (2, 288, 288), "olive": (115, 330, 288),
           "yellow": (14, 115, 330), "orange": (191, 25, 484), "rust": (25, 484, 320)}
tree_fam = {}; why = {}
objs = ndi.find_objects(seg); mobjs = ndi.find_objects(markers)
top_struct = top_of(struct)
for t in range(1, ntree + 1):
    sl = objs[t - 1] if t - 1 < len(objs) else None
    if sl is None:
        continue
    cells = np.argwhere(seg[sl] == t) + [sl[0].start, sl[1].start]
    if len(cells) < 3:
        why["small"] = why.get("small", 0) + 1; continue
    mc = np.argwhere(markers[mobjs[t - 1]] == t) + [mobjs[t - 1][0].start, mobjs[t - 1][1].start]
    ti, tj = np.round(mc.mean(0)).astype(int)
    if edge_d[ti, tj] < 2:
        why["edge"] = why.get("edge", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = DSM[mc[:, 0], mc[:, 1]].max()
    hgt_t = zt - gt
    if hgt_t < 2.5:
        why["low"] = why.get("low", 0) + 1; continue
    R = np.clip(np.sqrt(len(cells) / np.pi) * 1.15, 1.5, 0.42 * hgt_t + 1.8)
    zz = zv[segv == t]
    basez = np.percentile(zz, 8) if len(zz) > 20 else gt + 0.4 * hgt_t
    basez = np.clip(basez, gt + max(1.6, 0.2 * hgt_t), zt - max(2.0, 0.52 * hgt_t))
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
    zm = 0.5 * (basez + zt); a = zt - zm
    for (ci, cj) in cells:
        rr = np.hypot(ci - ti, cj - tj) / R
        if rr >= 1.0 or edge_d[ci, cj] < 1.5:
            continue
        f = (1 - rr ** 2.4) ** (1 / 2.4)
        top_c = min(DSM[ci, cj] + 0.4, zm + a * f)
        top_c -= H * 2.0 * max(0.0, 1.0 - dist_b[ci, cj] / 2.0)
        top_c -= H * 3.0 * max(0.0, 1.0 - (edge_d[ci, cj] - 1) / 3.0)
        bot_c = max(zm - a * f * 0.9, ground_z[ci, cj] + 1.0)
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci, cj] + 1, top_struct[ci, cj] + 2), kof(top_c)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
    kb = surf_k[ti, tj] + 1; kt = kof(zm - a * 0.5) + 1
    if kt > kb:
        cols_ = [(ti, tj)] + ([(ti + 1, tj), (ti, tj + 1), (ti + 1, tj + 1)] if hgt_t > 17 else [])
        for (a_, b_) in cols_:
            if a_ < NX and b_ < NY:
                trunk[a_, b_, surf_k[a_, b_] + 1:kt] = True; trunk_id[a_, b_, surf_k[a_, b_] + 1:kt] = t
        nb = 2 + int(R > 3) + int(R > 5)
        for b in range(nb):
            ang_b = rng.uniform(0, 2 * np.pi) if b == 0 else ang_b + 2 * np.pi / nb + rng.uniform(-0.4, 0.4)
            ln = int(min(R * 0.45, 3)) + 1
            kk = kt - 2 - rng.integers(0, 3)
            for s_ in range(1, ln + 1):
                bi, bj = int(round(ti + np.cos(ang_b) * s_)), int(round(tj + np.sin(ang_b) * s_))
                if 0 <= bi < NX and 0 <= bj < NY:
                    trunk[bi, bj, min(kk + s_, NZ - 1)] = True; trunk_id[bi, bj, min(kk + s_, NZ - 1)] = t
crown &= ~solid; trunk &= ~solid; crown &= ~trunk
fp_id = np.where(crown, tree_id, 0).max(2)
near_masonry = ndi.binary_dilation((struct & ~terrain).any(2), iterations=2)
for t in list(tree_fam):
    fp = fp_id == t
    n = int(fp.sum())
    thin = not ndi.binary_erosion(fp, structure=np.ones((2, 2)), border_value=0).any()
    ks_ = np.nonzero((tree_id == t).any((0, 1)))[0]
    hemmed = (fp & near_masonry).sum() > 0.3 * max(n, 1)
    narrow = hemmed and n > 4 and not ndi.binary_erosion(fp, structure=np.ones((3, 3)), border_value=0).any()
    columnar = hemmed and len(ks_) and (ks_.max() - ks_.min() + 1) * H > 2.2 * 2 * np.sqrt(max(n, 1) / np.pi)
    if (n >= 3 and thin) or narrow or columnar:
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t)
        why["sliver"] = why.get("sliver", 0) + 1
tree_id[~crown] = 0
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        trunk[trunk_id == t] = False; tree_fam.pop(t); why["stick"] = why.get("stick", 0) + 1
print(why)
print("trees", len(tree_fam), "of", ntree, {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE})

struct2d = (struct & ~terrain).any(2)
bushcol = (~(seg > 0)) & ~struct2d & ~houses & ~road & (LOWVEG >= 2) & (chm > 0.5) & (edge_d >= 1.5)
bushcol |= (~(seg > 0)) & ~struct2d & ~houses & ~road & (chm > 0.8) & (chm <= 2.5) & (Vc >= 2) & (edge_d >= 1.5)
bushcol &= ~ndi.binary_dilation(tower_zone | lodcol, iterations=1)
bushcol = ndi.binary_opening(bushcol, iterations=1) | (bushcol & (noise2d < 0.12))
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
lab_v = srgb2lab(frgb_s); Lv, bv = lab_v[..., 0], lab_v[..., 2]

# stone palette for the masonry (Osning sandstone and limestone: warm grey-beige, weathered dark, light repairs)
orient = np.full((NX, NY, NZ), 4, np.int8)
for o_i, nm in enumerate(["xp", "xm", "yp", "ym"]):
    orient[exp_side & air[nm] & (orient == 4)] = o_i
def stone_colours(sel_mask):
    """Masonry colours. The aerial texture of vertical faces is shadowed and blue-tinted, so only the relative
    brightness per facade direction is used; the hue is that of the local sandstone: a patchwork of dark tan and
    light grey, darker weathered courses, light tan repairs, and ivy where the texture is clearly green."""
    Lrel = np.ones_like(Lv)
    for o_i in range(5):
        sel = sel_mask & (orient == o_i)
        if sel.sum() > 50:
            Lrel[sel] = Lv[sel] / max(np.median(Lv[sel]), 1)
    bmed = np.median(bv[sel_mask]) if sel_mask.any() else 0.0
    warmth = blot3 + 0.025 * (bv - bmed)
    mid = np.where(warmth < 0.52, 28, 71)
    bright = np.where(warmth < 0.6, 19, 71)
    c = np.select([Lrel < 0.66, Lrel < 1.3], [72, mid], bright).astype(np.int16)
    ivy = lab_v[..., 1] < -9.0
    c = np.where(ivy, np.where(blot3f < 0.5, 330, 288), c)
    cand = [72, 28, 71, 19, 330, 288]
    votes = np.stack([ndi.uniform_filter(((c == q) & sel_mask).astype(np.float32), size=(3, 3, 5)) for q in cand], -1)
    c = np.asarray(cand, np.int16)[np.argmax(votes, -1)]
    c = np.where((c == 28) & (blot3 > 0.97), 72, c)
    return c

# ------------------------------------------------------------------ terrain
ter = solid & ~struct
gy, gx = np.gradient(G); slope = np.hypot(gx, gy) / S
under = ndi.binary_dilation(seg > 0, iterations=1) | vegmask
green = ((h_g > 50) & (h_g < 200) & (s_g > 0.10)) | ((v_g < 0.25) & under)
grass = (green | grass_osm) & ~road & ~foot & ~steps
paved = ~green & ~under & (s_g < 0.16) & (v_g > 0.33)
forest_floor = pick([28, 2, 330, 288, 70], [5, 3, 2, 2, 2], blot2)
meadow = pick([2, 10, 330, 288], [6, 5, 2, 1], blot2)
meadow = np.where(noise2d < 0.008, 14, np.where(noise2d > 0.994, 15, meadow))      # scattered flowers
meadow = np.where(under, forest_floor, meadow)
cob = pick([71, 72, 151, 19], [5, 3, 1, 1], np.clip(blot2f * 0.6 + noise2d * 0.4, 0, 0.999))
gravel = pick([19, 28, 71], [5, 2, 1], blot2f)
gcol = np.where(grass | under, meadow, np.where(paved & zone, cob, np.where(paved, pick([71, 72], [3, 1], blot2), 28)))
gcol = np.where(houses & ~under, pick([2, 10, 330], [5, 3, 2], blot2), gcol)               # gardens where houses stand
gkind = np.full((NX, NY), SOLID, np.uint8)
pth = foot & ~struct2d
gcol = np.where(pth, np.where(zone, cob, gravel), gcol); gkind[pth] = TILE
stp = steps & ~struct2d; gcol = np.where(stp, 71, gcol); gkind[stp] = TILE
rd = road & ~struct2d; gcol = np.where(rd, np.where(noise2d < 0.06, 71, 72), gcol); gkind[rd] = TILE
pav = paved & zone & ~struct2d; gkind[pav] = TILE
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE

# steep steps of the terrain inside the fortress are its masonry walls (ramparts, Rondelle, Scherpentiner)
wallzone = (ndi.binary_dilation(castle, iterations=3) & (ndi.maximum_filter(slope, size=3) > 0.75)) | castle_rim | inner_walls
side = ter & exp_side & ~((K >= sk - 1) & (K <= sk) & ~ndi.binary_dilation(wallzone, iterations=1)[..., None])
# height of the step down to the lowest neighbour: only tall steps (> 2.4 m) are masonry or bare soil, the small
# steps of a grassy or wooded slope simply continue the surface colour down their side
skp = np.pad(surf_k, 1, mode="edge")
drop = surf_k - np.minimum.reduce([skp[2:, 1:-1], skp[:-2, 1:-1], skp[1:-1, 2:], skp[1:-1, :-2]])
tall = drop > 6
rampart = side & (wallzone & tall)[..., None]
rampart |= side & (ndi.binary_dilation(wallzone, iterations=1) & tall)[..., None] & (K < sk - 1)
edge_col = (I2 == 0) | (I2 == NX - 1) | (J2 == 0) | (J2 == NY - 1)
model_edge = side & edge_col[..., None] & ~rampart
slope_step = side & ~rampart & ~model_edge & ~tall[..., None]
code[slope_step] = np.broadcast_to(gcol[..., None], code.shape)[slope_step]; kind[slope_step] = SOLID
mat[slope_step] = M_TERR
inner_step = side & ~rampart & ~model_edge & ~slope_step
# cut faces at the model edge: soil, then steeply tilted strata of the Teutoburger Wald (sandstone, limestone, marl)
wave = (np.sin(I2 * 0.08 + J2 * 0.05) * 2.0)[..., None] + 0.55 * (I2 - J2)[..., None] * 0.35
band = np.floor(K + wave).astype(int) % 21
strata = np.select([band < 4, band < 6, band < 11, band < 12, band < 17], [19, 28, 71, 151, 28], 72)
strata = np.where((band >= 6) & (band < 11) & (noise < 0.04), 72, strata)
strata = np.where((band < 4) & (noise < 0.03), 28, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(blot3 < 0.3, 308, 70), strata)
code[model_edge] = strata[model_edge]; kind[model_edge] = SOLID; mat[model_edge] = M_CUT
soil = np.where(blot3 < 0.25, 308, np.where(blot3 < 0.6, 70, 28))
code[inner_step] = soil[inner_step]; kind[inner_step] = SOLID; mat[inner_step] = M_TERR

# ------------------------------------------------------------------ castle masonry and buildings
st = struct & exposed & ~tower
keave = np.where(lodcol, kof(np.nan_to_num(LEAVE, nan=1e4)), NZ)
colTop = top_of(struct & ~tower)
lod_roof = st & lodcol[..., None] & (K >= keave[..., None]) & ~((LRT == 1000)[..., None] & ~exp_top)
flat_top = st & exp_top & ~lod_roof
facade = st & ~lod_roof & ~flat_top
wall_sel = facade | rampart
stone = stone_colours(wall_sel)
# columns in the middle of a battered wall face (tall step down and tall step up): the whole face is stone,
# so the ramparts read as one masonry slope instead of stone/grass stripes
rise = np.maximum.reduce([skp[2:, 1:-1], skp[:-2, 1:-1], skp[1:-1, 2:], skp[1:-1, :-2]]) - surf_k
mid_face = wallzone & tall & (rise > 6)
face_top = ter & (K >= sk - 1) & (K <= sk) & mid_face[..., None]
rampart |= face_top
code[rampart] = stone[rampart]; kind[rampart] = SOLID; mat[rampart] = M_FAC
kind[face_top & exp_top] = TILE
# restaurant: rendered walls (light), stone base course
rest_col = lodcol & np.isin(LPART, [n for n, p in enumerate(PARTS) if p["zg"] < 175.0])
plaster = np.where(blot3f < 0.75, 151, 71)
hg = ZC - np.nan_to_num(LZG, nan=Z0)[..., None]
fac_c = np.where(rest_col[..., None], np.where(hg < 1.2, 28, plaster), stone)
code[facade] = fac_c[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
roofc = np.where(blot3 < 0.82, 320, 4)                                             # clay tiles in patches
code[lod_roof] = roofc[lod_roof]; kind[lod_roof] = SOLID; mat[lod_roof] = M_ROOF
kind[lod_roof & exp_top] = TILE
# flat tops: wall crowns and parapets in stone, the BIZ roof in tan, paving in grey
flatc = np.where(Lv > 62, np.where(bv > 9, 19, 151), np.where(Lv > 45, np.where(bv > 9, 28, 71), 72))
flatc = np.where(blot3f < 0.04, 72, flatc)
greentop = flat_top & (((hsv(frgb_s)[0] > 55) & (hsv(frgb_s)[0] < 190) & (hsv(frgb_s)[1] > 0.12)))
flatc = np.where(greentop, pick([2, 330, 288, 10], [5, 3, 2, 1], blot3), flatc)    # turf and ivy on the wall crowns
code[flat_top] = flatc[flat_top]; kind[flat_top] = TILE; mat[flat_top] = M_FLAT

# windows on the restaurant (artistic: the aerial texture does not resolve them): regular rows, recessed one stud
hpl = np.floor(hg / H).astype(int)
row = ((hpl % 8) >= 2) & ((hpl % 8) < 6) & (hg > 2.0) & (K < keave[..., None] - 2)
cont_up = np.pad(facade[:, :, 3:], ((0, 0), (0, 0), (0, 3)))
nwin = 0
for nm, (dx, dy) in {"xp": (1, 0), "xm": (-1, 0), "yp": (0, 1), "ym": (0, -1)}.items():
    u_ = (J2 if dx != 0 else I2)[..., None]
    f = facade & air[nm] & rest_col[..., None] & row & cont_up & ((u_ % 3) == 1)
    a_ = facade & air[nm]
    if dx != 0:
        flat = np.pad(a_[:, 1:], ((0, 0), (0, 1), (0, 0))) & np.pad(a_[:, :-1], ((0, 0), (1, 0), (0, 0)))
    else:
        flat = np.pad(a_[1:], ((0, 1), (0, 0), (0, 0))) & np.pad(a_[:-1], ((1, 0), (0, 0), (0, 0)))
    for i, j, k in np.argwhere(f & flat):
        bi, bj, b2i, b2j = i - dx, j - dy, i - 2 * dx, j - 2 * dy
        if 0 <= b2i < NX and 0 <= b2j < NY and struct[bi, bj, k] and struct[b2i, b2j, k]:
            solid[i, j, k] = False; occ[i, j, k] = False; struct[i, j, k] = False
            code[i, j, k] = -1; kind[i, j, k] = AIR; mat[i, j, k] = 0
            code[bi, bj, k] = 0; kind[bi, bj, k] = SOLID; mat[bi, bj, k] = M_GLASS
            nwin += 1
print("window voxels", nwin)

# ------------------------------------------------------------------ the tower: colours and details
tw_exp = tower & exposed
tstone = np.where(blot3f < 0.55, 19, np.where(blot3f < 0.80, 28, np.where(blot3f < 0.93, 71, 151))).astype(np.int16)
tstone = np.where((tower & (K <= k_base + 2)), np.where(blot3f < 0.45, 28, np.where(blot3f < 0.8, 19, 72)), tstone)
code[tower] = tstone[tower]; kind[tower] = SOLID; mat[tower] = M_TOWER
ring = tower & ((K == k_plat - 2) | (K == k_base))                                   # string courses
code[ring & tw_exp] = 71
top_t = tower & exp_top & ~hatch
code[top_t & (K == k_plat)] = 19; kind[top_t] = TILE
code[hatch & exposed] = 28
code[hatch_roof] = 378; kind[hatch_roof] = TILE; mat[hatch_roof] = M_ROOF
occ |= hatch_roof; solid |= hatch_roof
# arched slit windows on the shaft (artistic): dark one-stud niches on four sides at three levels
nslit = 0
for k_mid in (kof(TW["z_base_top"] + 4.5), kof(TW["z_base_top"] + 10.0), kof(TW["z_base_top"] + 15.5)):
    for a0 in (-np.pi / 2 + 0.25, np.pi / 2 + 0.25, 0.25):
        pu, pv = tc[0] + np.cos(a0) * (r_s - 0.3), tc[1] + np.sin(a0) * (r_s - 0.3)
        i, j = int((pu - XA) / S), int((pv - YA) / S)
        for k in range(k_mid - 2, k_mid + 2):
            if 0 <= i < NX and 0 <= j < NY and tower[i, j, k] and exposed[i, j, k]:
                code[i, j, k] = 0; mat[i, j, k] = M_GLASS; nslit += 1
# flag pole and the Bielefeld flag with the red-white chevrons ("Sparren") of the Counts of Ravensberg
k_tip = kof(TW["pole_tip"])
pole = np.zeros_like(tower)
pole[pi_, pj_, k_plat + 1:k_tip + 1] = True
code[pole] = 71; kind[pole] = TRUNK; mat[pole] = M_TOWER
code[pi_, pj_, k_tip - 1:k_tip + 1] = 297
kft, kfb = kof(TW["flag_top"]), kof(TW["flag_bottom"])
fd = TW["flag_dir"]
flag = np.zeros_like(tower)
for s_ in range(1, 4):
    fi, fj = pi_ + fd[0] * s_, pj_ + fd[1] * s_
    for k in range(kfb, kft + 1):
        flag[fi, fj, k] = True
        chev = (k - kfb + abs(s_ - 2)) // 2 % 2          # chevron stripes, point towards the pole
        code[fi, fj, k] = 4 if chev == 0 else 15
        kind[fi, fj, k] = SOLID; mat[fi, fj, k] = M_TOWER
# the top flag row reaches over the pole so the flag hangs from one plate gripped by the pole
code[pi_, pj_, kft] = code[pi_ + fd[0], pj_ + fd[1], kft]; kind[pi_, pj_, kft] = SOLID
occ |= pole | flag; solid |= flag
print("tower slit windows", nslit)

# ------------------------------------------------------------------ the Great Elector monument (stylised)
sn = [e for e in json.load(open(os.path.join(os.path.dirname(cfg["osm_castle"]), "castle_nodes.json")))["elements"]
      if e["id"] == cfg["statue_osm_node"]][0]
sx, sy = tr.transform(sn["lon"], sn["lat"]); su, sv = FR.to_local(sx, sy)
si, sj = int((su - XA) / S), int((sv - YA) / S)
kst = surf_k[si:si + 2, sj:sj + 2].max() + 1
ped = np.zeros_like(tower); ped[si:si + 2, sj:sj + 2, kst:kst + 8] = True
for blk in (ped,):
    solid[blk] = True; occ[blk] = True; struct[blk] = True
code[ped] = np.where(blot3f[ped] < 0.5, 71, 151); kind[ped] = SOLID; mat[ped] = M_FAC
kind[ped & (K == kst + 7)] = TILE
fig_k = kst + 8
for k in range(fig_k, fig_k + 6):
    code[si, sj, k] = 308 if k < fig_k + 5 else 72; kind[si, sj, k] = TRUNK; mat[si, sj, k] = M_FAC; occ[si, sj, k] = True
print("statue at", si, sj, "ground plate", kst)

# ------------------------------------------------------------------ vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
cvis = crown & exposed
for t, fam in tree_fam.items():
    l1, l2, l3 = FOLIAGE[fam]
    sel = cvis & (tree_id == t)
    c_top = np.where(blot3 < 0.6, l1, l2); c_side = np.where(blot3 < 0.55, l2, l3)
    code[sel] = np.where(exp_top, c_top, c_side)[sel]
kind[crown] = LEAF
code[crown & ~cvis] = 288                                        # crown interior (kept solid: fewer, larger parts)
bc = pick([288, 2, 330, 10], [4, 4, 2, 1], blot3)
code[bush] = bc[bush]; kind[bush] = LEAF

# ------------------------------------------------------------------ interior
air2 = airmap(occ); exposed2 = air2["xp"] | air2["xm"] | air2["yp"] | air2["ym"] | air2["zp"]
kind[occ & ~exposed2 & (kind == AIR)] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID
mat[occ & (mat == 0) & terrain] = M_TERR

# ------------------------------------------------------------------ plinth + nameplate (north-east = city side)
MW, ME, MS, MN, PL = 2, 2, 10, 2, 6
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
    "P": ["1111.", "1...1", "1...1", "1111.", "1....", "1....", "1...."],
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "B": ["1111.", "1...1", "1...1", "1111.", "1...1", "1...1", "1111."],
    "U": ["1...1", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "G": [".111.", "1...1", "1....", "1.111", "1...1", "1...1", ".111."],
    "I": ["111", ".1.", ".1.", ".1.", ".1.", ".1.", "111"],
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
    "F": ["11111", "1....", "1....", "1111.", "1....", "1....", "1...."],
    "D": ["1111.", "1...1", "1...1", "1...1", "1...1", "1...1", "1111."],
    " ": ["...."] * 7,
}
text = cfg.get("title", cfg["name"]).upper()
glyphs = [FONT.get(ch, FONT[" "]) for ch in text]
total = sum(len(g[0]) for g in glyphs) + len(glyphs) - 1
icur = MW + NX // 2 - total // 2
j_top = MS - 2
letters = np.zeros((NX2, NY2), bool)
for g in glyphs:
    for r in range(7):
        for c_ in range(len(g[r])):
            if g[r][c_] == "1":
                letters[icur + c_, j_top - r] = True
    icur += len(g[0]) + 1
code2[letters, PL - 1] = 297; kind2[letters, PL - 1] = LETTER; mat2[letters, PL - 1] = M_LET

np.savez_compressed(out, code=code2, kind=kind2, mat=mat2, plinth=PL, seg=seg, foot=foot2d, origin=np.array([MW, MS, kmin]),
                    cfg=json.dumps(cfg), z_cut=ZCUT)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

"""Stage B (Burg Schnellenberg): turn the raw voxel grid into an artistic LEGO voxel model of the hill castle.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, courtyards, roofs, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, spire shafts)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone (spire tips)
mat: 1 terrain 2 roof 3 facade 4 flat top 5 vegetation 6 plinth 7 cut 8 letter 9 glass/door 10 tower roof

Geometry of the castle: the LoD2 model generalises the Oberburg (with its courtyard) and the Vorburg ranges to
flat boxes, so every building column is filled up to the roof height measured by the laser scan (single-return
points of class 20 = masonry and slate). The photo mesh gives the colours, DGM1 the hill, the laser scan the trees.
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

G, RGB, NS, NZS = v["G"], v["rgb"], v["n"], v["nz"].astype(np.float32)
LD = np.load(cfg["lod2_raster"])
LPART, LZG = LD["part"], LD["zg"]
lodcol = LPART >= 0
VEG, DSM, LOWVEG = v["veg"], v["dsm"], v["lowveg"]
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
def geom_of(e):
    g = e.get("geometry") or []
    if not g and e.get("type") == "relation":
        g = [p for m in e.get("members", []) for p in (m.get("geometry") or [])]
    return g
osm_c = json.load(open(cfg["osm_castle"]))["elements"]
osm_p = json.load(open(cfg["osm_paths"]))["elements"]
castle_poly = raster(lambda d: [d.polygon(to_cell(geom_of(e)), fill=1) for e in osm_c if e.get("id") == cfg["castle_osm_id"]])
obld = raster(lambda d: [d.polygon(to_cell(geom_of(e)), fill=1) for e in osm_c
                         if "building" in e.get("tags", {}) and len(geom_of(e)) > 2])
WIDTH = {"footway": 2.0, "path": 1.6, "steps": 2.0, "track": 2.8, "service": 3.6, "unclassified": 4.5,
         "residential": 5.0, "secondary": 7.0, "pedestrian": 4.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("geometry"):
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
foot = lines({"footway", "path", "steps", "pedestrian"}); track = lines({"track"})
road = lines({"service", "unclassified", "residential", "secondary"})
meadow_osm = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                               if e.get("tags", {}).get("landuse") in ("meadow", "grass") and len(e.get("geometry", [])) > 2])

# ------------------------------------------------------------------ LiDAR per column
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
hagL = L[:, 2] - G[li, lj]; multi = L[:, 5] > 1; cls = L[:, 3]
isb = (cls == 20) & ~multi & (hagL > 1.0)                        # masonry and roofs
isv = ((cls == 1) | ((cls == 20) & multi)) & (hagL > 1.0)         # foliage
colL = li * NY + lj
nb = np.bincount(colL[isb], minlength=NX * NY).reshape(NX, NY)
nv = np.bincount(colL[isv], minlength=NX * NY).reshape(NX, NY)
def col_pct(sel, q):
    z = np.full(NX * NY, np.nan)
    o = np.lexsort((L[sel, 2], colL[sel])); cs = colL[sel][o]; zs = L[sel, 2][o]
    st = np.searchsorted(cs, np.arange(NX * NY)); cnt = np.bincount(cs, minlength=NX * NY)
    ok = cnt > 0
    z[ok] = zs[np.minimum(st[ok] + np.floor(q * (cnt[ok] - 1)).astype(int), len(zs) - 1)]
    return z.reshape(NX, NY)
zb90 = col_pct(isb, 0.9); zbmax = col_pct(isb, 1.0)
Vc = VEG.sum(2).astype(float)

# ------------------------------------------------------------------ castle buildings and walls from the laser scan
zone = ndi.binary_dilation(castle_poly | obld | lodcol, iterations=4)
bm = (nb >= 4) & (nb >= 0.5 * nv) & zone
bm = ndi.binary_closing(bm, structure=np.ones((3, 3))) & zone
lab, nl = ndi.label(bm)
sizes = ndi.sum(bm, lab, range(1, nl + 1))
bm = np.isin(lab, 1 + np.nonzero(sizes >= 6)[0])
zr = np.where(bm & (nb >= 2), zb90, np.nan)
for it in range(4):                                               # closed pinholes: mean of neighbours
    nanm = bm & np.isnan(zr)
    if not nanm.any():
        break
    zz = np.nan_to_num(zr); ww = (~np.isnan(zr)).astype(float)
    s = ndi.uniform_filter(zz * ww, 3); w = ndi.uniform_filter(ww, 3)
    zr[nanm & (w > 0)] = (s / np.maximum(w, 1e-9))[nanm & (w > 0)]
zr = np.where(bm, np.nan_to_num(zr, nan=np.nanmedian(zr)), np.nan)
# isolated one-column spikes (chimneys, the flag pole, spire needles) are flattened here and rebuilt below
med = ndi.median_filter(np.nan_to_num(zr, nan=-1e3), size=3)
spike = bm & (zr - med > 2.5)
spikes = [(int(i), int(j), float(zbmax[i, j])) for i, j in np.argwhere(spike)]
zr = np.where(spike, med, zr)
hb = np.where(bm, zr - G, 0.0)                                    # building height above ground
ktop = np.where(bm, np.floor((zr - Z0) / H - 0.5).astype(int), -1)
dist_in = ndi.distance_transform_edt(bm)
# a building is a "house" (rooms, windows) where it is thick and tall; else a curtain / garden wall
house = bm & (ndi.maximum_filter(dist_in, size=3) >= 2.0) & (hb > 3.0)
wall2d = bm & ~house
print("building columns", int(bm.sum()), "house", int(house.sum()), "walls", int(wall2d.sum()), "spikes", len(spikes))

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
struct = bm[..., None] & (K <= ktop[..., None])
solid = struct | terrain
foot2d = (G >= ZCUT) | ndi.binary_dilation(bm, iterations=3)
foot2d = ndi.binary_closing(ndi.binary_opening(foot2d, iterations=2), iterations=2)
lab, nl = ndi.label(foot2d)
if nl > 1:
    sizes = ndi.sum(foot2d, lab, range(1, nl + 1)); foot2d = lab == (1 + np.argmax(sizes))
foot2d = ndi.binary_fill_holes(foot2d)
kB = kof(ZCUT)
solid &= foot2d[..., None]; solid[:, :, :kB] = False; struct &= solid; terrain &= solid
need = foot2d & (top_of(solid) < kB)
solid[need, kB] = True; terrain[need, kB] = True
surf_k = top_of(terrain)                                          # ground surface (also under buildings)
ground_z = Z0 + (surf_k + 1) * H
edge_d = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1]
edge_m = edge_d / CM

# ------------------------------------------------------------------ photo colours
w = NS.astype(np.float32)
acc = RGB.astype(np.float32) * w[..., None]
have = w > 0
frgb = np.zeros_like(acc); frgb[have] = acc[have] / w[have][..., None]
kern = np.ones((3, 3, 3), np.float32)
for it in range(6):
    a2 = np.stack([ndi.convolve(frgb[..., c] * have, kern, mode="constant") for c in range(3)], -1)
    w2 = ndi.convolve(have.astype(np.float32), kern, mode="constant")
    newly = (~have) & (w2 > 0)
    frgb[newly] = a2[newly] / w2[newly][..., None]
    have |= newly
sm_w = ndi.gaussian_filter(have.astype(np.float32), 0.8 * CM)
frgb_s = np.stack([ndi.gaussian_filter(frgb[..., c] * have, 0.8 * CM) for c in range(3)], -1) / np.maximum(sm_w, 1e-3)[..., None]
del acc, frgb
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
h_t, s_t, v_t = hsv(topcol)

# ------------------------------------------------------------------ trees
chm = ndi.median_filter(DSM - G, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=int(2 * CM)), iterations=int(CM))
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(bm, iterations=1) & ~(obld & ~zone) & foot2d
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
isvv = (cls == 1) & (L[:, 2] > G[li, lj] + 1.0)
segv = seg[li[isvv], lj[isvv]]; zv = L[isvv, 2]
FOLIAGE = {"green": (10, 2, 288), "deep": (2, 288, 288), "olive": (115, 330, 288),
           "yellow": (115, 330, 288), "orange": (191, 25, 484), "rust": (25, 484, 320),
           "conifer": (288, 288, 2)}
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
    narrow_tall = hgt > 14 and Rm < 0.22 * hgt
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
    if narrow_tall and fam in ("deep", "green") and vv < 0.33:
        fam = "conifer"
    tree_fam[t] = fam
    zm = 0.5 * (base + zt); a = zt - zm
    for (ci, cj) in cells:
        rr = np.hypot(ci - ti, cj - tj) / CM / Rm
        if rr >= 1.0 or edge_m[ci, cj] < 0.75 or not foot2d[ci, cj]:
            continue
        if fam == "conifer":                                    # cone-shaped crown
            top_c = min(DSM[ci, cj] + 0.4, zt - (zt - base) * rr)
            bot_c = max(base, ground_z[ci, cj] + 1.0)
        else:
            f = (1 - rr ** 2.4) ** (1 / 2.4)
            top_c = min(DSM[ci, cj] + 0.4, zm + a * f)
            bot_c = max(zm - a * f * 0.9, ground_z[ci, cj] + 1.0)
        top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci, cj] / 2.0)
        top_c -= 1.2 * max(0.0, 1.0 - (edge_m[ci, cj] - 0.5) / 3.0)
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci, cj] + 1), kof(top_c)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
    kb = surf_k[ti, tj] + 1; kt = kof(zm - a * 0.5) + 1
    if kt > kb:
        cols = [(ti, tj)] + ([(ti + 1, tj), (ti, tj + 1), (ti + 1, tj + 1)] if hgt > 22 else [])
        for (a_, b_) in cols:
            if a_ < NX and b_ < NY:
                trunk[a_, b_, surf_k[a_, b_] + 1:kt] = True; trunk_id[a_, b_, surf_k[a_, b_] + 1:kt] = t
        nbr = 2 + int(Rm > 3) + int(Rm > 5)
        for b in range(nbr):
            ang = rng.uniform(0, 2 * np.pi) if b == 0 else ang + 2 * np.pi / nbr + rng.uniform(-0.4, 0.4)
            ln = int(min(Rm * 0.45, 3) * CM) + 1
            kk = kt - 2 - rng.integers(0, 3)
            for s_ in range(1, ln + 1):
                bi, bj = int(round(ti + np.cos(ang) * s_)), int(round(tj + np.sin(ang) * s_))
                kz = min(kk + int(s_ * 1.2), NZ - 1)
                if 0 <= bi < NX and 0 <= bj < NY:
                    trunk[bi, bj, kz] = True; trunk_id[bi, bj, kz] = t
crown &= ~solid; trunk &= ~solid; crown &= ~trunk
fp_id = np.where(crown, tree_id, 0).max(2)
near_masonry = ndi.binary_dilation(bm, iterations=int(2 * CM))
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

bushcol = (~(seg > 0)) & ~bm & ~road & ~track & foot2d & (LOWVEG >= 2) & (chm > 0.5) & (edge_m >= 0.75)
bushcol |= (~(seg > 0)) & ~bm & ~road & ~track & foot2d & (chm > 0.8) & (chm <= 2.5) & (Vc >= 2) & (edge_m >= 0.75)
bushcol &= ~ndi.binary_dilation(bm, iterations=1) | castle_poly       # garden hedges inside the castle stay
bushcol &= ~bm
bushcol = ndi.binary_opening(bushcol, iterations=1) | (bushcol & (noise2d < 0.1))
bh = np.clip(chm, 0.6, 2.2)
bush = bushcol[..., None] & (K > surf_k[..., None]) & (K <= (surf_k + np.round(bh / H)).astype(int)[..., None])
bush &= ~crown & ~trunk & ~solid

# ------------------------------------------------------------------ colouring setup
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8)
mat = np.zeros((NX, NY, NZ), np.uint8)
occ = solid | crown | trunk | bush
DIRS4 = {"xp": (1, 0), "xm": (-1, 0), "yp": (0, 1), "ym": (0, -1)}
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
gy, gx = np.gradient(G); slope = np.hypot(gx, gy) / S
under = ndi.binary_dilation(seg > 0, iterations=1) | vegmask
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.10)) | ((v_t < 0.25) & under)
grass = (green | meadow_osm) & ~road & ~foot & ~track
gravel = ~grass & ~under & (h_t >= 8) & (h_t < 45) & (s_t > 0.12) & (v_t > 0.38)      # reddish courtyard gravel
paved = ~grass & ~under & ~gravel & (s_t < 0.16) & (v_t > 0.33)
inner = castle_poly & ~bm                                         # courtyards and gardens
forest_floor = pick([28, 70, 330, 484, 308, 2, 288], [6, 1.6, 3, 0.6, 1, 2.2, 2.2], blot2)
meadow = pick([2, 10, 330, 288], [6, 5, 2, 1], blot2)
meadow = np.where(noise2d < 0.02, 14, np.where(noise2d > 0.987, 15, meadow))            # scattered flowers
lawn = pick([10, 2, 326], [6, 3, 0.4], blot2f)                                            # mown castle lawns
sett = pick([71, 72, 151, 28], [5, 4, 0.4, 0.6], np.clip(blot2 * 0.8 + noise2d * 0.2, 0, 0.999))
grav = pick([84, 19, 28], [6, 2, 1], np.clip(blot2 * 0.85 + noise2d * 0.15, 0, 0.999))
rockc = pick([72, 71, 0, 28], [6, 3, 1, 1], blot2)
gcol = np.where(under, forest_floor, np.where(grass, np.where(inner, lawn, meadow), np.where(gravel, grav, np.where(paved, sett, 28))))
gcol = np.where((slope > 1.4) & ~grass & ~paved & ~gravel, rockc, gcol)
gkind = np.where(grass | under, SOLID, TILE).astype(np.uint8)
pth = (foot | track) & ~bm
gcol = np.where(pth, np.where(inner, grav, pick([19, 28, 19], [5, 2, 1], blot2f)), gcol); gkind[pth] = TILE
rd = road & ~bm; gcol = np.where(rd, np.where(noise2d < 0.06, 71, 72), gcol); gkind[rd] = TILE
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
# cut faces: soil band, then folded Sauerland slate and greywacke
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.09 + J2 * 0.05) * 2.2 + np.sin(J2 * 0.031) * 3.0)[..., None]
band = np.floor(K + wave).astype(int) % 23
strata = np.select([band < 2, band < 9, band < 10, band < 17, band < 19], [308, 72, 0, 72, 28], 0)
strata = np.where((band >= 2) & (band < 9) & (noise < 0.12), 71, strata)
strata = np.where((band >= 10) & (band < 17) & (noise < 0.10), 0, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ castle: roof / facade split
st = struct & exposed
ktopn = {}
STEP = int(round(2.6 / H))                     # a step of more than 2.6 m between building columns is a wall
roof_side = np.zeros(code.shape, bool); fac_side = np.zeros(code.shape, bool)
for nm, (dx, dy) in DIRS4.items():
    nt = np.full((NX, NY), -1)
    xs = slice(max(dx, 0), NX + min(dx, 0)); xd = slice(max(-dx, 0), NX + min(-dx, 0))
    ys = slice(max(dy, 0), NY + min(dy, 0)); yd = slice(max(-dy, 0), NY + min(-dy, 0))
    nt[xd, yd] = ktop[xs, ys]
    nbm = np.zeros((NX, NY), bool); nbm[xd, yd] = bm[xs, ys]
    gentle = nbm & (ktop - nt <= STEP) & (nt >= 0)
    e = st & air[nm]
    roof_side |= e & gentle[..., None] & (K > nt[..., None])
    fac_side |= e & ~(gentle[..., None] & (K > nt[..., None]))
roofv = (st & exp_top & house[..., None]) | (roof_side & ~fac_side)
walltop = st & exp_top & wall2d[..., None]
facade = st & ~roofv & ~walltop
# tower roofs: the columns of the four towers rise far above the ranges around them
loc_med = ndi.median_filter(np.where(bm, zr, -1e3), size=15)
tower2d = bm & (zr - np.maximum(loc_med, G + 6) > 4.0) & (hb > 18)
tower2d = ndi.binary_opening(tower2d, structure=np.ones((2, 2)))
tlab, ntw = ndi.label(ndi.binary_dilation(tower2d, iterations=1) & bm)
print("towers", ntw, [(int(c[0].start), int(c[1].start), int(c[0].stop - c[0].start), int(c[1].stop - c[1].start))
                       for c in ndi.find_objects(tlab)])

lab_v = srgb2lab(frgb_s); Lv, av, bv = lab_v[..., 0], lab_v[..., 1], lab_v[..., 2]
orient = np.full((NX, NY, NZ), 4, np.int8)
for o_i, nm in enumerate(["xp", "xm", "yp", "ym"]):
    orient[facade & air[nm] & (orient == 4)] = o_i
Lrel = np.ones_like(Lv)
for o_i in range(5):
    sel = facade & (orient == o_i)
    if sel.sum() > 50:
        Lrel[sel] = Lv[sel] / max(np.median(Lv[sel]), 1)
warm = bv > 7.0
reddish = (av > 9.0) & (Lv < 55)
# Sauerland rubble stone: grey greywacke with brownish patches, lighter dressed corners
# rank of the shadow-corrected brightness among all facade voxels -> about 30 % dark, 25 % brown, 45 % light stone
fl = facade.nonzero(); rk = np.zeros(Lrel.shape, np.float32)
rk[fl] = np.argsort(np.argsort(Lrel[fl])) / max(len(fl[0]) - 1, 1)
fac = np.select([rk < 0.30, (rk < 0.58) & warm, rk < 0.50], [72, 28, 72], 71).astype(np.int16)
fac = np.where((rk >= 0.30) & (rk < 0.58) & ~warm & (blot3 < 0.45), 28, fac)
fac = np.where(reddish & (rk < 0.6), 70, fac)
cand = [72, 28, 71, 70]
votes = np.stack([ndi.uniform_filter(((fac == c) & facade).astype(np.float32), size=(3, 3, 5)) for c in cand], -1)
fac = np.asarray(cand, np.int16)[np.argmax(votes, -1)]
fac = np.where((fac == 71) & (blot3f < 0.06), 72, fac)
fac = np.where((fac == 72) & (blot3f > 0.95), 28, fac)
code[facade] = fac[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
# slate roofs: dark bluish grey with scattered black slates; tower helmets darker
roofc = np.where((ndi.uniform_filter(noise, size=(3, 1, 1)) < 0.2) & ~exp_top, 0, 72)   # a few dark slates in short streaks
twv = (tlab > 0)[..., None] & roofv
roofc = np.where(twv & (blot3f < 0.55), 0, roofc)
code[roofv] = roofc[roofv]; kind[roofv] = SOLID; mat[roofv] = np.where(twv, M_SPIRE, M_ROOF)[roofv]
kind[roofv & exp_top] = TILE
wtc = np.where(blot3f < 0.7, 71, 72)
code[walltop] = wtc[walltop]; kind[walltop] = TILE; mat[walltop] = M_FLAT
print("roof voxels", int(roofv.sum()), "facade", int(facade.sum()), "wall tops", int(walltop.sum()))

# ------------------------------------------------------------------ windows (artistic) on the inhabited ranges
zg_ref = np.where(lodcol, np.nan_to_num(LZG, nan=0), np.nan)
blab, nbl = ndi.label(house)
for b in range(1, nbl + 1):
    sel = (blab == b) & np.isnan(zg_ref)
    if sel.any():
        zg_ref[sel] = np.percentile(G[blab == b], 20)
zg_ref = np.where(np.isnan(zg_ref), G, zg_ref)
hg = ZC - zg_ref[..., None]
hpl = np.floor(hg / H).astype(int)
row = ((hpl % 8) >= 2) & ((hpl % 8) < 6) & (hg > 1.6)
cont_up = np.pad(facade[:, :, 3:], ((0, 0), (0, 0), (0, 3)))
nwin = 0
for nm, (dx, dy) in DIRS4.items():
    u = (J2 if dx != 0 else I2)[..., None]
    f = facade & air[nm] & house[..., None] & ~(tlab > 0)[..., None] & row & cont_up & ((u % 3) == 1)
    a_ = facade & air[nm]
    if dx != 0:
        flat = np.pad(a_[:, 1:], ((0, 0), (0, 1), (0, 0))) & np.pad(a_[:, :-1], ((0, 0), (1, 0), (0, 0)))
    else:
        flat = np.pad(a_[1:], ((0, 1), (0, 0), (0, 0))) & np.pad(a_[:-1], ((1, 0), (0, 0), (0, 0)))
    for i, j, k in np.argwhere(f & flat):
        bi, bj, b2i, b2j = i - dx, j - dy, i - 2 * dx, j - 2 * dy
        if 0 <= b2i < NX and 0 <= b2j < NY and struct[bi, bj, k] and struct[b2i, b2j, k] and k >= surf_k[i + dx if 0 <= i + dx < NX else i, j + dy if 0 <= j + dy < NY else j] + 2:
            solid[i, j, k] = False; occ[i, j, k] = False; struct[i, j, k] = False
            code[i, j, k] = -1; kind[i, j, k] = AIR; mat[i, j, k] = 0
            code[bi, bj, k] = 0 if noise[i, j, k] > 0.12 else 272; kind[bi, bj, k] = SOLID; mat[bi, bj, k] = M_GLASS
            if hpl[i, j, k] % 8 == 2 and facade[i, j, k - 1]:
                code[i, j, k - 1] = 15                                     # white sill under the window
            nwin += 1
print("window voxels", nwin)

# tower slit windows and the gate arch into the Oberburg courtyard (artistic)
def carve(i, j, k0, k1, dx, dy, back=0):
    n = 0
    for k in range(k0, k1):
        if 0 <= i < NX and 0 <= j < NY and struct[i, j, k] and exposed[i, j, k]:
            bi, bj = i - dx, j - dy
            if 0 <= bi < NX and 0 <= bj < NY and struct[bi, bj, k]:
                solid[i, j, k] = False; occ[i, j, k] = False; struct[i, j, k] = False
                code[i, j, k] = -1; kind[i, j, k] = AIR; mat[i, j, k] = 0
                code[bi, bj, k] = back; kind[bi, bj, k] = SOLID; mat[bi, bj, k] = M_GLASS
                n += 1
    return n
nslit = 0
for c in ndi.find_objects(tlab):
    i0, i1, j0, j1 = c[0].start, c[0].stop - 1, c[1].start, c[1].stop - 1
    if i1 - i0 < 4 or j1 - j0 < 4:
        continue
    kt = int(np.median(ktop[c][bm[c]]))
    ic, jc = (i0 + i1) // 2, (j0 + j1) // 2
    for (i, j, dx, dy) in ((i0, jc, -1, 0), (i1, jc, 1, 0), (ic, j0, 0, -1), (ic, j1, 0, 1)):
        for kk in range(kt - 34, kt - 6, 9):
            nslit += carve(i, j, kk, kk + 4, dx, dy)
print("tower slits", nslit)

# spires and flag pole rebuilt from the laser maxima: 1x1 round shaft with a cone
def column(i, j, k0, n_round, color=0, cone=True, finial=None):
    if not (0 <= i < NX and 0 <= j < NY):
        return
    k1 = min(NZ - 4, k0 + n_round)
    occ[i, j, k0:k1] = True; code[i, j, k0:k1] = color; kind[i, j, k0:k1] = TRUNK; mat[i, j, k0:k1] = M_SPIRE
    if cone and k1 + 3 <= NZ:
        occ[i, j, k1:k1 + 3] = True; code[i, j, k1:k1 + 3] = finial or color; kind[i, j, k1:k1 + 3] = CONE
        mat[i, j, k1:k1 + 3] = M_SPIRE
top_k = top_of(occ & ~crown & ~trunk & ~bush)
nsp = 0
for c in ndi.find_objects(tlab):                                   # one spire per tower, at its highest laser point
    zm_ = np.where(bm[c], np.nan_to_num(zbmax[c], nan=-1e3), -1e3)
    a_, b_ = np.unravel_index(np.argmax(zm_), zm_.shape)
    i, j = c[0].start + a_, c[1].start + b_
    zmax = float(zm_[a_, b_]); k = top_k[i, j] + 1
    n_round = kof(zmax) - k - 2
    print(f"  tower at ({i},{j}): roof top {Z0 + k * H:.1f} m, laser max {zmax:.1f} m -> shaft {max(n_round, 0)} plates")
    if n_round >= 1 and k > 0:
        column(i, j, k, n_round, 0, True, 297); nsp += 1
print("spires / poles", nsp)

# ------------------------------------------------------------------ vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
cvis = crown & exposed
for t, fam in tree_fam.items():
    l1, l2, l3 = FOLIAGE[fam]
    sel = cvis & (tree_id == t)
    c_top = np.where(blot3 < 0.6, l1, l2); c_side = np.where(blot3 < 0.55, l2, l3)
    code[sel] = np.where(exp_top, c_top, c_side)[sel]
kind[crown] = LEAF
bc = pick([288, 2, 330, 10], [4, 4, 2, 1], blot3)
code[bush] = bc[bush]; kind[bush] = LEAF

# ------------------------------------------------------------------ interior
kind[occ & ~exposed & (kind == AIR)] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID

# ------------------------------------------------------------------ plinth + nameplate (south-east side)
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
    "B": ["1111.", "1...1", "1...1", "1111.", "1...1", "1...1", "1111."],
    "U": ["1...1", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "G": [".111.", "1...1", "1....", "1.111", "1...1", "1...1", ".111."],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
    " ": ["..."] * 7,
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
                    cfg=json.dumps(cfg), z_cut=ZCUT, bm=bm, house=house, tlab=tlab)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

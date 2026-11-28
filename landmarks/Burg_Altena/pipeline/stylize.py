"""Stage B: turn the raw voxel grid into an artistic LEGO voxel model.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later
decides the part type:
  SOLID  visible plate/brick material
  TILE   smooth top surface (paths, roads, pavement, roofs, plinth)
  HIDDEN interior, colour irrelevant (may be hollowed out)
  TRUNK  tree trunk / branch (round 1x1 parts)
  LEAF   tree crown / bush
  LETTER nameplate glyph tile
Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from palette import LEGO

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER = 0, 1, 2, 3, 4, 5, 6

cfg = json.load(open(sys.argv[1])); out = sys.argv[3]
v = np.load(sys.argv[2])
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg.get("z_cut", 200.0)
rng = np.random.default_rng(7)

G, mesh, RGB, NS, NZS = v["G"], v["mesh"], v["rgb"], v["n"], v["nz"].astype(np.float32)
LD = np.load(cfg.get("lod2_raster", "work/lod2.npz"))
LOCC, LPART, LEAVE, LZG, LRT = LD["occ"], LD["part"], LD["eave"], LD["zg"], LD["rtype"]
lodcol = LPART >= 0
VEG, VEGM, BLD, DSM, LOWVEG = v["veg"], v["vegm"], v["bld"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
noise = rng.random((NX, NY, NZ)); noise2d = rng.random((NX, NY))
def blotch(shape, sigma):
    """Smoothed random field, rank-normalised to uniform [0,1): gives natural colour patches."""
    f = ndi.gaussian_filter(rng.random(shape), sigma)
    r = np.empty(f.size); r[np.argsort(f, axis=None)] = np.arange(f.size) / f.size
    return r.reshape(shape)
blot2 = blotch((NX, NY), 1.3)
blot3 = blotch((NX, NY, NZ), (1.2, 1.2, 2.0))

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

# ------------------------------------------------------------------ OSM rasters
tr = pyproj.Transformer.from_crs(4326, 25832, always_xy=True)
def to_cell(geom):
    xs, ys = tr.transform([p["lon"] for p in geom], [p["lat"] for p in geom])
    return [((x - XA) / S, NY - (y - YA) / S) for x, y in zip(xs, ys)]
def raster(draw_fn):
    im = Image.new("L", (NX, NY), 0); d = ImageDraw.Draw(im); draw_fn(d)
    return np.asarray(im)[::-1].T > 0
osm_c = json.load(open(cfg["osm_castle"]))["elements"]
osm_p = json.load(open(cfg["osm_paths"]))["elements"]
castle = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_c
                            if e.get("tags", {}).get("historic") == "castle"])
blds = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_c
                          if "building" in e.get("tags", {}) and len(e.get("geometry", [])) > 2])
WIDTH = {"footway": 2, "path": 2, "steps": 2, "track": 3, "pedestrian": 3, "service": 4, "residential": 6,
         "secondary": 7, "primary": 8}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("geometry"):
                d.line(to_cell(e["geometry"]), fill=1, width=WIDTH[hw])
    return raster(f)
foot = lines({"footway", "path", "track"}); steps = lines({"steps"})
road = lines({"service", "residential", "secondary", "primary", "pedestrian"})
struct2d = ndi.binary_dilation(castle | blds, iterations=2)

# ------------------------------------------------------------------ LiDAR per column
L = np.load(cfg["lidar"])
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
col = li * NY + lj
o = np.lexsort((L[:, 2], col)); cs = col[o]; zs = L[o, 2]
start = np.searchsorted(cs, np.arange(NX * NY)); cnt = np.bincount(cs, minlength=NX * NY)
zlow = np.where(cnt > 0, zs[np.minimum(start + np.minimum(1, np.maximum(cnt - 1, 0)), len(zs) - 1)], np.nan)
zlow = np.where(np.isnan(zlow), G.ravel(), zlow).reshape(NX, NY)
Vc = VEG.sum(2).astype(float); Bc = BLD.sum(2).astype(float)

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
occm = mesh >= 115
veg_col = struct2d & (Vc >= 4) & (Vc > 1.5 * Bc)
kLow = np.clip(np.round((zlow - Z0) / H).astype(int), 0, NZ)
struct = occm & struct2d[..., None]
struct &= ~(veg_col[..., None] & (K >= kLow[..., None] + 1))
struct |= terrain & struct2d[..., None] & (K < np.minimum(kG, kLow)[..., None])
kzg = np.where(lodcol, np.floor((np.nan_to_num(LZG, nan=0) - Z0) / H).astype(int), NZ)
above_g = K >= kzg[..., None]
struct = np.where(above_g & lodcol[..., None], LOCC >= 110, struct)
struct |= lodcol[..., None] & (LOCC >= 110)
struct2d = struct2d | lodcol
solid = struct | (terrain & ~struct2d[..., None])
def top_of(a):
    return np.where(a.any(2), NZ - 1 - np.argmax(a[:, :, ::-1], 2), -1)

# ------------------------------------------------------------------ footprint & cut
foot2d = (G >= ZCUT) | struct2d
foot2d = ndi.binary_closing(ndi.binary_opening(foot2d, iterations=2), iterations=2)
lab, nl = ndi.label(foot2d)
if nl > 1:
    sizes = ndi.sum(foot2d, lab, range(1, nl + 1)); foot2d = lab == (1 + np.argmax(sizes))
kB = kof(ZCUT)
solid &= foot2d[..., None]; solid[:, :, :kB] = False; struct &= solid
need = foot2d & (top_of(solid) < kB)
solid[need, kB] = True
surf_k = top_of(solid)
ground_z = Z0 + (surf_k + 1) * H
edge_d = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1]       # distance to model edge

# ------------------------------------------------------------------ photo colours
w = NS.astype(np.float32)
acc = RGB.astype(np.float32) * w[..., None]; ws = w.copy(); nacc = NZS * w
have = ws > 0
frgb = np.zeros_like(acc); fnz = np.zeros_like(ws)
frgb[have] = acc[have] / ws[have][..., None]; fnz[have] = nacc[have] / ws[have]
kern = np.ones((3, 3, 3), np.float32)
for it in range(4):
    a2 = np.stack([ndi.convolve(frgb[..., c] * have, kern, mode="constant") for c in range(3)], -1)
    n2 = ndi.convolve(fnz * have, kern, mode="constant")
    w2 = ndi.convolve(have.astype(np.float32), kern, mode="constant")
    newly = (~have) & (w2 > 0)
    frgb[newly] = a2[newly] / w2[newly][..., None]; fnz[newly] = n2[newly] / w2[newly]
    have |= newly
# gentle smoothing of the facade texture so colour patches become coherent
sm_w = ndi.gaussian_filter(have.astype(np.float32), 0.8)
frgb_s = np.stack([ndi.gaussian_filter(frgb[..., c] * have, 0.8) for c in range(3)], -1) / np.maximum(sm_w, 1e-3)[..., None]
fnz_s = ndi.gaussian_filter(fnz * have, 1.0) / np.maximum(ndi.gaussian_filter(have.astype(np.float32), 1.0), 1e-3)
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
h_t, s_t, v_t = hsv(topcol)

# ------------------------------------------------------------------ trees
chm_ground = np.where(veg_col, zlow, G)
chm = ndi.median_filter(DSM - chm_ground, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=2), iterations=1)
vegmask &= (chm > 2.0) & ~(struct2d & ~veg_col) & foot2d
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.7)
mf5 = ndi.maximum_filter(chs, size=5); mf7 = ndi.maximum_filter(chs, size=7)
tops = vegmask & (chs == mf5) & (chs > 3.0) & ((chs < 16) | (chs == mf7))
markers, ntree = ndi.label(tops)
# Voronoi assignment of vegetation cells to the nearest tree top -> compact crowns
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
FOLIAGE = {   # (sunlit top, mid, shade)
    "green":  (10, 2, 288),
    "deep":   (2, 288, 288),
    "olive":  (115, 330, 288),
    "yellow": (14, 115, 330),
    "orange": (191, 25, 484),
    "rust":   (25, 484, 320),
}
why = {}
tree_fam = {}
objs = ndi.find_objects(seg)
mobjs = ndi.find_objects(markers)
for t in range(1, ntree + 1):
    sl = objs[t - 1] if t - 1 < len(objs) else None
    if sl is None:
        continue
    cells = np.argwhere(seg[sl] == t) + [sl[0].start, sl[1].start]
    if len(cells) < 3:
        why['small'] = why.get('small', 0) + 1; continue
    mc = np.argwhere(markers[mobjs[t - 1]] == t) + [mobjs[t - 1][0].start, mobjs[t - 1][1].start]
    ti, tj = np.round(mc.mean(0)).astype(int)
    if not foot2d[ti, tj] or edge_d[ti, tj] < 2:
        why['edge'] = why.get('edge', 0) + 1; continue
    gt = ground_z[ti, tj]; zt = DSM[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < 2.5:
        why['low'] = why.get('low', 0) + 1; continue
    R = np.clip(np.sqrt(len(cells) / np.pi) * 1.15, 1.5, 0.42 * hgt + 1.8)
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
        rr = np.hypot(ci - ti, cj - tj) / R
        if rr >= 1.0 or edge_d[ci, cj] < 1.5:
            continue
        f = (1 - rr ** 2.4) ** (1 / 2.4)                               # superellipse profile
        top_c = min(DSM[ci, cj] + 0.4, zm + a * f)
        top_c -= H * 2.0 * max(0.0, 1.0 - dist_b[ci, cj] / 2.0)       # crowns separate at their seams
        top_c -= H * 3.0 * max(0.0, 1.0 - (edge_d[ci, cj] - 1) / 3.0)  # round off at the model edge
        bot_c = max(zm - a * f * 0.9, ground_z[ci, cj] + 1.0)
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci, cj] + 1), kof(top_c)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
    kb = surf_k[ti, tj] + 1; kt = kof(zm - a * 0.5) + 1
    if kt > kb:
        trunk[ti, tj, kb:kt] = True; trunk_id[ti, tj, kb:kt] = t
        nb = 2 + int(R > 3) + int(R > 5)
        for b in range(nb):
            ang = rng.uniform(0, 2 * np.pi) if b == 0 else ang + 2 * np.pi / nb + rng.uniform(-0.4, 0.4)
            ln = int(min(R * 0.45, 3)) + 1
            kk = kt - 2 - rng.integers(0, 3)
            for s_ in range(1, ln + 1):
                bi, bj = int(round(ti + np.cos(ang) * s_)), int(round(tj + np.sin(ang) * s_))
                if 0 <= bi < NX and 0 <= bj < NY:
                    trunk[bi, bj, min(kk + s_, NZ - 1)] = True; trunk_id[bi, bj, min(kk + s_, NZ - 1)] = t
crown &= ~solid; trunk &= ~solid; crown &= ~trunk
# remove crown slivers (e.g. a courtyard tree squeezed against a tower): footprint without any 2x2 block
fp_id = np.where(crown, tree_id, 0).max(2)
near_masonry = ndi.binary_dilation(struct2d & ~veg_col, iterations=2)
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
tree_id[~crown] = 0
# trees left with no crown at all are just sticks: drop their trunks too
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        trunk[trunk_id == t] = False; tree_fam.pop(t)
print("trees", len(tree_fam), "of", ntree, {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE})

# bushes: low vegetation outside tree crowns
bushcol = (~(seg > 0)) & foot2d & ~struct2d & (LOWVEG >= 2) & (chm > 0.5) & (edge_d >= 1.5)
bushcol |= (~(seg > 0)) & foot2d & ~struct2d & (chm > 0.8) & (chm <= 2.5) & (Vc >= 2) & (edge_d >= 1.5)
bushcol = ndi.binary_opening(bushcol, iterations=1) | (bushcol & (noise2d < 0.15))
bh = np.clip(chm, 0.8, 2.8)
bush = bushcol[..., None] & (K > surf_k[..., None]) & (K <= (surf_k + np.round(bh / H)).astype(int)[..., None])
bush &= ~crown & ~trunk & ~solid

# ------------------------------------------------------------------ colouring
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8)
mat = np.zeros((NX, NY, NZ), np.uint8)   # 1 terrain 2 roof 3 facade 4 pavement 5 vegetation 6 plinth 7 cut 8 letter
occ = solid | crown | trunk | bush
pad = np.pad(occ, 1)
air = {nm: ~pad[1 + dx:1 + dx + NX, 1 + dy:1 + dy + NY, 1 + dz:1 + dz + NZ]
       for nm, (dx, dy, dz) in {"xp": (1, 0, 0), "xm": (-1, 0, 0), "yp": (0, 1, 0), "ym": (0, -1, 0),
                                "zp": (0, 0, 1)}.items()}
exp_side = air["xp"] | air["xm"] | air["yp"] | air["ym"]
exp_top = air["zp"]
exposed = exp_side | exp_top
sk = surf_k[..., None]

# --- terrain surface
ter = solid & ~struct
gy, gx = np.gradient(G); slope = np.hypot(gx, gy) / S
under = ndi.binary_dilation(seg > 0, iterations=1) | vegmask
grass = ~under & (((h_t > 50) & (h_t < 200) & (s_t > 0.10)) | (v_t < 0.30)) & ~(s_t < 0.08)
paved = ~under & ~grass & (s_t < 0.14) & (v_t > 0.35)
rock = slope > 1.3
forest_floor = pick([28, 70, 330, 484, 308, 2], [5, 3, 2, 2, 1, 1], blot2)
meadow = pick([2, 10, 330, 288], [6, 5, 2, 1], blot2)
meadow = np.where(noise2d < 0.022, 14, np.where(noise2d > 0.986, 15, meadow))   # scattered flowers
rockc = pick([72, 71, 0, 28], [6, 3, 1, 1], blot2)
gcol = np.where(under, forest_floor, np.where(grass, meadow, np.where(paved, pick([71, 72], [3, 1], blot2), 28)))
gcol = np.where(rock & ~paved, rockc, gcol)
gkind = np.full((NX, NY), SOLID, np.uint8)
pth = foot & ~struct2d; gcol = np.where(pth, pick([19, 28], [5, 1], blot2), gcol); gkind[pth] = TILE
stp = steps & ~struct2d; gcol = np.where(stp, 71, gcol); gkind[stp] = TILE
rd = road & ~struct2d; gcol = np.where(rd, np.where(noise2d < 0.06, 71, 72), gcol); gkind[rd] = TILE
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = 1
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE

# --- cut faces: soil band and folded slate/greywacke strata
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.09 + J2 * 0.05) * 2.2 + np.sin(J2 * 0.031) * 3.0)[..., None]
band = np.floor(K + wave).astype(int) % 23
strata = np.select([band < 2, band < 9, band < 10, band < 17, band < 19], [308, 72, 0, 72, 28], 0)
strata = np.where((band >= 2) & (band < 9) & (noise < 0.12), 71, strata)
strata = np.where((band >= 10) & (band < 17) & (noise < 0.10), 0, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = 7

# --- castle
st = struct & exposed
lab_v = srgb2lab(frgb_s); Lv, bv = lab_v[..., 0], lab_v[..., 2]
top_z = Z0 + (surf_k + 1) * H
court = ndi.minimum_filter(np.where(struct2d, top_z, 1e9), size=11)
court = np.where(court > 1e8, top_z, court)
habove = (Z0 + (K + 0.5) * H) - court[..., None]
keave = np.where(lodcol, np.floor((np.nan_to_num(LEAVE, nan=1e4) - Z0) / H).astype(int), NZ)
lod_roof = st & lodcol[..., None] & (K >= keave[..., None]) & ~((LRT == 1000)[..., None] & ~exp_top)
roofish = (st & ~lodcol[..., None] & (fnz_s > 0.33) & (habove > 2.5)) | lod_roof
flat_top = st & exp_top & ~roofish
facade = st & ~roofish & ~flat_top
orient = np.full((NX, NY, NZ), 4, np.int8)
for o_i, nm in enumerate(["xp", "xm", "yp", "ym"]):
    orient[facade & air[nm] & (orient == 4)] = o_i
Lrel = np.ones_like(Lv)
for o_i in range(5):
    sel = facade & (orient == o_i)
    if sel.sum() > 50:
        Lrel[sel] = Lv[sel] / max(np.median(Lv[sel]), 1)
warm = bv > 8.5
fac = np.select([Lrel < 0.40, Lrel < 0.78, warm & (Lrel < 1.15), Lrel < 1.6], [72, 72, 28, 71], 151).astype(np.int16)
# majority filter on the facade colours -> coherent masonry patches
cand = [0, 72, 28, 71, 151]
votes = np.stack([ndi.uniform_filter(((fac == c) & facade).astype(np.float32), size=3) for c in cand], -1)
fac = np.asarray(cand, np.int16)[np.argmax(votes, -1)]
fac = np.where((fac == 71) & (blot3 < 0.08), 72, fac)
fac = np.where((fac == 72) & (blot3 > 0.94), 28, fac)
code[facade] = fac[facade]; kind[facade] = SOLID; mat[facade] = 3
# windows (artistic): the aerial texture cannot resolve them, so the inhabited buildings
# (OSM building footprints) get a regular floor grid of 1-stud windows, recessed one stud
bmask = (lodcol & (LRT != 4000))[..., None]
hg = (Z0 + (K + 0.5) * H) - np.nan_to_num(LZG, nan=0)[..., None]
hpl = np.floor(hg / H).astype(int)
row = ((hpl % 8) >= 2) & ((hpl % 8) < 6) & (hg > 2.0) & (K < keave[..., None] - 2)
cont_up = np.pad(facade[:, :, 3:], ((0, 0), (0, 0), (0, 3)))          # wall continues >= 3 plates above
nwin = 0
for nm, (dx, dy) in {"xp": (1, 0), "xm": (-1, 0), "yp": (0, 1), "ym": (0, -1)}.items():
    u = (J2 if dx != 0 else I2)[..., None]
    f = facade & air[nm] & bmask & row & cont_up & ((u % 4) == 1)
    # flat wall: in-plane neighbours are facade facing the same way
    a_ = facade & air[nm]
    if dx != 0:
        flat = np.pad(a_[:, 1:], ((0, 0), (0, 1), (0, 0))) & np.pad(a_[:, :-1], ((0, 0), (1, 0), (0, 0)))
    else:
        flat = np.pad(a_[1:], ((0, 1), (0, 0), (0, 0))) & np.pad(a_[:-1], ((1, 0), (0, 0), (0, 0)))
    for i, j, k in np.argwhere(f & flat):
        bi, bj, b2i, b2j = i - dx, j - dy, i - 2 * dx, j - 2 * dy
        if 0 <= b2i < NX and 0 <= b2j < NY and struct[bi, bj, k] and struct[b2i, b2j, k]:
            solid[i, j, k] = False; occ[i, j, k] = False
            code[i, j, k] = -1; kind[i, j, k] = AIR; mat[i, j, k] = 0
            code[bi, bj, k] = 0; kind[bi, bj, k] = SOLID; mat[bi, bj, k] = 3
            nwin += 1
print("window voxels", nwin)
code[roofish] = 72; kind[roofish] = SOLID; mat[roofish] = 2
kind[roofish & exp_top] = TILE
pave = np.select([Lv < 38, bv > 14, Lv < 60], [72, 19, 71], 151)
pave = np.where(blot3 < 0.05, 72, pave)
code[flat_top] = pave[flat_top]; kind[flat_top] = TILE; mat[flat_top] = 4

# --- vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = 5
cvis = crown & exposed
for t, fam in tree_fam.items():
    l1, l2, l3 = FOLIAGE[fam]
    sel = cvis & (tree_id == t)
    c_top = np.where(blot3 < 0.6, l1, l2); c_side = np.where(blot3 < 0.55, l2, l3)
    code[sel] = np.where(exp_top, c_top, c_side)[sel]
kind[crown] = LEAF
bc = pick([288, 2, 330, 10], [4, 4, 2, 1], blot3)
code[bush] = bc[bush]; kind[bush] = LEAF

# --- interior
kind[occ & ~exposed & (kind == AIR)] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID

# ------------------------------------------------------------------ plinth + nameplate
MW, ME, MS, MN, PL = 10, 2, 2, 2, 6
NX2, NY2 = NX + MW + ME, NY + MS + MN
kmin = kB - PL; NZ2 = NZ - kmin
code2 = np.full((NX2, NY2, NZ2), -1, np.int16); kind2 = np.zeros((NX2, NY2, NZ2), np.uint8)
mat2 = np.zeros((NX2, NY2, NZ2), np.uint8)
mat2[MW:MW + NX, MS:MS + NY, PL:] = mat[:, :, kB:]
mat2[:, :, :PL] = 6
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
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
    "T": ["11111", "..1..", "..1..", "..1..", "..1..", "..1..", "..1.."],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    " ": ["....."] * 7,
}
text = cfg.get("title", "BURG ALTENA").upper()
widths = [5 if ch != " " else 3 for ch in text]
total = sum(widths) + (len(text) - 1)
jcur = MS + NY // 2 + total // 2
i_top = MW - 2
letters = np.zeros((NX2, NY2), bool)
for ch, wdt in zip(text, widths):
    g = FONT.get(ch, FONT[" "])
    for r in range(7):
        for c in range(wdt):
            if c < len(g[r]) and g[r][c] == "1":
                letters[i_top - r, jcur - c] = True
    jcur -= wdt + 1
code2[letters, PL - 1] = 297; kind2[letters, PL - 1] = LETTER; mat2[letters, PL - 1] = 8

np.savez_compressed(out, code=code2, kind=kind2, mat=mat2, plinth=PL, seg=seg, foot=foot2d, origin=np.array([MW, MS, kmin]),
                    cfg=json.dumps(cfg), z_cut=ZCUT)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

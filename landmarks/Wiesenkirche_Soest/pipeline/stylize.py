"""Stage B (Wiesenkirche): turn the raw voxel grid into an artistic LEGO voxel model of the church.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, cobbles, platforms, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, pinnacles)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone (pinnacle tops)
mat: 1 terrain 2 roof 3 facade 4 flat church top 5 vegetation 6 plinth 7 cut 8 letter 9 glass/door 10 spire
Geometry of the church comes from LoD2 only (plus the laser-measured spires); the photo mesh gives colours.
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
CM = 1.0 / S                                   # cells per metre
odd = lambda x: int(2 * round((x - 1) / 2) + 1)
rng = np.random.default_rng(7)
FR = Frame(cfg)

G, RGB, NS, NZS = v["G"], v["rgb"], v["n"], v["nz"].astype(np.float32)
LD = np.load(cfg["lod2_raster"])
LOCC, LPART, LEAVE, LZG, LRT, LSPIRE = LD["occ"], LD["part"], LD["eave"], LD["zg"], LD["rtype"], LD["spire"]
PARTS = json.load(open(os.path.join(os.path.dirname(cfg["lod2_raster"]), "lod2_parts.json")))
lodcol = LPART >= 0
VEG, BLD, DSM, LOWVEG = v["veg"], v["bld"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
UC, VC = XA + (I2 + 0.5) * S, YA + (J2 + 0.5) * S             # cell centres, model metres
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

# ------------------------------------------------------------------ OSM rasters (model frame)
tr = pyproj.Transformer.from_crs(4326, 25832, always_xy=True)
def to_cell(geom):
    xs, ys = tr.transform([p["lon"] for p in geom], [p["lat"] for p in geom])
    u, w = FR.to_local(xs, ys)
    return [((a - XA) / S, NY - (b - YA) / S) for a, b in zip(u, w)]
def raster(draw_fn):
    im = Image.new("L", (NX, NY), 0); d = ImageDraw.Draw(im); draw_fn(d)
    return np.asarray(im)[::-1].T > 0
osm_c = json.load(open(cfg["osm_church"]))["elements"]
osm_p = json.load(open(cfg["osm_paths"]))["elements"]
houses = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_c
                           if "building" in e.get("tags", {}) and e.get("id") != cfg["church_osm_id"]
                           and len(e.get("geometry", [])) > 2])
WIDTH = {"footway": 2.5, "path": 2.0, "steps": 2.0, "service": 4.0, "residential": 6.0, "tertiary": 8.0,
         "pedestrian": 5.0, "living_street": 5.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("geometry"):
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
road = lines({"service", "residential", "tertiary", "pedestrian", "living_street"})
foot = lines({"footway", "path", "steps"})
grass_osm = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                              if e.get("tags", {}).get("landuse") in ("grass", "meadow") and len(e.get("geometry", [])) > 2])
church2d = lodcol.copy()

# ------------------------------------------------------------------ LiDAR per column
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
Vc = VEG.sum(2).astype(float)

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
struct = lodcol[..., None] & (LOCC >= 110) & (K >= kof(np.nan_to_num(LZG, nan=1e4))[..., None] - 1)
struct |= church2d[..., None] & terrain                      # church stands on solid ground
solid = struct | terrain
kB = kof(ZCUT)
solid[:, :, :kB] = False; struct &= solid
need = top_of = None
def top_of(a):
    return np.where(a.any(2), NZ - 1 - np.argmax(a[:, :, ::-1], 2), -1)
need = top_of(solid) < kB
solid[need, kB] = True
foot2d = np.ones((NX, NY), bool)
surf_k = top_of(solid & ~(struct & ~terrain))                # ground surface (under the church too)
ground_z = Z0 + (surf_k + 1) * H
edge_d = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1]

# ------------------------------------------------------------------ photo colours
w = NS.astype(np.float32)
acc = RGB.astype(np.float32) * w[..., None]; ws = w.copy(); nacc = NZS * w
have = ws > 0
frgb = np.zeros_like(acc); fnz = np.zeros_like(ws)
frgb[have] = acc[have] / ws[have][..., None]; fnz[have] = nacc[have] / ws[have]
kern = np.ones((3, 3, 3), np.float32)
for it in range(6):
    a2 = np.stack([ndi.convolve(frgb[..., c] * have, kern, mode="constant") for c in range(3)], -1)
    w2 = ndi.convolve(have.astype(np.float32), kern, mode="constant")
    newly = (~have) & (w2 > 0)
    frgb[newly] = a2[newly] / w2[newly][..., None]
    have |= newly
sm_w = ndi.gaussian_filter(have.astype(np.float32), 0.8 * CM)
frgb_s = np.stack([ndi.gaussian_filter(frgb[..., c] * have, 0.8 * CM) for c in range(3)], -1) / np.maximum(sm_w, 1e-3)[..., None]
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
h_t, s_t, v_t = hsv(topcol)

# ------------------------------------------------------------------ trees
chm = ndi.median_filter(DSM - G, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=int(2 * CM)), iterations=int(CM))
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(church2d, iterations=1) & ~houses
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.7 * CM)
mfa = ndi.maximum_filter(chs, size=odd(5 * CM)); mfb = ndi.maximum_filter(chs, size=odd(7 * CM))
tops = vegmask & (chs == mfa) & (chs > 3.0) & ((chs < 16) | (chs == mfb))
markers, ntree = ndi.label(tops)
_, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
seg = np.where(vegmask, markers[ni, nj], 0)
bnd = np.zeros_like(seg, bool)
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    bnd |= np.roll(seg, (dx, dy), (0, 1)) != seg
dist_b = ndi.distance_transform_edt(~bnd) / CM                    # metres
crown = np.zeros((NX, NY, NZ), bool); tree_id = np.zeros((NX, NY, NZ), np.int32)
trunk = np.zeros((NX, NY, NZ), bool); trunk_id = np.zeros((NX, NY, NZ), np.int32)
isv = (L[:, 3] == 1) & (L[:, 2] > G[li, lj] + 1.0)
segv = seg[li[isv], lj[isv]]; zv = L[isv, 2]
FOLIAGE = {"green": (10, 2, 288), "deep": (2, 288, 288), "olive": (115, 330, 288),
           "yellow": (14, 115, 330), "orange": (191, 25, 484), "rust": (25, 484, 320)}
tree_fam = {}; why = {}
objs = ndi.find_objects(seg); mobjs = ndi.find_objects(markers)
edge_m = edge_d / CM
for t in range(1, ntree + 1):
    sl = objs[t - 1] if t - 1 < len(objs) else None
    if sl is None:
        continue
    cells = np.argwhere(seg[sl] == t) + [sl[0].start, sl[1].start]
    if len(cells) < 3 * CM * CM:
        why["small"] = why.get("small", 0) + 1; continue
    mc = np.argwhere(markers[mobjs[t - 1]] == t) + [mobjs[t - 1][0].start, mobjs[t - 1][1].start]
    ti, tj = np.round(mc.mean(0)).astype(int)
    if edge_m[ti, tj] < 2.0:
        why["edge"] = why.get("edge", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = DSM[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < 2.5:
        why["low"] = why.get("low", 0) + 1; continue
    Rm = np.clip(np.sqrt(len(cells) / np.pi) / CM * 1.15, 1.5, 0.42 * hgt + 1.8)   # crown radius, metres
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
        if rr >= 1.0 or edge_m[ci, cj] < 0.75:
            continue
        f = (1 - rr ** 2.4) ** (1 / 2.4)
        top_c = min(DSM[ci, cj] + 0.4, zm + a * f)
        top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci, cj] / 2.0)            # crowns separate at their seams
        top_c -= 1.2 * max(0.0, 1.0 - (edge_m[ci, cj] - 0.5) / 3.0)     # round off at the model edge
        bot_c = max(zm - a * f * 0.9, ground_z[ci, cj] + 1.0)
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci, cj] + 1), kof(top_c)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
    kb = surf_k[ti, tj] + 1; kt = kof(zm - a * 0.5) + 1
    if kt > kb:
        cols = [(ti, tj)] + ([(ti + 1, tj), (ti, tj + 1), (ti + 1, tj + 1)] if hgt > 12 else [])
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
near_masonry = ndi.binary_dilation(church2d, iterations=int(2 * CM))
for t in list(tree_fam):
    fp = fp_id == t
    n = int(fp.sum())
    thin = not ndi.binary_erosion(fp, structure=np.ones((3, 3)), border_value=0).any()
    ks_ = np.nonzero((tree_id == t).any((0, 1)))[0]
    hemmed = (fp & near_masonry).sum() > 0.3 * max(n, 1)
    narrow = hemmed and n > 16 and not ndi.binary_erosion(fp, structure=np.ones((5, 5)), border_value=0).any()
    columnar = hemmed and len(ks_) and (ks_.max() - ks_.min() + 1) * H > 2.2 * 2 * np.sqrt(max(n, 1) / np.pi) / CM
    if (n >= 8 and thin) or narrow or columnar:
        key = "thin" if (n >= 8 and thin) else ("narrow" if narrow else "columnar")
        why[key] = why.get(key, 0) + 1; print("  drop tree", t, key, "n", n, "hemmed", hemmed)
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t)
tree_id[~crown] = 0
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        trunk[trunk_id == t] = False; tree_fam.pop(t); why["stick"] = why.get("stick", 0) + 1
print(why)
print("trees", len(tree_fam), "of", ntree, {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE})

bushcol = (~(seg > 0)) & ~church2d & ~houses & ~road & (LOWVEG >= 2) & (chm > 0.5) & (edge_m >= 0.75)
bushcol |= (~(seg > 0)) & ~church2d & ~houses & ~road & (chm > 0.8) & (chm <= 2.5) & (Vc >= 2) & (edge_m >= 0.75)
bushcol &= ~ndi.binary_dilation(church2d, iterations=1)
bushcol = ndi.binary_opening(bushcol, iterations=1) | (bushcol & (noise2d < 0.1))
bh = np.clip(chm, 0.6, 2.2)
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
ter = solid & ~(struct & ~terrain) & ~church2d[..., None]
under = ndi.binary_dilation(seg > 0, iterations=1) | vegmask
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.10)) | ((v_t < 0.25) & under)
grass = (green | grass_osm) & ~road & ~foot & ~houses
cob_blot = blotch((NX, NY), 0.7)
sett = pick([71, 72, 151, 28], [5, 4, 0.6, 0.8], np.clip(cob_blot * 0.55 + noise2d * 0.45, 0, 0.999))
flag = pick([71, 151, 72], [6, 2, 1], blot2f)                      # paved footpaths: light flagstones
meadow = pick([2, 10, 330, 288], [6, 5, 2, 1], blot2)
meadow = np.where(under, pick([288, 2, 330, 28, 484], [4, 4, 2, 1, 0.6], blot2f), meadow)  # shade + leaves
meadow = np.where(noise2d < 0.018, 14, np.where(noise2d > 0.988, 15, meadow))              # scattered flowers
gcol = np.where(grass, meadow, np.where(foot & ~road, flag, sett))
gkind = np.where(grass, SOLID, TILE).astype(np.uint8)
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
# cut faces: soil band, then Soest greensandstone strata
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.07 + J2 * 0.04) * 1.6 + np.sin(J2 * 0.05) * 1.2)[..., None]
band = np.floor(K + wave).astype(int) % 9
strata = np.select([band < 3, band < 4, band < 7], [378, 28, 330], 72)
strata = np.where(noise < 0.08, 71, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ church
st = struct & ~terrain & exposed
lab_v = srgb2lab(frgb_s); Lv = lab_v[..., 0]
keave = np.where(lodcol, kof(np.nan_to_num(LEAVE, nan=1e4)), NZ)
spire_col = LSPIRE >= 0
spire_eave = np.full((NX, NY), 1e4)
for m_, ze in enumerate(LD["spire_eave"]):
    spire_eave[LSPIRE == m_] = ze
is_spire = spire_col[..., None] & (ZC >= spire_eave[..., None]) & struct & ~terrain
colTop = top_of(struct & ~terrain)
lod_roof = st & (K >= keave[..., None]) & ~((LRT == 1000)[..., None]) & ~is_spire & (K >= colTop[..., None] - 2)
flat_top = st & exp_top & ~lod_roof & ~is_spire
facade = st & ~lod_roof & ~flat_top & ~is_spire
# stone colours: Soest greensandstone (sand green), weathered (dark bluish grey), sunlit/restored (light grey)
orient = np.full((NX, NY, NZ), 4, np.int8)
for o_i, nm in enumerate(["xp", "xm", "yp", "ym"]):
    orient[facade & air[nm] & (orient == 4)] = o_i
Lrel = np.ones_like(Lv)
for o_i in range(5):
    sel = (facade | is_spire) & (orient == o_i)
    if sel.sum() > 50:
        Lrel[sel] = Lv[sel] / max(np.median(Lv[sel]), 1)
stone = np.select([Lrel < 0.68, Lrel < 1.28, Lrel < 1.75], [72, 378, 71], 151).astype(np.int16)
cand = [72, 378, 71, 151]
votes = np.stack([ndi.uniform_filter(((stone == c) & (facade | is_spire)).astype(np.float32), size=(3, 3, 5)) for c in cand], -1)
stone = np.asarray(cand, np.int16)[np.argmax(votes, -1)]
stone = np.where((stone == 378) & (blot3f > 0.95), 72, stone)
stone = np.where((stone == 72) & (blot3 > 0.70), 378, stone)                     # keep the green dominant
stone = np.where((stone == 151) & (blot3 < 0.5), 71, stone)
hg = ZC - np.nan_to_num(LZG, nan=Z0)[..., None]
stone = np.where(hg < 0.7, 72, stone)                                             # dark base course
code[facade] = stone[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
spire_c = np.where(blot3f < 0.68, 378, np.where(blot3f < 0.94, 71, 151))
# openwork helmet (the spires are pierced neo-Gothic tracery): light rings every 4.8 m and rows of
# dark lancet openings on the faces in between
ring = (K % 24) == 0
spire_c = np.where(ring, 71, spire_c)
code[is_spire] = spire_c[is_spire]; kind[is_spire] = SOLID; mat[is_spire] = M_SPIRE
sp_side = is_spire & exp_side
lanc = ((K % 24) >= 6) & ((K % 24) <= 16)
hole = np.zeros_like(sp_side)
for m_, c in enumerate(LD["spire_c"]):
    du, dv = UC - c[0], VC - c[1]
    ang = np.arctan2(dv, du)
    oc = np.radians(cfg.get("spire_corner_deg", 0.0))            # octagon corners at oc + n*45 deg
    sec = (np.floor((ang - oc) / (np.pi / 4)) + 0.5) * (np.pi / 4) + oc
    tang = np.abs(-np.sin(sec) * du + np.cos(sec) * dv)          # distance from the face centre line
    near_c = (np.hypot(du, dv) < 8.0) & (np.hypot(du, dv) > 1.3) & (tang < 0.45)
    zt = LD["spire_tip"][m_]
    hole |= sp_side & lanc & near_c[..., None] & (ZC < zt - 9.0) & (LSPIRE == m_)[..., None]
code[hole] = 0; mat[hole] = M_SPIRE
print("spire openings", int(hole.sum()))
roofc = np.where(ndi.uniform_filter(noise, size=(2, 1, 1)) < 0.16, 0, 72)              # slate, sparse dark slates
code[lod_roof] = roofc[lod_roof]; kind[lod_roof] = SOLID; mat[lod_roof] = M_ROOF
kind[lod_roof & exp_top] = TILE
flatc = np.where(blot3f < 0.6, 71, 378)
code[flat_top] = flatc[flat_top]; kind[flat_top] = TILE; mat[flat_top] = M_FLAT

# ------------------------------------------------------------------ windows, portal, belfry openings
GLASS = lambda u: pick([272, 0, 320, 272, 72], [5, 2.6, 1.1, 1.0, 0.3], u)
def wall_list():
    """Merge collinear LoD2 wall polygons of each part into straight wall runs (model metres)."""
    walls = []
    for pn, p in enumerate(PARTS):
        segs = []
        for w in p["walls"]:
            P = np.asarray(w)
            if np.ptp(P[:, 2]) < 3.0:
                continue
            xy = P[:, :2]; c = xy.mean(0)
            u_, s_, vt = np.linalg.svd(xy - c); t = vt[0]
            sv = (xy - c) @ t
            if np.ptp(sv) < 0.4:
                continue
            a = c + t * sv.min(); b = c + t * sv.max()
            segs.append(dict(a=a, b=b, zlo=P[:, 2].min(), zhi=P[:, 2].max()))
        # merge
        used = [False] * len(segs)
        for i0, s0 in enumerate(segs):
            if used[i0]:
                continue
            used[i0] = True; a, b = s0["a"], s0["b"]; zlo, zhi = s0["zlo"], s0["zhi"]
            changed = True
            while changed:
                changed = False
                t = (b - a) / np.linalg.norm(b - a); nrm = np.array([-t[1], t[0]])
                for i1, s1 in enumerate(segs):
                    if used[i1]:
                        continue
                    for q in (s1["a"], s1["b"]):
                        pass
                    da, db = (s1["a"] - a) @ nrm, (s1["b"] - a) @ nrm
                    if abs(da) < 0.25 and abs(db) < 0.25:
                        sa, sb = sorted([(s1["a"] - a) @ t, (s1["b"] - a) @ t])
                        L0 = np.linalg.norm(b - a)
                        if sa <= L0 + 0.35 and sb >= -0.35:
                            lo, hi = min(0, sa), max(L0, sb)
                            a, b = a + t * lo, a + t * hi
                            zlo, zhi = min(zlo, s1["zlo"]), max(zhi, s1["zhi"])
                            used[i1] = True; changed = True
            walls.append(dict(part=pn, a=a, b=b, zlo=zlo, zhi=zhi, L=float(np.linalg.norm(b - a))))
    return walls

def outward(wl):
    a, b = wl["a"], wl["b"]; t = (b - a) / wl["L"]; nrm = np.array([t[1], -t[0]])
    mid = 0.5 * (a + b)
    def inside(pt):
        i, j = int((pt[0] - XA) / S), int((pt[1] - YA) / S)
        return 0 <= i < NX and 0 <= j < NY and church2d[i, j]
    po, pi_ = inside(mid + nrm * 0.9), inside(mid - nrm * 0.9)
    if po and not pi_:
        nrm = -nrm
    elif po == pi_:
        return None, None
    return t, nrm

def carve_opening(wl, t, nrm, s_c, nst, z0, z1, palette, mullions=True, arch=True, recess_kind=SOLID):
    """Cut a pointed-arch opening (nst studs wide) one stud deep into the wall and fill its back.
    s_c: centre along the wall (metres from wall start a)."""
    a = wl["a"]
    Wm = nst * S
    arch_h = Wm * 0.866 if arch else 0.0
    zs = z1 - arch_h
    k0, k1 = kof(z0), kof(z1)
    pts = [a + t * (s_c - Wm), a + t * (s_c + Wm)]
    i_lo = max(0, int((min(p[0] for p in pts) - XA) / S) - 4); i_hi = min(NX, int((max(p[0] for p in pts) - XA) / S) + 5)
    j_lo = max(0, int((min(p[1] for p in pts) - YA) / S) - 4); j_hi = min(NY, int((max(p[1] for p in pts) - YA) / S) + 5)
    if i_hi <= i_lo or j_hi <= j_lo or k1 <= k0:
        return 0
    sub = (slice(i_lo, i_hi), slice(j_lo, j_hi), slice(k0, k1 + 1))
    U, Vv = UC[sub[:2]][..., None], VC[sub[:2]][..., None]
    zc = ZC[..., k0:k1 + 1]
    s = (U - a[0]) * t[0] + (Vv - a[1]) * t[1] - s_c
    d = (U - a[0]) * nrm[0] + (Vv - a[1]) * nrm[1]
    h = np.maximum(zc - zs, 0)
    hw = np.where(zc <= zs, Wm / 2, np.sqrt(np.maximum(Wm ** 2 - h ** 2, 0)) - Wm / 2) if arch else np.full(zc.shape, Wm / 2)
    shape = (np.abs(s) <= hw + 1e-6) & (zc >= z0) & (zc <= z1)
    mcol = np.floor(s / S + nst / 2).astype(int)
    stone_bar = np.zeros(shape.shape, bool)
    if mullions and nst in (5, 8, 11):
        stone_bar = (mcol % 3 == 2) & (zc <= zs + 0.45 * arch_h)
    surf = struct[sub] & exposed[sub] & (d > -0.95 * S) & (d < 0.75 * S) & shape
    carve = surf & ~stone_bar
    if not carve.any():
        return 0
    ii, jj, kk = np.nonzero(carve)
    gi, gj, gk = ii + i_lo, jj + j_lo, kk + k0
    solid[gi, gj, gk] = False; struct[gi, gj, gk] = False; occ[gi, gj, gk] = False
    code[gi, gj, gk] = -1; kind[gi, gj, gk] = AIR; mat[gi, gj, gk] = 0
    # back: the next voxel inward along the dominant normal axes
    back = np.zeros(code.shape, bool)
    for di, dj in ((int(np.sign(-nrm[0])) if abs(nrm[0]) > 0.35 else 0, 0),
                   (0, int(np.sign(-nrm[1])) if abs(nrm[1]) > 0.35 else 0)):
        if di == 0 and dj == 0:
            continue
        bi, bj = np.clip(gi + di, 0, NX - 1), np.clip(gj + dj, 0, NY - 1)
        okb = struct[bi, bj, gk]
        back[bi[okb], bj[okb], gk[okb]] = True
    code[back] = palette(blot3f[back]) if callable(palette) else palette
    kind[back] = recess_kind; mat[back] = M_GLASS
    # stone bars keep the wall colour but get a light tone so the tracery reads
    sb = surf & stone_bar
    if sb.any():
        bi_, bj_, bk_ = np.nonzero(sb)
        code[bi_ + i_lo, bj_ + j_lo, bk_ + k0] = 71
    return int(carve.sum())

walls = wall_list()
main_pn = int(np.argmax([np.ptp(np.concatenate([np.asarray(w)[:, 0] for w in p["walls"]])) for p in PARTS]))
nwin = {"hall": 0, "portal": 0, "belfry": 0, "octagon": 0}
spire_parts = {n for n, p in enumerate(PARTS) if p["spire"]}
tower_parts = {n for n, p in enumerate(PARTS) if p["roof_type"] == "1000" and p["eave"] - p["zg"] > 30}
for wl in walls:
    p = PARTS[wl["part"]]; pn = wl["part"]
    if pn in spire_parts:
        a_, b_ = wl["a"], wl["b"]; t = (b_ - a_) / wl["L"]; nrm = np.array([t[1], -t[0]])
        cc = LD["spire_c"][np.argmin(np.linalg.norm(LD["spire_c"] - 0.5 * (a_ + b_), axis=1))]
        if np.dot(0.5 * (a_ + b_) - cc, nrm) < 0:
            nrm = -nrm
    else:
        t, nrm = outward(wl)
    if t is None:
        continue
    zg, eave = p["zg"], p["eave"]
    if pn in spire_parts:                                   # octagon belfry: one lancet per face
        if 3.0 <= wl["L"] <= 4.5:
            nwin["octagon"] += carve_opening(wl, t, nrm, wl["L"] / 2, 3, 125.9, 130.3, 0, mullions=False)
        continue
    if pn in tower_parts:                                   # tower bodies: handled on their outline below
        continue
    if pn == main_pn and wl["zhi"] > eave + 3 and abs(nrm[0]) > 0.9 and nrm[0] < 0:     # west front between the towers
        nwin["portal"] += carve_opening(wl, t, nrm, wl["L"] / 2, 6, zg, zg + 4.2, 70, mullions=False)
        nwin["portal"] += carve_opening(wl, t, nrm, wl["L"] / 2, 9, zg + 7.0, eave - 1.0, GLASS)
        continue
    if wl["L"] < 2.6 or wl["zhi"] - wl["zlo"] < 8 or wl["zlo"] > zg + 1:
        continue
    nw = max(1, int(round(wl["L"] / 8.0)))
    span = wl["L"] / nw
    run = span * CM
    nst = next((n for n in (11, 8, 5, 4, 3) if n <= min(run - (4 if run > 10 else 2), 0.8 * run)), 0)
    if not nst:
        continue
    for q in range(nw):
        nwin["hall"] += carve_opening(wl, t, nrm, span * (q + 0.5), nst, zg + 3.4, eave - 1.5, GLASS)
    print(f"  window x{nw} {nst} studs on wall L={wl['L']:.1f} m facing ({nrm[0]:+.2f},{nrm[1]:+.2f}) part {pn}")
# tower bodies: on each side of the outline, find the real wall plane at the face centre and cut
# a pair of belfry lancets (louvred, black) and a pair of tall glazed lancets below
for pn in tower_parts:
    cols = np.argwhere(LPART == pn)
    if not len(cols):
        continue
    u0, v0 = UC[tuple(cols.min(0))], VC[tuple(cols.min(0))]
    u1, v1 = UC[tuple(cols.max(0))], VC[tuple(cols.max(0))]
    eave = PARTS[pn]["eave"]
    for (a, b, nrm) in [((u0, v0), (u0, v1), (-1, 0)), ((u1, v0), (u1, v1), (1, 0)),
                        ((u0, v0), (u1, v0), (0, -1)), ((u0, v1), (u1, v1), (0, 1))]:
        a, b, nrm = np.array(a, float), np.array(b, float), np.array(nrm, float)
        t = (b - a) / np.linalg.norm(b - a); mid = 0.5 * (a + b)
        # scan inward from outside at the face centre (belfry height) for the first solid voxel
        kz = kof(eave - 6.0)
        shift = None
        for step in np.arange(1.0, -6.0, -S / 2):
            pt = mid + nrm * step
            i, j = int((pt[0] - XA) / S), int((pt[1] - YA) / S)
            if 0 <= i < NX and 0 <= j < NY and struct[i, j, kz]:
                shift = step; break
        if shift is None:
            continue
        wl = dict(a=a + nrm * (shift + 0.5 * S), b=b + nrm * (shift + 0.5 * S), L=float(np.linalg.norm(b - a)))
        wl["a"] = wl["a"] - nrm * 0.25 * S; wl["b"] = wl["b"] - nrm * 0.25 * S
        for off in (-1.5, 1.5):
            nwin["belfry"] += carve_opening(wl, t, nrm, wl["L"] / 2 + off, 4, eave - 11.0, eave - 2.2, 0, mullions=False)
            nwin["belfry"] += carve_opening(wl, t, nrm, wl["L"] / 2 + off, 3, PARTS[pn]["zg"] + 10.5, eave - 15.0, GLASS,
                                            mullions=False)
print("opening voxels", nwin)

# ------------------------------------------------------------------ pinnacles, tower corner turrets, finials
def column(i, j, k0, n_round, color=378, cone=True, finial=None):
    """1x1 round column of n_round plates starting at layer k0, with a cone (3 plates) on top."""
    if not (0 <= i < NX and 0 <= j < NY):
        return
    k1 = min(NZ - 4, k0 + n_round)
    occ[i, j, k0:k1] = True; code[i, j, k0:k1] = color; kind[i, j, k0:k1] = TRUNK; mat[i, j, k0:k1] = M_FAC
    if cone and k1 + 3 <= NZ:
        occ[i, j, k1:k1 + 3] = True; code[i, j, k1:k1 + 3] = finial or color; kind[i, j, k1:k1 + 3] = CONE
        mat[i, j, k1:k1 + 3] = M_FAC
npin = 0
top_k = top_of(struct)
for pn, p in enumerate(PARTS):
    R = np.concatenate([np.asarray(r) for r in p["roofs"]]) if p["roofs"] else None
    if R is None:
        continue
    area = (np.ptp(R[:, 0]) * np.ptp(R[:, 1]))
    if p["roof_type"] == "1000" and area < 7.0 and 105 < p["eave"] < 118:       # buttress: pinnacle on top
        cols = np.argwhere(LPART == pn)
        if not len(cols):
            continue
        d_out = [np.hypot(*(np.array([UC[i, j], VC[i, j]]) - [0.4, 0.9])) for i, j in cols]
        i, j = cols[int(np.argmax(d_out))]
        k = top_k[i, j] + 1
        if k > 0 and not occ[i, j, k]:
            column(i, j, k, 9, 378); npin += 1
    if pn in tower_parts:                                                       # corner turrets on the tower top
        cols = np.argwhere(LPART == pn)
        if not len(cols):
            continue
        i0, j0 = cols.min(0); i1, j1 = cols.max(0)
        for (ci, cj) in ((i0 + 1, j0 + 1), (i1 - 2, j0 + 1), (i0 + 1, j1 - 2), (i1 - 2, j1 - 2)):
            k = max(top_k[ci:ci + 2, cj:cj + 2].max() + 1, 0)
            blk = (slice(ci, ci + 2), slice(cj, cj + 2), slice(k, k + 15))
            if occ[blk].any():
                continue
            occ[blk] = True; code[blk] = np.where(blot3f[blk] < 0.6, 378, 71); kind[blk] = SOLID; mat[blk] = M_FAC
            column(ci, cj, k + 15, 9, 378); column(ci + 1, cj + 1, k + 15, 6, 71)
            npin += 1
for m_, (tip, c) in enumerate(zip(LD["spire_tip"], LD["spire_c"])):            # gold finials on the spire tips
    i, j = int((c[0] - XA) / S), int((c[1] - YA) / S)
    k = top_k[i, j] + 1
    column(i, j, k, 3, 297, cone=True, finial=297); npin += 1
print("pinnacles / turrets / finials", npin)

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

# ------------------------------------------------------------------ plinth + nameplate (south side)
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
    "W": ["1...1", "1...1", "1...1", "1.1.1", "1.1.1", "11.11", "1...1"],
    "I": ["111", ".1.", ".1.", ".1.", ".1.", ".1.", "111"],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "K": ["1...1", "1..1.", "1.1..", "11...", "1.1..", "1..1.", "1...1"],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "O": [".111.", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "T": ["11111", "..1..", "..1..", "..1..", "..1..", "..1..", "..1.."],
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
                    cfg=json.dumps(cfg), z_cut=ZCUT)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

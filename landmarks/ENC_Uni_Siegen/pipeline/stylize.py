"""Stage B (Emmy-Noether-Campus, Universität Siegen): raw voxel grid -> artistic LEGO voxel model of the campus.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, courtyards, roofs, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, lantern shafts)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone (finials)
mat: 1 terrain 2 roof 3 facade 4 flat top 5 vegetation 6 plinth 7 cut 8 letter 9 glass/door 10 tower roof

Geometry: the LoD2 model lumps the whole historic range (C-B-A with the D wing) into one part with a generalised
roof and misses the eastern wing heights, so every campus building column is filled up to the roof height measured
by the laser scan (90th percentile of the single-return class-20 points); OSM + LoD2 decide which columns belong to
the campus. Neighbouring houses outside the campus are left out (lawn). The photo mesh gives the colours, DGM1 the
terrain, the laser scan the trees and the two roof lanterns.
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
odd = lambda x: max(3, int(2 * round((x - 1) / 2) + 1))
it_ = lambda x: max(1, int(round(x)))
rng = np.random.default_rng(7)
FR = Frame(cfg)

G, RGB, NS = v["G"], v["rgb"], v["n"]
LD = np.load(cfg["lod2_raster"])
LPART, LRT = LD["part"], LD["rtype"]
VEG, DSM, LOWVEG = v["veg"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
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
campus = raster(lambda d: [d.polygon(to_cell(geom_of(e)), fill=1) for e in osm_c if e.get("id") == cfg["castle_osm_id"]])
obld_c = raster(lambda d: [d.polygon(to_cell(geom_of(e)), fill=1) for e in osm_c
                           if "building" in e.get("tags", {}) and len(geom_of(e)) > 2])
obld_all = raster(lambda d: [d.polygon(to_cell(geom_of(e)), fill=1) for e in osm_p
                             if "building" in e.get("tags", {}) and len(geom_of(e)) > 2])
WIDTH = {"footway": 2.0, "path": 1.6, "steps": 2.0, "track": 2.8, "service": 3.6, "unclassified": 4.5,
         "residential": 5.5, "tertiary": 6.5, "secondary": 7.0, "pedestrian": 4.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("geometry") and e.get("tags", {}).get("tunnel") != "yes":
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
foot = lines({"footway", "path", "steps", "pedestrian"}); track = lines({"track"})
road = lines({"service", "unclassified", "residential", "tertiary", "secondary"})
area_of = lambda pred: raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                                         if pred(e.get("tags", {})) and len(e.get("geometry") or []) > 2
                                         and e["geometry"][0] == e["geometry"][-1]])
parking = area_of(lambda t: t.get("amenity") == "parking")
meadow_osm = area_of(lambda t: t.get("landuse") in ("meadow", "grass"))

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

# ------------------------------------------------------------------ campus buildings from the laser scan
# LoD2 parts that touch an OSM campus building belong to the campus; all other buildings are left out
cparts = np.unique(LPART[ndi.binary_dilation(obld_c, iterations=1) & (LPART >= 0)])
lod_c = np.isin(LPART, cparts) & (LPART >= 0)
lod_c &= ndi.binary_dilation(obld_c, iterations=6)
zone = ndi.binary_dilation(obld_c | lod_c, iterations=1)
bm = (nb >= 4) & (nb >= 0.5 * nv) & zone
bm |= (obld_c & lod_c) & (nb >= 2)
bm = ndi.binary_closing(bm, structure=np.ones((3, 3))) & zone
lab, nl = ndi.label(bm)
sizes = ndi.sum(bm, lab, range(1, nl + 1))
bm = np.isin(lab, 1 + np.nonzero(sizes >= 6)[0])
zr = np.where(bm & (nb >= 2), zb90, np.nan)
for it in range(6):                                               # closed pinholes: mean of neighbours
    nanm = bm & np.isnan(zr)
    if not nanm.any():
        break
    zz = np.nan_to_num(zr); ww = (~np.isnan(zr)).astype(float)
    s = ndi.uniform_filter(zz * ww, 3); w = ndi.uniform_filter(ww, 3)
    zr[nanm & (w > 0)] = (s / np.maximum(w, 1e-9))[nanm & (w > 0)]
zr = np.where(bm, np.nan_to_num(zr, nan=np.nanmedian(zr)), np.nan)
# the two roof lanterns of the corner pavilions rise far above everything around them
loc_med = ndi.median_filter(np.where(bm, zr, -1e3), size=odd(22 * CM))
lantern = bm & (zr - np.maximum(loc_med, G + 6) > 5.0) & (zr - G > 22)
lantern = ndi.binary_opening(lantern, structure=np.ones((2, 2)))
tlab, ntw = ndi.label(lantern)
lant_info = []
for t in range(1, ntw + 1):
    sel = tlab == t
    zl = float(np.percentile(zr[sel], 60))                       # top of the slate-clad lantern body
    zmx = float(np.nanmax(np.where(sel, zbmax, -1e3)))            # weather vane tip
    ci, cj = [int(round(x)) for x in np.argwhere(sel).mean(0)]
    lant_info.append((t, ci, cj, zl, zmx))
    zr[sel] = zl
print("lanterns", [(ci, cj, round(zl, 1), round(zmx, 1)) for t, ci, cj, zl, zmx in lant_info])
# isolated one-column spikes (chimneys, antennas) are flattened
med = ndi.median_filter(np.nan_to_num(zr, nan=-1e3), size=3)
spike = bm & (zr - med > 2.5) & ~ndi.binary_dilation(lantern, iterations=1)
zr = np.where(spike, med, zr)
hb = np.where(bm, zr - G, 0.0)                                    # building height above ground
ktop = np.where(bm, np.floor((zr - Z0) / H - 0.5).astype(int), -1)
dist_in = ndi.distance_transform_edt(bm)
house = bm & (ndi.maximum_filter(dist_in, size=3) >= 2.0) & (hb > 3.0)
wall2d = bm & ~house
# flat-roofed modern buildings (LoD2 roof type 1000, or a level laser roof)
zr_rng = ndi.maximum_filter(np.nan_to_num(zr, nan=-1e3), 3) - ndi.minimum_filter(np.nan_to_num(zr, nan=1e4), 3)
flat2d = bm & ((np.isin(LRT, [1000]) & lod_c) & (zr_rng < 1.2))
flat2d = ndi.binary_opening(flat2d, iterations=1)
print("building columns", int(bm.sum()), "house", int(house.sum()), "walls", int(wall2d.sum()),
      "flat", int(flat2d.sum()), "spikes", int(spike.sum()))

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
struct = bm[..., None] & (K <= ktop[..., None])
solid = struct | terrain
foot2d = np.ones((NX, NY), bool)
kB = kof(ZCUT)
solid[:, :, :kB] = False; struct &= solid; terrain &= solid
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
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=it_(2 * CM)), iterations=1)
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(bm, iterations=1) & ~(obld_all & ~zone) & foot2d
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
           "conifer": (288, 288, 2), "birch": (10, 10, 2)}
# the birches on the meadow below the long range (Commons photos): white trunks, light, slimmer crowns
bldg_south = np.where(bm.any(1), np.argmax(bm, 1), -1)           # first building row per column (from the south)
road_top = np.array([max([j for j in range(NY) if road[i, j] and j < bldg_south[i]] or [-1]) for i in range(NX)])
bi_ = np.nonzero(bm.any(1))[0]
south_meadow = (J2 < bldg_south[:, None]) & (J2 > road_top[:, None]) & (I2 >= bi_.min()) & (I2 <= bi_.max())
tree_fam = {}; why = {}; birch = set()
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
    if not foot2d[ti, tj] or edge_m[ti, tj] < 1.5:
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
    if south_meadow[ti, tj] and fam != "conifer":
        fam = "birch"; birch.add(t); Rm = max(1.5, Rm * 0.62)
    tree_fam[t] = fam
    if fam == "birch":                                          # birches: crown starts high on a slim trunk
        base = max(base, gt + 0.45 * hgt)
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
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci, cj] + 1), kof(top_c)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
    kb = surf_k[ti, tj] + 1; kt = kof(zm - a * 0.5) + 1
    if kt > kb:
        trunk[ti, tj, surf_k[ti, tj] + 1:kt] = True; trunk_id[ti, tj, surf_k[ti, tj] + 1:kt] = t
crown &= ~solid; trunk &= ~solid; crown &= ~trunk
fp_id = np.where(crown, tree_id, 0).max(2)
for t in list(tree_fam):
    fp = fp_id == t
    n = int(fp.sum())
    if n == 0:
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t); why["gone"] = why.get("gone", 0) + 1
tree_id[~crown] = 0
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        trunk[trunk_id == t] = False; tree_fam.pop(t); why["stick"] = why.get("stick", 0) + 1
print(why)
print("trees", len(tree_fam), "of", ntree, {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE})

bushcol = (~(seg > 0)) & ~bm & ~road & ~track & ~parking & foot2d & (LOWVEG >= 2) & (chm > 0.5) & (edge_m >= 0.75)
bushcol |= (~(seg > 0)) & ~bm & ~road & ~track & ~parking & foot2d & (chm > 0.8) & (chm <= 2.5) & (Vc >= 2) & (edge_m >= 0.75)
bushcol &= ~ndi.binary_dilation(bm, iterations=1) & ~(obld_all & ~zone)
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
under = (ndi.binary_dilation(seg > 0, iterations=1) | vegmask) & ~south_meadow
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.10)) | ((v_t < 0.25) & under)
other_bld = obld_all & ~zone & ~bm                                # neighbouring houses: left out, shown as gardens
asph = (road | parking) & ~bm
grass = (green | meadow_osm | other_bld) & ~asph & ~foot & ~track
paved = ~grass & ~under & ~asph & (s_t < 0.18) & (v_t > 0.30)
inner = campus & ~bm
forest_floor = pick([28, 330, 308, 2, 288, 70], [6, 3, 1, 2.5, 2.5, 0.5], blot2)
meadow = pick([2, 10, 330, 288], [6, 5, 2, 1], blot2)
meadow = np.where(noise2d < 0.02, 14, np.where(noise2d > 0.987, 15, meadow))            # scattered flowers
lawn = pick([10, 2, 326], [6, 3, 0.4], blot2f)                                            # mown campus lawns
garden = pick([10, 2, 288, 330], [5, 4, 1.5, 1], blot2f)
sett = pick([71, 151, 72], [6, 2, 1], np.clip(blot2 * 0.8 + noise2d * 0.2, 0, 0.999))
rockc = pick([72, 71, 0, 28], [6, 3, 1, 1], blot2)
gcol = np.where(under, forest_floor, np.where(grass, np.where(other_bld, garden, np.where(inner, lawn, meadow)),
                                              np.where(paved, sett, 28)))
gcol = np.where((slope > 1.4) & ~grass & ~paved, rockc, gcol)
gkind = np.where(grass | under, SOLID, TILE).astype(np.uint8)
pth = (foot | track) & ~bm & ~asph
gcol = np.where(pth, pick([71, 151, 71], [5, 2, 1], blot2f), gcol); gkind[pth] = TILE
gcol = np.where(asph, np.where(noise2d < 0.05, 71, 72), gcol); gkind[asph] = TILE
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
# cut faces: soil band, then folded Siegerland slate and greywacke
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.09 + J2 * 0.05) * 2.2 + np.sin(J2 * 0.031) * 3.0)[..., None]
band = np.floor(K + wave).astype(int) % 23
strata = np.select([band < 2, band < 9, band < 10, band < 17, band < 19], [308, 72, 0, 72, 28], 0)
strata = np.where((band >= 2) & (band < 9) & (noise < 0.12), 71, strata)
strata = np.where((band >= 10) & (band < 17) & (noise < 0.10), 0, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ buildings: roof / facade split
st = struct & exposed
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
lant3 = (tlab > 0)[..., None] & struct & (ZC > (np.where(bm, zr, 0) - 6.5)[..., None])   # lantern body
facade_l = facade & lant3; facade &= ~lant3

lab_v = srgb2lab(frgb_s); Lv, av, bv = lab_v[..., 0], lab_v[..., 1], lab_v[..., 2]
# plastered historic ranges: pale ochre (Tan) with a few darker weathered patches; modern flat buildings light grey
modern = (flat2d | (obld_c & ~lod_c & (hb < 9)))[..., None]
fac = np.where(blot3f < 0.04, 28, 19).astype(np.int16)
fac = np.where(modern, np.where(blot3f < 0.5, 71, 151), fac)
code[facade] = fac[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
# white cornice under the eaves: top facade voxel of a column side that has roof directly above
cornice = facade & np.pad(roofv[:, :, 1:] | walltop[:, :, 1:], ((0, 0), (0, 0), (0, 1))) & ~modern
code[cornice] = 15
# slate roofs: dark bluish grey with black slates; flat roofs light grey; blue panels on the south slope (photo mesh)
roofc = np.where((ndi.uniform_filter(noise, size=(3, 1, 1)) < 0.2) & ~exp_top, 0, 72).astype(np.int16)
blue = (srgb2lab(topcol)[..., 2] < -14.0)[..., None] & bm[..., None]
roofc = np.where(blue, 272, roofc)
roofc = np.where(flat2d[..., None], np.where(blot3f < 0.75, 71, 151), roofc)
twv = (tlab > 0)[..., None] & roofv
code[roofv] = roofc[roofv]; kind[roofv] = SOLID; mat[roofv] = np.where(twv, M_SPIRE, M_ROOF)[roofv]
kind[roofv & exp_top] = TILE
wtc = np.where(blot3f < 0.7, 71, 72)
code[walltop] = wtc[walltop]; kind[walltop] = TILE; mat[walltop] = M_FLAT
# lantern bodies: slate cladding, black openings, white cornice on top
code[facade_l] = 72; kind[facade_l] = SOLID; mat[facade_l] = M_SPIRE
print("roof voxels", int(roofv.sum()), "blue", int((roofv & blue).sum()), "facade", int(facade.sum()),
      "wall tops", int(walltop.sum()), "lantern", int(facade_l.sum()))

# ------------------------------------------------------------------ windows (rows per storey, white sills)
# storeys of about 3.6 m (6 plates) counted from the ground in front of each facade
nwin = 0
for nm, (dx, dy) in DIRS4.items():
    gout = np.full((NX, NY), np.nan)
    xs = slice(max(dx, 0), NX + min(dx, 0)); xd = slice(max(-dx, 0), NX + min(-dx, 0))
    ys = slice(max(dy, 0), NY + min(dy, 0)); yd = slice(max(-dy, 0), NY + min(-dy, 0))
    gout[xd, yd] = ground_z[xs, ys]
    hg = ZC - gout[..., None]
    hpl = np.floor(np.nan_to_num(hg, nan=-99) / H).astype(int)
    u = (J2 if dx != 0 else I2)[..., None]
    a_ = facade & air[nm]
    if dx != 0:
        flat = np.pad(a_[:, 1:], ((0, 0), (0, 1), (0, 0))) & np.pad(a_[:, :-1], ((0, 0), (1, 0), (0, 0)))
    else:
        flat = np.pad(a_[1:], ((0, 1), (0, 0), (0, 0))) & np.pad(a_[:-1], ((1, 0), (0, 0), (0, 0)))
    up2 = np.pad(facade[:, :, 2:] & ~cornice[:, :, 2:], ((0, 0), (0, 0), (0, 2)))
    row = ((hpl % 6) >= 2) & ((hpl % 6) < 5) & (hg > 1.0)
    hist = a_ & flat & up2 & row & ~modern & ((u % 2) == 0)
    mod = a_ & flat & up2 & modern & ((hpl % 5) >= 1) & ((hpl % 5) < 4) & (hg > 0.5)
    win = (hist | mod) & ~cornice
    code[win] = np.where(noise[win] < 0.1, 272, 0); mat[win] = M_GLASS
    sill = np.pad(win[:, :, 1:], ((0, 0), (0, 0), (0, 1))) & facade & ~win & ~modern & ((hpl % 6) == 1)[...]
    code[sill] = 15
    nwin += int(win.sum())
print("window voxels", nwin)

# lantern openings (one per face, 2 plates) and white cornice on top of the lantern
for t, ci, cj, zl, zmx in lant_info:
    sel = (tlab == t)
    kl = int(np.max(np.where(sel, ktop, -1)))
    ii_, jj_ = np.nonzero(sel)
    for (i, j, dx, dy) in ((ii_.min(), cj, -1, 0), (ii_.max(), cj, 1, 0), (ci, jj_.min(), 0, -1), (ci, jj_.max(), 0, 1)):
        for k in range(kl - 4, kl - 1):
            if facade_l[i, j, k]:
                code[i, j, k] = 0; mat[i, j, k] = M_GLASS
    for i, j in zip(ii_, jj_):
        if struct[i, j, kl]:
            code[i, j, kl] = 15; kind[i, j, kl] = TILE if exp_top[i, j, kl] else SOLID; mat[i, j, kl] = M_SPIRE

# small domed cap + gilded weather vane on each lantern, up to the highest laser point
def column(i, j, k0, n_round, color=0, cone=True, finial=None):
    k1 = min(NZ - 4, k0 + n_round)
    occ[i, j, k0:k1] = True; code[i, j, k0:k1] = color; kind[i, j, k0:k1] = TRUNK; mat[i, j, k0:k1] = M_SPIRE
    if cone and k1 + 3 <= NZ:
        occ[i, j, k1:k1 + 3] = True; code[i, j, k1:k1 + 3] = finial or color; kind[i, j, k1:k1 + 3] = CONE
        mat[i, j, k1:k1 + 3] = M_SPIRE
top_k = top_of(occ & ~crown & ~trunk & ~bush)
for t, ci, cj, zl, zmx in lant_info:
    sel = tlab == t
    kl = int(np.max(np.where(sel, ktop, -1)))
    ii_, jj_ = np.nonzero(sel)
    # cap: one black plate over the whole lantern, a small round dome (1x1, 3 plates) and the gilded vane
    for i, j in zip(ii_, jj_):
        occ[i, j, kl + 1] = True; code[i, j, kl + 1] = 0; kind[i, j, kl + 1] = TILE; mat[i, j, kl + 1] = M_SPIRE
    k = kl + 2
    n_round = min(3, kof(zmx) - k - 2)
    print(f"  lantern at ({ci},{cj}): body top {Z0 + (kl + 1) * H:.1f} m, laser max {zmx:.1f} m -> shaft {max(n_round, 0)} plates")
    column(ci, cj, k, max(n_round, 2), 0, True, 297)

# ------------------------------------------------------------------ vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
for t in birch:                                                    # white birch bark with black marks
    sel = trunk & (trunk_id == t)
    code[sel] = np.where(noise[sel] < 0.25, 0, 15)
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
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "G": [".111.", "1...1", "1....", "1.111", "1...1", "1...1", ".111."],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "I": ["111", ".1.", ".1.", ".1.", ".1.", ".1.", "111"],
    "M": ["1...1", "11.11", "1.1.1", "1.1.1", "1...1", "1...1", "1...1"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "O": [".111.", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "P": ["1111.", "1...1", "1...1", "1111.", "1....", "1....", "1...."],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "T": ["11111", "..1..", "..1..", "..1..", "..1..", "..1..", "..1.."],
    "U": ["1...1", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "Y": ["1...1", "1...1", ".1.1.", "..1..", "..1..", "..1..", "..1.."],
    "-": ["...", "...", "...", "111", "...", "...", "..."],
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

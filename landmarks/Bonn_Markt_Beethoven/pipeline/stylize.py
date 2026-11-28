"""Stage B (Unteres Schloss Siegen): raw voxel grid -> artistic LEGO voxel model of the palace and the Schlossplatz.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, square, roofs, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, finial)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone (finials)
mat: 1 terrain 2 roof 3 facade 4 flat top 5 vegetation 6 plinth 7 cut 8 letter 9 glass/door 10 tower roof

Geometry: every building column is filled up to the roof height measured by the laser scan (90th percentile of the
single-return class-20 points), so the hipped slate roofs of the three palace wings come out of the measurement.
The Dicker Turm is built from its laser profile: round shaft (r = 6.5 m), domed hood measured ring by ring, open
bell lantern, small cap and gilded finial up to the highest laser point. The palace (OSM way 28822252) gets the
photo look: pale yellow plaster (Tan), sandstone-red window surrounds (Sand Red), white cornice, a string course,
dormers, the 1884 central risalit with pediment and clock, and the arcade of the Corps de Logis. Neighbouring
buildings are kept as quiet light-grey context with their real roof colour from the photo mesh. DGM1 gives the
terrain (the square on the old town terrace and the drop to the street on the north side), the laser scan the trees.
Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from shapely.geometry import Polygon, box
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
P = cfg["palace"]
ZREF = P["z_square"]                     # floor level of the Schlossplatz in front of the Corps de Logis

G, RGB, NS = v["G"], v["rgb"], v["n"]
LD = np.load(cfg["lod2_raster"])
LPART, LRT = LD["part"], LD["rtype"]
VEG, DSM, LOWVEG = v["veg"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
noise = rng.random((NX, NY, NZ)).astype(np.float32); noise2d = rng.random((NX, NY))

def blotch(shape, sigma):
    f = ndi.gaussian_filter(rng.random(shape).astype(np.float32), sigma)
    r = np.empty(f.size, np.float32); r[np.argsort(f, axis=None)] = np.arange(f.size) / f.size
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

def shift(a, dx, dy):
    """b[i, j] = a[i + dx, j + dy] (False / 0 outside)."""
    b = np.zeros_like(a)
    xs = slice(max(dx, 0), NX + min(dx, 0)); xd = slice(max(-dx, 0), NX + min(-dx, 0))
    ys = slice(max(dy, 0), NY + min(dy, 0)); yd = slice(max(-dy, 0), NY + min(-dy, 0))
    b[xd, yd] = a[xs, ys]
    return b

# ------------------------------------------------------------------ OSM rasters (model frame)
tr = pyproj.Transformer.from_crs(4326, 25832, always_xy=True)
def local_xy(geom):
    xs, ys = tr.transform([p["lon"] for p in geom], [p["lat"] for p in geom])
    return FR.to_local(xs, ys)
def to_cell(geom):
    u, w = local_xy(geom)
    return [((a - XA) / S, NY - (b - YA) / S) for a, b in zip(u, w)]
def raster(draw_fn):
    im = Image.new("L", (NX, NY), 0); d = ImageDraw.Draw(im); draw_fn(d)
    return np.asarray(im)[::-1].T > 0
def geom_of(e):
    g = e.get("geometry") or []
    if not g and e.get("type") == "relation":
        g = [p for m in e.get("members", []) for p in (m.get("geometry") or [])]
    return g
osm_p = [e for e in json.load(open(cfg["osm_paths"]))["elements"] if e.get("type") == "way"]
byid = {e["id"]: e for e in osm_p}
def poly_mask(ids):
    return raster(lambda d: [d.polygon(to_cell(byid[i]["geometry"]), fill=1) for i in ids if i in byid])
palace_osm = poly_mask([cfg["castle_osm_id"]])
square_osm = poly_mask(P["square_ids"])
usc_osm = poly_mask([P["usc_id"]])
# buildings mostly outside the frame are left out (ground instead); the others are cut at the edge
frame_box = box(XA, YA, XA + NX * S, YA + NY * S)
keep_ids, drop_ids = [], []
for e in osm_p:
    t = e.get("tags", {})
    g = e.get("geometry") or []
    if "building" not in t or len(g) < 4:
        continue
    try:
        pg = Polygon(list(zip(*local_xy(g)))).buffer(0)
    except Exception:
        continue
    if pg.area <= 0 or not pg.intersects(frame_box):
        continue
    (keep_ids if pg.intersection(frame_box).area / pg.area >= 0.5 else drop_ids).append(e["id"])
obld_all = poly_mask(keep_ids)
obld_drop = poly_mask(drop_ids) & ~obld_all
WIDTH = {"footway": 2.0, "path": 1.6, "steps": 2.0, "track": 2.8, "service": 3.6, "unclassified": 4.5,
         "residential": 6.0, "tertiary": 7.0, "secondary": 8.0, "primary": 9.0, "pedestrian": 4.0,
         "living_street": 5.0, "cycleway": 2.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("geometry") and e.get("tags", {}).get("tunnel") != "yes" \
                    and e.get("tags", {}).get("area") != "yes":
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
foot = lines({"footway", "path", "steps", "pedestrian", "cycleway"})
road = lines({"service", "unclassified", "residential", "tertiary", "secondary", "primary", "living_street"})
area_of = lambda pred: raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                                         if pred(e.get("tags", {})) and len(e.get("geometry") or []) > 2
                                         and e["geometry"][0] == e["geometry"][-1]])
parking = area_of(lambda t: t.get("amenity") == "parking" and "building" not in t)
ped_area = area_of(lambda t: t.get("highway") == "pedestrian" or t.get("place") == "square")
grass_osm = area_of(lambda t: t.get("landuse") in ("meadow", "grass") or t.get("leisure") in ("park", "garden"))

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

# ------------------------------------------------------------------ buildings from the laser scan
zone = ndi.binary_dilation(obld_all, iterations=1)
bm = (nb >= 3) & (nb >= 0.5 * nv) & zone
bm |= obld_all & (nb >= 1)
bm = ndi.binary_closing(bm, structure=np.ones((3, 3))) & zone
lab, nl = ndi.label(bm)
sizes = ndi.sum(bm, lab, range(1, nl + 1))
bm = np.isin(lab, 1 + np.nonzero(sizes >= 6)[0])

# Dicker Turm: round shaft + hood profile measured ring by ring (laser class 20, 90th percentile)
TW = P["tower"]
ti_c = (TW["u"] - XA) / S - 0.5; tj_c = (TW["v"] - YA) / S - 0.5
ci_t, cj_t = int(round(ti_c)), int(round(tj_c))
rT = np.hypot(I2 - ci_t, J2 - cj_t) * S                           # metres from the tower axis (cell centres)
tower2d = rT <= TW["r"]
bm |= tower2d
zr = np.where(bm & (nb >= 1), zb90, np.nan)
for it in range(8):                                               # closed pinholes: mean of neighbours
    nanm = bm & np.isnan(zr)
    if not nanm.any():
        break
    zz = np.nan_to_num(zr); ww = (~np.isnan(zr)).astype(float)
    s = ndi.uniform_filter(zz * ww, 3); w = ndi.uniform_filter(ww, 3)
    zr[nanm & (w > 0)] = (s / np.maximum(w, 1e-9))[nanm & (w > 0)]
zr = np.where(bm, np.nan_to_num(zr, nan=np.nanmedian(zr)), np.nan)
# isolated one-column spikes (chimneys, antennas) are flattened
med = ndi.median_filter(np.nan_to_num(zr, nan=-1e3), size=3)
spike = bm & (zr - med > 2.0) & ~ndi.binary_dilation(tower2d, iterations=2)
zr = np.where(spike, med, zr)
prof_r, prof_z = np.array(TW["hood_r"]), np.array(TW["hood_z"])
zr = np.where(tower2d, np.interp(rT, prof_r, prof_z), zr)
# the hood overhangs the shaft: columns just outside it are lowered to the roof of the wing (or dropped outside)
collar = bm & (rT > TW["r"]) & (rT <= TW["r"] + 1.6)
ring_ref = bm & (rT > TW["r"] + 2.0) & (rT <= TW["r"] + 9.0) & palace_osm
zcap = float(np.median(zr[ring_ref]))
bm &= ~(collar & ~palace_osm)
zr = np.where(collar & palace_osm, np.minimum(zr, zcap), zr)
zr = np.where(bm, zr, np.nan)
print("tower collar", int(collar.sum()), "capped at", round(zcap, 1))
lantern2d = rT <= TW["lantern_r"]
zr = np.where(lantern2d, TW["lantern_base"], zr)

pal = bm & ndi.binary_dilation(palace_osm, iterations=1) & ~tower2d
usc = bm & ndi.binary_dilation(usc_osm, iterations=1) & ~pal & ~tower2d
ctx = bm & ~pal & ~usc & ~tower2d
hb = np.where(bm, zr - G, 0.0)
ktop = np.where(bm, np.floor((zr - Z0) / H - 0.5).astype(int), -1)
dist_in = ndi.distance_transform_edt(bm)
house = bm & (ndi.maximum_filter(dist_in, size=3) >= 2.0) & (hb > 3.0)
wall2d = bm & ~house & ~tower2d
zr_rng = ndi.maximum_filter(np.nan_to_num(zr, nan=-1e3), 3) - ndi.minimum_filter(np.nan_to_num(zr, nan=1e4), 3)
flat2d = bm & ~pal & ~tower2d & (np.isin(LRT, [1000]) | usc) & (zr_rng < 1.0)
flat2d = ndi.binary_opening(flat2d, iterations=1)

# central risalit (1884) on the courtyard side of the Corps de Logis, over the Fuerstengruft
RS = P["risalit"]
jc0 = int(round((RS["v"] - YA) / S - 0.5))
jc = min((jc0 + d for d in range(-2, 3)), key=lambda j: (j % P["axis"] != 2, abs(j - jc0)))  # on a window axis
rj0 = jc - RS["half"]; rj1 = jc + RS["half"] + 1
iw = int(np.floor((P["corps_u_max"] - XA) / S))                  # columns west of this belong to the Corps de Logis
ris_rows = range(rj0, rj1)
i_face = {j: int(np.max(np.nonzero(pal[:iw, j])[0])) for j in ris_rows if pal[:iw, j].any()}
i_fc = int(np.median(list(i_face.values())))
k_eave_r = int(np.median([ktop[i_fc, j] for j in ris_rows]))
ris2d = np.zeros((NX, NY), bool)
for j in ris_rows:
    ris2d[i_fc + 1, j] = True
bm |= ris2d; pal |= ris2d; house |= ris2d
ktop = np.where(ris2d, k_eave_r, ktop); zr = np.where(ris2d, Z0 + (k_eave_r + 1) * H, zr)
print("building columns", int(bm.sum()), "palace", int(pal.sum()), "US-C", int(usc.sum()), "context", int(ctx.sum()),
      "tower", int(tower2d.sum()), "flat", int(flat2d.sum()), "spikes", int(spike.sum()),
      "risalit col", i_fc + 1, "rows", rj0, rj1, "eave k", k_eave_r)

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
# under the palace the ground is the floor of the square (the wings stand on the old town terrace)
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
edge_m = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1] / CM

# ------------------------------------------------------------------ photo colours
w = NS.astype(np.float32)
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
topcol_s = np.stack([ndi.median_filter(topcol[..., c], 3) for c in range(3)], -1)
h_t, s_t, v_t = hsv(topcol)
lab_t = srgb2lab(topcol_s)

# ------------------------------------------------------------------ trees
chm = ndi.median_filter(DSM - G, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=it_(2 * CM)), iterations=1)
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(bm, iterations=1) & ~obld_all & foot2d
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.7 * CM)
mfa = ndi.maximum_filter(chs, size=odd(4 * CM)); mfb = ndi.maximum_filter(chs, size=odd(7 * CM))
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
    if edge_m[ti, tj] < 1.5:
        why["edge"] = why.get("edge", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = DSM[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < 2.5:
        why["low"] = why.get("low", 0) + 1; continue
    Rm = np.clip(np.sqrt(len(cells) / np.pi) / CM * 1.15, 1.5, 0.42 * hgt + 1.8)
    zz = zv[segv == t]
    base = np.percentile(zz, 8) if len(zz) > 20 else gt + 0.4 * hgt
    base = np.clip(base, gt + max(1.8, 0.25 * hgt), zt - max(2.0, 0.52 * hgt))
    cc = np.median(topcol[cells[:, 0], cells[:, 1]], 0)
    hh, ss, vv = hsv(cc)
    narrow_tall = hgt > 12 and Rm < 0.22 * hgt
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
        if rr >= 1.0 or edge_m[ci, cj] < 0.75:
            continue
        if fam == "conifer":
            top_c = min(DSM[ci, cj] + 0.4, zt - (zt - base) * rr)
            bot_c = max(base, ground_z[ci, cj] + 1.0)
        else:
            f = (1 - rr ** 2.4) ** (1 / 2.4)
            top_c = min(DSM[ci, cj] + 0.4, zm + a * f)
            bot_c = max(zm - a * f * 0.9, ground_z[ci, cj] + 1.6)
        top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci, cj] / 2.0)
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci, cj] + 1), kof(top_c)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
    kt = kof(zm - a * 0.5) + 1
    if kt > surf_k[ti, tj] + 1:
        trunk[ti, tj, surf_k[ti, tj] + 1:kt] = True; trunk_id[ti, tj, surf_k[ti, tj] + 1:kt] = t
crown &= ~solid; trunk &= ~solid; crown &= ~trunk
fp_id = np.where(crown, tree_id, 0).max(2)
for t in list(tree_fam):
    if not (fp_id == t).any():
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t); why["gone"] = why.get("gone", 0) + 1
tree_id[~crown] = 0
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        trunk[trunk_id == t] = False; tree_fam.pop(t); why["stick"] = why.get("stick", 0) + 1
print(why)
print("trees", len(tree_fam), "of", ntree, {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE})

paved_any = road | foot | parking | ped_area | square_osm
bushcol = (~(seg > 0)) & ~bm & ~paved_any & (LOWVEG >= 2) & (chm > 0.5) & (edge_m >= 0.75)
bushcol |= (~(seg > 0)) & ~bm & ~paved_any & (chm > 0.8) & (chm <= 2.5) & (Vc >= 2) & (edge_m >= 0.75)
bushcol &= ~ndi.binary_dilation(bm, iterations=1) & ~obld_all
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
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.12) & (v_t > 0.12)) & ~paved_any
grass = (green | (grass_osm & ~road & ~foot)) & ~square_osm & ~ped_area
asph = (road | parking) & ~bm & ~square_osm & ~ped_area
setts = (square_osm | ped_area | foot) & ~bm
other = ~grass & ~asph & ~setts
lawn = pick([10, 2, 326], [6, 3, 0.4], blot2f)
# the square: light grey setts with bands of lighter slabs on an 8-stud grid (as on the photos), a few dark setts
square_c = np.where((I2 % 12 == 5) | (J2 % 12 == 5), 151, np.where(noise2d < 0.03, 72, 71))
walk_c = np.where(blot2f < 0.7, 151, 71)
other_c = np.where(blot2 < 0.65, 71, 72)
gcol = np.where(grass, lawn, np.where(asph, np.where(noise2d < 0.04, 71, 72),
                np.where(square_osm & ~bm, square_c, np.where(setts, walk_c, other_c))))
gkind = np.where(grass, SOLID, TILE).astype(np.uint8)
gcol = np.where(bm, 72, gcol)
rockc = np.where(noise2d < 0.3, 71, 72)                                     # retaining walls / old town wall
gcol = np.where((slope > 1.2) & ~asph & ~setts & ~bm, rockc, gcol)        # the steep bank below the north wing
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
# cut faces: soil band, then folded Siegerland slate and greywacke (the Siegberg)
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.09 + J2 * 0.05) * 2.2 + np.sin(J2 * 0.031) * 3.0)[..., None]
band = np.floor(K + wave).astype(int) % 23
strata = np.select([band < 2, band < 9, band < 10, band < 17, band < 19], [308, 72, 0, 72, 28], 0)
strata = np.where((band >= 2) & (band < 9) & (noise < 0.12), 71, strata)
strata = np.where((band >= 10) & (band < 17) & (noise < 0.10), 0, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT
# terrain steps inside the model (terraces of the old town, the bank below the north wing) are masonry walls
border = ((I2 == 0) | (I2 == NX - 1) | (J2 == 0) | (J2 == NY - 1))[..., None]
wallm = cut & ~border
code[wallm] = np.where(noise[wallm] < 0.3, 71, 72); mat[wallm] = M_FAC

# ------------------------------------------------------------------ buildings: roof / facade split
st = struct & exposed
STEP = int(round(2.4 / H))                     # a step of more than 2.4 m between building columns is a wall
roof_side = np.zeros(code.shape, bool); fac_side = np.zeros(code.shape, bool)
for nm, (dx, dy) in DIRS4.items():
    nt = shift(np.where(bm, ktop, -1), dx, dy)
    nbm = shift(bm, dx, dy)
    gentle = nbm & (ktop - nt <= STEP) & (nt >= 0)
    e = st & air[nm]
    roof_side |= e & gentle[..., None] & (K > nt[..., None])
    fac_side |= e & ~(gentle[..., None] & (K > nt[..., None]))
roofv = (st & exp_top & house[..., None]) | (roof_side & ~fac_side)
walltop = st & exp_top & wall2d[..., None]
facade = st & ~roofv & ~walltop
T3 = tower2d[..., None]
kEaveT = kof(TW["eave"])
# the tower shaft is facade up to its eave, the hood above is roof
facade_t = st & T3 & (K <= kEaveT)
roofv = (roofv & ~T3) | (st & T3 & (K > kEaveT))
facade = (facade & ~T3) | facade_t
walltop &= ~T3

PAL3, USC3, CTX3 = pal[..., None], usc[..., None], ctx[..., None]
modern = (flat2d | usc)[..., None]
# palace: pale yellow plaster (Tan), a dark tan socle course; tower shaft white; context light grey / white
fac = np.full(code.shape, 151, np.int16)                         # context: quiet, uniform very light grey
fac = np.where(USC3, 15, fac)                                     # US-C: white
fac = np.where(PAL3, 19, fac)
fac = np.where(T3, 15, fac)
socle = (K == sk + 1) & (PAL3 | T3)
fac = np.where(socle, 28, fac)
code[facade] = fac[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
# white cornice under the eaves of the palace and the tower
upper = np.pad(roofv[:, :, 1:] | walltop[:, :, 1:], ((0, 0), (0, 0), (0, 1)))
cornice = facade & upper & (PAL3 | T3)
code[cornice] = 15
# string course between the storeys of the palace (sandstone red)
kS = kof(ZREF + P["storey"])
string = facade & PAL3 & (K == kS) & ~cornice
code[string] = 335
# roofs: slate (dark bluish grey with black slates) on palace and tower; context roofs keep their photo colour class
roofc = np.where((ndi.uniform_filter(noise, size=(3, 1, 1)) < 0.2) & ~exp_top, 0, 72).astype(np.int16)
# one roof colour per context building (median photo colour of its roof): slate, light grey, red tiles; flat = white
blab, nbl = ndi.label(bm & ~pal & ~tower2d)
ctx_roof2 = np.full((NX, NY), 72, np.int16)
for b, sl in enumerate(ndi.find_objects(blab), 1):
    sel = blab[sl] == b
    Lm, am = np.median(lab_t[sl][sel][:, 0]), np.median(lab_t[sl][sel][:, 1])
    fl = flat2d[sl][sel].mean()
    c = 151 if fl > 0.5 else (320 if am > 10 else (71 if Lm > 60 else 72))
    ctx_roof2[sl][sel] = c
ctx_roof = ctx_roof2
Lr = lab_t[..., 0]
roofc = np.where((CTX3 | USC3) & ~T3, ctx_roof[..., None], roofc)
roofc = np.where(flat2d[..., None] & ~T3, np.where(noise < 0.03, 71, 151), roofc)
code[roofv] = roofc[roofv]; kind[roofv] = SOLID; mat[roofv] = np.broadcast_to(np.where(T3, M_SPIRE, M_ROOF), code.shape)[roofv]
kind[roofv & exp_top] = TILE
wtc = np.where(blot3f < 0.7, 71, 72)
code[walltop] = wtc[walltop]; kind[walltop] = TILE; mat[walltop] = M_FLAT
print("roof voxels", int(roofv.sum()), "facade", int(facade.sum()), "wall tops", int(walltop.sum()))

# ------------------------------------------------------------------ windows
# palace and tower: tall windows (2.2 m) with sandstone-red surrounds on a 4 m axis, storeys of 5 m counted from the
# square; context: small dark windows every 3 studs on 3.2 m storeys; modern: continuous glass bands
nwin = 0
PITCH = P["axis"]
ext = lambda zl, zh: (ZC >= zl) & (ZC < zh)
win_rows = np.zeros((1, 1, NZ), bool); frm_rows = np.zeros((1, 1, NZ), bool)
for n in range(-3, 3):
    f0 = ZREF + n * P["storey"]
    win_rows |= ext(f0 + 1.25, f0 + 3.45); frm_rows |= ext(f0 + 0.93, f0 + 3.77)
for nm, (dx, dy) in DIRS4.items():
    gout = shift(ground_z, dx, dy).astype(float)
    hg = ZC - gout[..., None]
    a_ = facade & air[nm] & ~cornice
    along = (J2 if dx != 0 else I2)[..., None]
    if dx != 0:
        n1 = np.pad(a_[:, 1:], ((0, 0), (0, 1), (0, 0))); n2 = np.pad(a_[:, :-1], ((0, 0), (1, 0), (0, 0)))
    else:
        n1 = np.pad(a_[1:], ((0, 1), (0, 0), (0, 0))); n2 = np.pad(a_[:-1], ((1, 0), (0, 0), (0, 0)))
    flat = a_ & n1 & n2
    up2 = np.pad(facade[:, :, 2:] & ~cornice[:, :, 2:], ((0, 0), (0, 0), (0, 2)))
    ph = along % PITCH
    big = (PAL3 | T3)
    glass = a_ & flat & up2 & big & (ph == 2) & win_rows & (hg > 0.6)
    # surround: jambs beside the glass, lintel and sill above/below
    gl_l = np.zeros_like(glass); gl_r = np.zeros_like(glass)
    if dx != 0:
        gl_l[:, 1:] = glass[:, :-1]; gl_r[:, :-1] = glass[:, 1:]
    else:
        gl_l[1:] = glass[:-1]; gl_r[:-1] = glass[1:]
    jamb = a_ & (gl_l | gl_r)
    jamb_ext = np.zeros_like(jamb)
    for dk in (-1, 1):
        jamb_ext |= np.roll(jamb, dk, 2)
    gl_ud = np.roll(glass, 1, 2) | np.roll(glass, -1, 2)
    frame = a_ & big & ((jamb | jamb_ext | gl_ud) & frm_rows) & ~glass
    code[frame & ~cornice] = 335
    hpl = np.floor(np.nan_to_num(hg, nan=-99) / H).astype(int)
    hist = a_ & flat & up2 & CTX3 & ~modern & ((along % 3) == 1) & ((hpl % 10) >= 3) & ((hpl % 10) < 8) & (hg > 1.0)
    mod = a_ & flat & up2 & modern & ~big & ((hpl % 11) >= 2) & ((hpl % 11) < 8) & (hg > 0.5)
    win = glass | hist | mod
    code[win] = np.where(CTX3, 72, np.where(noise < 0.08, 272, 0))[win]; mat[win] = M_GLASS
    nwin += int(win.sum())
# tower: windows on eight axes around the shaft, four rows, sandstone-red surrounds
ring2d = tower2d & ~ndi.binary_erosion(tower2d)
ri, rj = np.nonzero(ring2d)
rang = np.degrees(np.arctan2(rj - cj_t, ri - ci_t)) % 360
order = np.argsort(rang); ri, rj, rang = ri[order], rj[order], rang[order]
nring = len(ri)
for a0 in np.arange(22.5, 360, 45):
    n0 = int(np.argmin(np.abs((rang - a0 + 180) % 360 - 180)))
    i, j = ri[n0], rj[n0]
    nbrs = [(ri[(n0 - 1) % nring], rj[(n0 - 1) % nring]), (ri[(n0 + 1) % nring], rj[(n0 + 1) % nring])]
    for zl in TW["win_z"]:
        k0, k1 = kof(zl), kof(zl + 1.9)
        if not all(facade[i, j, k] and exp_side[i, j, k] for k in range(k0 - 1, k1 + 2)):
            continue
        code[i, j, k0:k1 + 1] = 0; mat[i, j, k0:k1 + 1] = M_GLASS
        code[i, j, k0 - 1] = 335; code[i, j, k1 + 1] = 335
        for (a, b) in nbrs:
            for k in range(k0 - 1, k1 + 2):
                if facade[a, b, k]:
                    code[a, b, k] = 335
        nwin += k1 - k0 + 1
print("window voxels", nwin)

# ------------------------------------------------------------------ arcade of the Corps de Logis (courtyard side)
# round-arched arcade on the ground floor: openings 3 studs wide, pillars 2 studs; the arch crown is one stud wide;
# behind each opening a recessed wall with a dark door or window
k_a0 = int(surf_k[min(i_fc + 3, NX - 1), (rj0 + rj1) // 2]) + 1
k_a1 = kof(ZREF + P["arcade_h"])
narc = 0
for j in range(NY):
    cols = np.nonzero(pal[:iw, j])[0]
    if len(cols) == 0:
        continue
    i_f = int(cols.max())
    if not (P["arcade_v"][0] <= YA + (j + 0.5) * S <= P["arcade_v"][1]):
        continue
    if bm[i_f + 1:i_f + 3, j].any():                            # something in front (N/S wing): no arcade
        continue
    ph = (j - 1) % PITCH                                          # crown (ph 1) on the window axes above
    if ph not in (0, 1, 2):
        continue
    for k in range(k_a0, k_a1 + 1):
        crown_k = k >= k_a1 - 1
        if crown_k and ph != 1:
            continue
        if not struct[i_f, j, k] or cornice[i_f, j, k]:
            continue
        # open the outer voxel, show the recessed wall behind it
        code[i_f, j, k] = -1; kind[i_f, j, k] = AIR; occ[i_f, j, k] = False; struct[i_f, j, k] = False
        ib = i_f - 1
        door = (ph == 1) and (k < k_a0 + int(2.6 / H))
        code[ib, j, k] = 0 if door else 28; kind[ib, j, k] = SOLID; mat[ib, j, k] = M_GLASS if door else M_FAC
        narc += 1
print("arcade voxels", narc)

# ------------------------------------------------------------------ pediment of the risalit with the clock
pk = 0
half = RS["half"]
for j in ris_rows:
    d = min(j - rj0, rj1 - 1 - j)                               # 0 at the edges
    hgt = int(round(d * RS["rise"]))
    for i in (i_fc + 1, i_fc):
        for k in range(k_eave_r + 1, k_eave_r + 2 + hgt):
            if k >= NZ:
                continue
            edge = (k == k_eave_r + 1 + hgt) or (i == i_fc + 1 and k == k_eave_r + 1)
            occ[i, j, k] = True; struct[i, j, k] = True
            code[i, j, k] = 335 if edge else 19
            kind[i, j, k] = SOLID; mat[i, j, k] = M_FAC; pk += 1
        if i == i_fc + 1:
            kk = k_eave_r + 1 + hgt
            if kk < NZ:
                kind[i, j, kk] = TILE
kc = k_eave_r + 1 + int(round(half * RS["rise"] * 0.45))
code[i_fc + 1, jc, kc] = 15; code[i_fc + 1, jc, kc + 1] = 15   # the clock
# white cornice along the risalit eave
for j in ris_rows:
    code[i_fc + 1, j, k_eave_r] = 15
print("pediment voxels", pk)

# ------------------------------------------------------------------ dormers on the palace roofs
# small dormers on the lower roof slope, one on every window axis: dark window, white header, slate cap
nd = 0
din = ndi.distance_transform_edt(pal | ris2d)
cand = pal & ~ris2d & (din > 1.5) & (din <= 2.6)
for i, j in zip(*np.nonzero(cand)):
    # outward direction = towards the nearest outside cell
    best = None
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        for s_ in (1, 2, 3):
            ii, jj = i + dx * s_, j + dy * s_
            if 0 <= ii < NX and 0 <= jj < NY and not (pal[ii, jj] or ris2d[ii, jj]):
                if best is None or s_ < best[0]:
                    best = (s_, dx, dy)
                break
    if best is None:
        continue
    _, dx, dy = best
    along = j if dx != 0 else i
    if along % PITCH != 2:
        continue
    k = ktop[i, j]
    if k < 0 or k + 3 >= NZ or not roofv[i, j, k]:
        continue
    for dk, c in ((1, 0), (2, 15), (3, 72)):
        occ[i, j, k + dk] = True; code[i, j, k + dk] = c; kind[i, j, k + dk] = SOLID; mat[i, j, k + dk] = M_ROOF
    kind[i, j, k + 3] = TILE
    nd += 1
print("dormers", nd)

# ------------------------------------------------------------------ Dicker Turm: bell lantern, cap and finial
kl0, kl1 = kof(TW["lantern_base"]) + 1, kof(TW["lantern_top"])
ring = lantern2d & ~(rT <= TW["lantern_r"] - 1.1 * S)
ang = np.degrees(np.arctan2(J2 - cj_t, I2 - ci_t)) % 360
post = ring & ((np.floor(ang / 45.0).astype(int) % 2) == 0)
for k in range(kl0, kl1 + 1):
    top_band = k >= kl1 - 1; bot_band = k <= kl0
    sel = lantern2d
    occ[sel, k] = True
    code[sel, k] = 72; kind[sel, k] = HIDDEN; mat[sel, k] = M_SPIRE
    if not (top_band or bot_band):
        openings = ring & ~post
        code[openings, k] = 0; kind[openings, k] = SOLID
    code[ring, k] = np.where(top_band | bot_band, 15, code[ring, k])
    kind[ring, k] = SOLID
cap = [(TW["lantern_r"] - 0.4, kl1 + 1, kof(TW["cap_top"]) - 2), (0.9, kof(TW["cap_top"]) - 1, kof(TW["cap_top"]))]
for rr, ka, kb_ in cap:
    sel = rT <= rr
    for k in range(ka, kb_ + 1):
        occ[sel, k] = True; code[sel, k] = np.where(noise[sel, k] < 0.25, 0, 72); kind[sel, k] = SOLID; mat[sel, k] = M_SPIRE
        kind[sel & (rT > rr - 1.1 * S), k] = SOLID
    kind[sel, kb_] = TILE
kf = kof(TW["cap_top"]) + 1
kft = kof(TW["tip"])
n_shaft = max(1, kft - kf - 2)
occ[ci_t, cj_t, kf:kf + n_shaft] = True; code[ci_t, cj_t, kf:kf + n_shaft] = 297
kind[ci_t, cj_t, kf:kf + n_shaft] = TRUNK; mat[ci_t, cj_t, kf:kf + n_shaft] = M_SPIRE
k = kf + n_shaft
occ[ci_t, cj_t, k:k + 3] = True; code[ci_t, cj_t, k:k + 3] = 297; kind[ci_t, cj_t, k:k + 3] = CONE; mat[ci_t, cj_t, k:k + 3] = M_SPIRE
print(f"tower: centre cell ({ci_t},{cj_t}), shaft {int(tower2d.sum())} columns, eave {TW['eave']} m, lantern k {kl0}-{kl1},"
      f" finial to {Z0 + (k + 3) * H:.1f} m (laser max {np.nanmax(np.where(tower2d, zbmax, np.nan)):.1f} m)")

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
air2 = airmap(occ)
exposed2 = air2["xp"] | air2["xm"] | air2["yp"] | air2["ym"] | air2["zp"]
kind[occ & ~exposed2 & (kind == AIR)] = HIDDEN
kind[occ & ~exposed2 & (kind == SOLID) & (mat != M_GLASS)] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID
code[~occ] = -1; kind[~occ] = AIR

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
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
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
                    cfg=json.dumps(cfg), z_cut=ZCUT, bm=bm, house=house, tlab=tower2d.astype(np.int32))
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

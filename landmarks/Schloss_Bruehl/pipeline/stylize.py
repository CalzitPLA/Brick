"""Stage B (Schloss Augustusburg, Brühl): raw voxel grid -> artistic LEGO voxel model of the palace and its parterre.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, gravel, water, roofs, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, fountain jets)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone
mat: 1 terrain 2 roof 3 facade 4 flat top 5 vegetation 6 plinth 7 cut 8 letter 9 glass/door 10 ornament

Geometry: every building column is filled up to the roof height measured by the laser scan (90th percentile of the
single-return class-20 points), so the mansard roofs of the three wings come out of the measurement. The palace
(OSM way 25187730) and the two orangeries get the photo look: ochre plaster (Tan), white corner quoins, cornice,
string courses and window heads/sills, the white pilasters of the central risalit, dormers on every window axis,
the coat-of-arms crest above the garden front and chimneys where the scan shows them. The terrace in front of the
south front (raised parts measured by the scan) gets ochre retaining walls with a white balustrade. The parterre:
the two broderie beds are classified stud by stud from the photo mesh (box scrolls, lawn ribbons, white gravel) and
made symmetric (garden axis and bed axes, as laid out), plates-bandes from OSM, four round basins with fountain jets,
the clipped lime walls beside the parterre from the laser canopy heights (flat-topped), free trees from the scan.
Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from shapely.geometry import Polygon, MultiPoint, box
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

G, RGB, NS = v["G"], v["rgb"], v["n"]
LD = np.load(cfg["lod2_raster"])
LRT = LD["rtype"]
VEG, DSM, LOWVEG = v["veg"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
U2 = XA + (I2 + 0.5) * S; V2 = YA + (J2 + 0.5) * S                 # cell centres in the model frame (m)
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

def mirror_i(i_axis2):
    """index map i -> mirrored column about the line u where 2*u_cell = i_axis2 (in cell units, may be x.5)."""
    m = np.rint(i_axis2 - np.arange(NX)).astype(int)
    return np.clip(m, 0, NX - 1), (m >= 0) & (m < NX)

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
osm_p = [e for e in json.load(open(cfg["osm_paths"]))["elements"] if e.get("type") == "way"]
byid = {e["id"]: e for e in osm_p}
def poly_mask(ids):
    return raster(lambda d: [d.polygon(to_cell(byid[i]["geometry"]), fill=1) for i in ids if i in byid])
palace_osm = poly_mask([cfg["castle_osm_id"]])
orangery_osm = poly_mask(P["orangery_ids"])
basin_osm = poly_mask(P["basin_ids"])
pond_osm = poly_mask(P["pond_ids"])
water2d = basin_osm | pond_osm
# buildings mostly outside the frame are left out (ground instead); the others are cut at the edge.
# The South Orangery reaches far beyond the west edge but is part of the ensemble: always kept.
frame_box = box(XA, YA, XA + NX * S, YA + NY * S)
keep_ids, drop_ids = list(P["orangery_ids"]), []
for e in osm_p:
    t = e.get("tags", {})
    g = e.get("geometry") or []
    if "building" not in t or len(g) < 4 or e["id"] in P["orangery_ids"]:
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
         "living_street": 5.0, "cycleway": 2.0, "bridleway": 2.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("geometry") and e.get("tags", {}).get("tunnel") != "yes" \
                    and e.get("tags", {}).get("area") != "yes":
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
foot = lines({"footway", "path", "steps", "pedestrian", "cycleway", "bridleway", "track"})
road = lines({"service", "unclassified", "residential", "tertiary", "secondary", "primary", "living_street"})
area_of = lambda pred: raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                                         if pred(e.get("tags", {})) and len(e.get("geometry") or []) > 2
                                         and e["geometry"][0] == e["geometry"][-1]])
parking = area_of(lambda t: t.get("amenity") == "parking" and "building" not in t)
grass_osm = area_of(lambda t: t.get("landuse") in ("meadow", "grass"))
flowerbed = area_of(lambda t: t.get("landuse") == "flowerbed")
# the two broderie beds = convex hulls of the plates-bandes (OSM flowerbeds) on either side of the garden axis
GA = P["garden_axis_u"]
beds = np.zeros((NX, NY), bool)
for side in (-1, 1):
    pts = []
    for e in osm_p:
        if e.get("tags", {}).get("landuse") != "flowerbed" or not e.get("geometry"):
            continue
        u_, w_ = local_xy(e["geometry"])
        u_, w_ = np.asarray(u_), np.asarray(w_)
        if (side * (u_.mean() - GA) > 0) and (-160 < w_.mean() < -30) and abs(u_.mean() - GA) < 40:
            pts += list(zip(u_, w_))
    if len(pts) >= 3:
        hull = MultiPoint(pts).convex_hull
        cells = [((a - XA) / S, NY - (b - YA) / S) for a, b in hull.exterior.coords]
        beds |= raster(lambda d: d.polygon(cells, fill=1))
print("OSM: palace", int(palace_osm.sum()), "orangeries", int(orangery_osm.sum()), "basins", int(basin_osm.sum()),
      "ponds", int(pond_osm.sum()), "bed cells", int(beds.sum()), "flowerbeds", int(flowerbed.sum()))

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
zhard = col_pct(np.isin(cls, [2, 20, 26]) & ~multi, 0.5)              # median of the hard surfaces (terrace, stairs)
Vc = VEG.sum(2).astype(float)

# ------------------------------------------------------------------ buildings from the laser scan
zone = ndi.binary_dilation(obld_all, iterations=1)
bm = (nb >= 3) & (nb >= 0.5 * nv) & zone
bm |= obld_all & (nb >= 1)
bm = ndi.binary_closing(bm, structure=np.ones((3, 3))) & zone
lab, nl = ndi.label(bm)
sizes = ndi.sum(bm, lab, range(1, nl + 1))
bm = np.isin(lab, 1 + np.nonzero(sizes >= 6)[0])
zr = np.where(bm & (nb >= 1), zb90, np.nan)
for it in range(8):                                               # closed pinholes: mean of neighbours
    nanm = bm & np.isnan(zr)
    if not nanm.any():
        break
    zz = np.nan_to_num(zr); ww = (~np.isnan(zr)).astype(float)
    s = ndi.uniform_filter(zz * ww, 3); w = ndi.uniform_filter(ww, 3)
    zr[nanm & (w > 0)] = (s / np.maximum(w, 1e-9))[nanm & (w > 0)]
zr = np.where(bm, np.nan_to_num(zr, nan=np.nanmedian(zr)), np.nan)
# isolated one-column spikes are flattened; on the palace roofs they are chimneys (rebuilt below)
med = ndi.median_filter(np.nan_to_num(zr, nan=-1e3), size=3)
spike = bm & (np.nan_to_num(zbmax, nan=-1e3) - med > 1.2)
pal = bm & ndi.binary_dilation(palace_osm, iterations=1)
ora = bm & ndi.binary_dilation(orangery_osm, iterations=1) & ~pal
ctx = bm & ~pal & ~ora
chim_lab, nch = ndi.label(spike & pal & ~ndi.binary_dilation(~pal, iterations=2))
chimneys = []
for c_ in range(1, nch + 1):
    cc = np.argwhere(chim_lab == c_)
    zt = [zbmax[a, b] for a, b in cc]
    a, b = cc[int(np.argmax(zt))]
    chimneys.append((int(a), int(b), float(max(zt))))
zr = np.where(spike & (zr - med > 2.0), med, zr)
# garden front: the scan shows only bits of the portico in front of the south wing; they are dropped and the central
# risalit (three window axes, one stud proud of the front, up to the eave) is set as built
i_ax = int(np.floor((P["axis_u"] - XA) / S))
jfs = [int(np.nonzero(pal[i])[0].min()) for i in range(i_ax - 12, i_ax + 13) if pal[i].any()]
j_f = int(np.median(jfs))
junk = pal & (J2 < j_f) & (np.abs(I2 - i_ax) <= 22)
bm &= ~junk; pal &= ~junk
for i in range(i_ax - 4, i_ax + 5):
    bm[i, j_f - 1] = pal[i, j_f - 1] = True; zr[i, j_f - 1] = zr[i, j_f]
print("garden front row j", j_f, "dropped", int(junk.sum()), "risalit columns", i_ax - 4, "-", i_ax + 4)
big = pal | ora
# the outer ring of the palace stops at the eave (white cornice); the mansard rises behind it
ring_p = pal & (ndi.distance_transform_edt(pal) <= 1.0)
zr = np.where(ring_p, np.minimum(zr, P["eave"]), zr)
hb = np.where(bm, zr - G, 0.0)
ktop = np.where(bm, np.floor((zr - Z0) / H - 0.5).astype(int), -1)
dist_in = ndi.distance_transform_edt(bm)
house = bm & (ndi.maximum_filter(dist_in, size=3) >= 2.0) & (hb > 3.0)
wall2d = bm & ~house
zr_rng = ndi.maximum_filter(np.nan_to_num(zr, nan=-1e3), 3) - ndi.minimum_filter(np.nan_to_num(zr, nan=1e4), 3)
flat2d = bm & ~big & np.isin(LRT, [1000]) & (zr_rng < 1.0)
flat2d = ndi.binary_opening(flat2d, iterations=1)
print("building columns", int(bm.sum()), "palace", int(pal.sum()), "orangeries", int(ora.sum()), "context",
      int(ctx.sum()), "chimneys", len(chimneys))

# ------------------------------------------------------------------ terrace and stairs in front of the garden front
tb = P["terrace_box"]
inbox = (U2 >= tb[0]) & (U2 <= tb[1]) & (V2 >= tb[2]) & (V2 <= tb[3])
chm0 = np.nan_to_num(DSM - G)
zh = ndi.median_filter(np.nan_to_num(zhard, nan=-1e3), size=3)
terr = inbox & ~bm & (zh - G > 0.7) & (zh < P["z_floor"] + 0.8) & (chm0 < 5.0) & ~water2d
terr = ndi.binary_opening(ndi.binary_closing(terr, iterations=1), iterations=1) & inbox & ~bm
Gt = np.where(terr, np.maximum(G, np.minimum(zh, P["z_floor"])), G)
print("terrace cells", int(terr.sum()))

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((Gt - Z0) / H).astype(int), 0, NZ)
# the parterre is laid out level: one surface for the broderie beds and their surroundings, plates-bandes one plate up
bandes = beds & flowerbed & ~basin_osm
pz = ndi.binary_dilation(beds, iterations=3) & (V2 < -30) & ~water2d & ~bm
k_par = int(np.median(kG[pz & ~bandes]))
kG[pz] = k_par; kG[bandes] = k_par + 1
print("parterre level k", k_par, "z", Z0 + (k_par + 0.5) * H)
# basins and ponds: the water surface lies one plate below the surrounding ground
wl, nw = ndi.label(water2d)
for t in range(1, nw + 1):
    sel = wl == t
    ring = ndi.binary_dilation(sel, iterations=2) & ~sel & ~bm
    if ring.any():
        kr = int(np.median(kG[ring]))
        kG[sel] = np.minimum(kG[sel], kr - 1)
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
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
topcol_s = np.stack([ndi.median_filter(topcol[..., c], 3) for c in range(3)], -1)
h_t, s_t, v_t = hsv(topcol)
lab_t = srgb2lab(topcol_s)

# ------------------------------------------------------------------ clipped lime walls beside the parterre
chm = ndi.median_filter(DSM - G, size=3)
garden = V2 < P["garden_v_max"]
hc = P["hedge_chm"]
chm_raw = np.nan_to_num(DSM - G)
hedge2d = garden & (chm_raw > hc[0]) & (chm_raw < hc[1]) & (chm > hc[0]) & ~bm & ~terr & ~water2d & ~beds & (nv + nb >= 1)
hl, nh = ndi.label(hedge2d)
hsz = ndi.sum(hedge2d, hl, range(1, nh + 1))
hedge2d = np.isin(hl, 1 + np.nonzero(hsz >= 12)[0])
hl, nh = ndi.label(hedge2d)
hedge_top = np.zeros((NX, NY))
for t in range(1, nh + 1):
    sel = hl == t
    hedge_top[sel] = np.median(DSM[sel])
# a long hedge may step: follow the scan along it with a wide median, but keep the top flat across
hedge = hedge2d[..., None] & (K > surf_k[..., None]) & (K <= kof(hedge_top)[..., None])
print("hedge walls", nh, "columns", int(hedge2d.sum()))

# ------------------------------------------------------------------ trees
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=it_(2 * CM)), iterations=1)
near_pal = ndi.distance_transform_edt(~big) * S < P["tree_clear_m"]          # keep the facades free
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(bm, iterations=1) & ~obld_all & foot2d & ~near_pal
vegmask &= ~ndi.binary_dilation(hedge2d, iterations=1) & ~terr & ~beds & ~water2d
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

paved_any = road | foot | parking | terr
bushcol = (~(seg > 0)) & ~bm & ~paved_any & (LOWVEG >= 2) & (chm > 0.8) & (chm <= 2.5) & (edge_m >= 0.75)
bushcol &= ~ndi.binary_dilation(bm, iterations=1) & ~obld_all & ~beds & ~water2d & ~hedge2d & ~near_pal
bushcol = ndi.binary_opening(bushcol, iterations=1)
bh = np.clip(chm, 0.6, 2.2)
bush = bushcol[..., None] & (K > surf_k[..., None]) & (K <= (surf_k + np.round(bh / H)).astype(int)[..., None])
bush &= ~crown & ~trunk & ~solid
hedge &= ~solid & ~crown & ~trunk

# ------------------------------------------------------------------ colouring setup
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8)
mat = np.zeros((NX, NY, NZ), np.uint8)
occ = solid | crown | trunk | bush | hedge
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

# ------------------------------------------------------------------ the broderie parterre (photo mesh, symmetric)
# per stud: greenness and brightness of the photo; averaged over the four symmetric positions (garden axis, and each
# bed's own long axis) so that the scrolls come out as laid out; then lawn ribbons / box scrolls / white gravel
gr = topcol[..., 1] - 0.5 * (topcol[..., 0] + topcol[..., 2])
br = topcol.mean(-1)
ia = 2 * (GA - XA) / S - 1                                         # garden axis in cell units (i + i' = ia)
mg, okg = mirror_i(ia)
bed_core = beds & ~ndi.binary_dilation(basin_osm, iterations=1)
def sym(f):
    acc = np.where(bed_core, f, 0.0); n = bed_core.astype(float)
    # bed axis mirrors are applied on each side, then the garden-axis mirror of all of them
    mbL, _ = mirror_i(2 * (P["bed_axis_u"][0] - XA) / S - 1)
    mbR, _ = mirror_i(2 * (P["bed_axis_u"][1] - XA) / S - 1)
    mb = np.where(U2[:, 0] < GA, mbL, mbR)                       # own bed axis of each column
    for mp in (mg, mb, mg[mb], mb[mg]):
        src_ok = bed_core[mp, :]
        acc += np.where(bed_core & src_ok, f[mp, :], 0.0); n += (bed_core & src_ok)
    return acc / np.maximum(n, 1)
gr_s = sym(gr); br_s = sym(br)
inb = bed_core & ~flowerbed
q_gr = np.percentile(gr_s[inb], 82) if inb.any() else 1e9
q_br = np.percentile(br_s[inb], 30) if inb.any() else -1e9
lawn_b = inb & (gr_s >= q_gr)
box_b = inb & ~lawn_b & (br_s <= q_br)
# clean: drop single isolated studs of a class (keeps the scroll lines, removes speckle)
for msk in (lawn_b, box_b):
    nbh = ndi.convolve(msk.astype(int), np.ones((3, 3), int), mode="constant") - msk
    msk &= ~(nbh == 0)
gravel_b = inb & ~lawn_b & ~box_b
print("broderie: lawn", int(lawn_b.sum()), "box", int(box_b.sum()), "gravel", int(gravel_b.sum()),
      "plates-bandes", int(bandes.sum()), "thresholds", round(q_gr, 1), round(q_br, 1))

# ------------------------------------------------------------------ terrain
ter = solid & ~struct
gy_, gx_ = np.gradient(Gt); slope = np.hypot(gx_, gy_) / S
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.12) & (v_t > 0.12))
grass = (green | grass_osm) & ~road & ~terr & ~beds & ~water2d & ~foot
grass = ndi.binary_opening(grass, iterations=1) | (grass & grass_osm)
asph = (road | parking) & ~bm & ~terr
lawn = pick([10, 2, 326], [6, 3, 0.4], blot2f)
gravel_c = np.where(blot2 < 0.7, 15, 151)                                    # white / light grey gravel
pave_c = np.where(noise2d < 0.1, 151, 71)                                        # terrace slabs
gcol = np.where(grass, lawn, np.where(asph, np.where(noise2d < 0.04, 71, 72), gravel_c))
pave2d = (terr | (inbox & (Gt >= P["z_floor"] - 0.7))) & ~bm & ~water2d        # the terrace at palace level
gcol = np.where(pave2d, pave_c, gcol)
# broderie: white gravel ground, dark green box scrolls, green lawn ribbons; plates-bandes = box edging with flowers
gcol = np.where(gravel_b, np.where(noise2d < 0.06, 151, 15), gcol)
gcol = np.where(box_b, 288, gcol)
gcol = np.where(lawn_b, np.where(noise2d < 0.2, 10, 2), gcol)
band_c = np.where(((I2 + J2) % 4 == 0) & (noise2d < 0.6), 320, 288)              # box edging, red flowers
gcol = np.where(bandes, band_c, gcol)
water_c = np.where(blot2 < 0.3, 73, 1)
gcol = np.where(water2d, water_c, gcol)
gkind = np.where(grass & ~water2d & ~pave2d, SOLID, TILE).astype(np.uint8)
gcol = np.where(bm, 72, gcol)
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
for nm, (dx, dy) in DIRS4.items():                                 # terrace walls: ochre up to the balustrade
    face = gsurf & air[nm] & pave2d[..., None] & (shift(surf_k, dx, dy)[..., None] <= sk - 3)
    code[face] = 19; mat[face] = M_FAC
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
# cut faces at the plinth edge: soil band, then Rhine terrace sand and gravel layers
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.09 + J2 * 0.05) * 1.6 + np.sin(J2 * 0.031) * 2.0)[..., None]
band = np.floor(K + wave).astype(int) % 11
strata = np.select([band < 4, band < 6, band < 9], [28, 19, 28], 84)
strata = np.where(noise < 0.12, 19, strata)
strata = np.where((K >= sk - 3) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT
# terrain steps inside the model (terrace walls, stairs) are ochre masonry like the palace
border = ((I2 == 0) | (I2 == NX - 1) | (J2 == 0) | (J2 == NY - 1))[..., None]
wallm = cut & ~border
terr3 = ndi.binary_dilation(terr, iterations=1)[..., None]
code[wallm & terr3] = 19; mat[wallm & terr3] = M_FAC
bank = wallm & ~terr3                                              # pond banks: the colour of the ground above
code[bank] = np.broadcast_to(np.where(water2d, 72, gcol)[..., None], code.shape)[bank]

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
# steep lower mansard slopes above the eave are slate, not plaster
mans = facade & pal[..., None] & (ZC > P["eave"] + 0.3)
roofv |= mans; facade &= ~mans

BIG3, CTX3 = big[..., None], ctx[..., None]
PAL3, ORA3 = pal[..., None], ora[..., None]
# corner quoins: building columns with outside cells on two sides
outs = sum((~shift(bm, dx, dy)).astype(int) for dx, dy in DIRS4.values())
corner2d = big & (outs >= 2)
# central risalit of the garden front: south-facing facade columns near the palace axis
ris2d = pal & (np.abs(U2 - P["axis_u"]) <= P["risalit_half_m"]) & ~shift(pal, 0, -1) & (V2 < 5)
fac = np.full(code.shape, 151, np.int16)                         # context: quiet, uniform very light grey
fac = np.where(BIG3, 19, fac)                                     # palace + orangeries: ochre plaster (Tan)
fac = np.where(BIG3 & corner2d[..., None], 15, fac)
fac = np.where(BIG3 & (ris2d & np.isin(np.abs(I2 - i_ax), [1, 4]))[..., None], 15, fac)   # risalit pilasters
socle = (K <= sk + 1) & BIG3
fac = np.where(socle, 28, fac)
code[facade] = fac[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
upper = np.pad(roofv[:, :, 1:] | walltop[:, :, 1:], ((0, 0), (0, 0), (0, 1)))
cornice = facade & upper & BIG3
code[cornice] = 15
string = facade & PAL3 & np.isin(K, kof(P["string_z"])) & ~cornice
code[string] = 15
roofc = np.where((ndi.uniform_filter(noise, size=(3, 1, 1)) < 0.12) & ~exp_top, 0, 72).astype(np.int16)
blab, nbl = ndi.label(ctx)
ctx_roof2 = np.full((NX, NY), 72, np.int16)
for b, sl in enumerate(ndi.find_objects(blab), 1):
    sel = blab[sl] == b
    Lm, am = np.median(lab_t[sl][sel][:, 0]), np.median(lab_t[sl][sel][:, 1])
    fl = flat2d[sl][sel].mean()
    c = 151 if fl > 0.5 else (320 if am > 10 else (71 if Lm > 60 else 72))
    ctx_roof2[sl][sel] = c
roofc = np.where(CTX3, ctx_roof2[..., None], roofc)
roofc = np.where(flat2d[..., None], np.where(noise < 0.03, 71, 151), roofc)
code[roofv] = roofc[roofv]; kind[roofv] = SOLID; mat[roofv] = M_ROOF
kind[roofv & exp_top] = TILE
wtc = np.where(blot3f < 0.7, 71, 72)
code[walltop] = wtc[walltop]; kind[walltop] = TILE; mat[walltop] = M_FLAT
print("roof voxels", int(roofv.sum()), "facade", int(facade.sum()), "wall tops", int(walltop.sum()))

# ------------------------------------------------------------------ windows
# palace: three storeys of tall windows on a 3-stud (3.75 m) axis, white heads and sills, the axis of the garden
# front centred on the palace axis; orangeries: one row of tall windows; context: small dark windows
nwin = 0
PITCH = P["pitch"]
ext = lambda zl, zh: (ZC >= zl) & (ZC < zh)
rows_p = np.zeros((1, 1, NZ), bool)
for zl, zh in P["storeys"]:
    rows_p |= ext(zl, zh)
rows_o = np.zeros((1, 1, NZ), bool)
for zl, zh in P["orangery_win"]:
    rows_o |= ext(zl, zh)
rows3 = np.where(PAL3, rows_p, np.where(ORA3, rows_o, False))
for nm, (dx, dy) in DIRS4.items():
    gout = shift(ground_z, dx, dy).astype(float)
    hg = ZC - gout[..., None]
    a_ = facade & air[nm] & ~cornice & ~string
    along = (J2 if dx != 0 else I2 - i_ax)[..., None]
    if dx != 0:
        n1 = np.pad(a_[:, 1:], ((0, 0), (0, 1), (0, 0))); n2 = np.pad(a_[:, :-1], ((0, 0), (1, 0), (0, 0)))
    else:
        n1 = np.pad(a_[1:], ((0, 1), (0, 0), (0, 0))); n2 = np.pad(a_[:-1], ((1, 0), (0, 0), (0, 0)))
    flat = a_ & n1 & n2 & ~corner2d[..., None]
    glass = flat & BIG3 & (along % PITCH == 0) & rows3 & (hg > 0.4)
    up = np.roll(glass, 1, 2) & ~glass; dn = np.roll(glass, -1, 2) & ~glass
    head = a_ & BIG3 & (up | dn)
    code[head] = 15
    hpl = np.floor(np.nan_to_num(hg, nan=-99) / H).astype(int)
    hist = flat & CTX3 & ((along % 3) == 1) & ((hpl % 6) >= 2) & ((hpl % 6) < 5) & (hg > 1.0)
    win = glass | hist
    code[win] = np.where(CTX3, 72, np.where(noise < 0.1, 72, 0))[win]; mat[win] = M_GLASS
    nwin += int(win.sum())
print("window voxels", nwin)

# ------------------------------------------------------------------ dormers in the mansard slopes
# one dormer window on every window axis: dark glass in the steep slate face, white frame head and sill
nd = 0
ZE = P["eave"]
for nm, (dx, dy) in DIRS4.items():
    a_ = mans & air[nm]
    along = (J2 if dx != 0 else I2 - i_ax)[..., None]
    if dx != 0:
        n1 = np.pad(a_[:, 1:], ((0, 0), (0, 1), (0, 0))); n2 = np.pad(a_[:, :-1], ((0, 0), (1, 0), (0, 0)))
    else:
        n1 = np.pad(a_[1:], ((0, 1), (0, 0), (0, 0))); n2 = np.pad(a_[:-1], ((1, 0), (0, 0), (0, 0)))
    dg = a_ & n1 & n2 & (along % PITCH == 0) & (ZC > ZE + 0.9) & (ZC < ZE + 3.0)
    up = np.roll(dg, 1, 2) & ~dg; dn = np.roll(dg, -1, 2) & ~dg
    code[a_ & (up | dn)] = 15
    code[dg] = 0; mat[dg] = M_GLASS
    nd += int(dg.sum())
print("dormer window voxels", nd)

# ------------------------------------------------------------------ chimneys (laser spikes on the palace roofs)
for (i, j, zt) in chimneys:
    k0 = ktop[i, j] + 1; k1 = max(k0 + 1, kof(zt))
    for k in range(k0, min(k1 + 1, NZ)):
        occ[i, j, k] = True; code[i, j, k] = 72 if k == k1 else 19; kind[i, j, k] = SOLID; mat[i, j, k] = M_ROOF
print("chimneys", [(i, j, round(z, 1)) for i, j, z in chimneys])

# ------------------------------------------------------------------ coat-of-arms crest above the garden front
rcols = np.argwhere(ris2d)
if len(rcols):
    jf = int(np.median(rcols[:, 1]))
    kc0 = int(np.median([ktop[a, b] for a, b in rcols])) + 1
    prof = {0: 6, 1: 5, -1: 5, 2: 3, -2: 3}
    for di, hh in prof.items():
        i = i_ax + di
        for jj in (jf, jf + 1):
            for k in range(kc0, min(kc0 + hh, NZ)):
                if occ[i, jj, k] and code[i, jj, k] >= 0 and k < ktop[i, jj] + 1:
                    continue
                occ[i, jj, k] = True; kind[i, jj, k] = SOLID; mat[i, jj, k] = M_SPIRE
                code[i, jj, k] = 151 if (di == 0 and k in (kc0 + 2, kc0 + 3) and jj == jf) else 15
    print("crest at i", i_ax, "j", jf, "k", kc0)

# ------------------------------------------------------------------ balustrades on the terrace edges
drop = np.zeros((NX, NY), bool)
for dx, dy in DIRS4.values():
    nk = shift(surf_k, dx, dy)
    inside = shift(np.ones((NX, NY), bool), dx, dy)
    drop |= inside & (surf_k - nk >= 3)
bal2d = pave2d & drop & ~bm
nbal = 0
for i, j in zip(*np.nonzero(bal2d)):
    k = surf_k[i, j] + 1
    for dk in (0, 1):
        if k + dk < NZ and not occ[i, j, k + dk]:
            occ[i, j, k + dk] = True; code[i, j, k + dk] = 15; kind[i, j, k + dk] = SOLID; mat[i, j, k + dk] = M_FAC
            nbal += 1
    kind[i, j, k + 1] = TILE
print("balustrade voxels", nbal)

# ------------------------------------------------------------------ fountain jets in the four basins
bl, nbsn = ndi.label(basin_osm)
for t in range(1, nbsn + 1):
    ci, cj = np.round(np.argwhere(bl == t).mean(0)).astype(int)
    k = surf_k[ci, cj] + 1
    kind[ci, cj, k - 1] = SOLID                                    # a plate with a stud under the jet
    for dk in range(4):
        occ[ci, cj, k + dk] = True; code[ci, cj, k + dk] = 15; kind[ci, cj, k + dk] = TRUNK; mat[ci, cj, k + dk] = M_SPIRE
print("fountains", nbsn)

# ------------------------------------------------------------------ vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush | hedge] = M_VEG
cvis = crown & exposed
for t, fam in tree_fam.items():
    l1, l2, l3 = FOLIAGE[fam]
    sel = cvis & (tree_id == t)
    c_top = np.where(blot3 < 0.6, l1, l2); c_side = np.where(blot3 < 0.55, l2, l3)
    code[sel] = np.where(exp_top, c_top, c_side)[sel]
kind[crown] = LEAF
bc = pick([288, 2, 330, 10], [4, 4, 2, 1], blot3)
code[bush] = bc[bush]; kind[bush] = LEAF
# clipped lime walls: flat tops, straight dark green sides
hcol = np.where(exp_top, np.where(blot3f < 0.8, 2, 288), np.where(blot3f < 0.85, 288, 2))
code[hedge] = hcol[hedge]; kind[hedge] = SOLID
kind[hedge & exp_top] = SOLID

# anything standing on a smooth tile needs a stud below it
above = np.pad(occ[:, :, 1:], ((0, 0), (0, 0), (0, 1)))
kind[occ & above & (kind == TILE)] = SOLID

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
    "B": ["1111.", "1...1", "1...1", "1111.", "1...1", "1...1", "1111."],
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
if total > NX2 - 4:
    raise SystemExit(f"nameplate text too wide: {total} > {NX2 - 4}")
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
                    cfg=json.dumps(cfg), z_cut=ZCUT, bm=bm, house=house, tlab=np.zeros((NX, NY), np.int32))
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

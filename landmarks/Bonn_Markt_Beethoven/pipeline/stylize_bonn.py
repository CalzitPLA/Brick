"""Stage B (Bonn): raw voxel grid -> LEGO voxel model of one part of the two-part Bonn diorama.

Part A: the triangular Markt with the Altes Rathaus (1737/38), its double staircase, the gilded coat of arms and the
flagpole, the Marktbrunnen (obelisk) and the house fronts around the square.
Part B: the Bonngasse with the Beethoven-Haus (Bonngasse 20) and its neighbours.

Geometry: building footprints from OSM (one id per house) and LoD2; roof heights from the LoD2 roof planes (mean of
4x4 samples per stud), checked against the laser scan (LiDAR replaces LoD2 where it is clearly higher or lower over a
connected patch). Every house gets ONE plaster colour (median photo-mesh colour of its facade, snapped to a small
plaster palette) and regular window rows: shop windows on the ground floor, upper windows on a 3-stud (2.4 m) axis
centred on each facade run, white sills and lintels. The Rathaus and the Beethoven-Haus get their facades after
photos (window axes, pilasters, gold, shutters). Output: work/model_<P>.npz (no plinth; compose.py joins the parts).
Usage: stylize_bonn.py pipeline/config_A.json work/vox_A.npz work/model_A.npz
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
PART = cfg["part"]; FE = cfg.get("features", {})
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg["z_cut"]
CM = 1.0 / S
odd = lambda x: max(3, int(2 * round((x - 1) / 2) + 1))
it_ = lambda x: max(1, int(round(x)))
rng = np.random.default_rng(11)
FR = Frame(cfg)

G, RGB, NS = v["G"], v["rgb"], v["n"]
VEG, DSM, LOWVEG = v["veg"], v["dsm"], v["lowveg"]
LD = np.load(cfg["lod2_raster"])
ROOFM, COV, LRT = LD["roofm"], LD["cov"], LD["rtype"]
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

def shift(a, dx, dy, fill=0):
    """b[i, j] = a[i + dx, j + dy] (fill outside)."""
    b = np.full_like(a, fill)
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
osm = json.load(open(cfg["osm_paths"]))["elements"]
osm_p = [e for e in osm if e.get("type") == "way"]
byid = {e["id"]: e for e in osm_p}
blds = []
for e in osm_p:
    t = e.get("tags", {}); g = e.get("geometry") or []
    if "building" in t and len(g) >= 4:
        blds.append(dict(id=e["id"], tags=t, geom=g))
for e in osm:
    if e.get("type") == "relation" and "building" in e.get("tags", {}):
        for m_ in e.get("members", []):
            if m_.get("role") == "outer" and len(m_.get("geometry") or []) >= 4:
                blds.append(dict(id=e["id"], tags=e["tags"], geom=m_["geometry"]))
frame_box = box(XA, YA, XA + NX * S, YA + NY * S)
FOUNT = FE.get("fountain_id")
keep, drop = [], []
for b in blds:
    if b["id"] == FOUNT:
        continue
    try:
        pg = Polygon(list(zip(*local_xy(b["geom"])))).buffer(0)
    except Exception:
        continue
    if pg.area <= 0 or not pg.intersects(frame_box):
        continue
    b["area"] = pg.area
    (keep if pg.intersection(frame_box).area / pg.area >= 0.5 else drop).append(b)
im = Image.new("I", (NX, NY), 0); dr = ImageDraw.Draw(im)
for n, b in sorted(enumerate(keep), key=lambda t: -t[1]["area"]):
    dr.polygon(to_cell(b["geom"]), fill=n + 1)
bid0 = np.asarray(im, dtype=np.int64)[::-1].T - 1
osm_drop = raster(lambda d: [d.polygon(to_cell(b["geom"]), fill=1) for b in drop]) & (bid0 < 0)
fountain2d = raster(lambda d: [d.polygon(to_cell(byid[FOUNT]["geometry"]), fill=1)]) if FOUNT in byid else np.zeros((NX, NY), bool)
WIDTH = {"footway": 2.0, "path": 1.6, "steps": 2.0, "service": 3.6, "residential": 6.0, "tertiary": 7.0,
         "secondary": 8.0, "primary": 9.0, "pedestrian": 4.0, "living_street": 5.0, "cycleway": 2.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("geometry") and e.get("tags", {}).get("tunnel") != "yes" \
                    and e.get("tags", {}).get("area") != "yes":
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
foot = lines({"footway", "path", "steps", "pedestrian", "cycleway"})
road = lines({"service", "residential", "tertiary", "secondary", "primary", "living_street"})
area_of = lambda pred: raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                                         if pred(e.get("tags", {})) and len(e.get("geometry") or []) > 2
                                         and e["geometry"][0] == e["geometry"][-1]])
ped_area = area_of(lambda t: (t.get("highway") == "pedestrian" and t.get("area") == "yes") or t.get("place") == "square"
                   or "area:highway" in t)
grass_osm = area_of(lambda t: t.get("landuse") in ("meadow", "grass") or t.get("leisure") in ("park", "garden"))

# ------------------------------------------------------------------ LiDAR per column
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
hagL = L[:, 2] - G[li, lj]; multi = L[:, 5] > 1; cls = L[:, 3]
isb = (cls == 20) & ~multi & (hagL > 1.0)
isv = ((cls == 1) | ((cls == 20) & multi)) & (hagL > 1.0)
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
zb90 = col_pct(isb, 0.9); zb50 = col_pct(isb, 0.5); zbmax = col_pct(isb, 1.0)
Vc = VEG.sum(2).astype(float)

# ------------------------------------------------------------------ buildings: footprints, ids, roof heights
osm_b = bid0 >= 0
bm = (osm_b | ((COV >= 0.5) & ~osm_drop)) & ~fountain2d
bm = ndi.binary_opening(bm, iterations=1) | (osm_b & ~fountain2d)
lab, nl = ndi.label(bm)
sizes = ndi.sum(bm, lab, range(1, nl + 1))
bm = np.isin(lab, 1 + np.nonzero(sizes >= 6)[0])
_, (ni, nj) = ndi.distance_transform_edt(bid0 < 0, return_indices=True)
bid = np.where(bm, bid0[ni, nj], -1)
NB_ = len(keep)
def bidx(osm_id):
    return [n for n, b in enumerate(keep) if b["id"] == osm_id]
# roof planes: every LoD2 roof face is refitted to the laser points that fall on it (robust least squares);
# faces with too few points keep the LoD2 plane, shifted by the median laser offset
SUB = 4
FIDS = LD["fidsub"]; FC, FN, FZ = LD["fcen"], LD["fnrm"], LD["fzr"]
nfc = len(FC)
P0 = FC[:, 2].copy(); P1 = -FN[:, 0] / FN[:, 2]; P2 = -FN[:, 1] / FN[:, 2]
LO, HI = FZ[:, 0].copy(), FZ[:, 1].copy()
sa = np.clip(np.floor((L[:, 0] - XA) / S * SUB).astype(int), 0, NX * SUB - 1)
sb = np.clip(np.floor((L[:, 1] - YA) / S * SUB).astype(int), 0, NY * SUB - 1)
pf = np.where(isb, FIDS[sa, sb], -1)
o_ = np.argsort(pf, kind="stable"); pfs = pf[o_]
st_ = np.searchsorted(pfs, np.arange(nfc)); en_ = np.searchsorted(pfs, np.arange(nfc), "right")
nplane = noff = 0; dz_rep = []
for f in range(nfc):
    idx = o_[st_[f]:en_[f]]
    if len(idx) < 6:
        continue
    u_, w_, z_ = L[idx, 0] - FC[f, 0], L[idx, 1] - FC[f, 1], L[idx, 2]
    zl0 = P0[f] + P1[f] * u_ + P2[f] * w_
    good = np.ones(len(idx), bool)
    if len(idx) >= 14 and np.ptp(u_) > 1.6 and np.ptp(w_) > 1.6:
        coef = None
        for thr in (3.0, 1.2, 0.6, 0.35):
            A = np.c_[np.ones(good.sum()), u_[good], w_[good]]
            coef = np.linalg.lstsq(A, z_[good], rcond=None)[0]
            res = z_ - (coef[0] + coef[1] * u_ + coef[2] * w_)
            g2 = np.abs(res) < thr
            if g2.sum() < 10:
                break
            good = g2
        if coef is not None and np.hypot(coef[1], coef[2]) < 0.1:      # flat roof: keep it level
            coef = np.array([np.median(z_[good]), 0.0, 0.0])
        if coef is not None and abs(coef[1]) < 4 and abs(coef[2]) < 4:
            dz_rep.append(np.median(coef[0] + coef[1] * u_ + coef[2] * w_ - zl0))
            P0[f], P1[f], P2[f] = coef
            LO[f], HI[f] = z_[good].min() - 0.3, z_[good].max() + 0.3
            nplane += 1
            continue
    off = float(np.median(z_ - zl0))
    P0[f] += off; LO[f] += off; HI[f] += off; noff += 1
ua = XA + (np.arange(NX * SUB) + 0.5) * S / SUB; vb = YA + (np.arange(NY * SUB) + 0.5) * S / SUB
UU, VV = np.meshgrid(ua, vb, indexing="ij")
fs = np.maximum(FIDS, 0)
zsub = np.clip(P0[fs] + P1[fs] * (UU - FC[fs, 0]) + P2[fs] * (VV - FC[fs, 1]), LO[fs], HI[fs])
zsub = np.where(FIDS >= 0, zsub, np.nan).reshape(NX, SUB, NY, SUB)
fin = np.isfinite(zsub)
ROOFF = np.where(fin.any(axis=(1, 3)), np.where(fin, zsub, 0).sum(axis=(1, 3)) / np.maximum(fin.sum(axis=(1, 3)), 1), np.nan)
dz_rep = np.array(dz_rep)
print("roof faces", nfc, "refitted planes", nplane, "shifted", noff, "plane change |dz| median %.2f, >1 m: %d" %
      (np.median(np.abs(dz_rep)) if len(dz_rep) else 0, int((np.abs(dz_rep) > 1).sum())))
zl = np.where(COV >= 0.25, ROOFF, np.nan)
zr = np.where(bm, np.where(np.isfinite(zl), zl, zb90), np.nan)
for it in range(10):                                              # holes: mean of the neighbours
    nanm = bm & np.isnan(zr)
    if not nanm.any():
        break
    zz = np.nan_to_num(zr); ww = (~np.isnan(zr)).astype(float)
    s_ = ndi.uniform_filter(zz * ww, 3); w_ = ndi.uniform_filter(ww, 3)
    zr[nanm & (w_ > 0)] = (s_ / np.maximum(w_, 1e-9))[nanm & (w_ > 0)]
zr = np.where(bm, np.nan_to_num(zr, nan=np.nanmedian(zr)), np.nan)
# LoD2 vs laser: patches where the laser is clearly higher (structures missing in LoD2) or clearly lower
zbm = ndi.median_filter(np.nan_to_num(zb90, nan=-1e3), size=3)
hi = bm & (nb >= 4) & (zbm > zr + 1.5) & (zbm > -100)
lo = bm & (nb >= 4) & (zbm < zr - 2.5) & (zbm > -100)
def patches(mk, nmin):
    lb, n_ = ndi.label(mk); sz = ndi.sum(mk, lb, range(1, n_ + 1))
    return np.isin(lb, 1 + np.nonzero(sz >= nmin)[0])
rat_osm = np.isin(bid, bidx(FE["rathaus_id"])) if FE.get("rathaus_id") else np.zeros((NX, NY), bool)
hi = patches(hi & ~rat_osm, 15); lo = patches(lo & ~rat_osm, 15)
zr = np.where(hi | lo, ndi.median_filter(np.where(bm, zbm, np.nan_to_num(zr)), size=3), zr)
med3 = ndi.median_filter(np.nan_to_num(zr, nan=-1e3), size=3)
spike = bm & (np.abs(zr - med3) > 1.2) & (med3 > -100)
zr = np.where(spike, med3, zr)
print("chimney/notch columns flattened", int(spike.sum()))
print("LoD2 vs LiDAR: raised", int(hi.sum()), "lowered", int(lo.sum()), "columns")
# per-building report (LoD2 max vs laser p99)
rep = []
for n, b in enumerate(keep):
    mk = bm & (bid == n)
    if mk.sum() < 8:
        continue
    lz = np.nanmax(np.where(mk, zr, np.nan)) if np.isfinite(np.where(mk, zr, np.nan)).any() else np.nan
    pz = np.nanpercentile(np.where(mk & (nb > 0), zb90, np.nan), 99) if (mk & (nb > 0)).any() else np.nan
    if np.isfinite(lz) and np.isfinite(pz) and abs(pz - lz) > 1.0:
        rep.append((b["id"], b["tags"].get("name") or b["tags"].get("addr:housenumber"), round(lz, 1), round(pz, 1)))
print("buildings with |LiDAR p99 - model roof max| > 1 m:", rep)
zr_n = np.where(bm, zr, np.nan)
zr_m = ndi.generic_filter(zr_n, np.nanmedian, size=3, mode="constant", cval=np.nan)
zr = np.where(bm & np.isfinite(zr_m) & ~rat_osm, zr_m, zr)
zr = np.where(bm, np.maximum(zr, G + 2.5), np.nan)
ktop = np.where(bm, np.floor((zr - Z0) / H - 0.5).astype(int), -1)
hb = np.where(bm, zr - G, 0.0)
dist_in = ndi.distance_transform_edt(bm)
house = bm & (ndi.maximum_filter(dist_in, size=3) >= 2.0) & (hb > 3.0)
wall2d = bm & ~house
zr_rng = ndi.maximum_filter(np.nan_to_num(zr, nan=-1e3), 3) - ndi.minimum_filter(np.nan_to_num(zr, nan=1e4), 3)
flat2d = bm & (np.isin(LRT, [1000]) | (zr_rng < 0.5))
flat2d = ndi.binary_opening(flat2d, iterations=1)

RAT = set(bidx(FE.get("rathaus_id"))) if FE.get("rathaus_id") else set()
BH = set(bidx(FE.get("bh_id"))) if FE.get("bh_id") else set()
rat2d = bm & np.isin(bid, list(RAT)) if RAT else np.zeros((NX, NY), bool)
bh2d = bm & np.isin(bid, list(BH)) if BH else np.zeros((NX, NY), bool)
print("building columns", int(bm.sum()), "houses", NB_, "flat", int(flat2d.sum()), "Rathaus", int(rat2d.sum()),
      "Beethoven-Haus", int(bh2d.sum()))

# ------------------------------------------------------------------ occupancy
G = np.where(bm, G, ndi.gaussian_filter(G, 2.5))                 # calm terraces on the open square
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
struct = bm[..., None] & (K <= ktop[..., None])
solid = struct | terrain
foot2d = np.ones((NX, NY), bool)
kB = kof(ZCUT)
solid[:, :, :kB] = False; struct &= solid; terrain &= solid
need = foot2d & (top_of(solid) < kB)
solid[need, kB] = True; terrain[need, kB] = True
# the floor under each building is flat: ground plate of the building = lowest ground around it
surf_k = top_of(terrain)
ground_z = Z0 + (surf_k + 1) * H
edge_m = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1] / CM

# ------------------------------------------------------------------ extra structures (Rathaus stairs, fountain, ...)
XC = np.full((NX, NY, NZ), -1, np.int16); XK = np.zeros((NX, NY, NZ), np.uint8); XM = np.zeros((NX, NY, NZ), np.uint8)
def put(i, j, k, c, kd=SOLID, mt=M_FAC):
    if 0 <= i < NX and 0 <= j < NY and 0 <= k < NZ:
        XC[i, j, k] = c; XK[i, j, k] = kd; XM[i, j, k] = mt

DIRS4 = {"xp": (1, 0), "xm": (-1, 0), "yp": (0, 1), "ym": (0, -1)}
def facade_runs(dname, mask2d=None):
    """Runs of building cells of one house whose outward neighbour (direction dname) is another house or open
    ground. Returns list of (house index, [(i, j), ...] ordered along the facade)."""
    dx, dy = DIRS4[dname]
    nbid = shift(bid, dx, dy, fill=-2)
    cand = bm & (nbid != bid)
    opn = ~shift(bm, dx, dy, fill=False)
    key = np.where(opn, bid, -10 - bid)
    if mask2d is not None:
        cand &= mask2d
    res = []
    if dx != 0:
        for i in range(NX):
            j = 0
            while j < NY:
                if cand[i, j]:
                    j0, h, kk_ = j, bid[i, j], key[i, j]
                    while j < NY and cand[i, j] and key[i, j] == kk_:
                        j += 1
                    res.append((h, [(i, jj) for jj in range(j0, j)]))
                else:
                    j += 1
    else:
        for j in range(NY):
            i = 0
            while i < NX:
                if cand[i, j]:
                    i0, h, kk_ = i, bid[i, j], key[i, j]
                    while i < NX and cand[i, j] and key[i, j] == kk_:
                        i += 1
                    res.append((h, [(ii, j) for ii in range(i0, i)]))
                else:
                    i += 1
    return res

def street_k(cells, dname):
    dx, dy = DIRS4[dname]
    ks = [surf_k[np.clip(i + dx, 0, NX - 1), np.clip(j + dy, 0, NY - 1)] for i, j in cells]
    return int(np.median(ks))

# Rathaus: front facade (towards the Markt = -u), double staircase, coat of arms, flagpole
rat_front = None
if RAT:
    runs = [r for r in facade_runs("xm", rat2d) if r[0] in RAT]
    rat_front = max(runs, key=lambda r: len(r[1]))
    cells = rat_front[1]
    i_f = int(np.median([c[0] for c in cells]))
    js = [c[1] for c in cells if c[0] == i_f]
    j0f, j1f = min(js), max(js)
    nf = j1f - j0f + 1
    ks_r = street_k(cells, "xm")
    jc = j0f + (nf - 2) // 2                                     # left cell of the central window pair
    print("Rathaus front: column", i_f, "rows", j0f, j1f, "street plate", ks_r, "centre pair", jc, jc + 1)
    LAND = 13                                                    # piano nobile floor = landing (plates above the street)
    # landing in front of the central bay: 3 deep, 6 wide; arched door below
    for dj in range(-2, 4):
        for di in (1, 2, 3):
            for p in range(1, LAND + 1):
                c = 151 if p == LAND else 71
                put(i_f - di, jc + dj, ks_r + p, c, TILE if p == LAND else SOLID)
    for dj in (0, 1):
        for p in range(1, 8):
            put(i_f - 3, jc + dj, ks_r + p, 0, SOLID, M_GLASS)
        put(i_f - 3, jc + dj, ks_r + 8, 15)
    # flights: along the facade to both sides, 2 deep, rising to the landing
    FL = 6
    for side in (-1, 1):
        for d in range(1, FL + 1):
            j = (jc - 2 - d) if side < 0 else (jc + 3 + d)
            hgt = max(1, int(round(LAND * (1 - d / (FL + 1)))))
            for di in (1, 2):
                for p in range(1, hgt + 1):
                    put(i_f - di, j, ks_r + p, 151 if p == hgt else 71, TILE if p == hgt else SOLID)
            # gilded railing on the outer edge of the flight
            put(i_f - 2, j, ks_r + hgt + 1, 0); put(i_f - 2, j, ks_r + hgt + 2, 297, TILE)
    for dj in range(-2, 4):
        put(i_f - 3, jc + dj, ks_r + LAND + 1, 0); put(i_f - 3, jc + dj, ks_r + LAND + 2, 297, TILE)
    for di in (1, 2):
        for dj in (-2, 3):
            pass
    # flagpole on the ridge (laser maximum), 1x1 round, gold knob
    fu, fv = FE["flag_uv"]
    fi, fj = int(np.clip((fu - XA) / S, 0, NX - 1)), int(np.clip((fv - YA) / S, 0, NY - 1))
    kf0 = ktop[fi, fj] + 1; kf1 = kof(FE["flag_top"]) - 1
    for k in range(kf0, kf1):
        put(fi, fj, k, 15, TRUNK, M_SPIRE)
    put(fi, fj, kf1, 297, CONE, M_SPIRE)
    print("flagpole", fi, fj, "plates", kf0, kf1, "top", round(Z0 + (kf1 + 1) * H, 1))

# Marktbrunnen: octagonal stone basin, pedestal, obelisk with gilded tip
if FOUNT in byid and fountain2d.any():
    ou, ov = FE["obelisk_uv"]
    oi, oj = (ou - XA) / S - 0.5, (ov - YA) / S - 0.5
    ci, cj = int(round(oi)), int(round(oj))
    rr = np.hypot(I2 - oi, J2 - oj) * S
    rmax = np.sqrt(fountain2d.sum() / np.pi) * S
    ksf = int(np.median(surf_k[fountain2d]))
    ring = fountain2d & (rr > rmax - 1.0)
    basin = fountain2d & ~ring
    for i, j in zip(*np.nonzero(ring)):
        for p in (1, 2, 3):
            put(i, j, ksf + p, 71 if p < 3 else 151, TILE if p == 3 else SOLID)
    for i, j in zip(*np.nonzero(basin)):
        put(i, j, ksf + 1, 379, TILE)                              # water (sand blue)
    ktip = kof(FE["obelisk_top"])
    # pedestal 3x3 (to ~3.8 m), shaft 2x2 tapering to 1x1, gilded tip
    ped = [(ci + a, cj + b) for a in (-1, 0, 1) for b in (-1, 0, 1)]
    for (i, j) in ped:
        for p in range(1, 13):
            put(i, j, ksf + p, 71 if p in (1, 2, 11, 12) else 151, TILE if p == 12 else SOLID)
    sh2 = [(ci, cj), (ci + 1, cj), (ci, cj + 1), (ci + 1, cj + 1)] if oi >= ci else [(ci, cj), (ci - 1, cj), (ci, cj + 1), (ci - 1, cj + 1)]
    kmid = ksf + 13 + int(0.3 * (ktip - ksf - 13))
    for k in range(ksf + 13, kmid):
        for (i, j) in sh2:
            put(i, j, k, 151)
    for k in range(kmid, ktip - 1):
        put(ci, cj, k, 151)
    put(ci, cj, ktip - 1, 297, CONE, M_SPIRE)
    print("Marktbrunnen: centre", ci, cj, "radius", round(rmax, 1), "m, street plate", ksf, "tip plate", ktip)

# Beethoven-Haus front (towards the Bonngasse = -u)
bh_front = None
if BH:
    runs = [r for r in facade_runs("xm", bh2d) if r[0] in BH]
    bh_front = max(runs, key=lambda r: len(r[1]))
    print("Beethoven-Haus front run", len(bh_front[1]), "cells, column", bh_front[1][0][0], "rows",
          bh_front[1][0][1], bh_front[1][-1][1])

xocc = XC >= 0
# ------------------------------------------------------------------ trees (laser canopy), cleared near the main facades
chm = ndi.median_filter(DSM - G, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=it_(2 * CM)), iterations=1)
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(bm, iterations=1) & foot2d & ~xocc.any(2)
clear = np.zeros((NX, NY), bool)
for mk in (rat2d, bh2d):
    if mk.any():
        clear |= ndi.distance_transform_edt(~mk) * S < 7.0
if fountain2d.any():
    clear |= ndi.distance_transform_edt(~fountain2d) * S < 4.0
if RAT_ID := FE.get("rathaus_id"):
    clear |= (I2 * S + XA > -95) & (I2 * S + XA < -10) & (J2 * S + YA > -32) & (J2 * S + YA < 22)
vegmask &= ~clear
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
dbld = ndi.distance_transform_edt(~bm) * S
crown = np.zeros((NX, NY, NZ), bool); tree_id = np.zeros((NX, NY, NZ), np.int32)
trunk = np.zeros((NX, NY, NZ), bool); trunk_id = np.zeros((NX, NY, NZ), np.int32)
isvv = (cls == 1) & (L[:, 2] > G[li, lj] + 1.0)
segv = seg[li[isvv], lj[isvv]]; zv = L[isvv, 2]
w = NS.astype(np.float32)
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
topcol_s = np.stack([ndi.median_filter(topcol[..., c], 3) for c in range(3)], -1)
h_t, s_t, v_t = hsv(topcol)
lab_t = srgb2lab(topcol_s)
FOLIAGE = {"green": (10, 2, 288), "deep": (2, 288, 288), "olive": (115, 330, 288), "yellow": (115, 330, 288),
           "orange": (191, 25, 484), "rust": (25, 484, 320), "conifer": (288, 288, 2)}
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
    if Rm < 2.2 or dbld[ti, tj] < 2.5:
        why["thin/wall"] = why.get("thin/wall", 0) + 1; continue
    zz = zv[segv == t]
    base = np.percentile(zz, 8) if len(zz) > 20 else gt + 0.4 * hgt
    base = np.clip(base, gt + max(2.2, 0.3 * hgt), zt - max(2.0, 0.52 * hgt))
    cc = np.median(topcol[cells[:, 0], cells[:, 1]], 0)
    hh, ss, vv = hsv(cc)
    fam = "deep" if (ss < 0.15 or vv < 0.2) else ("olive" if (40 <= hh < 85 and vv < 0.40) else "green")
    tree_fam[t] = fam
    zm = 0.5 * (base + zt); a = zt - zm
    for (ci_, cj_) in cells:
        rr_ = np.hypot(ci_ - ti, cj_ - tj) / CM / Rm
        if rr_ >= 1.0 or edge_m[ci_, cj_] < 0.75:
            continue
        f = (1 - rr_ ** 2.4) ** (1 / 2.4)
        top_c = min(DSM[ci_, cj_] + 0.4, zm + a * f)
        bot_c = max(zm - a * f * 0.9, ground_z[ci_, cj_] + 2.0)
        top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci_, cj_] / 2.0)
        if top_c - bot_c < 0.8:
            continue
        k0, k1 = max(kof(bot_c), surf_k[ci_, cj_] + 1), kof(top_c)
        if k1 >= k0:
            crown[ci_, cj_, k0:k1 + 1] = True; tree_id[ci_, cj_, k0:k1 + 1] = t
    kt = kof(zm) + 1                                              # trunk runs up into the crown
    if kt > surf_k[ti, tj] + 1:
        trunk[ti, tj, surf_k[ti, tj] + 1:kt] = True; trunk_id[ti, tj, surf_k[ti, tj] + 1:kt] = t
crown &= ~solid & ~xocc; trunk &= ~solid & ~xocc; crown &= ~trunk
fp_id = np.where(crown, tree_id, 0).max(2)
for t in list(tree_fam):
    if not (fp_id == t).any():
        crown[tree_id == t] = False; trunk[trunk_id == t] = False; tree_fam.pop(t); why["gone"] = why.get("gone", 0) + 1
tree_id[~crown] = 0
print(why, "trees", len(tree_fam), "of", ntree)

# ------------------------------------------------------------------ colouring setup
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8)
mat = np.zeros((NX, NY, NZ), np.uint8)
occ = solid | crown | trunk | xocc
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

# ------------------------------------------------------------------ terrain: basalt setts, gardens, cut faces
ter = solid & ~struct
paved_any = road | foot | ped_area
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.14) & (v_t > 0.12)) & ~paved_any & ~bm
green = ndi.binary_opening(green, iterations=1)
grass = (green | (grass_osm & ~road & ~foot)) & ~bm
lawn = pick([10, 2, 326], [6, 3, 0.4], blot2f)
sett = np.where(noise2d < 0.012, 72, 71)
if fountain2d.any():
    ring2 = (ndi.distance_transform_edt(~fountain2d) * S < 3.2) & ~fountain2d
    pass
gcol = np.where(grass, lawn, sett)
gkind = np.where(grass, SOLID, TILE).astype(np.uint8)
gcol = np.where(bm, 72, gcol)
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE) & exp_top; kind[tsel] = TILE
# cut faces at the model edge: Rhine terrace (dark soil, loam, sand and gravel bands)
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
band = (K - sk) % 9
strata = np.select([K >= sk - 3, band < 3, band < 6], [308, 28, 19], 72)
strata = np.where(noise < 0.08, 71, strata)
code[cut] = np.broadcast_to(strata, code.shape)[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ buildings: roof / facade split
st = struct & exposed
STEP = int(round(2.4 / H))
roof_side = np.zeros(code.shape, bool); fac_side = np.zeros(code.shape, bool)
for nm, (dx, dy) in DIRS4.items():
    nt = shift(np.where(bm, ktop, -1), dx, dy, fill=-1)
    nbm = shift(bm, dx, dy, fill=False)
    gentle = nbm & (ktop - nt <= STEP) & (nt >= 0)
    e = st & air[nm]
    roof_side |= e & gentle[..., None] & (K > nt[..., None])
    fac_side |= e & ~(gentle[..., None] & (K > nt[..., None]))
roofv = (st & exp_top & house[..., None]) | (roof_side & ~fac_side)
walltop = st & exp_top & wall2d[..., None]
facade = st & ~roofv & ~walltop
# steep mansard slopes above the LoD2 eave are roof, not wall (the roof rises towards the inner column);
# gable walls (no rise inwards) stay facade
EAVE = LD["eave"]
ev = np.where(np.isfinite(EAVE) & (EAVE - G > 5.0), EAVE, np.inf)
if FE.get("rathaus_eave"):
    ev = np.where(rat_osm, FE["rathaus_eave"], ev)
kev = np.where(np.isfinite(ev), np.floor((np.where(np.isfinite(ev), ev, 0) - Z0) / H).astype(int) + 1, 10 ** 6)
mans = np.zeros_like(facade)
for nm, (dx, dy) in DIRS4.items():
    kin = shift(np.where(bm, ktop, -1), -dx, -dy, fill=-1)
    rises = bm & (kin > ktop)
    mans |= facade & air[nm] & rises[..., None] & (K >= kev[..., None])
mans |= facade & rat_osm[..., None] & (K >= kev[..., None])
facade &= ~mans; roofv |= mans
print("mansard voxels turned to roof", int(mans.sum()))

# ------------------------------------------------------------------ one plaster colour per house (median photo colour)
FAC_PAL = {15: (255, 255, 255), 151: (230, 227, 224), 71: (160, 165, 169), 19: (228, 205, 158), 18: (251, 230, 150),
           78: (246, 215, 179), 28: (149, 138, 115), 84: (170, 125, 85), 335: (214, 117, 114), 378: (160, 188, 172),
           379: (112, 129, 154), 320: (114, 14, 15), 72: (108, 110, 104)}
pal_codes = list(FAC_PAL); pal_lab = srgb2lab(np.array([FAC_PAL[c] for c in pal_codes], float))
def snap(rgb):
    lb = srgb2lab(np.asarray(rgb, float))
    Lm, am, bm_ = lb
    C = np.hypot(am, bm_)
    # mesh facades are darker than the real plaster (shade, oblique texture): brighten and boost the chroma
    Lb = min(98.0, Lm * 1.18 + 8.0); f = 1.35 if C > 6 else 1.0
    q = np.array([Lb, am * f, bm_ * f])
    d = np.hypot(np.hypot(pal_lab[:, 0] - q[0], 1.6 * (pal_lab[:, 1] - q[1])), 1.6 * (pal_lab[:, 2] - q[2]))
    for c in (72, 320, 84, 379):                                  # dark plaster only if clearly dark
        d[pal_codes.index(c)] += 12
    return pal_codes[int(np.argmin(d))]
fac_vox = facade & (NS > 0) & (K >= sk + 6)
house_col = {}
hidx = np.where(fac_vox, bid[..., None], -1)
sel = hidx >= 0
hv = hidx[sel]; cv = RGB[sel].astype(float)
OVR = {int(k): c for k, c in cfg.get("facade_override", {}).items()}
med_lab = {}
for n in range(NB_):
    mk = hv == n
    if mk.sum() >= 6:
        lb_ = srgb2lab(cv[mk]); o2 = np.argsort(lb_[:, 0])
        med_lab[n] = np.median(lb_[o2[int(0.55 * len(o2)):]], 0)
ref = np.median(np.array(list(med_lab.values())), 0) if med_lab else np.zeros(3)
def snap2(lb):
    dL, da, db = lb - ref
    if da > 7 and da > db:                                        # reddish: peach, old rose, brick
        return 78 if dL > -2 else (335 if dL > -14 else 320)
    if db > 6:                                                    # warm: cream, yellow, ochre
        if dL < -12:
            return 28
        return 18 if db > 14 else 19
    if db < -10 and dL > -6:
        return 151
    return 15 if dL > 5 else (151 if dL > -9 else 71)
for n in range(NB_):
    house_col[n] = snap2(med_lab[n]) if n in med_lab else 151
    if n in med_lab:
        print("  house", keep[n]["id"], keep[n]["tags"].get("addr:street", "")[:10], keep[n]["tags"].get("addr:housenumber", ""),
              "Lab", np.round(med_lab[n]).astype(int).tolist(), "->", house_col[n])
    if keep[n]["id"] in OVR:
        house_col[n] = OVR[keep[n]["id"]]
for n in RAT:
    house_col[n] = 151
for n in BH:
    house_col[n] = 29
hc_arr = np.array([house_col.get(n, 151) for n in range(NB_)] + [151])
fac2d = np.where(bm, hc_arr[np.where(bid >= 0, bid, NB_)], 151)
fac = np.broadcast_to(fac2d[..., None], code.shape).copy()
socle = (K == sk + 1) & ~(np.isin(fac2d, [72, 320])[..., None])
fac = np.where(socle & bm[..., None] & ~rat2d[..., None], 72, fac)
code[facade] = fac[facade]; kind[facade] = SOLID; mat[facade] = M_FAC
from collections import Counter
print("facade colours", Counter(house_col.values()))

# ------------------------------------------------------------------ roofs: one colour per house
roofc2d = np.full((NX, NY), 72, np.int16)
for n in range(NB_):
    mk = bm & (bid == n)
    if not mk.any():
        continue
    Lm, am = np.median(lab_t[mk][:, 0]), np.median(lab_t[mk][:, 1])
    fl = flat2d[mk].mean()
    c = (151 if Lm > 72 else 71) if fl > 0.5 else (320 if am > 12 else (71 if Lm > 66 else 72))
    roofc2d[mk] = c
roofc2d = np.where(rat2d | bh2d, 72, roofc2d)
roofc = np.where((ndi.uniform_filter(noise, size=(3, 1, 1)) < 0.07) & ~exp_top & (roofc2d[..., None] == 72), 0,
                 roofc2d[..., None]).astype(np.int16)
roofc = np.where(flat2d[..., None] & (noise < 0.04), 72, roofc)
code[roofv] = roofc[roofv]; kind[roofv] = SOLID; mat[roofv] = M_ROOF
kind[roofv & exp_top] = TILE
wtc = np.where(blot3f < 0.7, 71, 72)
code[walltop] = wtc[walltop]; kind[walltop] = TILE; mat[walltop] = M_FLAT
print("roof voxels", int(roofv.sum()), "facade", int(facade.sum()), "wall tops", int(walltop.sum()))

# ------------------------------------------------------------------ windows
def win_cells(n, pitch=3, width=1, margin=1):
    """window start offsets in a run of n cells: pitch-spaced, centred, keeping `margin` cells at the ends."""
    m_ = n - 2 * margin
    if m_ < width:
        return []
    w_ = (m_ - width) // pitch + 1
    span = pitch * (w_ - 1) + width
    off = margin + (m_ - span) // 2
    return [off + pitch * a for a in range(w_)]
UPPER = [(15, 19), (25, 29), (35, 39), (45, 49), (55, 59)]
dormer_cells = []
nwin = 0
def can(i, j, k0, k1, nm):
    if not (0 <= i < NX and 0 <= j < NY) or k0 < 0 or k1 >= NZ:
        return False
    return bool(np.all(facade[i, j, k0:k1 + 1] & air[nm][i, j, k0:k1 + 1]))
def setv(i, j, k, c, mt=M_FAC):
    code[i, j, k] = c; mat[i, j, k] = mt
for nm, (dx, dy) in DIRS4.items():
    for h, cells in facade_runs(nm):
        if h < 0 or h in RAT or h in BH:
            continue
        n = len(cells); ks = street_k(cells, nm)
        fc = house_col.get(h, 151)
        oi_, oj_ = cells[n // 2][0] + dx, cells[n // 2][1] + dy
        if 0 <= oi_ < NX and 0 <= oj_ < NY and bm[oi_, oj_]:
            continue                                              # party wall above a lower neighbour: no windows
        trim = 71 if fc in (15, 151) else 15
        # upper floors
        pos = win_cells(n) if n >= 3 else ([0] if (cells[0][0] + cells[0][1]) % 2 == 0 else [])
        for a, r in enumerate(pos):
            i, j = cells[r]
            placed = 0
            for (p0, p1) in UPPER:
                if can(i, j, ks + p0 - 1, ks + p1 + 1, nm):
                    for k in range(ks + p0, ks + p1 + 1):
                        setv(i, j, k, 0, M_GLASS)
                    setv(i, j, ks + p0 - 1, trim); setv(i, j, ks + p1 + 1, trim)
                    nwin += 1; placed += 1
            if placed and n >= 3 and a % 2 == 0:
                dormer_cells.append((i - 2 * dx, j - 2 * dy, nm))
        # ground floor: shop windows between 1-stud pillars (only towards open ground)
        oi, oj = cells[n // 2][0] + dx, cells[n // 2][1] + dy
        if 0 <= oi < NX and 0 <= oj < NY and not bm[oi, oj] and n >= 3:
            for r, (i, j) in enumerate(cells):
                if r == 0 or r == n - 1 or r % 3 == 0:
                    continue
                if can(i, j, ks + 1, ks + 8, nm):
                    for k in range(ks + 1, ks + 8):
                        setv(i, j, k, 0, M_GLASS)
                    setv(i, j, ks + 8, 72)
                    nwin += 1
print("context windows", nwin)

# ------------------------------------------------------------------ Altes Rathaus: pilasters, window axes, gold
if RAT:
    nr = 0
    for nm, (dx, dy) in DIRS4.items():
        for h, cells in facade_runs(nm, rat2d):
            if h not in RAT or len(cells) < 4:
                continue
            n = len(cells); ks = street_k(cells, nm) if not (rat_front and cells == rat_front[1]) else ks_r
            pairs = win_cells(n, pitch=4, width=2, margin=2)
            axis = set()
            for r in pairs:
                axis |= {r, r + 1}
            for r, (i, j) in enumerate(cells):
                col = facade[i, j] & air[nm][i, j]
                kk = np.nonzero(col)[0]
                kk = kk[kk > ks]
                for k in kk:
                    p = k - ks
                    if p <= 12:
                        c = 71 if p % 3 == 0 else 151                  # rusticated ground floor
                    else:
                        c = 151 if r in axis else 15                 # wall fields in the axes, white pilasters
                    setv(i, j, k, c)
                # gold capitals under the cornice, white cornice (3 plates) at the eave
                if len(kk):
                    ke = kk.max()
                    if ke - ks > 30:
                        for k in range(ke - 2, ke + 1):
                            setv(i, j, k, 15)
                        if r not in axis:
                            setv(i, j, ke - 3, 297)
            for r in pairs:
                for rr_ in (r, r + 1):
                    i, j = cells[rr_]
                    central = rat_front is not None and cells == rat_front[1] and r == pairs[len(pairs) // 2]
                    # ground floor windows (behind the staircase they are hidden anyway)
                    if can(i, j, ks + 2, ks + 8, nm) and not central:
                        for k in range(ks + 2, ks + 8):
                            setv(i, j, k, 0, M_GLASS)
                        setv(i, j, ks + 8, 15)
                    # piano nobile: tall windows (10 plates), white sill, white hood with gold shell
                    lo_, hi_ = (ks + 14, ks + 24) if central else (ks + 15, ks + 24)
                    if can(i, j, lo_ - 1, hi_ + 2, nm):
                        for k in range(lo_, hi_ + 1):
                            setv(i, j, k, 0, M_GLASS)
                        setv(i, j, lo_ - 1, 15); setv(i, j, hi_ + 1, 15); setv(i, j, hi_ + 2, 297)
                        nr += 1
                    # second floor: square windows, or the clock cartouche in the central bay
                    if central:
                        for k in range(ks + 27, ks + 34):
                            if can(i, j, k, k, nm):
                                setv(i, j, k, 297 if k in (ks + 27, ks + 33) else 15)
                        if can(i, j, ks + 30, ks + 30, nm):
                            setv(i, j, ks + 30, 0)
                    elif can(i, j, ks + 28, ks + 34, nm):
                        for k in range(ks + 29, ks + 34):
                            setv(i, j, k, 0, M_GLASS)
                        setv(i, j, ks + 28, 15); setv(i, j, ks + 34, 15)
                        nr += 1
                # mansard window above the axis: white sill, black glass (4 plates), white arched head
                for rr_ in (r, r + 1):
                    i, j = cells[rr_]
                    kc = int(kev[i, j])
                    seq = [(kc + 1, 15)] + [(kc + 2 + q, 0) for q in range(4)] + [(kc + 6, 15), (kc + 7, 15)]
                    if all(0 <= k < NZ and roofv[i, j, k] and air[nm][i, j, k] for k, _ in seq):
                        for k, c in seq:
                            code[i, j, k] = c; kind[i, j, k] = SOLID; mat[i, j, k] = M_GLASS if c == 0 else M_ROOF
                        nr += 1
    print("Rathaus window cells", nr)
    # gilded coat of arms in front of the mansard over the central bay (6 x 12)
    CREST = ["..GG..", ".GRRG.", "GGGGGG", "GWWWWG", "GWKKWG", "GKKKKG", "GWKKWG", "GWWWWG", "GRWWRG", ".GRRG.",
             "..GG..", "GGGGGG"]
    CC = {"G": 297, "W": 15, "R": 4, "K": 0}
    col = facade[i_f, jc] | roofv[i_f, jc]
    ke = int(kev[i_f, jc]) - 1                                     # top plate of the cornice
    for rr_, row in enumerate(CREST):
        k = ke + len(CREST) - rr_
        for cc_, ch in enumerate(row):
            if ch == ".":
                continue
            j = jc - 2 + cc_
            put(i_f, j, k, CC[ch]); put(i_f + 1, j, k, 297)
    print("crest at plates", ke + 1, ke + len(CREST))

# ------------------------------------------------------------------ Beethoven-Haus: pink, shutters, door, dormer
if BH:
    PAT = {9: "SWWSPSWWS", 8: "SWWPPWWS"}
    for nm, (dx, dy) in DIRS4.items():
        for h, cells in facade_runs(nm, bh2d):
            if h not in BH:
                continue
            n = len(cells); ks = street_k(cells, nm)
            front = cells == bh_front[1]
            if front:
                cells = cells[::-1] if dx != 0 else cells            # north -> south (photo left -> right)
                pat = PAT.get(n) or ("S" + "WWS" * ((n - 1) // 3) + "P" * ((n - 1) % 3))
                pat = (pat + "P" * n)[:n]
            else:
                pos = set(win_cells(n))
                pat = "".join("W" if r in pos else "P" for r in range(n))
            for r, (i, j) in enumerate(cells):
                for (p0, p1) in ((13, 19), (23, 29)):
                    if not can(i, j, p0 + ks - 1, p1 + ks + 1, nm):
                        continue
                    if pat[r] == "W":
                        for k in range(ks + p0, ks + p1 + 1):
                            setv(i, j, k, 0, M_GLASS)
                        setv(i, j, ks + p0 - 1, 151); setv(i, j, ks + p1 + 1, 151)
                    elif pat[r] == "S":
                        for k in range(ks + p0, ks + p1 + 1):
                            setv(i, j, k, 288)
                if front:
                    # ground floor: shuttered window (north), stone-framed door (south), grey socle
                    g = {1: "F", 2: "S", 3: "S", 4: "F", 6: "F", 7: "D", 8: "D"}.get(r, "P") if n == 9 else \
                        {1: "F", 2: "S", 3: "S", 4: "F", 5: "F", 6: "D", 7: "D"}.get(r, "P") if n == 8 else \
                        ("D" if r in (n - 2, n - 1) else ("S" if r in (2, 3) else "P"))
                    for k in range(ks + 1, ks + 11):
                        if not can(i, j, k, k, nm):
                            continue
                        p = k - ks
                        if g == "S" and 2 <= p <= 9:
                            setv(i, j, k, 288)
                        elif g == "D" and p <= 8:
                            setv(i, j, k, 288, M_GLASS)
                        elif g in ("F", "S", "D") or p == 1:
                            setv(i, j, k, 151)
            if front:
                ic, jc_b = cells[2]
                dormer_cells.append((ic - 2 * dx, jc_b - 2 * dy, nm))

# ------------------------------------------------------------------ dormers (window axes, second roof row)
nd = 0
for (i, j, nm) in dormer_cells:
    if not (0 <= i < NX and 0 <= j < NY) or not bm[i, j]:
        continue
    k = ktop[i, j]
    if k < 0 or k + 3 >= NZ or not roofv[i, j, k] or occ[i, j, k + 1]:
        continue
    dx, dy = DIRS4[nm]
    io, jo = i + dx, j + dy
    if not (0 <= io < NX and 0 <= jo < NY) or ktop[io, jo] >= k:      # the roof must fall towards the facade
        continue
    for dk, c in ((1, 0), (2, 15), (3, 72)):
        occ[i, j, k + dk] = True; code[i, j, k + dk] = c; kind[i, j, k + dk] = SOLID; mat[i, j, k + dk] = M_ROOF
    kind[i, j, k + 3] = TILE
    nd += 1
print("dormers", nd)

# ------------------------------------------------------------------ extras (stairs, fountain, flagpole, crest)
xocc = XC >= 0
occupied_before = occ.copy(); occ |= xocc
code[xocc] = XC[xocc]; kind[xocc] = XK[xocc]; mat[xocc] = XM[xocc]
crown &= ~xocc; trunk &= ~xocc

# ------------------------------------------------------------------ vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown] = M_VEG
cvis = crown & exposed
for t, fam in tree_fam.items():
    l1, l2, l3 = FOLIAGE[fam]
    sel = cvis & (tree_id == t)
    c_top = np.where(blot3 < 0.6, l1, l2); c_side = np.where(blot3 < 0.55, l2, l3)
    code[sel] = np.where(exp_top, c_top, c_side)[sel]
kind[crown] = LEAF

# ------------------------------------------------------------------ interior
air2 = airmap(occ)
exposed2 = air2["xp"] | air2["xm"] | air2["yp"] | air2["ym"] | air2["zp"]
kind[occ & ~exposed2 & (kind == AIR)] = HIDDEN
kind[occ & ~exposed2 & (kind == SOLID) & (mat != M_GLASS)] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID
code[~occ] = -1; kind[~occ] = AIR
# buildability: nothing may rest on a studless tile -> tiles with a voxel above become plates
above = np.pad(occ[:, :, 1:], ((0, 0), (0, 0), (0, 1)))
fixt = (kind == TILE) & above
kind[fixt] = SOLID
print("tiles under other parts turned into plates", int(fixt.sum()))

np.savez_compressed(out, code=code[:, :, kB:], kind=kind[:, :, kB:], mat=mat[:, :, kB:], kB=kB, cfg=json.dumps(cfg),
                    bm=bm, bid=bid, foot=foot2d, z_base=Z0 + kB * H)
o2 = code[:, :, kB:] >= 0
print("part", PART, "grid", o2.shape, "voxels", int(o2.sum()), "visible", int((o2 & (kind[:, :, kB:] != HIDDEN)).sum()),
      "top", round(Z0 + (kB + np.nonzero(o2.any((0, 1)))[0].max() + 1) * H, 1))
vals, cnts = np.unique(code[:, :, kB:][o2 & (kind[:, :, kB:] != HIDDEN)], return_counts=True)
print({LEGO.get(int(a), (str(a),))[0]: int(b) for a, b in zip(vals, cnts)})

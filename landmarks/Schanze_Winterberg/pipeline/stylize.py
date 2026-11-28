"""Stage B (St.-Georg-Schanze Winterberg): raw voxel grid -> LEGO voxel model of the ski jump on the Herrloh, in winter.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (groomed snow, paths, roads, platform)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, pylons, people, stand)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
mat: 1 terrain 2 roof 3 facade 4 flat top 5 vegetation 6 plinth 7 cut 8 letter 9 glass 10 spire
     11 in-run (cheese slopes forced downhill, -u)   12 back leg of the arch (cheese slopes forced +u)

Geometry: the grid is turned 14.7 deg so the studs run along the jump axis (u from the out-run up to the tower, v across).
The concrete arch of 1959 (in-run tower, 43 m span, 22 m high) is built from its laser profile: the in-run is a straight
staircase of exactly 2 plates per stud (38.7 deg; the real in-run is 40 deg) that bricks.py covers with 1x1 cheese
slopes, the transition curve and take-off table follow the laser points, the back leg falls to the restaurant, and the
open arch below the in-run is cut out (the photo mesh drapes over it, so its shape follows photos and the 43 m span).
DGM1 gives the Herrloh slope; the landing hill (OSM pitch way) is levelled across its width from the DGM centre profile.
Winter look (artistic): snow everywhere, groomed tiles on the landing hill and the out-run, K-point line, advertising
boards, spectators in the finish area, a stylised ski jumper in flight on a clear stand, snow on roofs and conifers.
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
M_TERR, M_ROOF, M_FAC, M_FLAT, M_VEG, M_PLINTH, M_CUT, M_LET, M_GLASS, M_SPIRE, M_RAMP, M_RAMPE = range(1, 13)

cfg = json.load(open(sys.argv[1])); out = sys.argv[3]
v = np.load(sys.argv[2])
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg["z_cut"]
CM = 1.0 / S
JP = cfg["jump"]
odd = lambda x: max(3, int(2 * round((x - 1) / 2) + 1))
it_ = lambda x: max(1, int(round(x)))
rng = np.random.default_rng(7)
FR = Frame(cfg)

G0, RGB, NS = v["G"], v["rgb"], v["n"]
VEG, DSM, LOWVEG = v["veg"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
kt = lambda z: int(round((float(z) - Z0) / H)) - 1                  # top voxel index of a surface at height z
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
UC = XA + (np.arange(NX) + 0.5) * S; VC = YA + (np.arange(NY) + 0.5) * S
U2, V2 = UC[I2], VC[J2]
ci = lambda u: int(np.clip(np.floor((u - XA) / S), 0, NX - 1))
cj = lambda w: int(np.clip(np.floor((w - YA) / S), 0, NY - 1))
noise = rng.random((NX, NY, NZ)).astype(np.float32); noise2d = rng.random((NX, NY))

def blotch(shape, sigma):
    f = ndi.gaussian_filter(rng.random(shape).astype(np.float32), sigma)
    r = np.empty(f.size, np.float32); r[np.argsort(f, axis=None)] = np.arange(f.size) / f.size
    return r.reshape(shape)
blot2 = blotch((NX, NY), 1.6 * CM)

def pick(choices, weights, u):
    cw = np.cumsum(weights) / np.sum(weights)
    return np.asarray(choices)[np.minimum(np.searchsorted(cw, u), len(choices) - 1)]

def hsv(c):
    c = np.asarray(c, float) / 255.0; mx = c.max(-1); mn = c.min(-1); d = mx - mn + 1e-9
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    h = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, d / (mx + 1e-9), mx

def nearest(rgbv, cands):
    """nearest LEGO colour (weighted RGB distance) for one mean photo colour"""
    rgbv = np.asarray(rgbv, float)
    d = [np.sum(((rgbv - np.array(LEGO[c][1], float)) * [0.3, 0.59, 0.11]) ** 2) for c in cands]
    return int(cands[int(np.argmin(d))])

def top_of(a):
    return np.where(a.any(2), NZ - 1 - np.argmax(a[:, :, ::-1], 2), -1)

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
osm_p = [e for e in json.load(open(cfg["osm_paths"]))["elements"] if e.get("type") == "way" and e.get("geometry")]
byid = {e["id"]: e for e in osm_p}
def poly_mask(ids):
    return raster(lambda d: [d.polygon(to_cell(byid[i]["geometry"]), fill=1) for i in ids if i in byid])
frame_box = box(XA, YA, XA + NX * S, YA + NY * S)
keep_ids = []
for e in osm_p:
    t = e.get("tags", {}); g = e["geometry"]
    if "building" not in t or len(g) < 4 or e["id"] == JP["inrun_osm"]:
        continue
    try:
        pg = Polygon(list(zip(*local_xy(g)))).buffer(0)
    except Exception:
        continue
    if pg.area > 0 and pg.intersects(frame_box) and pg.intersection(frame_box).area / pg.area >= 0.5:
        keep_ids.append(e["id"])
obld_all = poly_mask(keep_ids)
WIDTH = {"footway": 2.0, "path": 1.6, "steps": 2.0, "track": 2.8, "service": 3.6, "unclassified": 4.5,
         "residential": 6.0, "tertiary": 7.0, "secondary": 8.0, "primary": 8.0, "pedestrian": 4.0,
         "living_street": 5.0, "cycleway": 2.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            hw = e.get("tags", {}).get("highway")
            if hw in kinds and e.get("tags", {}).get("tunnel") != "yes" and e.get("tags", {}).get("area") != "yes":
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
foot = lines({"footway", "path", "steps", "pedestrian", "cycleway", "track"})
road = lines({"unclassified", "residential", "tertiary", "secondary", "primary", "living_street"})
service = lines({"service"})
area_of = lambda pred: raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                                         if pred(e.get("tags", {})) and len(e["geometry"]) > 2
                                         and e["geometry"][0] == e["geometry"][-1]])
parking = area_of(lambda t: t.get("amenity") == "parking" and "building" not in t)

# ------------------------------------------------------------------ LiDAR per column
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
hagL = L[:, 2] - G0[li, lj]; multi = L[:, 5] > 1; cls = L[:, 3]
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
zb90 = col_pct(isb, 0.9)
Vc = VEG.sum(2).astype(float)

# ------------------------------------------------------------------ landing hill: levelled across its width
I_TO = ci(JP["takeoff_u"])                     # first in-run cell; the take-off edge is its -u side
J0 = cj(0.0)                                   # in-run centre line
pitch = poly_mask([JP["landing_osm"]])
hill = pitch | ((U2 > -9) & (U2 < JP["takeoff_u"]) & (np.abs(V2) <= 4.5))
hill = ndi.binary_closing(np.pad(hill, 3, mode="edge"), iterations=2)[3:-3, 3:-3] & (U2 < JP["takeoff_u"])
prof = np.full(NX, np.nan)
for i in range(NX):
    mm = hill[i] & (np.abs(VC) <= 5.0)
    if mm.any():
        prof[i] = np.median(G0[i, mm])
okp = np.isfinite(prof)
prof = np.interp(np.arange(NX), np.nonzero(okp)[0], prof[okp])
prof = ndi.gaussian_filter1d(prof, 1.0)
G = G0.copy()
G[hill] = np.broadcast_to(prof[:, None], G.shape)[hill]
# arc length along the landing hill from the take-off edge (jump length is measured along the profile)
sdist = np.full(NX, np.nan); sdist[I_TO - 1] = 0.5
for i in range(I_TO - 2, -1, -1):
    sdist[i] = sdist[i + 1] + np.hypot(S, prof[i + 1] - prof[i])
iK = int(np.nanargmin(np.abs(sdist - 81.0)))   # K-point (K 81 m, skisprungschanzen.com / SK Winterberg: K 80)
print("landing hill: take-off cell", I_TO, "K-point at u", UC[iK], "z", round(prof[iK], 1),
      "out-run low", round(prof.min(), 1), "at u", UC[int(np.argmin(prof))])

# ------------------------------------------------------------------ the jump: in-run, platform, back leg, arch
selr = (np.abs(L[:, 1]) < 1.6) & np.isin(cls, (20, 26))
zr = np.full(NX, np.nan)
for i in range(I_TO, NX):
    zz = L[selr & (li == i), 2]
    if len(zz) >= 3:
        zr[i] = np.percentile(zz, 90)
fit = (UC > 36) & (UC < 62) & np.isfinite(zr)
bsl, asl = np.polyfit(UC[fit], zr[fit], 1)
zline = lambda u: asl + bsl * np.asarray(u, float)
print(f"in-run laser fit: slope {bsl:.3f} ({np.degrees(np.arctan(bsl)):.1f} deg), z(50) {zline(50):.2f}, z(66) {zline(66):.2f}")
U_S, U_AP, U_PE = 33.0, 65.0, 68.0              # straight in-run from U_S to the top at U_AP, platform to U_PE
i_s, i_ap, i_pe = ci(U_S), ci(U_AP), ci(U_PE) - 1
i_a = ci(50.0); ka = kt(zline(UC[i_a]))
krun = np.full(NX, -1)
for i in range(i_s, i_ap + 1):
    krun[i] = ka + 2 * (i - i_a)                 # exactly 2 plates per stud: a clean 1x1 cheese-slope staircase
zr_f = zr.copy(); okr = np.isfinite(zr_f) & (np.arange(NX) >= I_TO) & (np.arange(NX) <= i_s + 3)
zr_f = np.interp(np.arange(NX), np.nonzero(okr)[0], zr_f[okr]); zr_f = ndi.gaussian_filter1d(zr_f, 1.2)
for i in range(i_s - 1, I_TO - 1, -1):           # transition curve and take-off table from the laser points
    krun[i] = int(np.clip(kt(zr_f[i]), krun[i + 1] - 2, krun[i + 1]))
kplat = max(krun[i_ap] + 1, kt(746.0))
ktopj = np.full(NX, -1)
ktopj[I_TO:i_ap + 1] = krun[I_TO:i_ap + 1]
ktopj[i_ap + 1:i_pe + 1] = kplat
ZBE0 = Z0 + (kplat + 1) * H
for i in range(i_pe + 1, NX):                    # back leg: laser 744.7 m at u 69 -> 730.2 m at u 81 (1.21 m/m)
    zbe = ZBE0 - 1.21 * (UC[i] - U_PE)
    if zbe < G[i, J0] + 0.4:
        break
    ktopj[i] = kt(zbe)
i_bend = i
# arch opening (intrados): 3.8 m under the in-run line at the front, a rounded crown at about 736 m, the back foot at
# u = 77 m -> span 34 .. 77 m = 43 m (SK Winterberg: "Spannweite des Bogens 43 m")
UF_B, UCR, ZCR = 77.0, 61.0, 737.0
zgb = G[ci(UF_B), J0]
Fz = zline(UC) - 3.8
Bz = ZCR - (ZCR - zgb) * ((UC - UCR) / (UF_B - UCR)) ** 2
mz_ = np.minimum(Fz, Bz); kk_ = 3.0
zi = mz_ - kk_ * np.log(np.exp(-(Fz - mz_) / kk_) + np.exp(-(Bz - mz_) / kk_))
jst = np.zeros((NX, NY, NZ), bool); jfp = np.zeros((NX, NY), bool)
for i in range(I_TO, NX):
    if ktopj[i] < 0:
        continue
    w = 1 if UC[i] < 56 else 2
    for j in range(J0 - w, J0 + w + 1):
        jst[i, j, :ktopj[i] + 1] = True; jfp[i, j] = True
        if zi[i] > G[i, j] + 1.0:
            jst[i, j, (ZC[0, 0, :] > G[i, j]) & (ZC[0, 0, :] < zi[i])] = False
# two openings in the triangular web under the platform (photos): left of a diagonal strut and right of it
web = np.zeros((NX, NZ), bool)
for i in range(ci(57), ci(72) + 1):
    zlo = zi[i] + 1.6
    zhi = min(zline(UC[i]) - 2.0 if UC[i] <= U_AP + 1 else 1e9, ZBE0 - 1.21 * max(UC[i] - U_PE, 0) - 1.5, ZBE0 - 1.4)
    strut = abs((UC[i] - 64.5) - (ZC[0, 0, :] - (ZCR + 2.0)) * 0.45) < 1.0
    web[i] = (ZC[0, 0, :] > zlo) & (ZC[0, 0, :] < zhi) & ~strut
for j in range(J0 - 2, J0 + 3):
    jst[:, j, :] &= ~web
print("jump: take-off top", Z0 + (krun[I_TO] + 1) * H, "in-run top", Z0 + (krun[i_ap] + 1) * H,
      "platform", Z0 + (kplat + 1) * H, "back leg to u", UC[i_bend], "web cells", int(web.sum()))

# ------------------------------------------------------------------ buildings from the laser scan
zone = ndi.binary_dilation(obld_all, iterations=1) & ~ndi.binary_dilation(jfp, iterations=1)
bm = (nb >= 3) & (nb >= 0.5 * nv) & zone
bm |= obld_all & (nb >= 1)
bm = ndi.binary_closing(bm, structure=np.ones((3, 3))) & zone & ~jfp
lab, nl = ndi.label(bm)
sizes = ndi.sum(bm, lab, range(1, nl + 1))
bm = np.isin(lab, 1 + np.nonzero(sizes >= 6)[0])
zr_b = np.where(bm & (nb >= 1), zb90, np.nan)
for it in range(10):
    nanm = bm & np.isnan(zr_b)
    if not nanm.any():
        break
    zz = np.nan_to_num(zr_b); ww = (~np.isnan(zr_b)).astype(float)
    s_ = ndi.uniform_filter(zz * ww, 3); w_ = ndi.uniform_filter(ww, 3)
    zr_b[nanm & (w_ > 0)] = (s_ / np.maximum(w_, 1e-9))[nanm & (w_ > 0)]
zr_b = np.where(bm, np.nan_to_num(zr_b, nan=float(np.nanmedian(zr_b))), np.nan)
# one label per OSM building (merged footprints in the laser mask are split along the OSM outlines)
osm_lab = np.zeros((NX, NY), np.int32)
for n_, id_ in enumerate(keep_ids, 1):
    osm_lab[poly_mask([id_]) & (osm_lab == 0)] = n_
_, (ni_, nj_) = ndi.distance_transform_edt(osm_lab == 0, return_indices=True)
blab = np.where(bm, osm_lab[ni_, nj_], 0)
_, blab = np.unique(blab, return_inverse=True); blab = blab.reshape(NX, NY).astype(np.int32); nbl = int(blab.max())
# clean roofs per building: flat or hipped (eave + pitch snapped to 0 / 1 / 2 / 3 plates per stud), capped by the
# median-smoothed laser ridge
dwall = (ndi.distance_transform_edt(bm) - 0.5) * S
ridge_env = ndi.median_filter(np.nan_to_num(zr_b, nan=-1e3), 5) + 0.3
for b_ in range(1, nbl + 1):
    sel = blab == b_
    gmin = float(np.median(G[sel]))
    okz = sel & (nb >= 2) & np.isfinite(zb90)
    if okz.sum() < 4:
        zr_b[sel] = max(float(np.nanmedian(zr_b[sel])), gmin + 2.4); continue
    best = None
    for s_ in (0.0, 0.4, 0.8, 1.2):
        r_ = zb90[okz] - s_ * dwall[okz]
        e_ = float(np.median(r_)); mad = float(np.median(np.abs(r_ - e_)))
        if best is None or mad < best[2] - 0.05:
            best = (s_, e_, mad)
    s_, e_, mad = best
    e_ = Z0 + H * np.round((e_ - Z0) / H)
    zh = np.maximum(np.minimum(e_ + s_ * dwall, ridge_env), e_) if s_ > 0 else np.full(G.shape, e_)
    zr_b[sel] = np.maximum(zh[sel], G[sel] + 2.0)
zr_b = np.where(bm, np.minimum(zr_b, G + 12.0), zr_b)                # laser hits on trees over small huts
ktopb = np.where(bm, kof(np.nan_to_num(zr_b, nan=Z0)) , -1)
for b_ in range(1, nbl + 1):
    sel = blab == b_
    print(f"  building {b_}: {int(sel.sum())} cells, u {UC[np.nonzero(sel)[0]].mean():.0f} v {VC[np.nonzero(sel)[1]].mean():.0f}, "
          f"height {np.nanmax(zr_b[sel] - G[sel]):.1f} m")
print("buildings", nbl)

# ------------------------------------------------------------------ occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
# buildings and the jump stand ON the terrain (stud path to the base through the ground below them)
jst &= K >= kG[..., None]
struct = (bm[..., None] & (K <= ktopb[..., None]) & (K >= kG[..., None])) | jst
solid = struct | terrain
foot2d = np.ones((NX, NY), bool)
kB = kof(ZCUT)
solid[:, :, :kB] = False; struct &= solid; terrain &= solid
need = foot2d & (top_of(solid) < kB)
solid[need, kB] = True; terrain[need, kB] = True
surf_k = top_of(terrain)
ground_z = Z0 + (surf_k + 1) * H
edge_m = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1] / CM

# ------------------------------------------------------------------ photo colours
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)

# ------------------------------------------------------------------ lifts (OSM aerialways, pylons from OSM + laser)
nodes = json.load(open(cfg["osm_nodes"]))["elements"]
pyl_nodes = [n for n in nodes if n.get("tags", {}).get("aerialway") == "pylon"]
pu, pv = (FR.to_local(*tr.transform([n["lon"] for n in pyl_nodes], [n["lat"] for n in pyl_nodes]))
          if pyl_nodes else (np.zeros(0), np.zeros(0)))
lifts = []
for e in osm_p:
    at = e.get("tags", {}).get("aerialway")
    if at not in ("chair_lift", "drag_lift", "t-bar", "gondola", "platter"):
        continue
    u_, w_ = local_xy(e["geometry"])
    if not ((u_ > XA - 60) & (u_ < XA + NX + 60) & (w_ > YA - 60) & (w_ < YA + NY + 60)).any():
        continue
    a0, a1 = np.array([u_[0], w_[0]]), np.array([u_[-1], w_[-1]])
    dvec = (a1 - a0) / np.linalg.norm(a1 - a0)
    tpos = []
    for x_, y_ in zip(pu, pv):                                    # pylons within 3 m of the lift line
        q = np.array([x_, y_]) - a0; t_ = q @ dvec
        if 0 < t_ < np.linalg.norm(a1 - a0) and abs(q[0] * dvec[1] - q[1] * dvec[0]) < 3.0:
            tpos.append(t_)
    lifts.append(dict(id=e["id"], kind=at, a0=a0, d=dvec, length=float(np.linalg.norm(a1 - a0)), pylons=sorted(tpos)))
lift_vox = []        # (i, j, k, colour, kind)
lift_corr = np.zeros((NX, NY), bool)
def inside(u, w):
    return XA <= u < XA + NX * S and YA <= w < YA + NY * S
for lf in lifts:
    nrm = np.array([-lf["d"][1], lf["d"][0]])
    offs = (-2.5, 2.5) if lf["kind"] == "chair_lift" else (0.0,)
    pts = [(0.0, "station")] + [(t, "pylon") for t in lf["pylons"]] + [(lf["length"], "station")]
    heads = []
    for t_, kind_ in pts:
        p = lf["a0"] + lf["d"] * t_
        if not inside(*p):
            heads.append(None); continue
        i_, j_ = ci(p[0]), cj(p[1])
        if kind_ == "pylon":
            near = (np.abs(L[:, 0] - p[0]) < 1.6) & (np.abs(L[:, 1] - p[1]) < 1.6) & (hagL > 3)
            ztop = float(L[near, 2].max()) if near.sum() >= 2 else G[i_, j_] + 9.0
            ztop = float(np.clip(ztop, G[i_, j_] + 6.0, G[i_, j_] + 14.0))
            kp = kt(ztop)
            for k_ in range(surf_k[i_, j_] + 1, kp + 1):
                lift_vox.append((i_, j_, k_, 72, TRUNK))
            for o in np.arange(-3.0, 3.01, 1.0):                  # cross arm
                q = p + nrm * o
                if inside(*q):
                    lift_vox.append((ci(q[0]), cj(q[1]), kp, 72, SOLID))
            heads.append((p, kp))
        else:
            kp = (int(ktopb[i_, j_]) + 1) if bm[i_, j_] else kt(G[i_, j_] + 4.0)
            heads.append((p, kp))
    print("lift", lf["id"], lf["kind"], "pylons", len(lf["pylons"]), "inside", sum(h is not None for h in heads))
    if not cfg.get("cables", False):
        for h_ in heads:
            if h_ is not None:
                i_, j_ = ci(h_[0][0]), cj(h_[0][1]); lift_corr[max(i_ - 2, 0):i_ + 3, max(j_ - 3, 0):j_ + 4] = True
        continue
    for a_, b_ in zip(heads[:-1], heads[1:]):                     # cables (stepped, each step overlaps) + chairs
        if a_ is None and b_ is None:
            continue
        if a_ is None or b_ is None:
            if lf["kind"] != "chair_lift":
                continue
            # span leaving the model: continue the cable to the edge at the same slope as the hill below
            pa, ka_ = a_ if a_ is not None else b_
            pb = None
        for o in offs:
            seq = []
            if a_ is not None and b_ is not None:
                (pa, ka_), (pb, kb_) = a_, b_
                n_ = int(np.linalg.norm(pb - pa) / 0.25) + 1
                for s in np.linspace(0, 1, n_):
                    q = pa + (pb - pa) * s + nrm * o
                    sag = 1.2 * 4 * s * (1 - s) * np.linalg.norm(pb - pa) / 60.0
                    zq = Z0 + (ka_ + (kb_ - ka_) * s + 0.5) * H - sag
                    if inside(*q):
                        seq.append((ci(q[0]), cj(q[1]), int(kof(zq))))
            else:
                sgn = 1.0 if a_ is not None else -1.0
                for s in np.arange(0, 200, 0.25):
                    q = pa + lf["d"] * s * sgn + nrm * o
                    if not inside(*q):
                        break
                    zq = Z0 + (ka_ + 0.5) * H + (G[ci(q[0]), cj(q[1])] - G[ci(pa[0]), cj(pa[1])])
                    seq.append((ci(q[0]), cj(q[1]), int(kof(zq))))
            cells = []
            for c in seq:
                if not cells or c[:2] != cells[-1][:2]:
                    cells.append(c)
            prev = None
            for n_c, (i_, j_, k_) in enumerate(cells):
                lift_corr[max(i_ - 2, 0):i_ + 3, max(j_ - 2, 0):j_ + 3] = True
                lo, hi = (min(prev, k_), max(prev, k_)) if prev is not None else (k_, k_)
                for kk2 in range(lo, hi + 1):
                    lift_vox.append((i_, j_, kk2, 72, SOLID))
                prev = k_
                if lf["kind"] == "chair_lift" and n_c % 14 == 7 and k_ - surf_k[i_, j_] > 7:
                    lift_vox += [(i_, j_, k_ - 1, 72, SOLID), (i_, j_, k_ - 2, 72, SOLID), (i_, j_, k_ - 3, 4, SOLID)]

# ------------------------------------------------------------------ trees (laser CHM, winter colours)
chm = ndi.median_filter(DSM - G0, size=3)
arch_zone = (U2 > 18) & (U2 < 95) & (np.abs(V2) < 10)
clear = ndi.binary_dilation(hill, iterations=2) | arch_zone | lift_corr | ndi.binary_dilation(bm | jfp, iterations=2)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=it_(2 * CM)), iterations=1)
vegmask &= (chm > 2.0) & ~ndi.binary_dilation(bm, iterations=1) & foot2d & ~jfp
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.7 * CM)
mfa = ndi.maximum_filter(chs, size=3)
tops = vegmask & (chs == mfa) & (chs > 3.0)                          # dense spruce stands: one top per 5 x 5 m
# the dense spruce canopy is smooth at 1 m, so few local maxima: add tops greedily (highest first, >= 3.5 m apart)
block = ndi.binary_dilation(tops, structure=np.ones((7, 7), bool))
cand = np.argwhere(vegmask & (chs > 4.0) & ~block & ~clear)
for i_, j_ in cand[np.argsort(-chs[cand[:, 0], cand[:, 1]], kind="stable")]:
    if not block[i_, j_]:
        tops[i_, j_] = True; block[max(i_ - 3, 0):i_ + 4, max(j_ - 3, 0):j_ + 4] = True
markers, ntree = ndi.label(tops)
_, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
seg = np.where(vegmask, markers[ni, nj], 0)
bnd = np.zeros_like(seg, bool)
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    bnd |= np.roll(seg, (dx, dy), (0, 1)) != seg
dist_b = ndi.distance_transform_edt(~bnd) / CM
crown = np.zeros((NX, NY, NZ), bool); tree_id = np.zeros((NX, NY, NZ), np.int32)
trunk = np.zeros((NX, NY, NZ), bool); trunk_id = np.zeros((NX, NY, NZ), np.int32)
isvv = (cls == 1) & (L[:, 2] > G0[li, lj] + 1.0)
segv = seg[li[isvv], lj[isvv]]; zv = L[isvv, 2]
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
    if clear[ti, tj]:
        why["clear"] = why.get("clear", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = DSM[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < 4.0:
        why["low"] = why.get("low", 0) + 1; continue
    Rm = np.clip(np.sqrt(len(cells) / np.pi) / CM * 1.2, 2.0, 0.3 * hgt + 1.5)
    zz = zv[segv == t]
    base = np.percentile(zz, 8) if len(zz) > 20 else gt + 0.4 * hgt
    base = np.clip(base, gt + max(1.8, 0.25 * hgt), zt - max(2.0, 0.52 * hgt))
    cc = np.median(topcol[cells[:, 0], cells[:, 1]], 0)
    hh, ss, vv = hsv(cc)
    # Sauerland: mostly spruce. Dark, narrow or dark-green crowns are conifers, the rest bare deciduous trees
    fam = "conifer"                     # artistic: all trees as snowy spruces (the Herrloh forest is mostly spruce)
    tree_fam[t] = fam
    zm = 0.5 * (base + zt); a = zt - zm
    for (ci_, cj_) in cells:
        rr = np.hypot(ci_ - ti, cj_ - tj) / CM / Rm
        if rr >= 1.0 or edge_m[ci_, cj_] < 0.75 or clear[ci_, cj_]:
            continue
        if fam == "conifer":
            top_c = min(DSM[ci_, cj_] + 0.4, zt - (zt - base) * rr)
            bot_c = max(base, ground_z[ci_, cj_] + 1.0)
        else:
            f = (1 - rr ** 2.4) ** (1 / 2.4)
            top_c = min(DSM[ci_, cj_] + 0.4, zm + a * f)
            bot_c = max(zm - a * f * 0.9, ground_z[ci_, cj_] + 1.6)
        top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci_, cj_] / 2.0)
        if top_c - bot_c < 0.8:
            continue
        k0 = max(kB + 3 * int(round((kof(bot_c) - kB) / 3)), surf_k[ci_, cj_] + 1)
        k1 = kB + 3 * int(round((kof(top_c) + 1 - kB) / 3)) - 1
        if k1 >= k0:
            crown[ci_, cj_, k0:k1 + 1] = True; tree_id[ci_, cj_, k0:k1 + 1] = t
    kt_ = kof(zm - a * 0.5) + 1
    if kt_ > surf_k[ti, tj] + 1:
        trunk[ti, tj, surf_k[ti, tj] + 1:kt_] = True; trunk_id[ti, tj, surf_k[ti, tj] + 1:kt_] = t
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
# every trunk stands under the crown cell nearest to the tree centre and ends right under the crown's lowest voxel
# there, so every crown has a stud path to the ground
for t in tree_fam:
    tk = np.argwhere(trunk_id == t)
    cc_ = np.argwhere((tree_id == t).any(2))
    if not len(cc_):
        continue
    c0 = tk[0][:2] if len(tk) else cc_[0]
    trunk[trunk_id == t] = False; trunk_id[trunk_id == t] = 0
    i_, j_ = cc_[np.argmin(np.hypot(cc_[:, 0] - c0[0], cc_[:, 1] - c0[1]))]
    kc = int(np.nonzero(tree_id[i_, j_] == t)[0].min())
    klow = max(int(np.nonzero((tree_id == t).any((0, 1)))[0].min()), surf_k[i_, j_] + 2)   # lowest crown layer
    if klow < kc:                                   # close the crown in the trunk column down to its lowest layer
        fill = np.zeros(NZ, bool); fill[klow:kc] = True; fill &= ~solid[i_, j_]
        crown[i_, j_, fill] = True; tree_id[i_, j_, fill] = t
        kc = klow
    if kc > surf_k[i_, j_] + 1:
        trunk[i_, j_, surf_k[i_, j_] + 1:kc] = True; trunk_id[i_, j_, surf_k[i_, j_] + 1:kc] = t
print(why)
print("trees", len(tree_fam), "of", ntree, {f: sum(1 for x in tree_fam.values() if x == f) for f in ("conifer", "bare")})
paved_any = road | foot | parking | service
bushcol = (~(seg > 0)) & ~bm & ~paved_any & (LOWVEG >= 2) & (chm > 0.5) & (edge_m >= 0.75)
bushcol &= ~ndi.binary_dilation(bm | jfp, iterations=1) & ~ndi.binary_dilation(hill, iterations=1) & ~lift_corr
bushcol = ndi.binary_opening(bushcol, iterations=1)
bh = np.clip(chm, 0.4, 1.6)
bush = bushcol[..., None] & (K > surf_k[..., None]) & (K <= (surf_k + np.round(bh / H)).astype(int)[..., None])
bush &= ~crown & ~trunk & ~solid

# ------------------------------------------------------------------ boards, spectators, ski jumper (artistic)
extra = []           # (i, j, k, colour, kind, mat)
ring1 = ndi.binary_dilation(hill, iterations=1) & ~hill
board = ring1 & (np.arange(NX)[:, None] < I_TO - 12) & ~bm & ~jfp
board_c = pick([4, 4, 272, 272, 14, 15], [1, 1, 1, 1, 1, 1], ((I2 // 3) % 6) / 6.0 + 0.01)
for i_, j_ in np.argwhere(board):
    for kk2 in (surf_k[i_, j_] + 1, surf_k[i_, j_] + 2):
        extra.append((i_, j_, kk2, int(board_c[i_, j_]), SOLID, M_FAC))
# spectators in the finish area: rows behind the boards on both sides of the out-run, plus a crowd at the bottom
ring_far = ndi.binary_dilation(hill, iterations=6) & ~ndi.binary_dilation(hill, iterations=1)
crowd = ring_far & (UC[I2] < -88) & ~bm & ~road & ~service & ~parking & ~ndi.binary_dilation(bm, iterations=1)
crowd &= (noise2d < 0.42) & ((I2 + J2) % 2 == 0)
crowd |= hill & (UC[I2] < -112) & (np.abs(V2) > 3) & (noise2d < 0.35) & ((I2 + J2) % 2 == 0)
BODY = [4, 14, 272, 2, 25, 1, 320, 191, 15]
nppl = 0
for i_, j_ in np.argwhere(crowd):
    k_ = surf_k[i_, j_] + 1
    leg = int(pick([0, 272, 72, 70], [3, 2, 2, 1], rng.random())); body = int(BODY[rng.integers(len(BODY))])
    cap = int(BODY[rng.integers(len(BODY))])
    for dk, c in ((0, leg), (1, leg), (2, body), (3, body), (4, cap)):
        extra.append((i_, j_, k_ + dk, c, TRUNK, M_FAC))
    nppl += 1
# the jumper: V style, about 2.8 x life size (skis 5 studs), flying at ~45 m from the take-off edge
iJ = int(np.nanargmin(np.abs(sdist - 45.0)))
kJ = surf_k[iJ, J0] + 9
ski = [(0, 0), (-1, 0), (-2, -1), (-3, -1), (-4, -1), (-2, 1), (-3, 1), (-4, 1)]
for du, dv in ski:
    extra.append((iJ + du, J0 + dv, kJ, 0, SOLID, M_FAC))
for du in (-1, -2, -3):
    for dv in (-1, 0, 1):
        extra.append((iJ + du, J0 + dv, kJ + 1, 4, SOLID, M_FAC))
extra.append((iJ, J0, kJ + 1, 4, SOLID, M_FAC))
extra += [(iJ - 1, J0, kJ + 2, 4, SOLID, M_FAC), (iJ - 2, J0, kJ + 2, 4, SOLID, M_FAC), (iJ - 3, J0, kJ + 2, 14, SOLID, M_FAC)]
for k_ in range(surf_k[iJ - 1, J0] + 1, kJ):
    extra.append((iJ - 1, J0, k_, 47, TRUNK, M_FAC))
print("spectators", nppl, "jumper at u", UC[iJ], "height above hill", round((kJ - surf_k[iJ, J0]) * H, 1))

# ------------------------------------------------------------------ colouring setup
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8)
mat = np.zeros((NX, NY, NZ), np.uint8)
xocc = np.zeros((NX, NY, NZ), bool)
for (i_, j_, k_, c, kd, *mt) in [(a[0], a[1], a[2], a[3], a[4], M_FAC) for a in lift_vox] + extra:
    if 0 <= i_ < NX and 0 <= j_ < NY and kB <= k_ < NZ and not solid[i_, j_, k_]:
        code[i_, j_, k_] = c; kind[i_, j_, k_] = kd; mat[i_, j_, k_] = mt[0]; xocc[i_, j_, k_] = True
crown &= ~xocc; trunk &= ~xocc; bush &= ~xocc
occ = solid | crown | trunk | bush | xocc
def airmap(o):
    pad = np.pad(o, 1)
    return {nm: ~pad[1 + dx:1 + dx + NX, 1 + dy:1 + dy + NY, 1 + dz:1 + dz + NZ]
            for nm, (dx, dy, dz) in {"xp": (1, 0, 0), "xm": (-1, 0, 0), "yp": (0, 1, 0), "ym": (0, -1, 0),
                                     "zp": (0, 0, 1)}.items()}
air = airmap(solid | xocc)
exp_side = air["xp"] | air["xm"] | air["yp"] | air["ym"]
exp_top = air["zp"]
exposed = exp_side | exp_top
sk = surf_k[..., None]

# ------------------------------------------------------------------ terrain (winter)
ter = solid & ~struct
snow = np.where(blot2 < 0.10, 151, 15)
packed = foot & ~bm
gcol = np.where(road | parking, 72, np.where(service, 71, np.where(packed, 151, snow)))
gkind = np.where(road | parking | service | packed | hill, TILE, SOLID).astype(np.uint8)
gcol = np.where(hill, 15, gcol)
# K-point line across the landing hill (red), spruce-twig marks along its edges (dark green) between 40 m and 95 m
hill_in = hill & ~ndi.binary_erosion(hill)
gcol = np.where(hill & (I2 == iK), 4, gcol)
sd2 = sdist[I2]
gcol = np.where(hill_in & (sd2 > 40) & (sd2 < 95) & ((I2 % 2) == 0), 288, gcol)
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
# cut faces: snow cap, soil band, then Sauerland slate (dark grey with darker bands)
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.07 + J2 * 0.05) * 2.0 + np.sin(J2 * 0.03) * 3.0)[..., None]
band = np.floor(K + wave).astype(int) % 19
strata = np.select([band < 3, band < 11, band < 13], [0, 72, 28], 72)
strata = np.where((band >= 3) & (band < 11) & (noise < 0.05), 71, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
strata = np.where(K == sk - 2, 15, strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ the jump: concrete, in-run track, platform
jvis = jst & solid
jcols = [RGB[i_, j_, k_] for i_, j_, k_ in np.argwhere(jvis & hastex & exposed & (ZC > G[..., None] + 2))]
conc_rgb = np.median(np.array(jcols, float), 0) if len(jcols) else np.array([200, 200, 200])
CONC = nearest(conc_rgb, [151, 71, 19, 15])
print("arch concrete photo colour", conc_rgb.round(), "->", LEGO[CONC][0])
code[jvis] = CONC; kind[jvis] = SOLID; mat[jvis] = M_FAC
for i in range(I_TO, i_ap + 1):
    w = 1 if UC[i] < 56 else 2
    for j in range(J0 - w, J0 + w + 1):
        kk2 = ktopj[i]
        c = 15 if j == J0 else (71 if abs(j - J0) == 1 else CONC)
        code[i, j, kk2 - 1:kk2 + 1] = c; mat[i, j, kk2 - 1:kk2 + 1] = M_RAMP
for i in range(i_pe + 1, i_bend):
    for j in range(J0 - 2, J0 + 3):
        kk2 = ktopj[i]
        code[i, j, kk2 - 1:kk2 + 1] = CONC; mat[i, j, kk2 - 1:kk2 + 1] = M_RAMPE
# take-off table: the last stud is flat (a sharp edge, no slope)
for j in range(J0 - 1, J0 + 2):
    mat[I_TO, j, krun[I_TO] - 1:krun[I_TO] + 1] = M_FLAT; kind[I_TO, j, krun[I_TO]] = TILE
# viewing platform: dark floor tiles, white railing, start bench at the top of the in-run, light mast (photos)
for i in range(i_ap + 1, i_pe + 1):
    for j in range(J0 - 2, J0 + 3):
        code[i, j, kplat] = 72; kind[i, j, kplat] = TILE; mat[i, j, kplat] = M_FLAT
rail = [(i, j) for i in range(i_ap + 1, i_pe + 1) for j in (J0 - 2, J0 + 2)] + [(i_pe, j) for j in range(J0 - 2, J0 + 3)]
for i, j in rail:
    for kk2 in (kplat + 1, kplat + 2):
        code[i, j, kk2] = 15; kind[i, j, kk2] = SOLID; mat[i, j, kk2] = M_FAC; occ[i, j, kk2] = True
    kind[i, j, kplat] = SOLID
for kk2 in range(kplat + 3, kplat + 12):
    code[i_pe, J0, kk2] = 72; kind[i_pe, J0, kk2] = TRUNK; mat[i_pe, J0, kk2] = M_FAC; occ[i_pe, J0, kk2] = True
code[i_pe, J0, kplat + 12] = 15; kind[i_pe, J0, kplat + 12] = TRUNK; mat[i_pe, J0, kplat + 12] = M_FAC
occ[i_pe, J0, kplat + 12] = True

# ------------------------------------------------------------------ buildings: one roof and one facade colour each
bstr = struct & ~jst
ROOFPAL = [72, 0, 70, 320, 71, 28, 19, 308, 378, 2]
FACPAL = [15, 151, 71, 72, 19, 28, 84, 70, 308, 320, 378]
air_b = airmap(solid)
for b_ in range(1, nbl + 1):
    sel2 = blab == b_
    sel3 = bstr & sel2[..., None]
    if not sel3.any():
        continue
    rc = nearest(np.median(topcol[sel2], 0), ROOFPAL)
    sv = sel3 & exp_side & hastex & ~exp_top
    fc = nearest(np.median(RGB[sv].astype(float), 0), FACPAL) if sv.sum() > 5 else 151
    gb = float(np.median(ground_z[sel2]))
    roof = sel3 & exp_top
    ring = sel2 & ~ndi.binary_erosion(sel2)
    eave = roof & ring[..., None]
    fac = sel3 & ~roof
    code[fac] = fc; mat[fac] = M_FAC; kind[fac] = SOLID
    code[roof] = 15; mat[roof] = M_ROOF; kind[roof] = SOLID                      # snow on the roof
    below_roof = sel3 & np.pad(roof[:, :, 1:], ((0, 0), (0, 0), (0, 1))) & ~roof
    below_eave = sel3 & np.pad(eave[:, :, 1:], ((0, 0), (0, 0), (0, 1))) & ~roof
    code[below_roof] = 15; mat[below_roof] = M_ROOF
    code[eave] = rc; code[below_eave] = rc
    hgt = float(np.max(np.where(sel2, ktopb, 0)) + 1) * H + Z0 - gb
    if hgt >= 2.8:
        rel = ZC - gb
        win = fac & exp_side & ((rel % 3.0) > 0.9) & ((rel % 3.0) < 2.1) & (rel < hgt - 0.9) & (((I2 + J2) % 2 == 0)[..., None])
        code[win] = 0; mat[win] = M_GLASS
code[bstr & (code < 0)] = 151

# ------------------------------------------------------------------ vegetation (winter)
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
blot3c = blotch((NX, NY, NZ), (2.6, 2.6, 5.0))
Ksn = np.clip(kB + 3 * ((np.arange(NZ) - kB) // 3), 0, NZ - 1)
blotL = blot3c[:, :, Ksn]
air2 = airmap(occ)
cvis = crown & (air2["xp"] | air2["xm"] | air2["yp"] | air2["ym"] | air2["zp"])
for t, fam in tree_fam.items():
    sel = cvis & (tree_id == t)
    if fam == "conifer":
        c_top = np.where(blotL < 0.38, 15, 288); c_side = np.where(blotL < 0.62, 288, np.where(blotL < 0.9, 2, 15))
    else:
        c_top = np.where(blotL < 0.55, 15, 28); c_side = np.where(blotL < 0.5, 70, np.where(blotL < 0.8, 28, 15))
    code[sel] = np.where(air2["zp"], c_top, c_side)[sel]
kind[crown] = LEAF
bc = pick([15, 288, 28], [5, 3, 2], blot3c)
code[bush] = bc[bush]; kind[bush] = LEAF

# ------------------------------------------------------------------ studs under everything that stands on the snow
under = np.pad(xocc[:, :, 1:], ((0, 0), (0, 0), (0, 1))) & ~xocc & (kind == TILE)
kind[under] = SOLID

# ------------------------------------------------------------------ interior
exposed2 = air2["xp"] | air2["xm"] | air2["yp"] | air2["ym"] | air2["zp"]
kind[occ & ~exposed2 & (kind == AIR)] = HIDDEN
kind[occ & ~exposed2 & (kind == SOLID) & (mat != M_GLASS)] = HIDDEN
kind[occ & ~exposed2 & (kind == LEAF)] = HIDDEN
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
inside2 = np.zeros((NX2, NY2), bool); inside2[MW:MW + NX, MS:MS + NY] = foot2d
kind2[inside2, PL - 1] = HIDDEN
FONT = {
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "B": ["1111.", "1...1", "1...1", "1111.", "1...1", "1...1", "1111."],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "G": [".111.", "1...1", "1....", "1.111", "1...1", "1...1", ".111."],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "I": ["111", ".1.", ".1.", ".1.", ".1.", ".1.", "111"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "O": [".111.", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "T": ["11111", "..1..", "..1..", "..1..", "..1..", "..1..", "..1.."],
    "W": ["1...1", "1...1", "1...1", "1.1.1", "1.1.1", "11.11", "1...1"],
    "Z": ["11111", "....1", "...1.", "..1..", ".1...", "1....", "11111"],
    "-": ["...", "...", "...", "111", "...", "...", "..."],
    ".": [".", ".", ".", ".", ".", ".", "1"],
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
                    cfg=json.dumps(cfg), z_cut=ZCUT, bm=bm, jfp=jfp)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

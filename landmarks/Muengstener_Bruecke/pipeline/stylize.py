"""Stage B (Müngstener Brücke): raw voxel grid -> LEGO voxel model of the steel arch bridge over the Wupper valley.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (water, paths, roads, deck)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks)
  LEAF   tree crown top (round plates)       LETTER nameplate glyph tile
mat: 1 terrain 2 roof 3 facade 5 vegetation 6 plinth 7 cut 8 letter 13 steel 14 concrete 15 train

Scale 1 stud = 1.2 m (1:150), plate = 0.48 m. The grid is turned -35.67 deg: u runs along the bridge from Solingen
(u < 0, WNW) to Remscheid (u > 0, ESE), v across (v < 0 = SSW, the Brückenpark side, is the front). Origin = arch crown.

The steel structure is built from measured figures, not from the photo mesh (which drapes over the truss) and not
from LoD2 (empty here): deck top 205.6 m and girder bottom 198.5 m (laser classes 17/20), intrados of the arch fitted
to the laser points (z = a0 + a2 u^2 + a4 u^4, springings at |u| = 77.5 m), ribs leaning inwards (|v| from 12.5 m at
the springings to 3.5 m at the crown), the two arch towers (legs at |u| 74.5 / 90 m, |v| 15.4 m at 127 m -> 4.5 m at
187 m, struts at the laser heights). Every member is drawn as a stud-connected voxel line: consecutive plate layers
of a member always share at least one stud column (see seg()).
DGM1 gives the valley, OSM the Wupper, paths and buildings, the laser CHM the forest. Output: work/model.npz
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
M_STEEL, M_CONC, M_TRAIN = 13, 14, 15

cfg = json.load(open(sys.argv[1])); out = sys.argv[3]
v = np.load(sys.argv[2])
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg["z_cut"]
CM = 1.0 / S
B = cfg["bridge"]
it_ = lambda x: max(1, int(round(x)))
rng = np.random.default_rng(7)
FR = Frame(cfg)

G0, RGB, NS = v["G"], v["rgb"], v["n"]
DSM, LOWVEG = v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z, float) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
UC = XA + (np.arange(NX) + 0.5) * S; VC = YA + (np.arange(NY) + 0.5) * S
U2, V2 = UC[I2], VC[J2]
cu = lambda u: np.floor((np.asarray(u, float) - XA) / S).astype(int)
cv = lambda w: np.floor((np.asarray(w, float) - YA) / S).astype(int)
noise = rng.random((NX, NY, NZ)).astype(np.float32); noise2d = rng.random((NX, NY))

def blotch(shape, sigma):
    f = ndi.gaussian_filter(rng.random(shape).astype(np.float32), sigma)
    r = np.empty(f.size, np.float32); r[np.argsort(f, axis=None)] = np.arange(f.size) / f.size
    return r.reshape(shape)
blot2 = blotch((NX, NY), 1.6 * CM); blot2f = blotch((NX, NY), 0.6)

def pick(choices, weights, u):
    cw = np.cumsum(weights) / np.sum(weights)
    return np.asarray(choices)[np.minimum(np.searchsorted(cw, u), len(choices) - 1)]

def hsv(c):
    c = np.asarray(c, float) / 255.0; mx = c.max(-1); mn = c.min(-1); d = mx - mn + 1e-9
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    h = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, d / (mx + 1e-9), mx

def nearest(rgbv, cands):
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
elems = json.load(open(cfg["osm_paths"]))["elements"]
osm_p = [e for e in elems if e.get("type") == "way" and e.get("geometry")]
byid = {e["id"]: e for e in osm_p}
frame_box = box(XA, YA, XA + NX * S, YA + NY * S)
closed = lambda e: len(e["geometry"]) > 3 and e["geometry"][0] == e["geometry"][-1]
WIDTH = {"footway": 2.0, "path": 1.6, "steps": 2.0, "track": 2.8, "service": 3.6, "unclassified": 4.5,
         "residential": 5.0, "tertiary": 7.0, "secondary": 8.0, "primary": 8.0, "pedestrian": 4.0, "cycleway": 2.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            t = e.get("tags", {}); hw = t.get("highway")
            if hw in kinds and t.get("tunnel") != "yes" and t.get("area") != "yes" and t.get("layer", "0") in ("0", "-1"):
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
foot = lines({"footway", "path", "steps", "pedestrian", "cycleway", "track"})
road = lines({"unclassified", "residential", "tertiary", "secondary", "primary"})
service = lines({"service"})
area_of = lambda pred: raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                                         if pred(e.get("tags", {})) and closed(e)])
parking = area_of(lambda t: t.get("amenity") == "parking" and "building" not in t)
lawn = area_of(lambda t: t.get("landuse") in ("grass", "meadow") or t.get("leisure") in ("park",) and t.get("landuse") != "forest")
# the Wupper: closed water polygons plus the outer rings of water multipolygons (stitched in order)
water = area_of(lambda t: t.get("natural") == "water")
for e in elems:
    if e.get("type") == "relation" and e.get("tags", {}).get("natural") == "water":
        pts = []
        for mbr in e.get("members", []):
            if mbr.get("role") == "outer" and mbr.get("geometry"):
                pts += mbr["geometry"]
        if len(pts) > 3:
            water |= raster(lambda d: d.polygon(to_cell(pts), fill=1))
stream = raster(lambda d: [d.line(to_cell(e["geometry"]), fill=1, width=1) for e in osm_p
                           if e.get("tags", {}).get("waterway") in ("stream", "ditch") and e.get("tags", {}).get("layer", "0") != "-1"])
river_line = raster(lambda d: [d.line(to_cell(e["geometry"]), fill=1, width=it_(18 * CM)) for e in osm_p
                               if e.get("tags", {}).get("waterway") == "river" and e.get("tags", {}).get("name") == "Wupper"])
if water.sum() < 0.5 * river_line.sum():
    print("water polygon missing -> river line buffer"); water |= river_line
print("water cells", int(water.sum()), "lawn", int(lawn.sum()), "paths", int(foot.sum()), "roads", int((road | service).sum()))
bld_ids = []
for e in osm_p:
    t = e.get("tags", {})
    if "building" in t and closed(e):
        pg = Polygon(list(zip(*local_xy(e["geometry"])))).buffer(0)
        if pg.area > 0 and pg.intersects(frame_box) and pg.intersection(frame_box).area / pg.area >= 0.5:
            bld_ids.append(e["id"])
obld = raster(lambda d: [d.polygon(to_cell(byid[i]["geometry"]), fill=1) for i in bld_ids])
print("buildings", bld_ids)

# ------------------------------------------------------------------ bridge geometry (measured, see docstring)
a0, a2, a4 = B["arch_coef"]; US = B["arch_spring_u"]
zi = lambda u: a0 + a2 * np.asarray(u, float) ** 2 + a4 * np.asarray(u, float) ** 4
dzi = lambda u: 2 * a2 * np.asarray(u, float) + 4 * a4 * np.asarray(u, float) ** 3
def depth(u):
    au = np.abs(np.asarray(u, float))
    return B["rib_depth"] * np.clip(1.0 - (au - 62.0) / (US - 62.0) * 0.7, 0.3, 1.0)
ze = lambda u: zi(u) + depth(u) * np.sqrt(1 + dzi(u) ** 2)
ribv = lambda z: np.maximum(3.7, B["rib_v_crown"] + B["rib_v_slope"] * (B["rib_z_crown"] - np.asarray(z, float)))
lv0, lz0, lv1, lz1 = B["tower_leg_v"]
legv = lambda z: np.maximum(B["girder_v"], lv0 + (np.asarray(z, float) - lz0) * (lv1 - lv0) / (lz1 - lz0))
ZDT = B["deck_top"]; ZGB = B["girder_bottom"]; GV = B["girder_v"]; PAN = B["panel"]
kdeck = int(kof(ZDT - 0.01))                 # deck surface layer (top at 205.6 m)
kgb = int(kof(ZGB))                          # lowest layer of the girder bottom chord
print("deck layer", kdeck, "girder bottom layer", kgb, "girder", kdeck - kgb + 1, "plates")

# ------------------------------------------------------------------ LiDAR per column (vegetation only)
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
lu, lv_, lz = L[:, 0], L[:, 1], L[:, 2]
hagL = lz - G0[li, lj]; multi = L[:, 5] > 1; cls = L[:, 3]
env = (np.abs(lv_) < GV + 2.0) & (lz > ZGB - 2.0)                                   # deck
for uc in (-82.25, 82.25):
    env |= (np.abs(lu - uc) < 9.8) & (np.abs(lv_) < legv(lz) + 2.0)                 # towers
au_ = np.abs(lu)
env |= (au_ < US + 2) & (lz > zi(np.minimum(au_, US)) - 2.0) & (np.abs(lv_) < ribv(lz) + 2.2)   # arch, posts, stairs
isv = ((cls == 1) | ((cls == 20) & multi)) & (hagL > 1.0) & ~env
isb = (cls == 20) & ~multi & (hagL > 1.0) & ~env
colL = li * NY + lj
vdsm = np.full(NX * NY, -np.inf); np.maximum.at(vdsm, colL[isv], lz[isv]); vdsm = vdsm.reshape(NX, NY)
nv = np.bincount(colL[isv], minlength=NX * NY).reshape(NX, NY)
nb = np.bincount(colL[isb], minlength=NX * NY).reshape(NX, NY)
zb90 = np.full(NX * NY, np.nan)
if isb.any():
    o = np.argsort(colL[isb]); cs = colL[isb][o]; zs = lz[isb][o]
    st = np.r_[0, np.nonzero(np.diff(cs))[0] + 1, len(cs)]
    for a, b in zip(st[:-1], st[1:]):
        zb90[cs[a]] = np.percentile(zs[a:b], 90)
zb90 = zb90.reshape(NX, NY)
print("veg pts", int(isv.sum()), "bridge env pts", int(env.sum()))

# ------------------------------------------------------------------ terrain and water
G = G0.copy()
wat = water & (G < 102.0)
wl = float(np.median(G[wat])) if wat.any() else 98.0
G = np.where(wat, np.minimum(G, wl + 0.2), G)
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
kB = int(kof(ZCUT))
terrain = (K < kG[..., None]) & (K >= kB)
need = top_of(terrain) < kB
terrain[need, kB] = True
surf_k = top_of(terrain)
ground_z = Z0 + (surf_k + 1) * H
print("water level", wl, "kB", kB, "ground", G.min(), G.max())

# ------------------------------------------------------------------ steel: voxel line drawing
steel = np.zeros((NX, NY, NZ), bool)
sid = np.zeros((NX, NY, NZ), np.uint8)       # 1 deck girder 2 arch 3 tower 4 post 5 bracing 6 railing 7 stairs
def put(i, j, k, part):
    i = np.atleast_1d(i); j = np.atleast_1d(j); k = np.atleast_1d(k)
    ok = (i >= 0) & (i < NX) & (j >= 0) & (j < NY) & (k >= kB) & (k < NZ)
    steel[i[ok], j[ok], k[ok]] = True
    sid[i[ok], j[ok], k[ok]] = np.where(sid[i[ok], j[ok], k[ok]] == 0, part, sid[i[ok], j[ok], k[ok]])
def seg(p0, p1, part, nk=1, nj=1, ni=1):
    """stud-connected voxel line from p0 to p1 (u, v, z in metres): every pair of consecutive plate layers shares a
    stud column, because at each layer change the cells before and after the change go into both layers"""
    p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    n = int(max(abs(p1[0] - p0[0]) / S, abs(p1[1] - p0[1]) / S, abs(p1[2] - p0[2]) / H) * 6) + 2
    t = np.linspace(0, 1, n)[:, None]; P = p0 + t * (p1 - p0)
    ii, jj, kk = cu(P[:, 0]), cv(P[:, 1]), kof(P[:, 2])
    cells = set(zip(ii.tolist(), jj.tolist(), kk.tolist()))
    ch = np.nonzero((np.diff(ii) != 0) | (np.diff(jj) != 0) | (np.diff(kk) != 0))[0]
    for a in ch:
        cells.add((int(ii[a]), int(jj[a]), int(kk[a + 1]))); cells.add((int(ii[a + 1]), int(jj[a + 1]), int(kk[a])))
        for kx in (int(kk[a]), int(kk[a + 1])):                     # diagonal step in u and v: keep the run 4-connected
            cells.add((int(ii[a + 1]), int(jj[a]), kx))
    c = np.array(sorted(cells))
    for dk in range(nk):
        for dj in range(nj):
            for di in range(ni):
                put(c[:, 0] + di, c[:, 1] + dj, c[:, 2] + dk, part)
def hbar(u0, u1, w0, w1, z, part, nk=2):
    """horizontal member, nk plates thick (seams of the two plate layers are staggered by bricks.py)"""
    seg((u0, w0, z), (u1, w1, z), part, nk=nk)

uL, uR = XA, XA + NX * S
# deck girder: two lattice planes at |v| = 4.3 m, bottom chord 2 plates, X-lattice + verticals every 7.5 m,
# top chord + deck slab, floor beams and bottom cross beams at the panel points
zb_lo = Z0 + (kgb + 0.5) * H; zw_lo = Z0 + (kgb + 2.5) * H; zw_hi = Z0 + (kdeck - 3 + 0.5) * H
for sgn in (-1, 1):
    w = sgn * GV
    hbar(uL, uR, w, w, zb_lo, 1)                                         # bottom chord (layers kgb, kgb+1)
    hbar(uL, uR, w, w, Z0 + (kdeck - 2 + 0.5) * H, 1)                    # top chord (kdeck-2, kdeck-1)
    nmin, nmax = int(np.floor(uL / PAN)) - 1, int(np.ceil(uR / PAN)) + 1
    for n_ in range(nmin, nmax + 1):
        ua, ub = n_ * PAN, (n_ + 1) * PAN
        seg((ua, w, zw_lo), (ua, w, zw_hi), 1)                           # vertical
        if n_ % 2 == 0:                                                  # alternating diagonals (the real web is a
            seg((ua, w, zw_lo), (ub, w, zw_hi), 1)                       # fine X-lattice; at 1:150 one diagonal per
        else:                                                            # 7.5 m panel reads better)
            seg((ua, w, zw_hi), (ub, w, zw_lo), 1)
for n_ in range(int(np.floor(uL / PAN)) - 1, int(np.ceil(uR / PAN)) + 2):
    hbar(n_ * PAN, n_ * PAN, -GV, GV, zb_lo - H, 5, nk=1)               # cross beams under the bottom chord
jdeck = np.arange(cv(-GV - 0.4), cv(GV + 0.4) + 1)
for j_ in jdeck:                                                         # deck slab (2 plates)
    put(np.arange(NX), np.full(NX, j_), np.full(NX, kdeck - 1), 1)
    put(np.arange(NX), np.full(NX, j_), np.full(NX, kdeck), 1)
krail = kdeck + 1                                                        # railing on both edges (1 plate)
for j_ in (jdeck[0], jdeck[-1]):
    put(np.arange(NX), np.full(NX, j_), np.full(NX, krail), 6)

# arch ribs: per stud column a lower and an upper chord band (vertical thickness >= slope step + 2 plates, so that
# neighbouring columns overlap by >= 1 plate), N-lattice with radial members at the 7.5 m panel points, ribs leaning
# inwards (|v| from the laser), cross struts between the ribs at every panel point of the upper chord
nrib = 0
brace_u = []
for i_ in range(NX):
    u = UC[i_]
    if abs(u) > US + 0.3 * S:
        continue
    uu = np.clip(u, -US, US)
    z_lo, z_hi = float(zi(uu)), float(ze(uu))
    tv = max(2 * H, abs(float(dzi(uu))) * S + 2 * H)
    for k_ in range(kof(z_lo - 0.25 * H), kof(z_hi) + 1):
        zc = Z0 + (k_ + 0.5) * H
        lo_c = (zc >= z_lo - 0.5 * H) & (zc <= z_lo + tv)
        hi_c = (zc <= z_hi + 0.5 * H) & (zc >= z_hi - tv)
        if not (lo_c or hi_c):
            continue
        for sgn in (-1, 1):
            j_ = int(cv(sgn * ribv(zc))); jb = int(cv(sgn * ribv(zc - H)))
            put(i_, j_, k_, 2); nrib += 1
            if jb != j_:                                                 # lean step: bond both columns in this layer
                put(i_, jb, k_, 2)
for n_ in range(-int(US // PAN), int(US // PAN) + 1):
    ua = n_ * PAN
    if abs(ua) > US - 2.0:
        continue
    ub = ua + (PAN if ua >= 0 else -PAN)
    ub = float(np.clip(ub, -US + 1.0, US - 1.0))
    for sgn in (-1, 1):
        zl, zh = float(zi(ua)) + 0.6, float(ze(ua)) - 0.6
        seg((ua, sgn * ribv(zl), zl), (ua, sgn * ribv(zh), zh), 2)                  # radial (vertical) member
        zl2 = float(zi(ub)) + 0.6
        seg((ua, sgn * ribv(zh), zh), (ub, sgn * ribv(zl2), zl2), 2)               # diagonal towards the springing
    if abs(ua) > 18:
        brace_u.append(ua)                                                          # wind bracing, see below
print("arch rib voxels", nrib)
# wind bracing between the ribs: two plates resting on the top of both upper chords (so each end sits on rib studs)
for ua in brace_u:
    i_ = int(cu(ua))
    if not (0 <= i_ < NX):
        continue
    col = steel[i_] & (sid[i_] == 2)
    tops_ = [int(np.nonzero(col[j_])[0].max()) for j_ in range(NY) if col[j_].any()]
    if not tops_:
        continue
    kt_ = max(tops_) + 1
    js = np.nonzero(col.any(1))[0]
    for j_ in range(int(js.min()), int(js.max()) + 1):
        put(i_, j_, kt_, 5); put(i_, j_, kt_ + 1, 5)
# gap between arch crown and deck girder near the crown: short verticals; posts (Pendelstützen) further out
for ua in (-15.0, -7.5, 0.0, 7.5, 15.0):
    for sgn in (-1, 1):
        z0_ = float(ze(ua)) - 0.4
        if ZGB - z0_ > 0.3:
            seg((ua, sgn * ribv(z0_), z0_), (ua, sgn * GV, ZGB + 0.2), 4)
for ua0 in B["posts_u"]:
    for ua in (-ua0, ua0):
        z0_ = float(ze(ua)) - 0.4
        for sgn in (-1, 1):
            seg((ua, sgn * ribv(z0_), z0_), (ua, sgn * GV, ZGB + 0.2), 4)
        zm_ = 0.5 * (z0_ + ZGB)
        hbar(ua, ua, -ribv(zm_), ribv(zm_), zm_, 5)

# towers at the springings: four legs (|v| from the laser), horizontal struts, X-bracing in all four faces
conc = np.zeros((NX, NY, NZ), bool)
def gz_at(u, w):
    return float(G[int(np.clip(cu(u), 0, NX - 1)), int(np.clip(cv(w), 0, NY - 1))])
for s_u in (-1, 1):
    ul = [s_u * x for x in B["tower_u"]]
    feet = [(a, sgn) for a in ul for sgn in (-1, 1)]
    gmax = max(gz_at(a, sgn * legv(130.0)) for a, sgn in feet)
    zbase = gmax + 1.0
    levels = [zbase] + [z for z in B["tower_struts"] if z > zbase + 3.0] + [ZGB - 0.3]
    for a, sgn in feet:                                                  # legs + concrete pedestals
        g_ = gz_at(a, sgn * legv(gmax))
        zf = g_ + 0.6
        zk_ = lz0 + (GV - lv0) * (lz1 - lz0) / (lv1 - lv0)            # knee: the leg reaches the girder plane
        seg((a, sgn * legv(zf), zf), (a, sgn * GV, zk_), 3)
        seg((a, sgn * GV, zk_), (a, sgn * GV, ZGB - 0.2), 3)
        ic, jc = int(cu(a)), int(cv(sgn * legv(zf)))
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                i_, j_ = ic + di, jc + dj
                if 0 <= i_ < NX and 0 <= j_ < NY:
                    conc[i_, j_, max(kB, surf_k[i_, j_] - 1):kof(zf) + 1] = True
    for z in levels[:-1]:
        for sgn in (-1, 1):
            hbar(ul[0], ul[1], sgn * legv(z), sgn * legv(z), z, 3)       # struts in the long faces
        for a in ul:
            hbar(a, a, -legv(z), legv(z), z, 3)                          # struts in the cross faces
    for za, zb in zip(levels[:-1], levels[1:]):
        for sgn in (-1, 1):
            seg((ul[0], sgn * legv(za), za), (ul[1], sgn * legv(zb), zb), 3)
            seg((ul[1], sgn * legv(za), za), (ul[0], sgn * legv(zb), zb), 3)
        for a in ul:
            seg((a, -legv(za), za), (a, legv(zb), zb), 3)
            seg((a, legv(za), za), (a, -legv(zb), zb), 3)
    # arch springing bearings: concrete blocks from the ground up to the rib feet
    for sgn in (-1, 1):
        zs = float(zi(US))
        ic, jc = int(cu(s_u * US)), int(cv(sgn * ribv(zs)))
        for di in (-1, 0, 1):
            for dj in (-1, 0, 1):
                i_, j_ = ic + di, jc + dj
                if 0 <= i_ < NX and 0 <= j_ < NY:
                    conc[i_, j_, max(kB, surf_k[i_, j_] - 1):kof(zs - 0.2) + 1] = True
    print("tower", s_u, "base", round(zbase, 1), "levels", [round(z, 1) for z in levels])
conc &= ~steel
# Brückensteig (guided climb on the Solingen half of the arch, OSM ways 1317078668 / 1523064048): treads on the
# upper chord, coloured later
steel_top = steel & ~np.pad(steel[:, :, 1:], ((0, 0), (0, 0), (0, 1)))
stairs = steel_top & (sid == 2) & (U2 < -8.0)[..., None] & (U2 > -US + 3)[..., None] & (ZC > ze(np.clip(U2, -US, US))[..., None] - 1.6)
print("steel voxels", int(steel.sum()), "concrete", int(conc.sum()), "stair treads", int(stairs.sum()))

# ------------------------------------------------------------------ train (stylised two-car railcar on the deck)
tr_code = {}
TRV = B.get("tracks_v", [-1.8, 1.8])[0]                              # the train runs on the front track
jt = int(cv(TRV)); jt0, jt1 = jt - 1, jt + 1                         # 3 studs wide
tu0 = B.get("train_u", -8.0); tlen = 35
it0 = int(cu(tu0)) - tlen // 2
for n_ in range(tlen):
    i_ = it0 + n_
    if not (0 <= i_ < NX):
        continue
    end = n_ in (0, tlen - 1); mid = n_ == tlen // 2
    for j_ in range(jt0, jt1 + 1):
        for dk in range(9):
            k_ = kdeck + 1 + dk
            if dk == 0:
                c = 0 if (n_ % 6 in (1, 2, 4) or mid or end) else -1     # bogies, gangway foot
                if c < 0:
                    continue
            elif dk >= 7:
                c = 71 if not end else 4                                 # roof
                if dk == 8 and (end or j_ != jt):
                    continue
            elif end:
                c = 0 if (dk in (4, 5) and j_ == jt) else 4              # red front with windscreen
            elif dk in (4, 5):
                c = 0 if (n_ % 3 != 0) else 15                           # window band
            elif dk == 1:
                c = 4 if not mid else 0
            else:
                c = 15 if not mid else 0
            if mid and dk > 0:
                c = 0                                                    # gangway between the cars
            tr_code[(i_, j_, k_)] = c

# ------------------------------------------------------------------ buildings (two small huts in the park)
bm = obld & (G > wl + 0.5)
bh = np.where(bm & (nb >= 1), np.nan_to_num(zb90, nan=0) - G, np.nan)
hut_h = float(np.clip(np.nanmedian(bh) if np.isfinite(bh).any() else 3.0, 2.4, 5.0))
ktopb = np.where(bm, kof(G + hut_h), -1)
hut = bm[..., None] & (K >= kG[..., None]) & (K <= ktopb[..., None])
print("huts", int(bm.sum()), "cells, height", round(hut_h, 1))

# ------------------------------------------------------------------ occupancy
solid = terrain | steel | conc | hut
for (i_, j_, k_), c in tr_code.items():
    solid[i_, j_, k_] = True
edge_m = ndi.distance_transform_edt(np.pad(np.ones((NX, NY), bool), 1))[1:-1, 1:-1] / CM

# ------------------------------------------------------------------ photo colours
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
# steel colour: median photo colour of mesh samples on the towers and the girder sides
probe = np.zeros((NX, NY, NZ), bool)
probe[:, :, kgb:kdeck - 2] = steel[:, :, kgb:kdeck - 2] & (sid[:, :, kgb:kdeck - 2] == 1)
probe |= steel & (sid == 3)
pm = probe & hastex
steel_rgb = np.median(RGB[pm].astype(float), 0) if pm.sum() > 20 else np.array([90, 80, 75.0])
STEEL = nearest(steel_rgb, [72, 308, 70])
print("steel photo median", steel_rgb.round(), "->", LEGO[STEEL][0])

# ------------------------------------------------------------------ trees (laser CHM, summer colours)
chm = ndi.median_filter(np.where(np.isfinite(vdsm), vdsm - G, 0.0), size=3)
steel2d = steel.any(2) | conc.any(2)
kst_min = np.where(steel2d, np.argmax(steel | conc, 2), NZ)
near_steel = ndi.binary_dilation(steel2d, iterations=it_(5 * CM))
clear = ndi.binary_dilation(bm, iterations=1) | wat | ndi.binary_dilation(road | service | parking, iterations=1)
vegmask = (chm > 3.0) & (nv >= 2) & ~clear
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=1), iterations=1) & ~clear
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.6 * CM)
tops = vegmask & (chs == ndi.maximum_filter(chs, size=7)) & (chs > 4.0)          # tree tops >= 4 studs apart
block = ndi.binary_dilation(tops, structure=np.ones((7, 7), bool))
cand = np.argwhere(vegmask & (chs > 4.0) & ~block)
for i_, j_ in cand[np.argsort(-chs[cand[:, 0], cand[:, 1]], kind="stable")]:
    if not block[i_, j_]:
        tops[i_, j_] = True; block[max(i_ - 3, 0):i_ + 4, max(j_ - 3, 0):j_ + 4] = True
markers, ntree = ndi.label(tops)
_, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
seg_t = np.where(vegmask, markers[ni, nj], 0)
bnd = np.zeros_like(seg_t, bool)
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    bnd |= np.roll(seg_t, (dx, dy), (0, 1)) != seg_t
dist_b = ndi.distance_transform_edt(~bnd) / CM
crown = np.zeros((NX, NY, NZ), bool); tree_id = np.zeros((NX, NY, NZ), np.int32)
trunk = np.zeros((NX, NY, NZ), bool)
isvv = isv & (lz > G0[li, lj] + 1.0)
segv = seg_t[li[isvv], lj[isvv]]; zv = lz[isvv]
order = np.argsort(segv); segv_s = segv[order]; zv_s = zv[order]
bounds = np.searchsorted(segv_s, np.arange(ntree + 2))
# keep-out zone around the steel: 3 studs sideways, 6 plates under any steel voxel of the column neighbourhood
steel_d = ndi.binary_dilation(steel | conc, structure=np.ones((13, 13, 1), bool), iterations=1)   # 7 m
steel_below = np.zeros((NX, NY, NZ), bool)                      # cells within 8 plates under / 3 plates over steel
for dk in range(-3, 9):
    if dk >= 0:
        steel_below[:, :, :NZ - dk] |= steel_d[:, :, dk:]
    else:
        steel_below[:, :, -dk:] |= steel_d[:, :, :NZ + dk]
tree_col = {}; why = {}
objs = ndi.find_objects(seg_t); mobjs = ndi.find_objects(markers)
for t in range(1, ntree + 1):
    sl = objs[t - 1] if t - 1 < len(objs) else None
    if sl is None:
        continue
    cells = np.argwhere(seg_t[sl] == t) + [sl[0].start, sl[1].start]
    if len(cells) < 3:
        why["small"] = why.get("small", 0) + 1; continue
    mc = np.argwhere(markers[mobjs[t - 1]] == t) + [mobjs[t - 1][0].start, mobjs[t - 1][1].start]
    ti, tj = np.round(mc.mean(0)).astype(int)
    if edge_m[ti, tj] < 4.0:                                        # no palisade of trunks along the cut edges
        why["edge"] = why.get("edge", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = vdsm[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < 4.0:
        why["low"] = why.get("low", 0) + 1; continue
    Rm = np.clip(np.sqrt(len(cells) / np.pi) / CM * 1.15, 2.0, 0.35 * hgt + 2.0)
    zz = zv_s[bounds[t]:bounds[t + 1]]
    dc = float(np.clip(0.55 * hgt, 4.0, 14.0))                          # crown depth (a canopy, not pillars)
    base = max(np.percentile(zz, 10) if len(zz) > 20 else gt, zt - dc, gt + 2.0)
    tree_col[t] = np.median(topcol[cells[:, 0], cells[:, 1]], 0)
    zm = 0.5 * (base + zt); a = zt - zm
    for (ci_, cj_) in cells:
        rr = np.hypot(ci_ - ti, cj_ - tj) / CM / Rm
        if rr >= 1.0 or edge_m[ci_, cj_] < 1.3 or clear[ci_, cj_]:
            continue
        f = (1 - rr ** 2.4) ** (1 / 2.4)
        top_c = min(vdsm[ci_, cj_] + 0.4, zm + a * f)
        gl = ground_z[ci_, cj_]                                       # on the downhill side the crown hangs lower
        bot_c = max(min(zm - a * f * 0.8, gl + 0.45 * (top_c - gl)), gl + 2.0)
        top_c -= 0.6 * max(0.0, 1.0 - dist_b[ci_, cj_] / 2.0)
        if top_c - bot_c < 0.9:
            continue
        k0 = max(kof(bot_c), surf_k[ci_, cj_] + 2); k1 = kof(top_c)
        if k1 >= k0:
            crown[ci_, cj_, k0:k1 + 1] = True; tree_id[ci_, cj_, k0:k1 + 1] = t
n_before = np.bincount(tree_id[crown].ravel(), minlength=ntree + 1)
crown &= ~solid & ~steel_below
tree_id[~crown] = 0
n_after = np.bincount(tree_id[crown].ravel(), minlength=ntree + 1)
cut_t = np.nonzero((n_before > 0) & (n_after < 0.7 * n_before))[0]        # trees cut by the keep-out zone: drop whole
drop = np.isin(tree_id, cut_t) & crown
crown[drop] = False; tree_id[drop] = 0
print("trees dropped near the steel", len(cut_t))
alive = set(np.unique(tree_id[crown]).tolist()) - {0}
for t in list(tree_col):
    if t not in alive:
        tree_col.pop(t); why["cleared"] = why.get("cleared", 0) + 1
# trunk under the crown cell nearest to the tree centre; the crown is closed down to its lowest layer in that column
for t in tree_col:
    cc_ = np.argwhere((tree_id == t).any(2))
    mc = np.argwhere(markers == t)
    c0 = np.round(mc.mean(0)).astype(int) if len(mc) else cc_[0]
    i_, j_ = cc_[np.argmin(np.hypot(cc_[:, 0] - c0[0], cc_[:, 1] - c0[1]))]
    kc = int(np.nonzero(tree_id[i_, j_] == t)[0].min())
    klow = max(int(np.nonzero((tree_id == t).any((0, 1)))[0].min()), surf_k[i_, j_] + 2)
    if klow < kc:
        fill = np.zeros(NZ, bool); fill[klow:kc] = True; fill &= ~solid[i_, j_] & ~steel_below[i_, j_]
        if fill[klow:kc].all():
            crown[i_, j_, fill] = True; tree_id[i_, j_, fill] = t; kc = klow
    if kc > surf_k[i_, j_] + 1:
        trunk[i_, j_, surf_k[i_, j_] + 1:kc] = True
trunk &= ~solid
print(why)
print("trees", len(tree_col), "of", ntree, "crown voxels", int(crown.sum()))
paved_any = road | foot | parking | service
bushcol = (~(seg_t > 0)) & ~bm & ~paved_any & ~wat & (LOWVEG >= 2) & (chm > 0.6) & (edge_m >= 0.75) & ~near_steel
bushcol = ndi.binary_opening(bushcol, iterations=1)
bhh = np.clip(chm, 0.5, 1.5)
bush = bushcol[..., None] & (K > surf_k[..., None]) & (K <= (surf_k + np.round(bhh / H)).astype(int)[..., None])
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
air = airmap(solid)
exp_side = air["xp"] | air["xm"] | air["yp"] | air["ym"]
exp_top = air["zp"]
exposed = exp_side | exp_top
sk = surf_k[..., None]

# ------------------------------------------------------------------ terrain (summer)
gy_, gx_ = np.gradient(G); slope = np.hypot(gx_, gy_) / S
under = vegmask | (chm > 2.0)
h_t, s_t, v_t = hsv(topcol)
green_ph = (h_t > 55) & (h_t < 170) & (s_t > 0.12)
meadow = pick([10, 2, 330], [6, 4, 1.0], blot2)
meadow = np.where(noise2d < 0.006, 14, np.where(noise2d > 0.996, 15, meadow))
forest_floor = np.where(blot2 < 0.75, 288, np.where(blot2 < 0.92, 308, 28))
rock = (slope > 1.2) & ~under
gcol = np.where(under, forest_floor, np.where(lawn | green_ph, meadow, np.where(v_t > 0.45, 28, meadow)))
gcol = np.where(rock, pick([72, 71, 28], [5, 3, 2], blot2f), gcol)
gkind = np.full((NX, NY), SOLID, np.uint8)
pth = foot & ~wat & ~bm
gcol = np.where(pth, pick([19, 28, 19], [5, 2, 1], blot2f), gcol); gkind[pth] = TILE
rd = (road | service | parking) & ~wat & ~bm
gcol = np.where(rd, np.where(noise2d < 0.05, 71, 72), gcol); gkind[rd] = TILE
gcol = np.where(stream & ~wat, 272, gcol)
wcol = np.where(blot2f < 0.12, 1, np.where(noise2d < 0.015, 151, 272))           # the Wupper: dark blue, some ripples
gcol = np.where(wat, wcol, gcol); gkind[wat] = TILE
ter = terrain
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
border = ((I2 == 0) | (I2 == NX - 1) | (J2 == 0) | (J2 == NY - 1))[..., None]
inner_step = ter & exp_side & ~border & (K < sk - 1)
code[inner_step] = np.broadcast_to(np.where(wat, 28, gcol)[..., None], code.shape)[inner_step]
kind[inner_step] = SOLID; mat[inner_step] = M_TERR
# cut faces: soil band, then Bergisch greywacke and slate layers (artistic)
cut = ter & exp_side & border & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.06 + J2 * 0.05) * 2.0 + np.sin(J2 * 0.04 + 1.0) * 2.5)[..., None]
band = np.floor(K + wave).astype(int) % 23
strata = np.select([band < 4, band < 11, band < 13, band < 19], [72, 71, 28, 72], 308)
strata = np.where((band >= 4) & (band < 11) & (noise < 0.08), 151, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.35, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ steel, concrete, huts, train
code[steel] = STEEL; kind[steel] = SOLID; mat[steel] = M_STEEL
deck_top = steel & (sid == 1) & (K == kdeck) & exp_top
inner_deck = (J2 > jdeck[0]) & (J2 < jdeck[-1])
code[deck_top & inner_deck[..., None]] = 71; kind[deck_top] = TILE    # light ballast bed (photo mesh: light grey)
code[deck_top & ~inner_deck[..., None]] = STEEL
for tv_ in B.get("tracks_v", [-1.8, 1.8]):                            # two tracks (OSM ways 14265683, 61479855)
    sel = deck_top & (J2 == int(cv(tv_)))[..., None]
    code[sel] = 72
rail_top = steel & (sid == 6) & exp_top
kind[rail_top] = TILE
code[stairs] = 71; kind[stairs] = TILE                                # Brückensteig treads (galvanised steps)
code[conc] = 71; kind[conc] = SOLID; mat[conc] = M_CONC
code[conc & exp_top & ~np.pad(steel[:, :, 1:], ((0, 0), (0, 0), (0, 1)))] = 151
if bm.any():
    hs = hut & ~ter
    rc = nearest(np.median(topcol[bm], 0), [72, 0, 70, 320, 71, 28, 308])
    code[hs] = 84 if rc in (70, 320) else 19; mat[hs] = M_FAC; kind[hs] = SOLID
    roof = hs & (K == ktopb[..., None])
    code[roof] = rc; mat[roof] = M_ROOF
for (i_, j_, k_), c in tr_code.items():
    code[i_, j_, k_] = c; kind[i_, j_, k_] = SOLID; mat[i_, j_, k_] = M_TRAIN
    if k_ == kdeck + 9 or (k_ == kdeck + 8 and (i_ - it0 in (0, tlen - 1) or j_ != jt)):
        kind[i_, j_, k_] = TILE

# ------------------------------------------------------------------ vegetation (summer: one colour per tree)
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
air2 = airmap(occ)
TREEPAL = [288, 2, 10, 330, 28]
for t, cc in tree_col.items():
    hh, ss, vv = hsv(cc)
    base_c = 288 if vv < 0.24 else (10 if (vv > 0.42 and ss > 0.25) else (330 if hh < 70 and ss > 0.2 else 2))
    rt = rng.random()
    base_c = 288 if rt < 0.08 else (330 if rt > 0.97 else base_c)
    sel = crown & (tree_id == t)
    code[sel] = base_c
    tp = sel & air2["zp"] & (noise < 0.18)
    code[tp] = {288: 2, 2: 10, 10: 27, 330: 10, 28: 330}.get(base_c, 10)       # sunlit specks on the crown top
kind[crown] = SOLID
ktop_c = top_of(crown)
leaf = crown & (K == ktop_c[..., None]) & tops[..., None]
kind[leaf] = LEAF
bc = pick([2, 288, 10, 330], [5, 3, 2, 1], blotch((NX, NY, NZ), (2.0, 2.0, 4.0)))
code[bush] = bc[bush]; kind[bush] = LEAF

# ------------------------------------------------------------------ interior
exposed2 = air2["xp"] | air2["xm"] | air2["yp"] | air2["ym"] | air2["zp"]
kind[occ & ~exposed2 & (kind == AIR)] = HIDDEN
kind[occ & ~exposed2 & np.isin(kind, [SOLID, LEAF]) & ~np.isin(mat, [M_STEEL, M_TRAIN])] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID
code[~occ] = -1; kind[~occ] = AIR

# ------------------------------------------------------------------ plinth + nameplate (front = SSW, park side)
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
inside2 = np.zeros((NX2, NY2), bool); inside2[MW:MW + NX, MS:MS + NY] = True
kind2[inside2, PL - 1] = HIDDEN
FONT = {
    "B": ["1111.", "1...1", "1...1", "1111.", "1...1", "1...1", "1111."],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "G": [".111.", "1...1", "1....", "1.111", "1...1", "1...1", ".111."],
    "K": ["1...1", "1..1.", "1.1..", "11...", "1.1..", "1..1.", "1...1"],
    "M": ["1...1", "11.11", "1.1.1", "1.1.1", "1...1", "1...1", "1...1"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "T": ["11111", "..1..", "..1..", "..1..", "..1..", "..1..", "..1.."],
    "Ü": [".1.1.", ".....", "1...1", "1...1", "1...1", "1...1", ".111."],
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

bm2 = np.zeros((NX, NY), bool)
sid2 = np.zeros((NX2, NY2, NZ2), np.uint8); sid2[MW:MW + NX, MS:MS + NY, PL:] = sid[:, :, kB:]
np.savez_compressed(out, sid=sid2, code=code2, kind=kind2, mat=mat2, plinth=PL, seg=seg_t, foot=np.ones((NX, NY), bool),
                    origin=np.array([MW, MS, kmin]), cfg=json.dumps(cfg), z_cut=ZCUT, bm=bm2, steel_rgb=steel_rgb)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

"""Stage B (Hohenzollernbrücke, Köln): raw voxel grid -> LEGO voxel model of the railway bridge over the Rhine.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (water, paths, deck)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks)
  LEAF   tree crown top (round plates)       LETTER nameplate glyph tile
mat: 1 terrain 3 facade 2 roof 5 vegetation 6 plinth 7 cut 8 letter 13 steel 14 stone 15 train/ship 16 locks 17 statues

Scale 1 stud = 2.0 m (1:250), plate = 0.8 m. The grid is turned -2.0 deg: u runs along the bridge from the Altstadt
(u < 0, west, Hauptbahnhof side) to Deutz (u > 0, east), v across (v < 0 = south = front, the side with the love
locks and the Rheinboulevard). Origin = centre of the middle arch (between the two river piers).

The steel structure is built from measured figures (pipeline/config.json "bridge", fitted to the 3D-Messdaten, see
work/ana_bridge.py): three tied truss arches per track pair, top chords z = a - b (u - c)^2 (rms 1-3 cm),
lower chords fitted the same way, six truss planes (three bridges side by side, two planes each), deck top 54.2 m,
river piers at u = -84.5 / +84.8 m. Every member is a stud-connected voxel line (see seg()).
DGM1 gives the banks and ramps, OSM the Rhine, promenades, roads and buildings, the laser CHM the trees.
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
M_STEEL, M_CONC, M_TRAIN, M_LOCK, M_STAT = 13, 14, 15, 16, 17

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

G0, RGB, NS, MESH = v["G"], v["rgb"], v["n"], v["mesh"]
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
blot2 = blotch((NX, NY), 1.6); blot2f = blotch((NX, NY), 0.6)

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

def lab(c):
    c = np.asarray(c, float) / 255.0
    c = np.where(c > 0.04045, ((c + 0.055) / 1.055) ** 2.4, c / 12.92)
    X = c @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])
    X = X / np.array([0.9505, 1.0, 1.089])
    f = np.where(X > 0.008856, np.cbrt(X), 7.787 * X + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], -1)

def nearest_lab(rgbv, cands):
    """closest LEGO colour in CIELAB (Delta E 76) - used for the few material colours (steel, stone, facades)"""
    d = [np.sum((lab(rgbv) - lab(LEGO[c][1])) ** 2) for c in cands]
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
WIDTH = {"footway": 2.5, "path": 2.0, "steps": 2.5, "track": 2.8, "service": 4.0, "unclassified": 5.0, "living_street": 5.0,
         "residential": 6.0, "tertiary": 7.0, "secondary": 9.0, "primary": 10.0, "pedestrian": 5.0, "cycleway": 2.5,
         "primary_link": 6.0, "secondary_link": 6.0, "trunk": 12.0}
def lines(kinds):
    def f(d):
        for e in osm_p:
            t = e.get("tags", {}); hw = t.get("highway")
            if hw in kinds and t.get("tunnel") not in ("yes", "building_passage") and t.get("area") != "yes" \
                    and t.get("layer", "0") in ("0", "-1") and t.get("bridge") is None:
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(WIDTH[hw] * CM))))
    return raster(f)
foot = lines({"footway", "path", "steps", "pedestrian", "cycleway", "track"})
road = lines({"unclassified", "residential", "tertiary", "secondary", "primary", "living_street", "primary_link",
              "secondary_link", "trunk"})
service = lines({"service"})
area_of = lambda pred: raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in osm_p
                                         if pred(e.get("tags", {})) and closed(e)])
parking = area_of(lambda t: t.get("amenity") == "parking" and "building" not in t)
lawn = area_of(lambda t: t.get("landuse") in ("grass", "meadow") or t.get("leisure") in ("park",))
plaza = area_of(lambda t: t.get("highway") == "pedestrian" or t.get("area:highway") in ("footway", "pedestrian")
                or t.get("place") == "square")
bleach = area_of(lambda t: t.get("leisure") == "bleachers")               # Rheinboulevard steps (Deutz)
water = area_of(lambda t: t.get("natural") == "water")
for e in elems:
    if e.get("type") == "relation" and e.get("tags", {}).get("natural") == "water":
        pts = []
        for mbr in e.get("members", []):
            if mbr.get("role") == "outer" and mbr.get("geometry"):
                pts += mbr["geometry"]
        if len(pts) > 3:
            water |= raster(lambda d: d.polygon(to_cell(pts), fill=1))
rails = raster(lambda d: [d.line(to_cell(e["geometry"]), fill=1, width=1) for e in osm_p
                          if e.get("tags", {}).get("railway") in ("rail", "light_rail") and e.get("tags", {}).get("tunnel") != "yes"])
print("water cells", int(water.sum()), "lawn", int(lawn.sum()), "paths", int(foot.sum()), "roads", int((road | service).sum()),
      "plaza", int(plaza.sum()), "bleachers", int(bleach.sum()), "rails", int(rails.sum()))
bld_ids = []
for e in osm_p:
    t = e.get("tags", {})
    if "building" in t and closed(e) and t.get("building") not in ("train_station", "roof") and t.get("layer", "0") in ("0",):
        pg = Polygon(list(zip(*local_xy(e["geometry"])))).buffer(0)
        if pg.area > 40 and pg.intersects(frame_box) and pg.intersection(frame_box).area > 0.4 * pg.area:   # no cut slivers
            bld_ids.append(e["id"])
obld = raster(lambda d: [d.polygon(to_cell(byid[i]["geometry"]), fill=1) for i in bld_ids])
print("buildings", bld_ids)
statues = []
for e in elems:
    t = e.get("tags", {})
    if t.get("memorial") == "statue" and e.get("type") in ("node", "way"):
        g = [e] if e["type"] == "node" else e["geometry"]
        su, sv = local_xy(g)
        su, sv = float(np.mean(su)), float(np.mean(sv))
        if XA + 4 < su < XA + NX * S - 4 and YA + 4 < sv < YA + NY * S - 4:
            statues.append((su, sv, t.get("name", "Reiterstandbild")))
print("statues", [(round(a, 1), round(b, 1), c) for a, b, c in statues])

# ------------------------------------------------------------------ bridge geometry (measured, see docstring)
ARCH = B["arches"]
UA0, UA1 = ARCH[0]["u0"], ARCH[-1]["u1"]
ia0, ia1 = int(cu(UA0 + 0.5 * S)), int(cu(UA1 - 0.5 * S))
KD0 = int(kof(B["deck_bottom"] + 0.01)); KDT = int(kof(B["deck_top"] - 0.01))
KT0, KT1 = KDT + 1, KDT + 2                                   # tie girder band of every truss plane (2 plates)
ZTIE = Z0 + (KT1 + 1) * H                                     # top of the tie band
JP = [int(cv(w)) for w in B["planes_v"]]
JS_RAIL, JS_WALK, JS_FENCE = int(cv(-20.0)), int(cv(-18.0)), int(cv(-16.0))
JN_WALK, JN_RAIL = int(cv(20.0)), int(cv(22.0))
print("deck layers", KD0, KDT, "tie", KT0, KT1, "planes j", JP, "bridge i", ia0, ia1)

# ------------------------------------------------------------------ LiDAR per column (vegetation, buildings, statues)
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
lu, lv_, lz = L[:, 0], L[:, 1], L[:, 2]
hagL = lz - G0[li, lj]; multi = L[:, 5] > 1; cls = L[:, 3]
env = (np.abs(lv_) < 26.0) & (lz > 48.0) & (lu > UA0 - 6) & (lu < UA1 + 6)          # bridge
for pu in B["piers_u"]:
    env |= (np.abs(lu - pu) < 9.0) & (np.abs(lv_) < 30.0)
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
G = np.minimum(G0.copy(), B["deck_top"] + 0.2)               # ramps flush with the bridge deck
wl = B["water"]
wat = water & (G < wl + 2.5)
G = np.where(wat, np.minimum(G, wl + 0.2), G)
G = np.maximum(G, wl - 0.6)
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
kB = int(kof(ZCUT))
terrain = (K < kG[..., None]) & (K >= kB)
need = top_of(terrain) < kB
terrain[need, kB] = True
surf_k = top_of(terrain)
ground_z = Z0 + (surf_k + 1) * H
print("water level", wl, "kB", kB, "ground", round(G.min(), 2), round(G.max(), 2))

# ------------------------------------------------------------------ steel: voxel line drawing
steel = np.zeros((NX, NY, NZ), bool)
sid = np.zeros((NX, NY, NZ), np.uint8)       # 1 deck 2 arch chord 3 web 4 hanger 5 bracing 6 railing 7 tie
def put(i, j, k, part, grid=None):
    grid = steel if grid is None else grid
    i = np.atleast_1d(i); j = np.atleast_1d(j); k = np.atleast_1d(k)
    ok = (i >= 0) & (i < NX) & (j >= 0) & (j < NY) & (k >= kB) & (k < NZ)
    grid[i[ok], j[ok], k[ok]] = True
    if grid is steel:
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
        for kx in (int(kk[a]), int(kk[a + 1])):
            cells.add((int(ii[a + 1]), int(jj[a]), kx))
    c = np.array(sorted(cells))
    for dk in range(nk):
        for dj in range(nj):
            for di in range(ni):
                put(c[:, 0] + di, c[:, 1] + dj, c[:, 2] + dk, part)

# deck: 3 plates over the whole width (south railing to north railing), tie band on every truss plane
for i_ in range(ia0, ia1 + 1):
    for j_ in range(JS_RAIL, JN_RAIL + 1):
        for k_ in range(KD0, KDT + 1):
            put(i_, j_, k_, 1)
    for j_ in JP:
        put(i_, j_, KT0, 7); put(i_, j_, KT1, 7)
    put(i_, JS_RAIL, KDT + 1, 6); put(i_, JN_RAIL, KDT + 1, 6)                # walkway railings (1 plate)
    put(i_, JS_FENCE, KDT + 4, 6)                                              # top rail of the love-lock fence
# arches: per stud column a lower and an upper chord band (vertical thickness >= slope step + 1 plate), Warren web with
# the apex at the top chord, hangers from the lower chord panel points down to the tie, end posts at the springings
zt_f = lambda a, u: a["top"][0] - a["top"][1] * (np.asarray(u, float) - a["top"][2]) ** 2
zl_f = lambda a, u: np.maximum(a["low"][0] - a["low"][1] * (np.asarray(u, float) - a["low"][2]) ** 2, ZTIE - 0.4)
brace = []
for a in ARCH:
    i0, i1 = int(cu(a["u0"] + 0.01)), int(cu(a["u1"] - 0.01))
    for i_ in range(i0, i1 + 1):
        u = float(np.clip(UC[i_], a["u0"], a["u1"]))
        zt, zl = float(zt_f(a, u)), float(zl_f(a, u))
        st_t = abs(2 * a["top"][1] * (u - a["top"][2])) * S
        st_l = abs(2 * a["low"][1] * (u - a["low"][2])) * S if zl > ZTIE else 0.0
        tv_t = max(H, st_t + H); tv_l = max(H, st_l + H)
        for k_ in range(int(kof(zl - H)), int(kof(zt)) + 1):
            zc = Z0 + (k_ + 0.5) * H
            if (zc >= zl - H and zc <= zl + tv_l - 0.5 * H) or (zc <= zt and zc >= zt - tv_t - 0.25 * H):
                for j_ in JP:
                    put(i_, j_, k_, 2)
    P = (a["u1"] - a["u0"]) / a["panels"]
    for n_ in range(a["panels"]):
        ua, ub = a["u0"] + n_ * P, a["u0"] + (n_ + 1) * P; um = 0.5 * (ua + ub)
        for w in B["planes_v"]:
            seg((ua, w, float(zl_f(a, ua)) + 0.2), (um, w, float(zt_f(a, um)) - 0.3), 3)
            seg((um, w, float(zt_f(a, um)) - 0.3), (ub, w, float(zl_f(a, ub)) + 0.2), 3)
            if n_ > 0 and float(zl_f(a, ua)) > ZTIE + 0.8:
                seg((ua, w, ZTIE - 0.3), (ua, w, float(zl_f(a, ua))), 4)              # hanger
        if float(zt_f(a, um)) > 63.5:
            brace.append(um)
    for ue in (a["u0"] + 0.3, a["u1"] - 0.3):                                     # end posts at the springings
        for w in B["planes_v"]:
            seg((ue, w, ZTIE - 0.3), (ue, w, float(zt_f(a, ue))), 2)
# wind bracing: one plate across all six planes, resting on the top chords at the web apexes
for um in brace:
    i_ = int(cu(um))
    col = steel[i_][JP[0]] & (sid[i_][JP[0]] == 2)
    if not col.any():
        continue
    kt_ = int(np.nonzero(col)[0].max()) + 1
    for j_ in range(JP[0], JP[-1] + 1):
        put(i_, j_, kt_, 5)
print("steel voxels", int(steel.sum()), "bracing", len(brace))

# river piers (stone): 9 m long, from -24 to +25 m across, cutwater pointing upstream (south)
conc = np.zeros((NX, NY, NZ), bool)
kpt = int(kof(B["pier_top"] - 0.01))
for pu in B["piers_u"]:
    for i_ in range(int(cu(pu - B["pier_half_u"])), int(cu(pu + B["pier_half_u"] - 0.01)) + 1):
        for j_ in range(int(cv(B["pier_v"][0])), int(cv(B["pier_v"][1] - 0.01)) + 1):
            w = VC[j_]; du = abs(UC[i_] - pu)
            if w < B["pier_v"][0] + 5.0 and du > (w - B["pier_v"][0]) * 0.9 + 0.6:
                continue                                                               # cutwater
            if w > B["pier_v"][1] - 3.0 and du > (B["pier_v"][1] - w) * 1.4 + 0.6:
                continue
            conc[i_, j_, kB:kpt + 1] = True
# abutment walls under the deck ends down to the ground
for ie in (ia0, ia1):
    for j_ in range(JS_RAIL, JN_RAIL + 1):
        conc[ie, j_, kB:KD0] = True
conc &= ~steel
print("pier/abutment voxels", int(conc.sum()))

# ------------------------------------------------------------------ love locks (south fence, 3 plates)
locks = np.zeros((NX, NY, NZ), bool)
locks[ia0:ia1 + 1, JS_FENCE, KDT + 1:KDT + 4] = True          # 3 plates (slightly taller than real)
LOCKPAL = [297, 4, 19, 71, 320, 1, 29, 14, 10, 26, 322, 0, 191]
LOCKW = [8.0, 5.0, 2.5, 2.0, 1.4, 1.4, 1.2, 1.0, 0.6, 0.6, 0.6, 0.5, 0.6]
lock_col = pick(LOCKPAL, LOCKW, rng.random((NX, NY, NZ)))

# ------------------------------------------------------------------ trains (stylised: ICE, regional double-deck, S-Bahn)
tr_code = {}
def train(kind_, j0, u_start, ncar, carlen, direction=1):
    """j0 = first of the two stud rows; cars of carlen studs with a 1-stud gangway; direction +1 = nose at the east end"""
    i_s = int(cu(u_start)); total = ncar * carlen + (ncar - 1)
    for n_ in range(total):
        i_ = i_s + n_
        car, pos = divmod(n_, carlen + 1)
        gang = pos == carlen
        head = (n_ == 0 and direction < 0) or (n_ == total - 1 and direction > 0)
        tail = (n_ == 0 and direction > 0) or (n_ == total - 1 and direction < 0)
        hh = 6 if kind_ == "RE" else 5
        for j_ in (j0, j0 + 1):
            for dk in range(hh):
                k_ = KDT + 1 + dk
                if gang:
                    c = 0 if 1 <= dk <= hh - 2 else (-1 if dk == hh - 1 else 72)
                elif dk == 0:
                    c = 72 if kind_ != "ICE" else (0 if pos % 4 in (1, 2) else 72)
                elif dk == hh - 1:
                    c = {"ICE": 15, "RE": 71, "SB": 71}[kind_]
                    if head and kind_ == "ICE":
                        c = -1                                             # sloping nose
                elif kind_ == "ICE":
                    c = {1: 4, 2: 0, 3: 15}[dk]
                    if dk == 2 and pos % 3 == 0:
                        c = 15
                    if head and dk >= 2:
                        c = 0 if dk == 2 else 15
                elif kind_ == "RE":
                    c = {1: 4, 2: 0, 3: 4, 4: 0}[dk]
                    if dk in (2, 4) and pos % 4 == 0:
                        c = 4
                    if head and dk in (2, 3):
                        c = 0
                else:
                    c = {1: 4, 2: 0, 3: 4}[dk]
                    if dk in (1, 2) and pos % 6 == 3:
                        c = 15                                             # white door frames
                    if head and dk == 2:
                        c = 0
                if tail and kind_ == "ICE" and dk == hh - 1:
                    c = -1
                if c >= 0:
                    tr_code[(i_, j_, k_)] = c
jt = [int(cv(w)) for w in (-12.3, 0.4, 13.7)]                 # south track, middle bridge, north track
train("ICE", jt[0], -150.0, 4, 13, +1)
train("RE", jt[1], 20.0, 3, 12, -1)
train("SB", jt[2], -70.0, 3, 11, +1)
print("train voxels", len(tr_code))

# ------------------------------------------------------------------ equestrian statues on their pedestals
stat = np.zeros((NX, NY, NZ), bool); ped = np.zeros((NX, NY, NZ), bool)
for (su, sv, nm) in statues:
    ic, jc = int(cu(su)), int(cv(sv))
    near = (np.abs(lu - su) < 4.0) & (np.abs(lv_ - sv) < 4.0) & (cls != 2)
    gz = float(np.percentile(G[max(ic - 2, 0):ic + 3, max(jc - 2, 0):jc + 3], 80))    # ramp level where it adjoins
    ztop = float(np.percentile(lz[near], 99)) if near.sum() > 5 else gz + 13.0
    ztop = float(np.clip(ztop, gz + 9.0, gz + 18.0))
    face = 1 if su < 0 else -1                                  # horses face the river
    kp = int(kof(ztop - 6.4))                                   # pedestal top layer
    for di in (-1, 0, 1):
        for dj in (0, 1):
            ped[ic + di, jc + dj, int(surf_k[ic + di, jc + dj]):kp + 1] = True
    # horse and rider (8 plates): legs, body, neck/head, rider
    ib, im_, if_, ih = ic - face, ic, ic + face, ic + 2 * face
    for dk, cells in ((1, [ib, if_]), (2, [ib, if_]), (3, [ib, im_, if_]), (4, [ib, im_, if_]), (5, [im_, if_]),
                      (6, [im_, if_, ih]), (7, [im_])):
        for i_ in cells:
            stat[i_, jc, kp + dk] = True
    print("statue", nm, "ground", round(gz, 1), "top", round(ztop, 1), "pedestal top layer", kp)

# ------------------------------------------------------------------ buildings (flat blocks, LiDAR height)
bm = obld & ~wat & ((U2 < UA0 - 4) | (U2 > UA1 + 4))
bh = np.where(bm & (nb >= 1), np.nan_to_num(zb90, nan=0) - G, np.nan)
lab_b, nlab_b = ndi.label(bm)
ktopb = np.full((NX, NY), -1)
for l_ in range(1, nlab_b + 1):
    sel = lab_b == l_
    hv = bh[sel]; hv = hv[np.isfinite(hv) & (hv > 2.0)]
    hgt = float(np.clip(np.median(hv) if len(hv) else 4.0, 3.0, 30.0))
    ktopb[sel] = kof(np.median(G[sel]) + hgt)
hut = bm[..., None] & (K >= kG[..., None]) & (K <= ktopb[..., None])
print("buildings", int(bm.sum()), "cells")

# ------------------------------------------------------------------ ships (photo mesh solids on the water)
ship = (MESH >= 128) & wat[..., None] & (ZC > wl + 0.6) & (ZC < wl + 12.0)
ship &= ~((np.abs(V2) < 28)[..., None]) & ~ndi.binary_dilation(conc.any(2), iterations=3)[..., None]
lab_s, nls = ndi.label(ship)
if nls:
    sz = ndi.sum(ship, lab_s, index=np.arange(1, nls + 1))
    ship &= np.isin(lab_s, np.nonzero(sz >= 40)[0] + 1)
# a ship floats on the water: fill each column down to the water surface
shcol = ship.any(2); ktop_s = top_of(ship)
ship = shcol[..., None] & (K > surf_k[..., None]) & (K <= ktop_s[..., None])
print("ship voxels", int(ship.sum()))
# a Rhine cargo ship heading downstream towards the bridge (artistic addition): hull, container rows, wheelhouse at the stern
barge = {}
bu0, bv0, blen, bwid = 38.0, -112.0, 30, 5
bi0, bj0 = int(cu(bu0)), int(cv(bv0))
kw = int(surf_k[bi0, bj0 + 5])
CONT = [4, 1, 288, 25, 15, 320, 272, 71]
for dj in range(blen):
    for di in range(bwid):
        i_, j_ = bi0 + di, bj0 + dj
        edge = di in (0, bwid - 1) or dj in (0, blen - 1)
        bow = dj >= blen - 3
        if bow and abs(di - bwid // 2) > (blen - 1 - dj) + 0.5:
            continue
        barge[(i_, j_, kw + 1)] = 0                                   # hull
        barge[(i_, j_, kw + 2)] = 4 if edge else 0                    # red sheer line
        if 3 <= dj <= blen - 5 and 0 < di < bwid - 1:                 # containers, 2 plates per box
            cc = CONT[((dj - 3) // 3 * 3 + di) % len(CONT)]
            barge[(i_, j_, kw + 3)] = cc; barge[(i_, j_, kw + 4)] = cc
        if dj < 3 and 0 < di < bwid - 1:                              # wheelhouse
            barge[(i_, j_, kw + 3)] = 15; barge[(i_, j_, kw + 4)] = 0 if dj == 2 else 15; barge[(i_, j_, kw + 5)] = 15
print("barge voxels", len(barge))
# people on the Rheinboulevard steps (artistic): sparse colourful round plates
people = {}
for i_, j_ in np.argwhere(bleach & ~wat & (noise2d > 0.955)):
    people[(int(i_), int(j_), int(surf_k[i_, j_]) + 1)] = int(pick([4, 1, 14, 15, 29, 10, 25, 0], [3, 3, 2, 2, 1, 1, 1, 2], rng.random()))
print("people", len(people))

# ------------------------------------------------------------------ occupancy
solid = terrain | steel | conc | hut | locks | stat | ped | ship
for (i_, j_, k_), c in list(tr_code.items()) + list(barge.items()) + list(people.items()):
    solid[i_, j_, k_] = True
edge_m = ndi.distance_transform_edt(np.pad(np.ones((NX, NY), bool), 1))[1:-1, 1:-1] / CM

# ------------------------------------------------------------------ photo colours
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
# steel colour: median photo colour of the up-facing (sunlit) mesh samples on the arch chords and the bracing
NZM = v["nz"].astype(np.float32)
probe = steel & np.isin(sid, [2, 5]) & hastex & (K > KT1 + 4) & (NZM > 0.5)
if probe.sum() < 50:
    probe = steel & (sid == 2) & hastex & (K > KT1 + 4)
steel_rgb = np.median(RGB[probe].astype(float), 0) if probe.sum() > 20 else np.array([150, 160, 160.0])
STEEL = nearest_lab(steel_rgb, [378, 71, 72, 151, 330])
pm = conc & hastex & (K < kpt) & (K > kof(wl + 1.0))
pier_rgb = np.median(RGB[pm].astype(float), 0) if pm.sum() > 20 else np.array([140, 135, 125.0])
STONE = nearest_lab(pier_rgb, [71, 72, 19, 28, 151])
print("steel photo median", steel_rgb.round(), "->", LEGO[STEEL][0], "| pier", pier_rgb.round(), "->", LEGO[STONE][0])

# ------------------------------------------------------------------ trees (laser CHM, summer colours)
chm = ndi.median_filter(np.where(np.isfinite(vdsm), vdsm - G, 0.0), size=3)
steel2d = steel.any(2) | conc.any(2)
near_steel = ndi.binary_dilation(steel2d, iterations=it_(5 * CM))
clear = ndi.binary_dilation(bm, iterations=1) | wat | ndi.binary_dilation(road | service | parking, iterations=1) | bleach
clear |= ndi.binary_dilation(ped.any(2), iterations=2)
vegmask = (chm > 3.0) & (nv >= 2) & ~clear
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=1), iterations=1) & ~clear
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 0.6 * CM)
tops = vegmask & (chs == ndi.maximum_filter(chs, size=5)) & (chs > 4.0)          # tree tops >= 3 studs apart
block = ndi.binary_dilation(tops, structure=np.ones((5, 5), bool))
cand = np.argwhere(vegmask & (chs > 4.0) & ~block)
for i_, j_ in cand[np.argsort(-chs[cand[:, 0], cand[:, 1]], kind="stable")]:
    if not block[i_, j_]:
        tops[i_, j_] = True; block[max(i_ - 2, 0):i_ + 3, max(j_ - 2, 0):j_ + 3] = True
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
rk = it_(7.0 * CM)                                          # keep-out zone: 7 m sideways, 6 plates under the steel
steel_d = ndi.binary_dilation(steel | conc | hut, structure=np.ones((2 * rk + 1, 2 * rk + 1, 1), bool), iterations=1)
steel_below = np.zeros((NX, NY, NZ), bool)
for dk in range(-3, 7):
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
    if edge_m[ti, tj] < 4.0:
        why["edge"] = why.get("edge", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = vdsm[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < 4.0:
        why["low"] = why.get("low", 0) + 1; continue
    Rm = np.clip(np.sqrt(len(cells) / np.pi) / CM * 1.15, 3.0, 0.35 * hgt + 3.0)
    zz = zv_s[bounds[t]:bounds[t + 1]]
    dc = float(np.clip(0.6 * hgt, 4.0, 14.0))
    base = max(np.percentile(zz, 10) if len(zz) > 20 else gt, zt - dc, gt + 2.4)
    tree_col[t] = np.median(topcol[cells[:, 0], cells[:, 1]], 0)
    zm = 0.5 * (base + zt); a = zt - zm
    for (ci_, cj_) in cells:
        rr = np.hypot(ci_ - ti, cj_ - tj) / CM / Rm
        if rr >= 1.0 or edge_m[ci_, cj_] < 1.3 * S or clear[ci_, cj_]:
            continue
        f = (1 - rr ** 2.4) ** (1 / 2.4)
        top_c = min(vdsm[ci_, cj_] + 0.4, zm + a * f)
        gl = ground_z[ci_, cj_]
        bot_c = max(min(zm - a * f * 0.8, gl + 0.45 * (top_c - gl)), gl + 2.4)
        top_c -= 0.6 * max(0.0, 1.0 - dist_b[ci_, cj_] / 2.0)
        if top_c - bot_c < 1.2:
            continue
        k0 = max(kof(bot_c), surf_k[ci_, cj_] + 2); k1 = kof(top_c)
        if k1 >= k0:
            crown[ci_, cj_, k0:k1 + 1] = True; tree_id[ci_, cj_, k0:k1 + 1] = t
n_before = np.bincount(tree_id[crown].ravel(), minlength=ntree + 1)
crown &= ~solid & ~steel_below
tree_id[~crown] = 0
n_after = np.bincount(tree_id[crown].ravel(), minlength=ntree + 1)
cut_t = np.nonzero((n_before > 0) & (n_after < 0.7 * n_before))[0]
drop = np.isin(tree_id, cut_t) & crown
crown[drop] = False; tree_id[drop] = 0
print("trees dropped near the steel/buildings", len(cut_t))
alive = set(np.unique(tree_id[crown]).tolist()) - {0}
for t in list(tree_col):
    if t not in alive:
        tree_col.pop(t); why["cleared"] = why.get("cleared", 0) + 1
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
paved_any = road | foot | parking | service | plaza | rails
bushcol = (~(seg_t > 0)) & ~bm & ~paved_any & ~wat & (LOWVEG >= 2) & (chm > 0.6) & (edge_m >= 1.5) & ~near_steel & ~bleach
bushcol = ndi.binary_opening(bushcol, iterations=1)
bhh = np.clip(chm, 0.8, 1.6)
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

# ------------------------------------------------------------------ terrain (city banks, Rhine)
gy_, gx_ = np.gradient(G); slope = np.hypot(gx_, gy_) / S
under = vegmask | (chm > 2.0)
smooth = np.stack([ndi.gaussian_filter(topcol[..., c], 1.2) for c in range(3)], -1)
h_t, s_t, v_t = hsv(smooth)
green_ph = (h_t > 55) & (h_t < 170) & (s_t > 0.14)
meadow = pick([10, 2, 330], [6, 4, 1.0], blot2)
pave = np.where(v_t > 0.62, 151, np.where(v_t > 0.40, 71, 72))
pave = np.where((h_t < 40) & (s_t > 0.28) & (v_t > 0.35), 335, pave)                  # red sandstone/terracotta paving
pave = np.where((h_t >= 25) & (h_t < 55) & (s_t > 0.18) & (v_t > 0.45), 19, pave)
gcol = np.where((lawn | green_ph | under) & ~plaza, meadow, pave)
wall = (slope > 0.9) & ~wat
gcol = np.where(wall, pick([71, 72], [3, 2], blot2f), gcol)
gkind = np.full((NX, NY), SOLID, np.uint8)
pth = (foot | plaza) & ~wat & ~bm & ~wall
gcol = np.where(pth, np.where(v_t > 0.55, 151, pick([71, 19], [4, 1], blot2f)), gcol); gkind[pth] = TILE
rd = (road | service | parking) & ~wat & ~bm
gcol = np.where(rd, np.where(noise2d < 0.04, 71, 72), gcol); gkind[rd] = TILE
ramp = (G > B["deck_top"] - 1.0) & ~wat
gcol = np.where(ramp, 28, gcol)                                                  # track ballast as on the deck
gcol = np.where(ramp & rails, 72, gcol); gkind[ramp] = TILE
gcol = np.where(bleach & ~wat, np.where(noise2d < 0.08, 71, 151), gcol); gkind[bleach & ~wat] = SOLID
wcol = np.where(blot2f < 0.08, 1, np.where(noise2d < 0.004, 151, 272))           # the Rhine: dark blue, some ripples
gcol = np.where(wat, wcol, gcol); gkind[wat] = TILE
ter = terrain
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
border = ((I2 == 0) | (I2 == NX - 1) | (J2 == 0) | (J2 == NY - 1))[..., None]
inner_step = ter & exp_side & ~border & (K < sk - 1)
code[inner_step] = np.broadcast_to(np.where(wat, 272, np.where(wall, 71, gcol))[..., None], code.shape)[inner_step]
kind[inner_step] = SOLID; mat[inner_step] = M_TERR
# cut faces: river bed under the water (sand and gravel), embankment fill and quay walls on the banks (artistic)
cut = ter & exp_side & border & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.06 + J2 * 0.05) * 1.5 + np.sin(J2 * 0.04 + 1.0) * 1.5)[..., None]
band = np.floor(K + wave).astype(int) % 7
strata = np.select([band < 2, band < 4, band < 5], [28, 19, 72], 71)
strata = np.where(noise < 0.06, 308, strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ steel, stone, locks, statues, buildings, trains
code[steel] = STEEL; kind[steel] = SOLID; mat[steel] = M_STEEL
deck_top = steel & (sid == 1) & (K == KDT)
jbr = np.zeros(NY, int)                                                 # 1 = ballast inside one of the three bridges
for (pa, pb) in B["bridges"]:
    jbr[JP[pa] + 1:JP[pb]] = 1
for j_ in range(NY):
    if jbr[j_]:
        code[:, j_][deck_top[:, j_]] = 28                                # ballast (photo mesh: brownish grey)
for tv_ in [w for pair in B["tracks_v"] for w in pair]:
    j_ = int(cv(tv_))
    if not jbr[j_]:
        j_ = j_ + 1 if jbr[min(j_ + 1, NY - 1)] else j_ - 1
    code[:, j_][deck_top[:, j_]] = 72                                    # rails and sleepers
for j_ in (JS_WALK, JN_WALK):
    code[:, j_][deck_top[:, j_]] = 71                                    # walkways
kind[deck_top] = TILE
kind[steel & (sid == 6) & exp_top] = TILE
code[conc] = STONE; kind[conc] = SOLID; mat[conc] = M_CONC
code[locks] = lock_col[locks]; kind[locks] = SOLID; mat[locks] = M_LOCK
code[ped] = 19; kind[ped] = SOLID; mat[ped] = M_CONC
code[ped & exp_top & ~stat] = 151
code[stat] = 378; kind[stat] = SOLID; mat[stat] = M_STAT                  # green bronze patina
if bm.any():
    hs = hut & ~ter
    facade = []
    for l_ in range(1, nlab_b + 1):
        sel = (lab_b == l_)[..., None] & hs
        fm = sel & hastex & ~exp_top
        fc = nearest_lab(np.median(RGB[fm].astype(float), 0), [151, 19, 71, 72, 28, 84]) if fm.sum() > 10 else 151
        rc = nearest_lab(np.median(topcol[lab_b == l_], 0), [72, 71, 151, 0, 28])
        code[sel] = fc; mat[sel] = M_FAC; kind[sel] = SOLID
        win = sel & exp_side & ((K - kG[..., None]) % 4 == 2) & (((I2 + J2) % 2) == 0)[..., None]
        code[win] = 0
        roof = sel & (K == ktopb[..., None])
        code[roof] = rc; mat[roof] = M_ROOF
for (i_, j_, k_), c in tr_code.items():
    code[i_, j_, k_] = c; kind[i_, j_, k_] = SOLID; mat[i_, j_, k_] = M_TRAIN
    if k_ + 1 < NZ and (i_, j_, k_ + 1) not in tr_code:
        kind[i_, j_, k_] = TILE
for (i_, j_, k_), c in barge.items():
    code[i_, j_, k_] = c; kind[i_, j_, k_] = SOLID; mat[i_, j_, k_] = M_TRAIN
for (i_, j_, k_), c in people.items():
    code[i_, j_, k_] = c; kind[i_, j_, k_] = LEAF; mat[i_, j_, k_] = M_STAT
if ship.any():
    srgb = RGB[ship & hastex].astype(float)
    hull = ship & (K <= sk + 1)
    code[ship] = 15; code[hull] = 72; code[ship & (K == sk + 2)] = 0
    tsh = ship & exp_top
    code[tsh] = 151
    mat[ship] = M_TRAIN; kind[ship] = SOLID; kind[tsh] = TILE

# ------------------------------------------------------------------ vegetation (summer: one colour per tree)
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
air2 = airmap(occ)
for t, cc in tree_col.items():
    hh, ss, vv = hsv(cc)
    base_c = 288 if vv < 0.24 else (10 if (vv > 0.42 and ss > 0.25) else (330 if hh < 70 and ss > 0.2 else 2))
    rt = rng.random()
    base_c = 288 if rt < 0.08 else (330 if rt > 0.97 else base_c)
    sel = crown & (tree_id == t)
    code[sel] = base_c
    tp = sel & air2["zp"] & (noise < 0.18)
    code[tp] = {288: 2, 2: 10, 10: 27, 330: 10, 28: 330}.get(base_c, 10)
kind[crown] = SOLID
ktop_c = top_of(crown)
leaf = crown & (K == ktop_c[..., None]) & tops[..., None]
kind[leaf] = LEAF
bc = pick([2, 288, 10, 330], [5, 3, 2, 1], blotch((NX, NY, NZ), (2.0, 2.0, 4.0)))
code[bush] = bc[bush]; kind[bush] = LEAF

# ------------------------------------------------------------------ interior; tiles only where nothing stands on them
exposed2 = air2["xp"] | air2["xm"] | air2["yp"] | air2["ym"] | air2["zp"]
kind[occ & ~exposed2 & (kind == AIR)] = HIDDEN
kind[occ & ~exposed2 & np.isin(kind, [SOLID, LEAF]) & ~np.isin(mat, [M_STEEL, M_TRAIN, M_LOCK, M_STAT])] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID
code[~occ] = -1; kind[~occ] = AIR
covered = np.pad(occ[:, :, 1:], ((0, 0), (0, 0), (0, 1)))
kind[(kind == TILE) & covered] = SOLID

# ------------------------------------------------------------------ plinth + nameplate (front = south, Rheinboulevard side)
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
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "K": ["1...1", "1..1.", "1.1..", "11...", "1.1..", "1..1.", "1...1"],
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "O": [".111.", "1...1", "1...1", "1...1", "1...1", "1...1", ".111."],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "Ü": [".1.1.", ".....", "1...1", "1...1", "1...1", "1...1", ".111."],
    "Z": ["11111", "....1", "...1.", "..1..", ".1...", "1....", "11111"],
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

sid2 = np.zeros((NX2, NY2, NZ2), np.uint8); sid2[MW:MW + NX, MS:MS + NY, PL:] = sid[:, :, kB:]
np.savez_compressed(out, sid=sid2, code=code2, kind=kind2, mat=mat2, plinth=PL, seg=seg_t, foot=np.ones((NX, NY), bool),
                    origin=np.array([MW, MS, kmin]), cfg=json.dumps(cfg), z_cut=ZCUT, bm=bm, steel_rgb=steel_rgb)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

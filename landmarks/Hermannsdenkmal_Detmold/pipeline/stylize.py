"""Stage B (Hermannsdenkmal): turn the raw voxel grid into an artistic LEGO voxel model of the Hermannsdenkmal on the
Grotenburg near Detmold: the round sandstone base with ten pillars and niches, the dome, the copper figure of Arminius
with the raised sword, the plaza with the staircase to the Bandel terrace, the lawns, hedges and the forest.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, steps, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, posts)
  LEAF   tree crown / bush                   LETTER nameplate glyph tile
  CONE   1x1 cone (sword tip)
mat: 1 terrain 2 roof (dome) 3 facade 4 paths 5 vegetation 6 plinth 7 cut 8 letter 11 figure (packed as plates only)

Geometry
- Hill from DGM1. Plaza, stairs, walls, hedges and benches from OSM.
- Base (Unterbau, 19.86 m + dome 7.03 m, hermannsdenkmal.de): a solid of revolution whose radius per plate is measured
  from the solid voxels of the 3D-Mesh (vertical ray casting with several hits = true 3D), regularised to ten
  pillars with pointed-arch niches between them, the cornice and the dome.
- Figure: the 3D-Mesh holds the figure only as a coarse body (about 17 m, no sword: neither mesh nor laser scan sees
  the 7 m blade). It is sculpted in true 3D from primitives (legs, tunic, torso, cloak, head with winged helmet,
  raised right arm, left arm on the shield) placed and scaled on the mesh body and the laser points of the raised
  hand; the sword is a 1x1 stud column on the fist up to the documented total height of 53.46 m with a 1x1 cone tip.
- Trees from the laser canopy model (round crowns, conifer cones), trunks running up into the crowns.
Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from palette import LEGO
from frame import Frame

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER, CONE = range(8)
M_TERR, M_ROOF, M_FAC, M_PAVE, M_VEG, M_PLINTH, M_CUT, M_LET, M_GLASS, M_SPIRE, M_FIG = range(1, 12)

cfg = json.load(open(sys.argv[1])); out = sys.argv[3]
v = np.load(sys.argv[2])
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
ZCUT = cfg["z_cut"]
CM = 1.0 / S
rng = np.random.default_rng(7)
FR = Frame(cfg)

G, RGB, NS = v["G"], v["rgb"], v["n"]
MESH = v["mesh"]
VEG, VEGM, DSM, LOWVEG = v["veg"], v["vegm"], v["dsm"], v["lowveg"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
kB = int(kof(ZCUT))
Ksn = np.clip(kB + 3 * ((np.arange(NZ) - kB) // 3), 0, NZ - 1)
K = np.arange(NZ)[None, None, :]
ZC = Z0 + (K + 0.5) * H
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
XC = XA + (I2 + 0.5) * S; YC = YA + (J2 + 0.5) * S                   # cell centres, model frame (m)
noise = rng.random((NX, NY, NZ)); noise2d = rng.random((NX, NY))

def blotch(shape, sigma):
    f = ndi.gaussian_filter(rng.random(shape), sigma)
    r = np.empty(f.size); r[np.argsort(f, axis=None)] = np.arange(f.size) / f.size
    return r.reshape(shape)
blot2 = blotch((NX, NY), 2.5)
blot2f = blotch((NX, NY), 1.2)
blot2c = blotch((NX, NY), 6.0)
blot3 = blotch((NX, NY, NZ), (1.5, 1.5, 2.5))
blot3c = blotch((NX, NY, NZ), (4.0, 4.0, 8.0))                       # coarse patches (leaves)

def pick(choices, weights, u):
    cw = np.cumsum(weights) / np.sum(weights)
    return np.asarray(choices)[np.minimum(np.searchsorted(cw, u), len(choices) - 1)]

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
    geom = [p for p in geom if p]
    xs, ys = tr.transform([p["lon"] for p in geom], [p["lat"] for p in geom])
    u, w = FR.to_local(xs, ys)
    return [((a - XA) / S, NY - (b - YA) / S) for a, b in zip(u, w)]
def raster(draw_fn):
    im = Image.new("L", (NX, NY), 0); d = ImageDraw.Draw(im); draw_fn(d)
    return np.asarray(im)[::-1].T > 0
def cell_of(lon, lat):
    x, y = tr.transform(lon, lat); u, w = FR.to_local(x, y)
    return int(np.floor((u - XA) / S)), int(np.floor((w - YA) / S))
def inside_grid(c):
    return 0 <= c[0] < NX and 0 <= c[1] < NY
osm = json.load(open(cfg["osm_paths"]))["elements"]
ways = [e for e in osm if e["type"] == "way" and e.get("geometry")]
def closed(e):
    return e["nodes"][0] == e["nodes"][-1] and len(e["nodes"]) > 3
WIDTH = {"footway": 2.0, "path": 1.6, "steps": 3.0, "track": 3.0, "service": 4.0, "pedestrian": 4.5}
def lines(fn, width_m):
    def f(d):
        for e in ways:
            if fn(e.get("tags", {})) and not (e["tags"].get("area") == "yes"):
                w = width_m(e["tags"]) if callable(width_m) else width_m
                d.line(to_cell(e["geometry"]), fill=1, width=max(1, int(round(w * CM))))
    return raster(f)
def polys(fn):
    return raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in ways
                             if closed(e) and fn(e.get("tags", {}))])
hw = lambda t: t.get("highway")
sett = lines(lambda t: hw(t) == "pedestrian", WIDTH["pedestrian"]) | polys(lambda t: hw(t) == "pedestrian" and t.get("area") == "yes")
gravel = lines(lambda t: hw(t) in ("footway", "path", "track", "service"),
               lambda t: float(t.get("width", WIDTH[t["highway"]])) if t.get("width", "").replace(".", "").isdigit() else WIDTH[t["highway"]])
stairs = polys(lambda t: t.get("area:highway") == "steps") | lines(lambda t: hw(t) == "steps", 2.0)
lawn = polys(lambda t: t.get("landuse") == "grass")
wall_ln = lines(lambda t: t.get("barrier") in ("wall", "retaining_wall"), 0.6) | polys(lambda t: t.get("barrier") in ("wall", "retaining_wall"))
hedge = lines(lambda t: t.get("barrier") == "hedge", 1.2)
fence = lines(lambda t: t.get("barrier") == "fence", 0.4)
bench_area = polys(lambda t: t.get("amenity") == "bench" and t.get("area") == "yes")
bench_area &= ~ndi.binary_erosion(bench_area, iterations=1)          # curved stone bench: the rim of the area
canopy = polys(lambda t: t.get("building") == "roof")
plinth_fp = raster(lambda d: [d.polygon(to_cell(e["geometry"]), fill=1) for e in ways if e["id"] == 207366382])
def nodes_where(fn):
    return [c for c in (cell_of(e["lon"], e["lat"]) for e in osm if e["type"] == "node" and fn(e.get("tags", {})))
            if inside_grid(c)]
benches = nodes_where(lambda t: t.get("amenity") == "bench")
boards = nodes_where(lambda t: t.get("tourism") == "information" and t.get("information") in ("board", "map"))
memorials = nodes_where(lambda t: t.get("historic") == "memorial" and t.get("name"))
print("OSM cells: sett", int(sett.sum()), "gravel", int(gravel.sum()), "stairs", int(stairs.sum()), "lawn", int(lawn.sum()),
      "wall", int(wall_ln.sum()), "hedge", int(hedge.sum()), "plinth", int(plinth_fp.sum()), "benches", len(benches),
      "boards", len(boards), "memorials", len(memorials))

# ------------------------------------------------------------------ LiDAR per column / voxel
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
lk = np.floor((L[:, 2] - Z0) / H).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY) & (lk >= 0) & (lk < NZ)
L, li, lj, lk = L[m], li[m], lj[m], lk[m]
Vc = VEG.sum(2).astype(float)

# ------------------------------------------------------------------ monument: centre and radial profile from the mesh
mx, my = FR.to_local(*cfg["monument"])
rho0 = np.hypot(XC - mx, YC - my)
zone = rho0 < 11.0
msol = MESH >= 128
kk = np.arange(kof(392), kof(402))
w_ = msol[:, :, kk].sum(2) * zone
cx = float((XC * w_).sum() / w_.sum()); cy = float((YC * w_).sum() / w_.sum())
print("base centre from mesh: %.2f %.2f m (OSM node %.2f %.2f)" % (cx, cy, mx, my))
RHO = np.hypot(XC - cx, YC - cy); TH = np.arctan2(YC - cy, XC - cx)
zone = RHO < 11.5
Zg = float(cfg.get("monument_ground", 385.65))            # DGM at the base
Z_PL = Zg + 2.20                                          # plinth (Sockel 2.20 m)
Z_UB = Zg + 19.86                                         # Unterbau (hermannsdenkmal.de: 19,86 m)
Z_DO = Zg + 26.89                                         # dome top = figure base (Unterbau gesamt 26,89 m)
Z_TIP = Zg + 53.46                                        # sword tip (Gesamthoehe 53,46 m)
Rk = np.zeros(NZ)
for k in range(NZ):
    a = (msol[:, :, k] & zone & (RHO < 10.5)).sum() * S * S
    Rk[k] = np.sqrt(a / np.pi)
Rk = ndi.median_filter(Rk, size=7)
kw = np.arange(kof(Z_PL + 1.0), kof(Z_UB - 2.0))
R_WALL = float(np.median(Rk[kw]))
print("mesh radius: walls %.2f m, dome base %.2f, dome mid %.2f, dome top %.2f" % (
    R_WALL, Rk[kof(Z_UB + 0.5)], Rk[kof(Z_UB + 3.5)], Rk[kof(Z_DO - 0.4)]))

# ------------------------------------------------------------------ terrain occupancy
kG = np.clip(np.round((G - Z0) / H).astype(int), 0, NZ)
terrain = K < kG[..., None]
solid = terrain.copy()
solid[:, :, :kB] = False
solid[top_of(solid) < kB, kB] = True
surf_k = top_of(solid)
ground_z = Z0 + (surf_k + 1) * H
foot2d = np.ones((NX, NY), bool)
edge_m = ndi.distance_transform_edt(np.pad(foot2d, 1))[1:-1, 1:-1] / CM

# ------------------------------------------------------------------ the base: plinth, ten pillars + niches, cornice, dome
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8)
mat = np.zeros((NX, NY, NZ), np.uint8)
mon = np.zeros((NX, NY, NZ), bool)
kpl = kof(Z_PL); kub = kof(Z_UB); kdo = kof(Z_DO)
plinth2d = ndi.binary_fill_holes(plinth_fp) | (RHO < R_WALL + 1.5)
NPIL = 10; TH0 = np.radians(cfg.get("pillar_azimuth_deg", 195.0))      # a pillar faces the staircase (WSW)
dth = (TH - TH0 + np.pi / NPIL) % (2 * np.pi / NPIL) - np.pi / NPIL     # angle to the nearest pillar axis
arc = np.abs(dth) * R_WALL                                              # metres along the wall from the pillar axis
bay_half = np.pi / NPIL * R_WALL                                        # half bay width (m)
PIL_HALF = 1.0                                                          # pillar half width (m)
Z_NICHE0, Z_SPRING, Z_ARCH = Z_PL + 0.6, Z_UB - 5.2, Z_UB - 2.4         # niche floor, arch springing, arch apex
Z_CORN = Z_UB - 1.4                                                     # cornice / walkway band
for k in range(kB, NZ):
    z = Z0 + (k + 0.5) * H
    if z < Z_PL:
        sl = plinth2d & (k >= surf_k - 2)
    elif z < Z_CORN:
        sl = RHO <= R_WALL
        # niches between the pillars, 2 studs deep, with a pointed arch
        nhw = bay_half - PIL_HALF                                       # niche half width
        d = np.clip((bay_half - arc) / nhw, 0, 1)                       # 0 at the niche centre, 1 at its edge
        ztop = Z_SPRING + (Z_ARCH - Z_SPRING) * np.sqrt(np.clip(1 - d, 0, 1))
        niche = (arc > PIL_HALF) & (RHO > R_WALL - 1.0) & (z >= Z_NICHE0) & (z < ztop)
        sl = sl & ~niche
    elif z < Z_UB:
        sl = RHO <= R_WALL + 0.5                                        # cornice with the visitor walkway
    elif z < Z_DO:
        t = (z - Z_UB) / (Z_DO - Z_UB)
        r_an = (R_WALL - 0.5) * np.sqrt(max(0.0, 1 - t ** 2)) + 0.0
        r_me = Rk[k] if Rk[k] > 0 else r_an
        rr = max(2.6, min(R_WALL - 0.3, 0.5 * (r_an + r_me)))              # analytic dome, nudged to the mesh
        sl = RHO <= rr
    else:
        break
    mon[:, :, k] = sl & zone
mon &= ~terrain | (K >= kG[..., None] - 2)
solid |= mon
print("base voxels", int(mon.sum()), "plinth top z %.2f, Unterbau %.2f, dome top %.2f" % (Z_PL, Z_UB, Z_DO))

# ------------------------------------------------------------------ the figure (Arminius), sculpted in true 3D
face = np.radians(cfg.get("figure_face_deg", 195.0))                    # looks WSW, sword arm towards the west
fx, fy = np.cos(face), np.sin(face); rx, ry = fy, -fx                   # forward, right
fig = np.zeros((NX, NY, NZ), bool)
kf0 = kdo
box = (RHO < 8.0)[..., None] & (K >= kf0) & (K <= kof(Z_TIP) + 1)
bi = np.argwhere(box)
P = np.c_[XC[bi[:, 0], bi[:, 1]] - cx, YC[bi[:, 0], bi[:, 1]] - cy, Z0 + (bi[:, 2] + 0.5) * H - Z_DO]
F = P[:, 0] * fx + P[:, 1] * fy; Rr = P[:, 0] * rx + P[:, 1] * ry; Hh = P[:, 2]
Q = np.c_[F, Rr, Hh]
def capsule(a, b, rad):
    a, b = np.asarray(a, float), np.asarray(b, float); ab = b - a
    t = np.clip(((Q - a) @ ab) / (ab @ ab), 0, 1)
    return np.linalg.norm(Q - (a + t[:, None] * ab), axis=1) <= rad
def ellipsoid(c, ax):
    return (((Q - np.asarray(c, float)) / np.asarray(ax, float)) ** 2).sum(1) <= 1.0
def slab(f0, f1, r0, r1, h0, h1):
    return (F >= f0) & (F <= f1) & (Rr >= r0) & (Rr <= r1) & (Hh >= h0) & (Hh <= h1)
# hand of the raised arm: laser top point near the figure (the fist; the blade itself is not in the scan)
nearfig = (np.hypot(L[:, 0] - cx, L[:, 1] - cy) < 6) & (L[:, 2] > Z_DO + 10)
q = np.nonzero(nearfig)[0]; q = q[np.argmax(L[q, 2])]
hp = np.array([L[q, 0] - cx, L[q, 1] - cy]); hand = np.array([hp @ [fx, fy], hp @ [rx, ry], L[q, 2] - Z_DO])
print("raised hand from the laser scan: forward %.2f right %.2f height %.2f m above the figure base" % tuple(hand))
hand_c = hand - [0.0, 0.0, 0.45]
parts_ = [
    Hh <= 0.6 & (np.hypot(F, Rr) <= 2.9) if False else (Hh <= 0.6) & (np.hypot(F, Rr) <= 2.9),   # base plate
    capsule((-0.1, 0.95, 0.6), (0.0, 0.85, 7.2), 0.72),                     # right leg (standing)
    capsule((0.9, -0.85, 1.5), (0.75, -0.8, 4.4), 0.70),                    # left leg, shin (bent, on the eagle)
    capsule((0.75, -0.8, 4.4), (0.05, -0.75, 7.2), 0.74),                   # left thigh
    ellipsoid((1.15, -0.85, 1.05), (0.95, 0.75, 0.55)),                     # left foot on the eagle / fasces
    ellipsoid((1.1, -0.2, 0.95), (0.9, 0.7, 0.45)),                         # eagle
    ellipsoid((0.15, 0.95, 0.85), (0.75, 0.5, 0.3)),                        # right foot
    (Hh >= 5.8) & (Hh <= 8.8) & (((F - 0.05) / 1.45) ** 2 + (Rr / (2.05 - 0.1 * (Hh - 5.8))) ** 2 <= 1),   # tunic
    (Hh >= 8.6) & (Hh <= 12.4) & ((F / 1.25) ** 2 + (Rr / (1.7 + 0.08 * (Hh - 8.6))) ** 2 <= 1),            # torso
    capsule((0.0, -1.75, 12.5), (0.0, 1.75, 12.5), 0.72),                   # shoulders
    (Hh >= 12.4) & (Hh <= 13.6) & (np.hypot(F, Rr) <= 0.5),                 # neck
    ellipsoid((0.1, 0.0, 14.35), (0.78, 0.72, 1.0)),                        # head
    ellipsoid((-0.05, 0.0, 15.05), (0.88, 0.82, 0.62)),                     # helmet
    capsule((-0.1, 1.7, 12.8), (0.55 * hand_c[0], 0.55 * hand_c[1] + 0.6, 15.6), 0.55),   # right upper arm
    capsule((0.55 * hand_c[0], 0.55 * hand_c[1] + 0.6, 15.6), hand_c, 0.46),              # right forearm
    ellipsoid(hand_c, (0.5, 0.5, 0.55)),                                    # fist
    capsule((0.0, -1.75, 12.5), (0.35, -2.25, 10.5), 0.5),                  # left upper arm
    capsule((0.35, -2.25, 10.5), (0.55, -2.35, 9.7), 0.45),                 # left forearm, hand on the shield
    (np.abs(Rr + 2.45) <= 0.3) & (((F - 0.25) / 1.15) ** 2 + ((Hh - 5.0) / 4.95) ** 2 <= 1) & (Hh >= 0.6),  # shield
    (F >= -1.6) & (F <= -0.7) & (Hh >= 3.0) & (Hh <= 12.8)
    & (np.abs(Rr + 0.25) <= 1.6 + 0.06 * (12.8 - Hh)),                     # cloak on the back
    (F >= -1.2) & (F <= 0.3) & (Rr <= -1.5) & (Rr >= -2.2) & (Hh >= 2.4) & (Hh <= 12.6),  # cloak on the left side
]
# helmet wings: 1 stud thick, 2 studs long, only slightly swept back so that every layer overlaps the one below
wing = lambda sgn: ((np.abs(Rr - sgn * 0.8) <= 0.26) & (Hh >= 15.0) & (Hh <= 16.4)
                    & (F <= 0.15 - 0.3 * (Hh - 15.0)) & (F >= -0.95 - 0.3 * (Hh - 15.0)))
inside = np.zeros(len(Q), bool)
for p_ in parts_:
    inside |= p_
inside |= wing(1) | wing(-1)
fig[bi[inside, 0], bi[inside, 1], bi[inside, 2]] = True
# the sword: a 1x1 column on the fist, cross-guard 1x3 across the blade, 1x1 cone as tip, top at 53.46 m
fk = np.argwhere(fig & (K > kof(Z_DO + hand[2] - 1.4)))
top_fist = fk[fk[:, 2] == fk[:, 2].max()]
si, sj = np.round(top_fist[:, :2].mean(0)).astype(int)
kg = int(fk[:, 2].max()) + 1
ktip = int(kof(Z_TIP))
fig[si, sj, int(fk[:, 2].min()):kg] |= True                                 # grip through the fist
sword = np.zeros_like(fig)
ga = (0, 1) if abs(ry) > abs(rx) else (1, 0)                              # guard across the arm plane (along 'right')
for d in (-1, 0, 1):
    sword[si + d * ga[0], sj + d * ga[1], kg] = True
sword[si, sj, kg + 1:ktip + 1] = True
fig |= sword
fig &= ~solid
print("figure voxels", int(fig.sum()), "sword cells", int(sword.sum()), "at", si, sj, "k", kg, "-", ktip,
      "(%.1f - %.1f m)" % (Z0 + kg * H, Z0 + (ktip + 1) * H))
mesh_fig = msol & (K >= kf0) & (RHO < 6)[..., None]
print("figure vs mesh body: %d mesh voxels, overlap %.0f %%" % (mesh_fig.sum(), 100 * (mesh_fig & fig).sum() / max(1, mesh_fig.sum())))

# ------------------------------------------------------------------ plaza furniture heights (occupancy before trees)
kwall = np.where(wall_ln, surf_k + 5, -1)        # walls about 1 m above the ground
khed = np.where(hedge & ~sett & ~stairs, surf_k + 6, -1)
furn = np.zeros((NX, NY, NZ), bool)
furn |= (K > surf_k[..., None]) & (K <= kwall[..., None])
furn |= (K > surf_k[..., None]) & (K <= khed[..., None])
furn &= ~zone[..., None]

# ------------------------------------------------------------------ trees (laser scan): broadleaf round, conifers conical
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
h_t, s_t, v_t = hsv(topcol)
chm = ndi.median_filter(DSM - G, size=3)
vegmask = (chm > 2.5) & (Vc >= 2)
vegmask = ndi.binary_opening(ndi.binary_closing(vegmask, iterations=2), iterations=2)
vegmask &= (chm > 2.0)
vegmask &= ~ndi.binary_dilation(zone, iterations=4)                     # nothing grows on the monument
chs = ndi.gaussian_filter(np.where(vegmask, chm, 0), 1.0 * CM)
mfa = ndi.maximum_filter(chs, size=int(4.5 * CM) | 1); mfb = ndi.maximum_filter(chs, size=int(7 * CM) | 1)
tops = vegmask & (chs == mfa) & (chs > 3.0) & ((chs < 18) | (chs == mfb))
markers, ntree = ndi.label(tops)
_, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
seg = np.where(vegmask, markers[ni, nj], 0)
bnd = np.zeros_like(seg, bool)
for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
    bnd |= np.roll(seg, (dx, dy), (0, 1)) != seg
dist_b = ndi.distance_transform_edt(~bnd) / CM
dcan = ndi.distance_transform_edt(vegmask) / CM                       # metres to the canopy edge
mondist = np.maximum(RHO - R_WALL, 0)                                    # metres to the monument wall
CLEAR_T, CLEAR_C = cfg.get("tree_clear_m", [7.0, 4.0])
crown = np.zeros((NX, NY, NZ), bool); tree_id = np.zeros((NX, NY, NZ), np.int32)
trunk = np.zeros((NX, NY, NZ), bool); trunk_id = np.zeros((NX, NY, NZ), np.int32)
isv = (L[:, 3] == 1) & (L[:, 2] > G[li, lj] + 1.0)
segv = seg[li[isv], lj[isv]]; zv = L[isv, 2]
FOLIAGE = {"green": (10, 2, 288), "green2": (2, 2, 288), "deep": (288, 2, 288), "olive": (330, 2, 288),
           "yellow": (115, 330, 2), "orange": (191, 25, 484), "rust": (25, 484, 320)}
tree_fam = {}; why = {}; conifer = {}; young = np.zeros((NX, NY), bool); trunk_at = {}
objs = ndi.find_objects(seg); mobjs = ndi.find_objects(markers)
blocked2d = sett | stairs | wall_ln | plinth2d
for t in range(1, ntree + 1):
    sl = objs[t - 1] if t - 1 < len(objs) else None
    if sl is None:
        continue
    cells = np.argwhere(seg[sl] == t) + [sl[0].start, sl[1].start]
    mc = np.argwhere(markers[mobjs[t - 1]] == t) + [mobjs[t - 1][0].start, mobjs[t - 1][1].start]
    ti, tj = np.round(mc.mean(0)).astype(int)
    if edge_m[ti, tj] < 1.5:
        why["edge"] = why.get("edge", 0) + 1; continue
    if mondist[ti, tj] < CLEAR_T:
        why["monument"] = why.get("monument", 0) + 1; continue
    gt = ground_z[ti, tj]; zt = DSM[mc[:, 0], mc[:, 1]].max()
    hgt = zt - gt
    if hgt < cfg.get("tree_min_h", 6.0):
        why["low"] = why.get("low", 0) + 1; young[cells[:, 0], cells[:, 1]] = True; continue
    if blocked2d[ti, tj]:                       # stem on a paved path or wall: move it to the nearest free cell
        free = cells[~blocked2d[cells[:, 0], cells[:, 1]]]
        if not len(free):
            why["paved"] = why.get("paved", 0) + 1; continue
        ti, tj = free[np.argmin((free[:, 0] - ti) ** 2 + (free[:, 1] - tj) ** 2)]
    Rm = np.clip(np.sqrt(len(cells) / np.pi) / CM * 1.1, 2.0, 0.40 * hgt + 2.0)
    zz = zv[segv == t]
    base_c = np.percentile(zz, 8) if len(zz) > 20 else gt + 0.4 * hgt
    base_c = np.clip(base_c, gt + max(2.5, 0.3 * hgt), zt - max(2.0, 0.45 * hgt))
    cc = np.median(topcol[cells[:, 0], cells[:, 1]], 0)
    hh, ss, vv = hsv(cc)
    if ss < 0.15 or vv < 0.22:
        fam = "deep"
    elif hh < 22:
        fam = "rust"
    elif hh < 42:
        fam = "orange"
    elif hh < 58:
        fam = "yellow" if vv > 0.45 else "olive"
    elif hh < 85:
        fam = "olive" if vv < 0.36 else "green"
    else:
        fam = "green" if vv > 0.34 else "deep"
    con = fam == "deep" and hgt > 8
    if fam in ("rust", "orange", "yellow"):      # leafless / brown in the aerial photos: summer canopy, a few autumn accents
        fam = fam if rng.random() < 0.15 else "green"
    if fam == "green":
        fam = pick(["green", "green2", "olive"], [5, 3, 1.5], rng.random())
    tree_fam[t] = fam; conifer[t] = con; trunk_at[t] = (ti, tj)
    zm = 0.5 * (base_c + zt); a = zt - zm
    for (ci, cj) in cells:
        rr = np.hypot(ci - ti, cj - tj) / CM / Rm
        # crowns round off towards the model edge and the canopy edge (paths, clearing) instead of ending in a flat face
        rr = np.hypot(rr, max(0.0, 1.0 - (min(edge_m[ci, cj], dcan[ci, cj] + 0.5) - 0.5) / 3.0))
        if rr >= 1.0 or edge_m[ci, cj] < 0.5 or mondist[ci, cj] < CLEAR_C:
            continue
        if con:
            top_c = min(DSM[ci, cj] + 0.6, zt - rr * (zt - base_c) * 1.05)
            bot_c = max(base_c - 1.0 + rr * 1.5, ground_z[ci, cj] + 1.0)
        else:
            f = (1 - rr ** 2.4) ** (1 / 2.4)
            top_c = min(DSM[ci, cj] + 0.4, zm + a * f)
            top_c -= 0.8 * max(0.0, 1.0 - dist_b[ci, cj] / 2.0)
            bot_c = max(zm - a * f * 0.9, ground_z[ci, cj] + 2.0)
        if top_c - bot_c < 0.8:
            continue
        k0 = max(kB + 3 * int(round((kof(bot_c) - kB) / 3)), surf_k[ci, cj] + 1)
        k1 = min(kB + 3 * int(round((kof(top_c) + 1 - kB) / 3)) - 1, NZ - 1)
        if k1 >= k0:
            crown[ci, cj, k0:k1 + 1] = True; tree_id[ci, cj, k0:k1 + 1] = t
crown &= ~solid & ~fig & ~furn
fp_id = np.where(crown, tree_id, 0).max(2)
for t in list(tree_fam):
    fp = fp_id == t
    n = int(fp.sum())
    thin = not ndi.binary_erosion(fp, structure=np.ones((3, 3)), border_value=0).any()
    if n < 8 or thin:
        why["thin"] = why.get("thin", 0) + 1
        crown[tree_id == t] = False; tree_fam.pop(t)
tree_id[~crown] = 0
alive = np.unique(tree_id[crown])
for t in list(tree_fam):
    if t not in alive:
        tree_fam.pop(t); why["stick"] = why.get("stick", 0) + 1
# trunks run up from the ground one brick layer into the (solid) crown, so the crown rests on its trunk
nmoved = 0
for t in list(tree_fam):
    sel = tree_id == t
    fp = sel.any(2)
    cells = np.argwhere(fp & ~blocked2d)
    if not len(cells):
        cells = np.argwhere(fp)
    ti, tj = trunk_at[t]
    ci, cj = cells[np.argmin((cells[:, 0] - ti) ** 2 + (cells[:, 1] - tj) ** 2)]
    ks = np.nonzero(sel[ci, cj])[0]
    if not len(ks):
        continue
    ktop, kbot = ks.max(), ks.min()
    kstop = kB + 3 * (-(-(kbot - kB) // 3)) + 3
    kstop = min(kstop, kB + 3 * ((ktop - kB) // 3))
    k0 = surf_k[ci, cj] + 1
    kstop = max(kstop, kbot + 1, k0 + 2)
    kstop = min(kstop, ktop)
    trunk[ci, cj, k0:kstop] = True; trunk_id[ci, cj, k0:kstop] = t
    crown[ci, cj, k0:kstop] = False; tree_id[ci, cj, k0:kstop] = 0
    nmoved += (ci, cj) != (ti, tj)
trunk &= ~solid & ~fig
print(why)
print("trees", len(tree_fam), "of", ntree, "conifers", sum(1 for t in tree_fam if conifer[t]),
      {f: sum(1 for x in tree_fam.values() if x == f) for f in FOLIAGE})

paved = sett | stairs | gravel | plinth2d | wall_ln
bushcol = (~(seg > 0)) & ~paved & (LOWVEG >= 2) & (chm > 0.6) & (edge_m >= 1.0)
bushcol |= (~(seg > 0)) & ~paved & (chm > 0.8) & (chm <= 3.0) & (Vc >= 2) & (edge_m >= 1.0)
bushcol = ndi.binary_opening(bushcol, iterations=2)
bushcol |= young & ~paved & (edge_m >= 1.0)
bushcol &= ~crown.any(2) & ~zone & ~lawn | (young & ~paved & ~zone)
bushcol &= ~crown.any(2)
bh = np.where(young, np.clip(0.45 * chm, 1.2, 3.0), np.clip(chm, 0.6, 1.8))
bush = bushcol[..., None] & (K > surf_k[..., None]) & (K <= (surf_k + np.round(bh / H)).astype(int)[..., None])
bush &= ~crown & ~trunk & ~solid & ~furn

# ------------------------------------------------------------------ colouring setup
occ = solid | crown | trunk | bush | fig | furn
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

# ------------------------------------------------------------------ terrain (forest floor, lawns, paths, stairs)
ter = solid & ~mon
under = ndi.binary_dilation(seg > 0, iterations=2) | vegmask
green = ((h_t > 50) & (h_t < 200) & (s_t > 0.10))
forest_floor = pick([28, 308, 70, 288, 330], [5, 3, 2, 1.5, 1.5], blot2)        # leaf litter, moss
meadow = pick([2, 10, 330, 2], [6, 3, 1, 1], blot2c)                              # mown lawn: calm patches
rough = np.where(green, pick([2, 330, 288, 10], [5, 3, 2, 1], blot2), pick([28, 330, 308, 70], [5, 3, 2, 1], blot2))
gcol = np.where(under, forest_floor, np.where(lawn, meadow, rough))
covered = crown.any(2) | ndi.binary_erosion(under, iterations=2)
gcol = np.where(covered, np.where(blot2c < 0.65, 28, 308), gcol)
gcol = np.where(gravel, pick([19, 19, 28], [5, 2, 1], blot2f), gcol)              # fine gravel paths
gcol = np.where(sett, np.where(blot2f < 0.85, 71, 72), gcol)                      # sett (Pflaster)
gcol = np.where(stairs, 71, gcol)
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
psel = ter & (K == sk) & (sett | stairs | gravel)[..., None]
kind[psel] = TILE; mat[psel] = M_PAVE
cut = ter & exp_side & ~((K >= sk - 1) & (K <= sk))
wave = (np.sin(I2 * 0.05 + J2 * 0.03) * 2.0)[..., None]
band = np.floor(K + wave).astype(int) % 23
strata = np.select([band < 2, band < 10, band < 12, band < 20], [308, 28, 19, 28], 28)      # sandstone of the Osning
strata = np.where((K >= sk - 5) & (K < sk - 1), np.where(noise < 0.3, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ the base colours (one colour per material)
ms = mon & exposed
zc = np.broadcast_to(ZC, mon.shape)
pl_s = ms & (zc < Z_PL)
code[pl_s] = 28; kind[pl_s] = SOLID; mat[mon & (zc < Z_PL)] = M_FAC
pl_top = pl_s & exp_top
code[pl_top] = 71; kind[pl_top] = TILE; mat[pl_top] = M_PAVE              # walkway round the base
wall_s = ms & (zc >= Z_PL) & (zc < Z_UB)
code[wall_s] = 28; kind[wall_s] = SOLID; mat[mon & (zc >= Z_PL) & (zc < Z_UB)] = M_FAC
pil = wall_s & (np.abs(arc) <= PIL_HALF)[..., None] & (zc < Z_CORN)
code[pil] = 19                                                             # lit pillar faces (Tan)
corn_top = wall_s & exp_top
code[corn_top] = 19; kind[corn_top] = TILE
dome_s = ms & (zc >= Z_UB)
code[dome_s] = 84; kind[dome_s] = SOLID; mat[mon & (zc >= Z_UB)] = M_ROOF       # reddish sandstone dome
fig_c = 378                                                                 # copper patina (Sand Green)
code[fig] = fig_c; kind[fig] = SOLID; mat[fig] = M_FIG          # figure: plates only (bricks.py)
tipk = slice(ktip - 2, ktip + 1)
cone = np.zeros_like(fig); cone[si, sj, tipk] = True
kind[cone] = CONE

# ------------------------------------------------------------------ plaza furniture
def put(i, j, k, color, knd, mt=M_FAC):
    if 0 <= i < NX and 0 <= j < NY and 0 <= k < NZ and not occ[i, j, k]:
        occ[i, j, k] = True; code[i, j, k] = color; kind[i, j, k] = knd; mat[i, j, k] = mt
        return True
    return False
fw = furn & (K > sk) & (K <= kwall[..., None])
code[fw] = 28; kind[fw] = SOLID; mat[fw] = M_FAC
code[fw & exp_top] = 19; kind[fw & exp_top] = TILE
fh = furn & ~fw
code[fh] = np.where(blot3[fh] < 0.5, 288, 2); kind[fh] = LEAF; mat[fh] = M_VEG
for (i, j) in np.argwhere(bench_area & ~wall_ln):
    put(i, j, surf_k[i, j] + 1, 28, SOLID); put(i, j, surf_k[i, j] + 2, 19, TILE)
for (i, j) in np.argwhere(fence & ~zone):
    if (i + j) % 3 == 0:
        put(i, j, surf_k[i, j] + 1, 70, TRUNK); put(i, j, surf_k[i, j] + 2, 70, TRUNK); put(i, j, surf_k[i, j] + 3, 70, TRUNK)
for (i, j) in benches:
    if put(i, j, surf_k[i, j] + 1, 72, SOLID):
        put(i, j, surf_k[i, j] + 2, 70, TILE)
for (i, j) in boards:
    k = surf_k[i, j] + 1
    if put(i, j, k, 72, TRUNK):
        for dk in range(1, 5):
            put(i, j, k + dk, 72, TRUNK)
        put(i, j, k + 5, 0, TILE)
for (i, j) in memorials:                     # memorial stones: small sandstone blocks
    for di in (0, 1):
        for dj in (0, 1):
            for dk in range(1, 6):
                put(i + di, j + dj, surf_k[i, j] + dk, 28, SOLID)
# canopy roof (building=roof, OSM 969895583): four posts and a dark roof slab 2.6 m above the ground
cv = np.argwhere(canopy)
if len(cv):
    kr = int(surf_k[canopy].max()) + 13
    i0, j0 = cv.min(0); i1, j1 = cv.max(0)
    for (i, j) in ((i0, j0), (i0, j1), (i1, j0), (i1, j1)):
        for k in range(surf_k[i, j] + 1, kr):
            put(i, j, k, 72, TRUNK)
    for (i, j) in cv:
        put(i, j, kr, 72, SOLID); put(i, j, kr + 1, 72, SOLID)
print("furniture: walls", int(fw.sum()), "hedges", int(fh.sum()), "benches", len(benches), "boards", len(boards))

# ------------------------------------------------------------------ vegetation
code[trunk] = 70; kind[trunk] = TRUNK; mat[trunk | crown | bush] = M_VEG
blotL = blot3c[:, :, Ksn]
cvis = crown & exposed
ctop = crown & exp_top
topb = np.zeros_like(crown)
for k0 in range(kB, NZ, 3):
    topb[:, :, k0:k0 + 3] = ctop[:, :, k0:k0 + 3].any(2)[..., None]
for t, fam in tree_fam.items():
    l1, l2, l3 = FOLIAGE[fam]
    sel = crown & (tree_id == t)
    c_top = np.where(blotL < 0.6, l1, l2); c_side = np.where(blotL < 0.55, l2, l3)
    code[sel] = np.where(topb, c_top, c_side)[sel]
kind[crown] = LEAF
kind[cvis & exp_top & (noise > 0.25)] = SOLID
kind[crown & ~exposed] = HIDDEN
bc_ = pick([288, 2, 330, 10, 28], [4, 4, 3, 1, 1], blot3)
code[bush] = bc_[bush]; kind[bush] = LEAF

# ------------------------------------------------------------------ interior
kind[occ & ~exposed & (kind == AIR)] = HIDDEN
kind[occ & ~exposed & (kind == SOLID) & ~fig] = HIDDEN
code[occ & (code < 0)] = 28
kind[occ & (kind == AIR)] = SOLID
code[~occ] = -1; kind[~occ] = AIR

# ------------------------------------------------------------------ plinth + nameplate (south side, read from the south)
MW, ME, MS, MN, PL = 2, 2, 9, 2, 6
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
inside_ = np.zeros((NX2, NY2), bool); inside_[MW:MW + NX, MS:MS + NY] = foot2d
kind2[inside_, PL - 1] = HIDDEN
FONT = {
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "M": ["1...1", "11.11", "1.1.1", "1.1.1", "1...1", "1...1", "1...1"],
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
    "D": ["1111.", "1...1", "1...1", "1...1", "1...1", "1...1", "1111."],
    "K": ["1...1", "1..1.", "1.1..", "11...", "1.1..", "1..1.", "1...1"],
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
    " ": ["..."] * 7,
}
text = cfg.get("title", cfg["name"]).upper()
glyphs = [FONT.get(ch, FONT[" "]) for ch in text]
total = sum(len(g[0]) for g in glyphs) + len(glyphs) - 1
icur = MW + NX // 2 - total // 2
j_bot = 1                                   # plate rows 1..7 in the south margin; letter tops point north
letters = np.zeros((NX2, NY2), bool)
for g in glyphs:
    for r in range(7):
        for c_ in range(len(g[r])):
            if g[r][c_] == "1":
                letters[icur + c_, j_bot + 6 - r] = True
    icur += len(g[0]) + 1
code2[letters, PL - 1] = 297; kind2[letters, PL - 1] = LETTER; mat2[letters, PL - 1] = M_LET

np.savez_compressed(out, code=code2, kind=kind2, mat=mat2, plinth=PL, seg=seg, foot=foot2d, origin=np.array([MW, MS, kmin]),
                    cfg=json.dumps(cfg), z_cut=ZCUT,
                    meta=json.dumps(dict(centre_local=[cx, cy], Z_DO=Z_DO, Z_TIP=Z_TIP, sword=[int(si), int(sj), int(kg), int(ktip)],
                                         R_WALL=R_WALL)))
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", occ2.sum(), "visible", (occ2 & (kind2 != HIDDEN)).sum())
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

"""Stage B (Drachenfels, Koenigswinter): turn the raw voxel grid into a LEGO landscape diorama, 1 stud = 4 m.

Every voxel gets a LEGO colour (LDraw code, -1 = air) and a 'kind' that later decides the part type:
  SOLID  visible plate/brick material        TILE   smooth top (paths, plateau, track, roofs, plinth)
  HIDDEN interior (may be hollowed)          TRUNK  1x1 round column (tree trunks, spire shafts)
  LEAF   tree crown                          LETTER nameplate glyph tile
  CONE   1x1 cone (spire tips)
mat: 1 terrain 2 roof 3 facade 4 flat top 5 vegetation 6 plinth 7 cut 8 letter 9 glass/window 10 spire 11 railway

Sources: DGM1 (terrain), LiDAR column statistics (work/lidar_cols.npz: forest canopy, ruin walls, tower tips),
LoD2 (buildings), 3D-Mesh (colours), OSM (track, platforms, paths, roads, vineyard, plateau, ruin outline).
Output: work/model.npz
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from collections import deque
from scipy import ndimage as ndi
from PIL import Image, ImageDraw
import pyproj
from palette import LEGO
from frame import Frame

AIR, SOLID, TILE, HIDDEN, TRUNK, LEAF, LETTER, CONE = 0, 1, 2, 3, 4, 5, 6, 7
M_TERR, M_ROOF, M_FAC, M_FLAT, M_VEG, M_PLINTH, M_CUT, M_LET, M_GLASS, M_SPIRE, M_RAIL = range(1, 12)

cfg = json.load(open(sys.argv[1])); v = np.load(sys.argv[2]); out = sys.argv[3]
C = np.load(cfg.get("lidar_cols", "work/lidar_cols.npz"))
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
rng = np.random.default_rng(7)
FR = Frame(cfg)
G = v["G"]; RGB, NS = v["rgb"], v["n"]
kof = lambda z: np.floor((np.asarray(z) - Z0) / H).astype(int)
krd = lambda z: np.round((np.asarray(z) - Z0) / H).astype(int)
K = np.arange(NZ)[None, None, :]
I2, J2 = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
noise = rng.random((NX, NY, NZ), dtype=np.float32); noise2d = rng.random((NX, NY))

def blotch(shape, sigma):
    f = ndi.gaussian_filter(rng.random(shape), sigma)
    r = np.empty(f.size); r[np.argsort(f, axis=None)] = np.arange(f.size) / f.size
    return r.reshape(shape)
blot2 = blotch((NX, NY), 1.6)
blot2f = blotch((NX, NY), 0.8)
blot3 = blotch((NX, NY, NZ), (1.0, 1.0, 1.5)).astype(np.float32)

def pick(choices, weights, u):
    cw = np.cumsum(weights) / np.sum(weights)
    return np.asarray(choices)[np.minimum(np.searchsorted(cw, u), len(choices) - 1)]

def hsv(c):
    c = np.asarray(c, float) / 255.0; mx = c.max(-1); mn = c.min(-1); d = mx - mn + 1e-9
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    h = np.where(mx == r, (g - b) / d % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) * 60
    return h, d / (mx + 1e-9), mx

def nearest(rgb, cands):
    """nearest LEGO colour (plain RGB distance, slightly brightness-weighted) among candidate codes"""
    rgb = np.asarray(rgb, float)
    d = [np.sum((rgb - np.array(LEGO[c][1])) ** 2 * np.array([0.3, 0.45, 0.25])) for c in cands]
    return int(cands[int(np.argmin(d))])

def top_of(a):
    return np.where(a.any(2), NZ - 1 - np.argmax(a[:, :, ::-1], 2), -1)

# ------------------------------------------------------------------ OSM rasters (model frame)
tr = pyproj.Transformer.from_crs(4326, 25832, always_xy=True)
seen, OSM = set(), []
for fn in (cfg["osm"], cfg["osm_extra"]):
    for e in json.load(open(fn))["elements"]:
        if (e["type"], e["id"]) not in seen:
            seen.add((e["type"], e["id"])); OSM.append(e)
BYID = {(e["type"], e["id"]): e for e in OSM}

def to_cell(geom, f=1):
    xs, ys = tr.transform([p["lon"] for p in geom], [p["lat"] for p in geom])
    u, w = FR.to_local(xs, ys)
    return [((a - XA) / S * f, (NY - (b - YA) / S) * f) for a, b in zip(u, w)]

def raster(draw_fn, f=1, thr=0.5):
    im = Image.new("L", (NX * f, NY * f), 0); d = ImageDraw.Draw(im); draw_fn(d, f)
    a = np.asarray(im, dtype=np.float32)[::-1].T / 255.0
    if f > 1:
        a = a.reshape(NX, f, NY, f).mean((1, 3))
    return a >= thr

def rings(e):
    """outer rings of a way or multipolygon relation (member ways joined end to end)"""
    if e["type"] == "way":
        return [e["geometry"]] if len(e.get("geometry") or []) > 2 else []
    segs = [list(m["geometry"]) for m in e.get("members", []) if m.get("role") == "outer" and m.get("geometry")]
    out_, key = [], lambda p: (round(p["lat"], 7), round(p["lon"], 7))
    while segs:
        ring = segs.pop(0)
        while key(ring[0]) != key(ring[-1]):
            for n, s in enumerate(segs):
                if key(s[0]) == key(ring[-1]): ring += s[1:]; segs.pop(n); break
                if key(s[-1]) == key(ring[-1]): ring += s[::-1][1:]; segs.pop(n); break
            else:
                break
        out_.append(ring)
    return out_

def polys(sel, f=4, thr=0.5):
    return raster(lambda d, f_: [d.polygon(to_cell(r, f_), fill=255) for e in OSM if sel(e.get("tags", {}), e)
                                for r in rings(e) if len(r) > 2], f, thr)

def lines(sel, width_m=None):
    def draw(d, f_):
        for e in OSM:
            tg = e.get("tags", {})
            if e["type"] == "way" and e.get("geometry") and sel(tg, e):
                w = width_m(tg) if width_m else 1.0
                d.line(to_cell(e["geometry"], f_), fill=255, width=max(1, int(round(w / S * f_))))
    return raster(draw, 1, 0.5)

is_dfb = lambda tg, e: tg.get("railway") == "narrow_gauge"
track = lines(is_dfb)
viaduct = lines(lambda tg, e: is_dfb(tg, e) and tg.get("bridge") == "viaduct")
platform = polys(lambda tg, e: e["id"] in (167051793, 458833298, 815065288), 4, 0.3)
RW = {"trunk": 9.0, "trunk_link": 6.0, "primary": 8.0, "secondary": 7.0, "tertiary": 6.5, "residential": 5.5,
      "unclassified": 5.0, "living_street": 4.5, "service": 4.0}
road = lines(lambda tg, e: tg.get("highway") in RW and tg.get("area") != "yes", lambda tg: RW[tg["highway"]])
foot = lines(lambda tg, e: tg.get("highway") in ("footway", "path", "steps", "pedestrian", "cycleway", "track", "bridleway")
             and tg.get("area") != "yes")
dbrail = lines(lambda tg, e: tg.get("railway") in ("rail", "light_rail"))
plateau = polys(lambda tg, e: e["id"] in (32901114, 488287659) or (tg.get("highway") == "pedestrian" and tg.get("area") == "yes"), 4, 0.4)
parking = polys(lambda tg, e: tg.get("amenity") == "parking")
vine = polys(lambda tg, e: tg.get("landuse") == "vineyard")
lawn_osm = polys(lambda tg, e: tg.get("landuse") in ("grass", "meadow") or tg.get("leisure") in ("park", "garden") or tg.get("natural") == "grassland")
cliff = lines(lambda tg, e: tg.get("natural") == "cliff") | polys(lambda tg, e: tg.get("natural") in ("bare_rock", "scree"))
ruin = polys(lambda tg, e: e["id"] == 11198453 and e["type"] == "relation", 4, 0.3)
obld = polys(lambda tg, e: "building" in tg)
burg_osm = polys(lambda tg, e: e["id"] == 118449146, 4, 0.3)
print("osm cells: track", int(track.sum()), "viaduct", int(viaduct.sum()), "platform", int(platform.sum()), "road", int(road.sum()),
      "foot", int(foot.sum()), "plateau", int(plateau.sum()), "vineyard", int(vine.sum()), "ruin", int(ruin.sum()))

def node_cell(lat, lon):
    x, y = tr.transform(lon, lat); u, w = FR.to_local(x, y)
    return int(np.clip((u - XA) // S, 0, NX - 1)), int(np.clip((w - YA) // S, 0, NY - 1))
BERG = node_cell(50.66454, 7.21092)          # OSM halt "Drachenfels" (Bergstation)
MITTEL = node_cell(50.66906, 7.20786)        # OSM station "Schloß Drachenburg" (Mittelstation)

# ------------------------------------------------------------------ photo colours (top surface)
hastex = NS > 0
toptex = np.where(hastex.any(2), NZ - 1 - np.argmax(hastex[:, :, ::-1], 2), 0)
topcol = RGB[I2, J2, toptex].astype(float)
tcs = np.stack([ndi.gaussian_filter(topcol[..., c], 0.7) for c in range(3)], -1)
h_t, s_t, v_t = hsv(tcs)

# ------------------------------------------------------------------ LiDAR columns
nb, nv, npts = C["nb"], C["nv"], np.maximum(C["npts"], 1)
zb90, zbmax, zv95 = C["zb90"], C["zbmax"], C["zv95"]
chm = np.nan_to_num(zv95 - G, nan=0.0)
chm = np.where(nv >= 8, chm, 0.0)

# ------------------------------------------------------------------ the track: order, height profile
kG = np.clip(np.round((G - Z0) / H).astype(int), 1, NZ - 1)     # number of terrain plates per column
lab_t, _ = ndi.label(track, structure=np.ones((3, 3)))
bi, bj = BERG
if not track[bi, bj]:
    dd, (ti_, tj_) = ndi.distance_transform_edt(~track, return_indices=True); bi, bj = int(ti_[bi, bj]), int(tj_[bi, bj])
dist = np.full((NX, NY), -1, int); dist[bi, bj] = 0; q = deque([(bi, bj)])
while q:
    i, j = q.popleft()
    for di in (-1, 0, 1):
        for dj in (-1, 0, 1):
            a, b = i + di, j + dj
            if 0 <= a < NX and 0 <= b < NY and track[a, b] and dist[a, b] < 0:
                dist[a, b] = dist[i, j] + 1; q.append((a, b))
trk = dist >= 0
dmax = dist.max()
deck = trk & (C["nbr"] >= 20) & np.isfinite(C["zbr90"]) & (C["zbr90"] > G + 1.0)     # LiDAR bridge class (viaduct, underpasses)
zsrc = np.where(deck, C["zbr90"], G)
gprof = np.array([zsrc[dist == d].mean() for d in range(dmax + 1)])
# isotonic (non-increasing with distance from the Bergstation) fit = pool adjacent violators
blocks = [[g, 1] for g in gprof]; st_ = []
for b in blocks:
    st_.append(b)
    while len(st_) > 1 and st_[-2][0] < st_[-1][0]:
        g2, n2 = st_.pop(); g1, n1 = st_.pop(); st_.append([(g1 * n1 + g2 * n2) / (n1 + n2), n1 + n2])
zprof = np.concatenate([[g] * n for g, n in st_])
zprof = ndi.uniform_filter1d(zprof, 3, mode="nearest")
zt = np.where(trk, zprof[np.clip(dist, 0, dmax)], np.nan)
kT = np.where(trk, np.round((zt - Z0) / H).astype(int), 0)
fill = trk & (kT > kG)
bridge = trk & (deck | viaduct) & (kT - kG >= 2)
print(f"track cells {int(trk.sum())}, length {dmax} cells, z {zprof[0]:.0f} -> {zprof[-1]:.0f} m, raised {int(fill.sum())}, "
      f"max raise {int((kT - kG)[trk].max())} plates, max cut {int((kG - kT)[trk].max())}, bridge cells {int(bridge.sum())}")
kG0 = kG.copy()
kG = np.where(trk, kT, kG)
# platforms at the level of the nearest track cell
_, (pi_, pj_) = ndi.distance_transform_edt(~trk, return_indices=True)
plat = platform & ~trk
kG = np.where(plat, kT[pi_, pj_], kG)

# ------------------------------------------------------------------ buildings (LoD2 + LiDAR), ruin (LiDAR)
LD = np.load(cfg["lod2_raster"])
locc = LD["occ"] >= 128
ltop = np.where(locc.any(2), NZ - 1 - np.argmax(locc[:, :, ::-1], 2), -1)     # top voxel index of LoD2
ruinz = ndi.binary_dilation(ruin, iterations=2)
# LoD2 models the castle ruin as one big block over the summit (and the keep as a gabled house): not used
_lp = json.load(open(os.path.join(os.path.dirname(cfg["lod2_raster"]), "lod2_parts.json")))
_rid = [n for n, p_ in enumerate(_lp) if p_["id"] in cfg.get("lod2_ruin_ids", [])]
lod_ruin = np.isin(LD["part"], _rid)
bm = (ltop >= kG + 1) & ~ruinz & ~trk & ~plat & ~lod_ruin
bm = ndi.binary_opening(bm, structure=np.ones((2, 2))) | (bm & (ltop >= kG + 4))
lab_b, nbld = ndi.label(bm)
sz = ndi.sum(bm, lab_b, range(1, nbld + 1))
bm = np.isin(lab_b, 1 + np.nonzero(sz >= 2)[0])
# roof heights: LoD2, raised to the laser roof (90th percentile of masonry returns) where the scan is dense
zlod = Z0 + (ltop + 1) * H
zr = np.where(bm, zlod, np.nan)
good = bm & (nb >= 6) & np.isfinite(zb90) & (zb90 > G + 2.0)
zr = np.where(good, np.maximum(zr, np.minimum(zb90, zlod + 12.0)), zr)
zr = np.where(bm, ndi.median_filter(np.nan_to_num(zr, nan=-1e3), size=3), np.nan)
zr = np.where(bm & (zr < G + 2.0), np.where(np.isfinite(zlod), zlod, G + 3), zr)
ktopb = np.where(bm, np.maximum(krd(zr) - 1, kG), -1)                        # last building voxel index
lab_b, nbld = ndi.label(bm)
print("buildings", nbld, "columns", int(bm.sum()))

# ruin: masonry returns inside the OSM outline of the Burgruine
rz = np.where(np.isfinite(zb90), zb90, -1e3)
rw = ruinz & (nb >= 3) & (rz > G + 2.0) & (nb >= 0.25 * nv)
rw |= ruinz & np.isfinite(zbmax) & (zbmax > G + 8.0) & (nb >= 2)
rtop = np.where(rw, np.maximum(rz, np.where(np.isfinite(zbmax) & (zbmax - rz < 6), zbmax - 0.8, rz)), np.nan)
krt = np.where(rw, np.maximum(krd(rtop) - 1, kG), -1)
print("ruin wall columns", int(rw.sum()), "ruin top", float(np.nanmax(rtop)) if rw.any() else None)

# ------------------------------------------------------------------ occupancy
terrain = K < kG[..., None]
struct = bm[..., None] & (K >= kG[..., None]) & (K <= ktopb[..., None])
ruinv = rw[..., None] & (K >= kG[..., None]) & (K <= krt[..., None])
surf_k = kG - 1                                                    # top terrain voxel index

# ------------------------------------------------------------------ forest
gy_, gx_ = np.gradient(G); slope0 = np.hypot(gx_, gy_) / S
open_ = bm | rw | trk | plat | plateau | road | dbrail | parking
clear = ndi.binary_dilation(bm, iterations=1) | ndi.binary_dilation(rw, iterations=1) | plateau | road | dbrail | parking
clear |= ndi.binary_dilation(trk, structure=np.ones((3, 3))) | plat
clear |= ndi.binary_dilation(burg_osm, iterations=1) | ndi.binary_dilation(bm & burg_osm, iterations=2)   # free view on the Drachenburg
veg2d = (chm > 3.0) & (nv >= 15) & ~clear
veg2d = ndi.binary_opening(ndi.binary_closing(veg2d, iterations=2), iterations=1) & ~clear
rockface = (slope0 > 1.25) & ndi.binary_dilation(cliff, iterations=2)
veg2d &= ~rockface
zc = G + ndi.gaussian_filter(ndi.median_filter(np.where(veg2d, chm, 0.0), size=3), 0.9)
zc = np.where(veg2d, np.maximum(zc, G + 3.2), G)
kc = np.where(veg2d, np.maximum(krd(zc) - 1, surf_k + 2), -1)        # top crown voxel per column
# individual trees: tree tops (local maxima, >= 3 studs apart) and Voronoi segments around them, max radius 2.5 studs
chs = np.where(veg2d, zc - G, 0.0)
tops = veg2d & (chs >= ndi.maximum_filter(chs, size=5)) & (chs > 3.0)
for it in range(4):
    markers, ntree = ndi.label(tops)
    dmk, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
    far = veg2d & (dmk > 2.6)
    if not far.any():
        break
    tops |= far & ((I2 % 4) == (it % 4)) & ((J2 % 4) == ((it * 2) % 4))
    tops |= far & (ndi.maximum_filter(np.where(far, chs, 0), size=5) <= chs) & (it == 3)
markers, ntree = ndi.label(tops)
_, (ni, nj) = ndi.distance_transform_edt(markers == 0, return_indices=True)
seg = np.where(veg2d, markers[ni, nj], 0)
idx = np.arange(1, ntree + 1)
ms_t = np.r_[0, ndi.median(surf_k, seg, idx)].astype(int)             # typical ground under the tree
mk_t = np.r_[0, ndi.maximum(np.where(veg2d, kc, -1), seg, idx)].astype(int)
h_t_ = np.r_[0, ndi.maximum(chs, seg, idx)]
dep_t = np.clip(np.round(0.35 * h_t_ / H), 2, 4).astype(int)
kb_t = np.maximum(ms_t + 2, mk_t - dep_t)                             # one flat crown base per tree
kcb = np.where(veg2d, np.maximum(kb_t[seg], surf_k + 2), 0)          # flat crown base, raised over higher ground
kc = np.where(veg2d, np.maximum(kc, kcb + 1), -1)                    # at least two plates of foliage everywhere
crown = veg2d[..., None] & (K >= kcb[..., None]) & (K <= kc[..., None])
trunk2d = tops & veg2d
peak = trunk2d
trunk = trunk2d[..., None] & (K > surf_k[..., None]) & (K < kcb[..., None])
print("forest columns", int(veg2d.sum()), "trees", ntree, "crown voxels", int(crown.sum()), "trunk voxels", int(trunk.sum()))

# ------------------------------------------------------------------ trains (stylised railcars of the Drachenfelsbahn)
# livery after photos (green body, light grey roof, window band); 1 stud wide, 3 studs per railcar
def path_cells(d0, n, near=None):
    cells = []
    for d in range(d0, d0 + n):
        cs = np.argwhere(dist == d)
        if not len(cs):
            return []
        if near is not None:
            cs = cs[np.argsort(np.hypot(cs[:, 0] - near[0], cs[:, 1] - near[1]))]
        cells.append(tuple(cs[0]))
    return cells
trains = []
trains.append(path_cells(1, 6))                                          # Doppel-ET at the Bergstation
dm = dist[MITTEL] if trk[MITTEL] else int(np.median(dist[trk & (np.hypot(I2 - MITTEL[0], J2 - MITTEL[1]) < 3)]))
trains.append(path_cells(max(int(dm) - 1, 1), 3, near=MITTEL))          # single ET at the Mittelstation
train = np.zeros((NX, NY, NZ), np.int16) - 1
for t_ in trains:
    for n, (i, j) in enumerate(t_):
        k0 = kG[i, j]
        train[i, j, k0] = 2; train[i, j, k0 + 1] = 0 if (n % 3) != 0 else 2; train[i, j, k0 + 2] = 151
print("trains", [len(t_) for t_ in trains], [t_[0] if t_ else None for t_ in trains])
trainv = train >= 0

# ------------------------------------------------------------------ occupancy and colouring setup
crown &= ~(terrain | struct | ruinv | trainv); trunk &= ~(terrain | struct | ruinv | trainv | crown)
occ = terrain | struct | ruinv | crown | trunk | trainv
code = np.full((NX, NY, NZ), -1, np.int16); kind = np.zeros((NX, NY, NZ), np.uint8)
mat = np.zeros((NX, NY, NZ), np.uint8)
def airmap(o):
    pad = np.pad(o, 1)
    return {nm: ~pad[1 + dx:1 + dx + NX, 1 + dy:1 + dy + NY, 1 + dz:1 + dz + NZ]
            for nm, (dx, dy, dz) in {"xp": (1, 0, 0), "xm": (-1, 0, 0), "yp": (0, 1, 0), "ym": (0, -1, 0),
                                     "zp": (0, 0, 1), "zm": (0, 0, -1)}.items()}
air = airmap(occ)
exp_side = air["xp"] | air["xm"] | air["yp"] | air["ym"]
exp_top = air["zp"]
exposed = exp_side | exp_top | (air["zm"] & (K > 0))
sk = surf_k[..., None]
DIRS4 = {"xp": (1, 0), "xm": (-1, 0), "yp": (0, 1), "ym": (0, -1)}

# ------------------------------------------------------------------ terrain surface
slope = slope0
under = veg2d | (chm > 2.0)
rock = ((slope > 1.05) & ~under) | (cliff & (slope > 0.6)) | rockface
rock |= (slope > 1.4) & (chm < 6)
green = ((h_t > 55) & (h_t < 170) & (s_t > 0.12)) | lawn_osm
forest_floor = np.where(blot2 < 0.8, 288, 308)
meadow = pick([10, 2, 330], [6, 4, 1.0], blot2)
meadow = np.where(noise2d < 0.005, 14, np.where(noise2d > 0.996, 15, meadow))
rockc = pick([71, 151, 28, 72], [5, 2.5, 1.2, 0.8], blot2f)
sett = pick([71, 151, 71, 72], [5, 2, 2, 0.4], np.clip(0.7 * blot2f + 0.3 * noise2d, 0, 0.999))
gcol = np.where(under, forest_floor, np.where(green | ~((s_t < 0.15) & (v_t > 0.5)), meadow, 71))
gkind = np.full((NX, NY), SOLID, np.uint8)
gcol = np.where(rock, rockc, gcol)
# vineyard rows (artistic): vine rows down the slope with soil lanes between them
vrow = vine & ~under & ~rock
gcol = np.where(vrow, np.where(I2 % 2 == 0, np.where(blot2f < 0.5, 2, 330), 28), gcol)
gkind[vrow & (I2 % 2 == 1)] = TILE
pth = foot & ~under & ~vrow & ~bm
gcol = np.where(pth, pick([19, 28, 19], [5, 2, 1], blot2f), gcol); gkind[pth] = TILE
pav = (plateau | parking) & ~bm
gcol = np.where(pav, sett, gcol); gkind[pav] = TILE
rd = (road | dbrail) & ~bm & ~trk
gcol = np.where(rd, np.where(dbrail & ~road, 28, np.where(noise2d < 0.05, 71, 72)), gcol); gkind[rd] = TILE
gcol = np.where(plat, np.where(blot2f < 0.75, 71, 151), gcol); gkind[plat] = TILE
ballast = ndi.binary_dilation(trk, structure=np.ones((3, 3))) & ~trk & ~bm & ~plat & ~pav & ~rd & ~veg2d
gcol = np.where(ballast, np.where(blot2f < 0.7, 71, 28), gcol); gkind[ballast] = TILE      # track bed beside the rails
gcol = np.where(trk, 0, gcol); gkind[trk] = TILE
ter = terrain
gsurf = ter & (K >= sk - 1) & (K <= sk) & exposed
code[gsurf] = np.broadcast_to(gcol[..., None], code.shape)[gsurf]
kind[gsurf] = SOLID; mat[gsurf] = M_TERR
tsel = ter & (K == sk) & (gkind[..., None] == TILE); kind[tsel] = TILE
mat[ter & (K == sk) & trk[..., None]] = M_RAIL
kind[ter & (K == sk) & trainv[:, :, :].any(2)[..., None]] = SOLID    # studs under the railcars
# raised track (embankment / viaduct) and steep paved edges: masonry
wallmask = (bridge[..., None] & ter & (K >= kG0[..., None]) & (K < sk)) | ((pav | plat)[..., None] & ter & exp_side & (K < sk))
wallc = np.where(blot3 < 0.6, 72, 71).astype(np.int16)
code[wallmask & exposed] = wallc[wallmask & exposed]
# viaduct arches (every second stud along the viaduct is open below the deck)
nva = 0
for i, j in np.argwhere(bridge):
    g0 = int(kG0[i, j])
    if kG[i, j] - g0 >= 3 and dist[i, j] % 2 == 1:
        ks = slice(max(g0, 1), kG[i, j] - 2)
        occ[i, j, ks] = False; code[i, j, ks] = -1; kind[i, j, ks] = AIR; terrain[i, j, ks] = False; nva += 1
print("viaduct arches", nva)
# cut faces: soil band, then volcanic rock layers (artistic)
border = ((I2 == 0) | (I2 == NX - 1) | (J2 == 0) | (J2 == NY - 1))[..., None]
inner_step = ter & exp_side & ~border & (K < sk - 1) & ~wallmask                 # steps inside the landscape: surface colour
code[inner_step] = np.broadcast_to(gcol[..., None], code.shape)[inner_step]; kind[inner_step] = SOLID; mat[inner_step] = M_TERR
cut = ter & exp_side & border & ~((K >= sk - 1) & (K <= sk)) & ~wallmask
wave = (np.sin(I2 * 0.07 + J2 * 0.04) * 2.0 + np.sin(J2 * 0.05 + 1.0) * 2.5)[..., None]
band = np.floor(K + wave).astype(int) % 21
strata = np.select([band < 3, band < 8, band < 9, band < 15, band < 17], [28, 71, 72, 19, 28], 72)
strata = np.where((band >= 3) & (band < 8) & (noise < 0.10), 151, strata)
strata = np.where((band >= 9) & (band < 15) & (noise < 0.10), 28, strata)
strata = np.where((K >= sk - 4) & (K < sk - 1), np.where(noise < 0.35, 308, 70), strata)
code[cut] = strata[cut]; kind[cut] = SOLID; mat[cut] = M_CUT

# ------------------------------------------------------------------ buildings: roof / facade split, one colour each
st = struct & exposed
STEP = 3
roof_side = np.zeros(code.shape, bool); fac_side = np.zeros(code.shape, bool)
for nm, (dx, dy) in DIRS4.items():
    nt = np.full((NX, NY), -1)
    xs = slice(max(dx, 0), NX + min(dx, 0)); xd = slice(max(-dx, 0), NX + min(-dx, 0))
    ys = slice(max(dy, 0), NY + min(dy, 0)); yd = slice(max(-dy, 0), NY + min(-dy, 0))
    nt[xd, yd] = ktopb[xs, ys]
    gentle = (nt >= 0) & (ktopb - nt <= STEP)
    e = st & air[nm]
    roof_side |= e & gentle[..., None] & (K > nt[..., None])
    fac_side |= e & ~(gentle[..., None] & (K > nt[..., None]))
roofv = (st & exp_top) | (roof_side & ~fac_side)
facade = st & ~roofv
# photo colours per voxel (for the per-building medians only)
w_ = NS.astype(np.float32); have = w_ > 0
frgb = np.zeros(RGB.shape, np.float32); frgb[have] = RGB[have]
for it in range(3):
    a2 = np.stack([ndi.uniform_filter(frgb[..., c] * have, 3) for c in range(3)], -1)
    w2 = ndi.uniform_filter(have.astype(np.float32), 3)
    newly = (~have) & (w2 > 0.01); frgb[newly] = a2[newly] / w2[newly][..., None]; have |= newly
FAC_C = [19, 151, 71, 15]
ROOF_C = [72, 0, 320]
bcols = {}
for b in range(1, nbld + 1):
    colm = (lab_b == b)[..., None]
    fsel = facade & colm; rsel = roofv & colm
    fc = np.median(frgb[fsel], 0) if fsel.sum() > 3 else np.array([200, 190, 170])
    rc = np.median(frgb[rsel], 0) if rsel.sum() > 3 else np.array([90, 90, 95])
    fcode = nearest(fc * 1.15, FAC_C); rcode = nearest(rc, ROOF_C)
    bcols[b] = (fcode, rcode)
    code[fsel] = fcode; kind[fsel] = SOLID; mat[fsel] = M_FAC
    code[rsel] = rcode; kind[rsel] = SOLID; mat[rsel] = M_ROOF
kind[roofv & exp_top & (np.isin(code, [71, 151, 28]))] = TILE                    # flat light roofs: tiles
# the Drachenburg: light stone, dark slate roofs (after the photo), whatever the mesh median says
bb = np.unique(lab_b[burg_osm & bm]); bb = bb[bb > 0]
_ens = np.zeros((NX, NY), bool); _bi = np.argwhere(burg_osm)
if len(_bi):
    _c = _bi.mean(0); _ens = np.hypot(I2 - _c[0], J2 - _c[1]) < 26                    # Drachenburg with its Vorburg
bb = np.unique(np.r_[bb, [b for b in np.unique(lab_b[_ens & bm]) if b > 0 and (lab_b == b).sum() >= 20]]).astype(int)
burgb = np.isin(lab_b, bb)
for b in bb:
    colm = (lab_b == b)[..., None]
    code[facade & colm] = 19; code[roofv & colm] = 72; bcols[int(b)] = (19, 72)
# plateau buildings (after a 2022 photo): white-plastered house with a slate roof, the flat-roofed glass cube
RT = LD["rtype"]
pb = np.unique(lab_b[ndi.binary_dilation(plateau, iterations=3) & bm]); pb = pb[pb > 0]
glass2d = np.zeros((NX, NY), bool)
for b in pb:
    cb = lab_b == b
    flat = cb & (RT == 1000)
    print("  plateau building", int(b), "columns", int(cb.sum()), "roof types", dict(zip(*[x.tolist() for x in np.unique(RT[cb], return_counts=True)])))
    hs_ = (cb & ~flat)[..., None]; fl_ = flat[..., None]
    code[facade & hs_] = 151; code[roofv & hs_] = 72
    code[facade & fl_] = 0; code[roofv & fl_] = 72; mat[facade & fl_] = M_GLASS
    kind[roofv & fl_ & exp_top] = TILE
    glass2d |= flat; bcols[int(b)] = (151, 72)
print("building colours", {int(b): c for b, c in bcols.items()})
# window rows (artistic): one dark plate per storey (3 plates) on every second stud of the walls
hpl = K - kG[..., None]
STOREY = max(2, int(round(4.5 / H)))
nwin = 0
for nm, (dx, dy) in DIRS4.items():
    u = (J2 if dx != 0 else I2)[..., None]
    f = facade & air[nm] & ((hpl % STOREY) == 1) & (hpl >= 1) & ((u % 2) == 0) & ~glass2d[..., None]
    f &= np.pad(struct[:, :, 1:], ((0, 0), (0, 0), (0, 1)))                       # wall continues above
    code[f] = 0; mat[f] = M_GLASS; nwin += int(f.sum())
print("window voxels", nwin)

# spires from the laser maxima (Drachenburg towers): 1x1 round shaft with a cone
def column(i, j, k0, n_round, color=72, finial=72):
    k1 = min(NZ - 4, k0 + n_round)
    occ[i, j, k0:k1] = True; code[i, j, k0:k1] = color; kind[i, j, k0:k1] = TRUNK; mat[i, j, k0:k1] = M_SPIRE
    occ[i, j, k1:k1 + 3] = True; code[i, j, k1:k1 + 3] = finial; kind[i, j, k1:k1 + 3] = CONE; mat[i, j, k1:k1 + 3] = M_SPIRE
zbm = np.where(bm & np.isfinite(zbmax), zbmax, -1e3)
cand = burgb & (zbm >= ndi.maximum_filter(zbm, size=5)) & (zbm - zr > 5.0)
cand = sorted([(float(zbm[i, j]), int(i), int(j)) for i, j in np.argwhere(cand)], reverse=True)[:3]
nsp = 0
for n_, (zmax_, i, j) in enumerate(cand):
    if n_ == 0:
        # main tower of the Drachenburg: 2x2 stone shaft, slate cap, then the spire up to the laser maximum
        best = None
        for di in (-1, 0):
            for dj in (-1, 0):
                cs = [(i + di + a, j + dj + b) for a in (0, 1) for b in (0, 1)]
                if all(0 <= a < NX and 0 <= b < NY and bm[a, b] for a, b in cs):
                    sc = sum(np.nan_to_num(zb90[a, b]) for a, b in cs)
                    if best is None or sc > best[0]:
                        best = (sc, cs)
        cs = best[1] if best else [(i, j)]
        kb_ = max(kof(zmax_ - 13.0), max(ktopb[a, b] for a, b in cs) + 2)
        for a, b in cs:
            ks = slice(kG[a, b], kb_ + 1)
            occ[a, b, ks] = True; code[a, b, ks] = 19; kind[a, b, ks] = SOLID; mat[a, b, ks] = M_FAC
            code[a, b, kb_ - 4:kb_ - 1] = 0                                   # belfry-like dark openings (artistic)
            occ[a, b, kb_ + 1:kb_ + 3] = True; code[a, b, kb_ + 1:kb_ + 3] = 72; kind[a, b, kb_ + 1:kb_ + 3] = SOLID
            mat[a, b, kb_ + 1:kb_ + 3] = M_SPIRE
        k = kb_ + 3; n_round = kof(zmax_) - k - 3
        print(f"  main tower at {cs}: shaft top {Z0 + (kb_ + 1) * H:.1f} m, spire to {zmax_:.1f} m ({n_round} plates)")
        if n_round >= 1:
            column(i, j, k, n_round); nsp += 1
    else:
        k = ktopb[i, j] + 1; n_round = kof(zmax_) - k - 3
        print(f"  spire at ({i},{j}): roof {Z0 + k * H:.1f} m, laser max {zmax_:.1f} m -> shaft {n_round} plates")
        if n_round >= 1:
            kind[i, j, k - 1] = SOLID
            column(i, j, k, n_round, color=19, finial=72); nsp += 1
print("spires", nsp)

# ------------------------------------------------------------------ ruin (trachyte rubble: grey with light/brown patches)
rv = ruinv & exposed
ruinc = np.select([blot3 < 0.45, blot3 < 0.75], [71, 72], 28).astype(np.int16)
code[rv] = ruinc[rv]; kind[rv] = SOLID; mat[rv] = M_FAC
crenel = rv & exp_top & (noise < 0.35) & ((I2 + J2) % 2 == 0)[..., None]          # broken wall tops
code[crenel] = -1; kind[crenel] = AIR; occ[crenel] = False
kind[ruinv & exp_top & (code >= 0)] = SOLID

# ------------------------------------------------------------------ vegetation colours
# one colour per tree from the mean photo colour of its crown
mc = np.stack([np.r_[0, ndi.mean(tcs[..., c], seg, idx)] for c in range(3)], -1)
th_, ts_, tv_ = hsv(mc)
famt = np.where(tv_ < 0.24, 288, np.where(tv_ > 0.40, 10, 2))
rt = rng.random(ntree + 1)
famt = np.where(rt < 0.08, 288, np.where(rt > 0.975, 330, famt))
near_t = np.r_[False, ndi.maximum(ndi.binary_dilation(trk, iterations=4).astype(int), seg, idx) > 0]
famt = np.where(near_t & (famt == 2), np.where(rt < 0.5, 288, 10), famt)          # keep the green railcars distinct
fam = famt[seg]
code[crown] = np.broadcast_to(fam[..., None], code.shape)[crown]
kind[crown] = SOLID; mat[crown | trunk] = M_VEG
ktop_c = np.where(veg2d, kc, -1)
leaf = crown & peak[..., None] & (K == ktop_c[..., None])
kind[leaf] = LEAF                                                                # round plate on each tree top
code[trunk] = 70; kind[trunk] = TRUNK

# ------------------------------------------------------------------ railcars
code[trainv] = train[trainv]; kind[trainv] = SOLID; mat[trainv] = M_RAIL
roof_t = trainv & (train == 151); kind[roof_t] = TILE

# ------------------------------------------------------------------ interior
kind[occ & ~exposed & (kind == AIR)] = HIDDEN
code[occ & (code < 0)] = 72
kind[occ & (kind == AIR)] = SOLID
kind[~occ] = AIR; code[~occ] = -1

covered = occ & np.pad(occ[:, :, 1:], ((0, 0), (0, 0), (0, 1)))
kind[covered & (kind == TILE)] = SOLID                                         # studs wherever something sits on top
# ------------------------------------------------------------------ plinth + nameplate (front = Rhine side)
MW, ME, MS, MN, PL = 2, 2, 10, 2, 6
NX2, NY2 = NX + MW + ME, NY + MS + MN
NZ2 = NZ + PL
code2 = np.full((NX2, NY2, NZ2), -1, np.int16); kind2 = np.zeros((NX2, NY2, NZ2), np.uint8)
mat2 = np.zeros((NX2, NY2, NZ2), np.uint8)
mat2[MW:MW + NX, MS:MS + NY, PL:] = mat
mat2[:, :, :PL] = M_PLINTH
code2[MW:MW + NX, MS:MS + NY, PL:] = code
kind2[MW:MW + NX, MS:MS + NY, PL:] = kind
code2[:, :, :PL] = 0; kind2[:, :, :PL] = HIDDEN
kind2[:, :, PL - 1] = TILE
kind2[[0, -1], :, :PL] = SOLID; kind2[:, [0, -1], :PL] = SOLID
inside = np.zeros((NX2, NY2), bool); inside[MW:MW + NX, MS:MS + NY] = True
kind2[inside, PL - 1] = HIDDEN
FONT = {
    "D": ["1111.", "1...1", "1...1", "1...1", "1...1", "1...1", "1111."],
    "R": ["1111.", "1...1", "1...1", "1111.", "1.1..", "1..1.", "1...1"],
    "A": [".111.", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "C": [".111.", "1...1", "1....", "1....", "1....", "1...1", ".111."],
    "H": ["1...1", "1...1", "1...1", "11111", "1...1", "1...1", "1...1"],
    "E": ["11111", "1....", "1....", "1111.", "1....", "1....", "11111"],
    "N": ["1...1", "11..1", "1.1.1", "1..11", "1...1", "1...1", "1...1"],
    "F": ["11111", "1....", "1....", "1111.", "1....", "1....", "1...."],
    "L": ["1....", "1....", "1....", "1....", "1....", "1....", "11111"],
    "S": [".1111", "1....", "1....", ".111.", "....1", "....1", "1111."],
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

np.savez_compressed(out, code=code2, kind=kind2, mat=mat2, plinth=PL, origin=np.array([MW, MS, 0]), cfg=json.dumps(cfg),
                    trk=trk, bm=bm, rw=rw, veg=veg2d, lab_b=lab_b, dist=dist)
occ2 = code2 >= 0
print("model grid", code2.shape, "voxels", int(occ2.sum()), "visible", int((occ2 & (kind2 != HIDDEN)).sum()))
vals, cnts = np.unique(code2[occ2 & (kind2 != HIDDEN)], return_counts=True)
print({LEGO[int(a)][0]: int(b) for a, b in zip(vals, cnts)})

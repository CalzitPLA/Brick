"""Body of the Aachen Rathaus from the cadastre footprint + laser-scan roof facets (after church_geom.py, Siegen).

LoD2 models the town hall as one block with a two-facet roof and no towers (ridge 209.8 m; the laser scan shows
both tower spires at 231 m), so the geometry is rebuilt:
  - walls: the LoD2 ground polygon (cadastre footprint), vertical from the DGM ground. The two stair flights in front
    of the north facade are cut off (they are terrain + steps, not walls); the central bay keeps its 2.6 m projection.
  - roofs: planes fitted to the 3D laser scan (sequential RANSAC, 12 cm tolerance), grouped into roof units by
    adjacency and similar top height; inside a unit the roof is the minimum of its planes (hips), between units the
    maximum (valleys)
  - Marktturm (west end): round base with a steep conical roof fitted to the laser points (z = a + b r);
    the octagonal shaft, lantern and spire above it are built in stylize.py
  - Granusturm (east end): square shaft from the OSM outline up to its parapet walk (laser scan); the crenellation,
    corner turrets, pyramid roof, lantern and spire are built in stylize.py
  - small stair turret at the south-west corner: wall up to the eave, the cone roof is built in stylize.py
  - Postwagen (timber-fronted house on the north-east corner): LoD2 footprint, roof from the scan
Outputs (cfg["church_raster"]):
  occ  (NX,NY,NZ) uint8 solid fraction 0..255 (4x4 sub-samples per stud)
  unit (NX,NY) int  -1 none, 0 Granusturm, 1.. roof units (1 = main roof), 90 Marktturm cone, 91 turret, 95 Postwagen
  roof (NX,NY) float max roof z, eave (NX,NY) float eave height of the unit
and work/church_geom.json: footprints, units with planes/top/eave, tower parameters.
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from matplotlib.path import Path
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
from shapely.geometry import Polygon, box
import pyproj
import lod2
from frame import Frame

cfg = json.load(open(sys.argv[1])); out = sys.argv[2]
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
SUB = 4
FR = Frame(cfg)
RT = cfg["rathaus"]
rng = np.random.default_rng(0)

# ---------------- footprints (LoD2 ground polygons) in model coordinates
corners = np.array(FR.to_world([XA, XA + NX * S, XA, XA + NX * S], [YA, YA, YA + NY * S, YA + NY * S])).T
bb = (corners[:, 0].min() - 30, corners[:, 1].min() - 30, corners[:, 0].max() + 30, corners[:, 1].max() + 30)
F = FP = None
for p in lod2.read(cfg["lod2"], bb):
    if p["id"] == RT["lod2_main"]:
        F = FR.xy_local(max(p["grounds"], key=len))[:, :2]
    if p["id"] == RT["lod2_postwagen"]:
        FP = FR.xy_local(max(p["grounds"], key=len))[:, :2]
assert F is not None and FP is not None, "footprints not found"
PF = Polygon(F).buffer(0)
fn = RT["north_facade_v"]; cb = RT["central_bay"]            # [u0, u1, v]
keep = box(-200, -200, 200, fn).union(box(cb[0], -200, cb[1], cb[2]))
PF = PF.intersection(keep)
PF = max(PF.geoms, key=lambda g: g.area) if PF.geom_type == "MultiPolygon" else PF
PP = Polygon(FP).buffer(0).difference(PF.buffer(0.05))
PP = max(PP.geoms, key=lambda g: g.area) if PP.geom_type == "MultiPolygon" else PP
Fm = np.array(PF.exterior.coords); Fp = np.array(PP.exterior.coords)
print("main footprint %.0f m2 (LoD2 %.0f), Postwagen %.0f m2" % (PF.area, Polygon(F).area, PP.area))

# Granusturm from the OSM outline (cadastre), Marktturm centre / turret from the laser scan (config)
tr = pyproj.Transformer.from_crs(4326, 25832, always_xy=True)
osm = json.load(open(cfg["osm_church"]))["elements"]
gt = [e for e in osm if e.get("id") == RT["osm_granusturm"]][0]
gu, gv = FR.to_local(*tr.transform([p["lon"] for p in gt["geometry"]], [p["lat"] for p in gt["geometry"]]))
GB = [float(gu.min()), float(gu.max()), float(gv.min()), float(gv.max())]
MTc = np.array(RT["markt_centre"]); TUc = np.array(RT["turret_centre"]); TUr = RT["turret_r"]
print("Granusturm box u %.2f..%.2f v %.2f..%.2f" % tuple(GB))

# ---------------- laser points
L = FR.xy_local(np.load(cfg["lidar"]))
U, V, Z = L[:, 0], L[:, 1], L[:, 2]
inM = Path(Fm).contains_points(np.c_[U, V])
inP = Path(Fp).contains_points(np.c_[U, V])
rM = np.hypot(U - MTc[0], V - MTc[1]); rT = np.hypot(U - TUc[0], V - TUc[1])
inGT = (U > GB[0] - 0.6) & (U < GB[1] + 0.6) & (V > GB[2] - 0.6) & (V < GB[3] + 0.6)
inMT = (rM < RT["markt_r"] + 0.3) & (U < MTc[0] + RT["markt_east"])
inTU = rT < TUr + 0.5
cls20 = L[:, 3] == 20

# Marktturm cone: z = a + b r on the west half of the round end
sel = cls20 & inMT & (U < MTc[0] + 1.0) & (rM > RT["shaft_r"] + 0.3) & (Z > 194) & (Z < RT["cone_top"] + 0.5)
A = np.c_[np.ones(sel.sum()), rM[sel]]; cone = np.linalg.lstsq(A, Z[sel], rcond=None)[0]
res = Z[sel] - A @ cone; ok = np.abs(res) < 0.8
cone = np.linalg.lstsq(A[ok], Z[sel][ok], rcond=None)[0]
print("Marktturm cone z = %.2f %+.3f r  (%d pts), z(r=8) %.2f" % (cone[0], cone[1], ok.sum(), cone[0] + 8 * cone[1]))
# turret profile (printed for stylize parameters)
for z in np.arange(194, 209, 1.0):
    s = cls20 & inTU & (Z >= z) & (Z < z + 1)
    if s.sum():
        print("  turret z %5.1f n %3d r50 %.2f rmax %.2f" % (z, s.sum(), np.median(rT[s]), rT[s].max()))

Q = np.c_[U, V, Z][cls20 & (inM | inP) & ~inGT & ~inMT & ~inTU & (Z > 180)]
print("roof points", len(Q))

# ---------------- sequential RANSAC planes, largest 2D-connected inlier set each
tree = cKDTree(Q[:, :2])
rem = np.ones(len(Q), bool); lab = np.full(len(Q), -1); planes = []
for it in range(60):
    idx = np.nonzero(rem)[0]
    if len(idx) < 20:
        break
    best = None
    for t in range(1500):
        a = idx[rng.integers(len(idx))]
        nb = [q for q in tree.query_ball_point(Q[a, :2], 2.5) if rem[q]]
        if len(nb) < 3:
            continue
        tri = Q[rng.choice(nb, 3, replace=False)]
        n = np.cross(tri[1] - tri[0], tri[2] - tri[0]); ln = np.linalg.norm(n)
        if ln < 1e-6 or abs(n[2] / ln) < 0.3:
            continue
        n /= ln
        inl = idx[np.abs((Q[idx] - tri[0]) @ n) < 0.12]
        if best is None or len(inl) > len(best):
            best = inl
    if best is None:
        break
    A = np.c_[Q[best, :2], np.ones(len(best))]; coef = np.linalg.lstsq(A, Q[best, 2], rcond=None)[0]
    res = np.abs(Q[idx, 0] * coef[0] + Q[idx, 1] * coef[1] + coef[2] - Q[idx, 2]); inl = idx[res < 0.15]
    gi = np.clip(((Q[inl, :2] + 80) / 0.6).astype(int), 0, 299)
    grid = np.zeros((300, 300), bool); grid[gi[:, 0], gi[:, 1]] = True
    cc, ncc = ndi.label(ndi.binary_closing(grid, iterations=1))
    lb = cc[gi[:, 0], gi[:, 1]]
    if ncc == 0:
        rem[best] = False; continue
    inl = inl[lb == np.bincount(lb[lb > 0]).argmax()]
    if len(inl) < 20:
        rem[best] = False; continue
    A = np.c_[Q[inl, :2], np.ones(len(inl))]; coef = np.linalg.lstsq(A, Q[inl, 2], rcond=None)[0]
    lab[inl] = len(planes); rem[inl] = False; planes.append(coef)
planes = np.array(planes)
NPL = len(planes)
zmax = np.array([np.percentile(Q[lab == k, 2], 98) for k in range(NPL)])
zmin = np.array([np.percentile(Q[lab == k, 2], 2) for k in range(NPL)])
slope = np.degrees(np.arctan(np.hypot(planes[:, 0], planes[:, 1])))
print("planes", NPL)

# ---------------- sub-sample grid, label = nearest labelled point
NA, NB = NX * SUB, NY * SUB
ua = XA + (np.arange(NA) + 0.5) * S / SUB; vb = YA + (np.arange(NB) + 0.5) * S / SUB
AA, BB = np.meshgrid(ua, vb, indexing="ij")
pts = np.c_[AA.ravel(), BB.ravel()]
insideM = Path(Fm).contains_points(pts).reshape(NA, NB)
insideP = Path(Fp).contains_points(pts).reshape(NA, NB) & ~insideM
inside = insideM | insideP
gtow = (AA > GB[0]) & (AA < GB[1]) & (BB > GB[2]) & (BB < GB[3]) & insideM
rMa = np.hypot(AA - MTc[0], BB - MTc[1])
mtow = insideM & (rMa < RT["markt_r"] + 0.6) & (AA < MTc[0] + RT["markt_east"]) & ~gtow
turr = insideM & (np.hypot(AA - TUc[0], BB - TUc[1]) < TUr + 0.1) & ~mtow
ok = lab >= 0
t2 = cKDTree(Q[ok, :2])
d, nn = t2.query(pts, k=1)
slab = lab[ok][nn].reshape(NA, NB)
slab[~inside | gtow | mtow | turr] = -1
for k in np.unique(slab[slab >= 0]):                       # tiny islands of a facet label -> neighbours
    cc, ncc = ndi.label(slab == k)
    if ncc > 1:
        sz = np.bincount(cc.ravel())
        small = (sz < 40) & (np.arange(len(sz)) > 0)
        slab[small[cc]] = -2
hole = slab == -2
if hole.any():
    _, (ni, nj) = ndi.distance_transform_edt(slab < 0, return_indices=True)
    slab[hole] = slab[ni[hole], nj[hole]]

# ---------------- roof units: adjacency + similar top; the Postwagen's facets form their own unit
parent = list(range(NPL))
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
onP = np.array([insideP[np.clip(int((Q[lab == k, 0].mean() - XA) / S * SUB), 0, NA - 1),
                        np.clip(int((Q[lab == k, 1].mean() - YA) / S * SUB), 0, NB - 1)] for k in range(NPL)])
adj = set()
for sh in ((1, 0), (0, 1)):
    a = slab[:NA - sh[0], :NB - sh[1]]; b = slab[sh[0]:, sh[1]:]
    m = (a >= 0) & (b >= 0) & (a != b)
    adj |= set(zip(a[m].tolist(), b[m].tolist()))
for a, b in adj:
    if onP[a] != onP[b]:
        continue
    if abs(zmax[a] - zmax[b]) < 1.5:
        parent[find(a)] = find(b)
roots = sorted({find(k) for k in range(NPL)}, key=lambda r: -max(zmax[k] for k in range(NPL) if find(k) == r))
members = {r: [k for k in range(NPL) if find(k) == r] for r in roots}
uid = {}
n_ = 1
for r in roots:
    if all(onP[k] for k in members[r]):
        uid[r] = 95 + sum(1 for x in uid.values() if x >= 95)
    else:
        uid[r] = n_; n_ += 1
for r in roots:
    print(f"  unit {uid[r]}: facets {members[r]}, top {max(zmax[k] for k in members[r]):.1f}, "
          f"eave {min(zmin[k] for k in members[r]):.1f}, slopes {[round(slope[k]) for k in members[r]]}")

# ---------------- roof height: max over units (dilated regions) of min over the unit's planes
zr = np.full((NA, NB), -np.inf); su = np.full((NA, NB), -1, np.int32)
for r in roots:
    reg = np.isin(slab, members[r])
    reg = ndi.binary_dilation(reg, iterations=6) & inside & ~gtow & ~mtow & ~turr
    z = np.full((NA, NB), np.inf)
    for k in members[r]:
        z = np.minimum(z, planes[k][0] * AA + planes[k][1] * BB + planes[k][2])
    z = np.minimum(z, max(zmax[k] for k in members[r]) + 0.05)
    upd = reg & (z > zr)
    zr[upd] = z[upd]; su[upd] = uid[r]
eave_u = {uid[r]: float(min(zmin[k] for k in members[r])) for r in roots}
# Granusturm shaft to the parapet walk, Marktturm cone, turret wall
su[gtow] = 0; zr[gtow] = RT["granus_walk"]; eave_u[0] = RT["granus_walk"]
zc_ = np.minimum(cone[0] + cone[1] * rMa, RT["cone_top"])
r1 = [r for r in roots if uid[r] == 1][0]                       # main roof planes run into the tower zone
z1 = np.full((NA, NB), np.inf)
for k in members[r1]:
    z1 = np.minimum(z1, planes[k][0] * AA + planes[k][1] * BB + planes[k][2])
z1 = np.minimum(z1, max(zmax[k] for k in members[r1]) + 0.05)
zc_ = np.where(AA > MTc[0], np.maximum(zc_, z1), zc_)
su[mtow] = 90; zr[mtow] = zc_[mtow]; eave_u[90] = float(cone[0] + cone[1] * RT["markt_r"])
su[turr] = 91; zr[turr] = RT["turret_wall"]; eave_u[91] = RT["turret_wall"]
left = inside & (su < 0)                                       # footprint cells without a roof label
if left.any():
    _, (ni, nj) = ndi.distance_transform_edt(su < 0, return_indices=True)
    su[left] = su[ni[left], nj[left]]; zr[left] = zr[ni[left], nj[left]]
    print("filled", int(left.sum()), "unlabelled sub-samples from neighbours")

# ---------------- ground (DGM) at the sub-samples, solid fraction per voxel
from PIL import Image
dgm = np.vstack([np.asarray(Image.open(f), dtype=np.float64) for f in cfg["dgm"]])
gx0, gy0 = cfg["dgm_origin"]
WX, WY = FR.to_world(AA, BB)
G = dgm[np.clip((gy0 - WY).astype(int), 0, dgm.shape[0] - 1), np.clip((WX - gx0).astype(int), 0, dgm.shape[1] - 1)]
zb = np.where(su >= 0, G - 1.0, np.inf)
zc = Z0 + (np.arange(NZ) + 0.5) * H
occ = np.zeros((NX, NY, NZ), np.float32)
for da in range(SUB):
    for db in range(SUB):
        zt = zr[da::SUB, db::SUB][..., None]; z0_ = zb[da::SUB, db::SUB][..., None]
        occ += (zc[None, None, :] <= zt) & (zc[None, None, :] >= z0_)
occ = np.round(occ / (SUB * SUB) * 255).astype(np.uint8)
pc = su.reshape(NX, SUB, NY, SUB).transpose(0, 2, 1, 3).reshape(NX, NY, SUB * SUB)
unit = np.full((NX, NY), -1, np.int32)
for i in range(NX):
    for j in range(NY):
        v = pc[i, j][pc[i, j] >= 0]
        if len(v) >= SUB * SUB // 2:
            unit[i, j] = np.bincount(v).argmax()
roof = zr.reshape(NX, SUB, NY, SUB).max(axis=(1, 3))
eave = np.where(unit >= 0, np.vectorize(lambda u: eave_u.get(int(u), np.nan))(np.maximum(unit, 0)), np.nan)
np.savez_compressed(out, occ=occ, unit=unit, roof=roof, eave=eave)
json.dump(dict(footprint=Fm.tolist(), postwagen=Fp.tolist(), granus_box=GB, markt_centre=MTc.tolist(),
               cone=cone.tolist(), eave={str(k): v for k, v in eave_u.items()},
               units={str(uid[r]): dict(planes=[planes[k].tolist() for k in members[r]],
                                        top=float(max(zmax[k] for k in members[r])),
                                        eave=float(min(zmin[k] for k in members[r]))) for r in roots}),
          open(os.path.join(os.path.dirname(out), "church_geom.json"), "w"), indent=1)
print("columns", (unit >= 0).sum(), "voxels >=50%", (occ >= 128).sum(), "units", sorted(set(unit[unit >= 0].tolist())))

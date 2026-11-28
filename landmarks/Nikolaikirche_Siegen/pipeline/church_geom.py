"""Church body of the Nikolaikirche from cadastre footprint + laser-scan roof facets (replaces lod2_raster.py).

The LoD2 model of the church is strongly generalised (a four-facet 'Mischform' roof with its ridge 7 m too low,
the tower as a plain pyramid), so the geometry is rebuilt:
  - walls: the LoD2 ground polygon (cadastre footprint) of the church, vertical from the DGM ground
  - roofs: planes fitted to the 3D laser scan (RANSAC, 12 cm tolerance), grouped into roof units
    (hexagonal tent roof, choir, apse, annexes); inside a unit the roof is the minimum of its planes
    (exact hips), between units the maximum (exact valleys)
  - tower: only the square shaft up to the cornice (the top is built in stylize.py)
Outputs (cfg["church_raster"]):
  occ  (NX,NY,NZ) uint8 solid fraction 0..255 (4x4 sub-samples per stud)
  unit (NX,NY) int  -1 none, 0 tower, 1 hexagon nave, 2 choir, 3 apse, 4.. annexes (majority)
  roof (NX,NY) float max roof z, eave (NX,NY) float eave height of the unit
and work/church_geom.json: footprint, hexagon corners, apex, planes per unit.
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from matplotlib.path import Path
from scipy import ndimage as ndi
from scipy.spatial import cKDTree
import lod2
from frame import Frame

cfg = json.load(open(sys.argv[1])); out = sys.argv[2]
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
SUB = 4
FR = Frame(cfg)
TW = cfg["tower"]
rng = np.random.default_rng(0)

# ---------------- footprints (LoD2 ground polygons) in model coordinates
corners = np.array(FR.to_world([XA, XA + NX * S, XA, XA + NX * S], [YA, YA, YA + NY * S, YA + NY * S])).T
bb = (corners[:, 0].min() - 30, corners[:, 1].min() - 30, corners[:, 0].max() + 30, corners[:, 1].max() + 30)
F = None
for p in lod2.read(cfg["lod2"], bb):
    if p["id"] in cfg["lod2_church_ids"]:
        g = max(p["grounds"], key=len)
        F = FR.xy_local(g)[:, :2]
assert F is not None, "church footprint not found"
# tower shaft: square box snapped to the stud grid, centred on a stud
ic = int(round((TW["cu"] - XA) / S - 0.5)); jc = int(round((TW["cv"] - YA) / S - 0.5)); hs = TW["half_studs"]
tu0, tu1 = XA + (ic - hs) * S, XA + (ic + hs + 1) * S
tv0, tv1 = YA + (jc - hs) * S, YA + (jc + hs + 1) * S
print("tower box u %.2f..%.2f v %.2f..%.2f, centre stud (%d,%d)" % (tu0, tu1, tv0, tv1, ic, jc))

# ---------------- laser points on the roofs
L = FR.xy_local(np.load(cfg["lidar"]))
U, V, Z = L[:, 0], L[:, 1], L[:, 2]
inF = Path(F).contains_points(np.c_[U, V], radius=-0.3)
inT = (U > tu0 - 0.6) & (U < tu1 + 0.6) & (V > tv0 - 0.6) & (V < tv1 + 0.6)
Q = np.c_[U, V, Z][inF & ~inT & (Z > 286) & (L[:, 3] == 20)]
print("roof points", len(Q))

# ---------------- sequential RANSAC planes, largest 2D-connected inlier set each
tree = cKDTree(Q[:, :2])
rem = np.ones(len(Q), bool); lab = np.full(len(Q), -1); planes = []
for it in range(40):
    idx = np.nonzero(rem)[0]
    if len(idx) < 25:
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
    A = np.c_[Q[best, :2], np.ones(len(best))]; coef = np.linalg.lstsq(A, Q[best, 2], rcond=None)[0]
    res = np.abs(Q[idx, 0] * coef[0] + Q[idx, 1] * coef[1] + coef[2] - Q[idx, 2]); inl = idx[res < 0.15]
    gi = ((Q[inl, :2] + 60) / 0.6).astype(int)
    grid = np.zeros((220, 220), bool); grid[gi[:, 0], gi[:, 1]] = True
    cc, ncc = ndi.label(ndi.binary_closing(grid, iterations=1))
    lb = cc[gi[:, 0], gi[:, 1]]
    if ncc == 0:
        rem[best] = False; continue
    inl = inl[lb == np.bincount(lb[lb > 0]).argmax()]
    if len(inl) < 25:
        rem[best] = False; continue
    A = np.c_[Q[inl, :2], np.ones(len(inl))]; coef = np.linalg.lstsq(A, Q[inl, 2], rcond=None)[0]
    lab[inl] = len(planes); rem[inl] = False; planes.append(coef)
planes = np.array(planes)
NPL = len(planes)
zmax = np.array([Q[lab == k, 2].max() for k in range(NPL)]); zmin = np.array([Q[lab == k, 2].min() for k in range(NPL)])
slope = np.degrees(np.arctan(np.hypot(planes[:, 0], planes[:, 1])))
print("planes", NPL)

# ---------------- sub-sample grid, label = nearest labelled point
NA, NB = NX * SUB, NY * SUB
ua = XA + (np.arange(NA) + 0.5) * S / SUB; vb = YA + (np.arange(NB) + 0.5) * S / SUB
AA, BB = np.meshgrid(ua, vb, indexing="ij")
inside = Path(F).contains_points(np.c_[AA.ravel(), BB.ravel()]).reshape(NA, NB)
tower = (AA > tu0) & (AA < tu1) & (BB > tv0) & (BB < tv1)
ok = lab >= 0
keep = ~((slope < 5) & (zmax > 310))                              # the tower platform is not a nave roof
ok &= keep[np.maximum(lab, 0)]
t2 = cKDTree(Q[ok, :2])
d, nn = t2.query(np.c_[AA.ravel(), BB.ravel()], k=1)
slab = lab[ok][nn].reshape(NA, NB)
slab[~inside | tower] = -1
# drop tiny islands of a facet label (stray points) and refill them from the surrounding labels
for k in np.unique(slab[slab >= 0]):
    cc, ncc = ndi.label(slab == k)
    if ncc > 1:
        sz = np.bincount(cc.ravel())
        small = (sz < 40) & (np.arange(len(sz)) > 0)
        slab[small[cc]] = -2
hole = slab == -2
if hole.any():
    _, (ni, nj) = ndi.distance_transform_edt(slab < 0, return_indices=True)
    slab[hole] = slab[ni[hole], nj[hole]]

# ---------------- roof units: hexagon = facets reaching the apex; others joined by adjacency + similar top
parent = list(range(NPL))
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
hexf = [k for k in range(NPL) if keep[k] and zmax[k] > 306.0]
for k in hexf[1:]:
    parent[find(k)] = find(hexf[0])
adj = set()
for sh in ((1, 0), (0, 1)):
    a = slab[:NA - sh[0], :NB - sh[1]]; b = slab[sh[0]:, sh[1]:]
    m = (a >= 0) & (b >= 0) & (a != b)
    adj |= set(zip(a[m].tolist(), b[m].tolist()))
for a, b in adj:
    if a in hexf or b in hexf:
        continue
    if abs(zmax[a] - zmax[b]) < 1.5:
        parent[find(a)] = find(b)
roots = sorted({find(k) for k in range(NPL) if keep[k]}, key=lambda r: -max(zmax[k] for k in range(NPL) if find(k) == r))
members = {r: [k for k in range(NPL) if keep[k] and find(k) == r] for r in roots}

def unit_at(pt):
    i, j = int((pt[0] - XA) / S * SUB), int((pt[1] - YA) / S * SUB)
    return find(slab[i, j]) if slab[i, j] >= 0 else None
r_hex = find(hexf[0]); r_choir = unit_at((15.0, -0.3)); r_apse = unit_at((21.5, -0.5))
order = [r_hex, r_choir, r_apse] + [r for r in roots if r not in (r_hex, r_choir, r_apse)]
uid = {r: n + 1 for n, r in enumerate(order)}
for r in order:
    print(f"  unit {uid[r]}: facets {members[r]}, top {max(zmax[k] for k in members[r]):.1f}, "
          f"eave {min(zmin[k] for k in members[r]):.1f}")

# ---------------- roof height: max over units (dilated regions) of min over the unit's planes
zr = np.full((NA, NB), -np.inf); su = np.full((NA, NB), -1, np.int32)
for r in order:
    reg = np.isin(slab, members[r])
    reg = ndi.binary_dilation(reg, iterations=6) & inside & ~tower
    z = np.full((NA, NB), np.inf)
    for k in members[r]:
        z = np.minimum(z, planes[k][0] * AA + planes[k][1] * BB + planes[k][2])
    z = np.minimum(z, max(zmax[k] for k in members[r]) + 0.05)
    upd = reg & (z > zr)
    zr[upd] = z[upd]; su[upd] = uid[r]
su[tower] = 0; zr[tower] = TW["platform"]
eave_u = {uid[r]: float(min(zmin[k] for k in members[r])) for r in order}
eave_u[0] = TW["platform"]

# ---------------- ground (DGM) at the sub-samples, solid fraction per voxel
from PIL import Image
dgm = np.vstack([np.asarray(Image.open(f), dtype=np.float64) for f in cfg["dgm"]])
gx0, gy0 = cfg["dgm_origin"]
WX, WY = FR.to_world(AA, BB)
G = dgm[(gy0 - WY).astype(int), (WX - gx0).astype(int)]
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
np.savez_compressed(out, occ=occ, unit=unit, roof=roof, eave=eave, tower_ij=np.array([ic, jc, hs]))

# ---------------- hexagon corners from the footprint (intersections of the four diagonal sides)
def line(p, q):
    return np.asarray(p, float), np.asarray(q, float) - np.asarray(p, float)
def isect(l1, l2):
    (p, d), (q, e) = l1, l2
    t = np.linalg.solve(np.c_[d, -e], q - p)[0]
    return p + t * d
def nearest_vertex(pt):
    return F[np.argmin(np.hypot(*(F - pt).T))]
A_ = [nearest_vertex(p) for p in [(-10.3, 10.0), (-1.2, 14.0), (0.6, 13.9), (11.0, 8.4), (10.9, -8.9), (0.0, -13.7),
                                   (-1.7, -14.1), (-7.8, -10.6), (-10.2, -9.1)]]
nw, ne = line(A_[0], A_[1]), line(A_[2], A_[3])
se, sw = line(A_[4], A_[5]), line(A_[6], A_[7])
hexc = [A_[0], isect(nw, ne), A_[3], A_[4], isect(se, sw), A_[8]]                 # WNW, N, ENE, ESE, S, WSW
Ah = np.array([[planes[k][0], planes[k][1], -1] for k in members[r_hex]])
apex = np.linalg.lstsq(Ah, -np.array([planes[k][2] for k in members[r_hex]]), rcond=None)[0]
json.dump(dict(footprint=F.tolist(), hex_corners=[list(map(float, c)) for c in hexc], apex=apex.tolist(),
               tower_box=[tu0, tu1, tv0, tv1], eave=eave_u,
               units={uid[r]: dict(planes=[planes[k].tolist() for k in members[r]],
                                    top=float(max(zmax[k] for k in members[r]))) for r in order}),
          open(os.path.join(os.path.dirname(out), "church_geom.json"), "w"), indent=1)
print("apex", apex.round(2), "hexagon corners", np.round(hexc, 2).tolist())
print("columns", (unit >= 0).sum(), "voxels >=50%", (occ >= 128).sum())

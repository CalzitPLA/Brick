"""Rasterise the LoD2 building parts of the castle into the (rotated) voxel grid, 4x4 sub-samples per stud.

- keeps only the buildings inside the fortress (centroid inside the OSM castle outline, buffered); parts listed in
  cfg["lod2_skip"] (id suffixes) are dropped: LoD2 models the whole fortress platform, the Scherpentiner and the
  Kiekstattrondell as flat-roofed blocks and the bridge as a slab - those come from the terrain model and the photo mesh
- (generic) LoD2 tower helmets (ALKIS roof type 4000 above ~30 m) would be replaced by spires up to the laser tip
Outputs (cfg["lod2_raster"], default work/lod2.npz):
  occ   (NX,NY,NZ) uint8 solid fraction 0..255
  part  (NX,NY) int   part index at the column (-1 none), by majority
  eave/zg/ridge (NX,NY) float, roof (NX,NY) max roof z, rtype (NX,NY) roof type code
  spire (NX,NY) int   spire index (-1 none)
and work/lod2_parts.json: per part id, roof type, zg, eave, ridge and wall polygons in model coordinates.
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from matplotlib.path import Path
from shapely.geometry import Polygon, Point
import pyproj
import lod2
from frame import Frame

cfg = json.load(open(sys.argv[1])); out = sys.argv[2]
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
SUB = 4
FR = Frame(cfg)

# ---------------- castle outline (OSM) in model coordinates
tr = pyproj.Transformer.from_crs(4326, 25832, always_xy=True)
osm = json.load(open(cfg["osm_castle"]))["elements"]
ch = [e for e in osm if e.get("id") == cfg["castle_osm_id"]][0]
cx_, cy_ = tr.transform([p["lon"] for p in ch["geometry"]], [p["lat"] for p in ch["geometry"]])
church_poly = Polygon(np.stack(FR.to_local(cx_, cy_), 1)).buffer(3.0)
SKIP = tuple(cfg.get("lod2_skip", []))

# ---------------- LoD2 parts (world bbox generously around the model)
corners = np.array(FR.to_world([XA, XA + NX * S, XA, XA + NX * S], [YA, YA, YA + NY * S, YA + NY * S])).T
bb = (corners[:, 0].min(), corners[:, 1].min(), corners[:, 0].max(), corners[:, 1].max())
loc = lambda P: FR.xy_local(P)
parts = []
for p in lod2.read(cfg["lod2"], bb):
    for key in ("roofs", "walls", "grounds"):
        p[key] = [loc(q) for q in p[key]]
    allp = np.concatenate(p["roofs"] + p["walls"] + p["grounds"])
    if church_poly.contains(Point(allp[:, 0].mean(), allp[:, 1].mean())) and not p["id"].endswith(SKIP):
        parts.append(p)
        print("  part", p["id"][-12:], p["roof_type"], "zg %.1f eave %.1f ridge %.1f" % (p["zg"], p["eave"], p["ridge"]))
print("LoD2 castle parts", len(parts))

# ---------------- spires: tip heights from the laser scan
L = FR.xy_local(np.load(cfg["lidar"]))
L = L[L[:, 2] < cfg.get("spire_tip_max", 1e9)]
spires = []
for n, p in enumerate(parts):
    if p["roof_type"] == "4000" and p["eave"] - p["zg"] > 30:
        R = np.concatenate(p["roofs"])
        hull = Polygon(R[:, :2]).convex_hull if len(R) >= 3 else None
        from shapely.geometry import MultiPoint
        hull = MultiPoint([tuple(q) for q in R[:, :2]]).convex_hull
        inside = np.array([hull.contains(Point(x, y)) for x, y in L[:, :2]]) if len(L) else np.zeros(0, bool)
        zt = np.sort(L[inside, 2])[-3:]
        tip = float(np.median(zt)) if len(zt) else p["ridge"]
        top_pts = L[inside][np.argsort(L[inside, 2])[-5:], :2]
        c = np.array(hull.centroid.coords[0])
        verts = np.array(hull.exterior.coords)[:-1]
        spires.append(dict(part=n, eave=p["eave"], tip=tip, c=c, verts=verts))
        print(f"spire on part {n}: eave {p['eave']:.1f} LoD2 apex {p['ridge']:.1f} -> laser tip {tip:.1f}, "
              f"centre {c.round(1)}, top points at {top_pts.mean(0).round(1)}")

def spire_z(sp, X, Y):
    """Height of the octagonal pyramid at (X, Y); -inf outside its base."""
    c, V = sp["c"], sp["verts"]
    s = np.full(X.shape, -np.inf)
    for a, b in zip(V, np.roll(V, -1, 0)):
        e = b - a; nrm = np.array([e[1], -e[0]])
        if np.dot(a - c, nrm) < 0:
            nrm = -nrm
        s = np.maximum(s, ((X - c[0]) * nrm[0] + (Y - c[1]) * nrm[1]) / np.dot(a - c, nrm))
    z = sp["eave"] + (sp["tip"] - sp["eave"]) * (1 - s)
    return np.where(s <= 1.0, z, -np.inf)

# ---------------- rasterise roofs
NA, NB = NX * SUB, NY * SUB
zr = np.full((NA, NB), -np.inf); pid = np.full((NA, NB), -1, np.int32)
ua = XA + (np.arange(NA) + 0.5) * S / SUB; vb = YA + (np.arange(NB) + 0.5) * S / SUB
for n, p in enumerate(parts):
    for poly in p["roofs"]:
        if len(poly) < 3:
            continue
        c = poly.mean(0); u_, s_, vt = np.linalg.svd(poly - c); nrm = vt[2]
        if abs(nrm[2]) < 1e-3:
            continue
        a0 = max(0, int(np.floor((poly[:, 0].min() - XA) / S * SUB))); a1 = min(NA, int(np.ceil((poly[:, 0].max() - XA) / S * SUB)) + 1)
        b0 = max(0, int(np.floor((poly[:, 1].min() - YA) / S * SUB))); b1 = min(NB, int(np.ceil((poly[:, 1].max() - YA) / S * SUB)) + 1)
        if a1 <= a0 or b1 <= b0:
            continue
        AA, BB = np.meshgrid(ua[a0:a1], vb[b0:b1], indexing="ij")
        inside = Path(poly[:, :2]).contains_points(np.stack([AA.ravel(), BB.ravel()], 1), radius=1e-6).reshape(AA.shape)
        z = c[2] - (nrm[0] * (AA - c[0]) + nrm[1] * (BB - c[1])) / nrm[2]
        z = np.clip(z, poly[:, 2].min(), poly[:, 2].max())
        blk = zr[a0:a1, b0:b1]; pb = pid[a0:a1, b0:b1]
        upd = inside & (z > blk)
        blk[upd] = z[upd]; pb[upd] = n
sid = np.full((NA, NB), -1, np.int32)
AA, BB = np.meshgrid(ua, vb, indexing="ij")
for m, sp in enumerate(spires):
    z = spire_z(sp, AA, BB)
    upd = z > zr
    zr[upd] = z[upd]; pid[upd] = sp["part"]
    sid[np.isfinite(z)] = m
zg_s = np.where(pid >= 0, np.array([p["zg"] for p in parts] + [0.0])[pid], np.inf)

zc = Z0 + (np.arange(NZ) + 0.5) * H
occ = np.zeros((NX, NY, NZ), np.float32)
for da in range(SUB):
    for db in range(SUB):
        zt = zr[da::SUB, db::SUB][..., None]; zb = zg_s[da::SUB, db::SUB][..., None]
        occ += (zc[None, None, :] <= zt) & (zc[None, None, :] >= zb)
occ = np.round(occ / (SUB * SUB) * 255).astype(np.uint8)

def majority(a, frac=3):
    pc = a.reshape(NX, SUB, NY, SUB).transpose(0, 2, 1, 3).reshape(NX, NY, SUB * SUB)
    res = np.full((NX, NY), -1, np.int32)
    for i in range(NX):
        for j in range(NY):
            v = pc[i, j][pc[i, j] >= 0]
            if len(v) >= SUB * SUB // frac:
                res[i, j] = np.bincount(v).argmax()
    return res
part = majority(pid); spire = majority(sid, 4)
arr = lambda key, d: np.where(part >= 0, np.array([p[key] for p in parts] + [d])[part], d)
rt = np.where(part >= 0, np.array([int(p["roof_type"] or 0) for p in parts] + [0])[part], 0)
roof = zr.reshape(NX, SUB, NY, SUB).max(axis=(1, 3))
np.savez_compressed(out, occ=occ, part=part, eave=arr("eave", np.nan), zg=arr("zg", np.nan),
                    ridge=arr("ridge", np.nan), roof=roof, rtype=rt, spire=spire,
                    spire_tip=np.array([sp["tip"] for sp in spires]), spire_c=np.array([sp["c"] for sp in spires]),
                    spire_eave=np.array([sp["eave"] for sp in spires]))
json.dump([dict(id=p["id"], roof_type=p["roof_type"], zg=p["zg"], eave=p["eave"], ridge=p["ridge"],
                walls=[w.tolist() for w in p["walls"]], roofs=[r.tolist() for r in p["roofs"]],
                spire=any(sp["part"] == n for sp in spires)) for n, p in enumerate(parts)],
          open(os.path.join(os.path.dirname(out), "lod2_parts.json"), "w"))
print("columns with LoD2", (part >= 0).sum(), "voxels >=50%", (occ >= 128).sum(),
      "roof types", dict(zip(*np.unique(rt[part >= 0], return_counts=True))))

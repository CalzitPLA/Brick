"""Rasterise the LoD2 building parts of the castle into the (rotated) voxel grid, 4x4 sub-samples per stud.

- keeps all LoD2 parts whose centroid lies inside the model grid
- the LoD2 roofs of Schnellenberg are partly generalised to flat boxes; stylize.py therefore takes the roof
  heights from the laser scan / photo mesh and uses LoD2 mainly for footprints, ground and eave heights
Outputs (cfg["lod2_raster"], default work/lod2.npz):
  occ   (NX,NY,NZ) uint8 solid fraction 0..255
  part  (NX,NY) int   part index at the column (-1 none), by majority
  eave/zg/ridge (NX,NY) float, roof (NX,NY) max roof z, rtype (NX,NY) roof type code
and work/lod2_parts.json: per part id, roof type, zg, eave, ridge, wall and roof polygons in model coordinates.
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from matplotlib.path import Path
import lod2
from frame import Frame

cfg = json.load(open(sys.argv[1])); out = sys.argv[2]
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
SUB = 4
FR = Frame(cfg)

corners = np.array(FR.to_world([XA, XA + NX * S, XA, XA + NX * S], [YA, YA, YA + NY * S, YA + NY * S])).T
bb = (corners[:, 0].min(), corners[:, 1].min(), corners[:, 0].max(), corners[:, 1].max())
parts = []
for p in lod2.read(cfg["lod2"], bb):
    for key in ("roofs", "walls", "grounds"):
        p[key] = [FR.xy_local(q) for q in p[key]]
    allp = np.concatenate(p["roofs"] + p["walls"] + p["grounds"])
    cu, cv = allp[:, 0].mean(), allp[:, 1].mean()
    if XA < cu < XA + NX * S and YA < cv < YA + NY * S:
        parts.append(p)
print("LoD2 parts in grid", len(parts))

NA, NB = NX * SUB, NY * SUB
zr = np.full((NA, NB), -np.inf); pid = np.full((NA, NB), -1, np.int32); fid = np.full((NA, NB), -1, np.int32)
fcen, fnrm, fzr = [], [], []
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
        blk = zr[a0:a1, b0:b1]; pb = pid[a0:a1, b0:b1]; fb = fid[a0:a1, b0:b1]
        upd = inside & (z > blk)
        blk[upd] = z[upd]; pb[upd] = n; fb[upd] = len(fcen)
        fcen.append(c); fnrm.append(nrm); fzr.append((poly[:, 2].min(), poly[:, 2].max()))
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
part = majority(pid, 2)
arr = lambda key, d: np.where(part >= 0, np.array([p[key] for p in parts] + [d])[part], d)
rt = np.where(part >= 0, np.array([int(p["roof_type"] or 0) for p in parts] + [0])[part], 0)
roof = zr.reshape(NX, SUB, NY, SUB).max(axis=(1, 3))
fin = np.isfinite(zr).reshape(NX, SUB, NY, SUB)
cov = fin.mean(axis=(1, 3))                                   # share of the column covered by LoD2 roofs
roofm = np.where(cov > 0, np.where(fin, zr.reshape(NX, SUB, NY, SUB), 0).sum(axis=(1, 3)) / np.maximum(fin.sum(axis=(1, 3)), 1), np.nan)
np.savez_compressed(out, occ=occ, part=part, eave=arr("eave", np.nan), zg=arr("zg", np.nan),
                    ridge=arr("ridge", np.nan), roof=roof, roofm=roofm, cov=cov, pidsub=pid, fidsub=fid,
                    fcen=np.array(fcen).reshape(-1, 3), fnrm=np.array(fnrm).reshape(-1, 3), fzr=np.array(fzr).reshape(-1, 2), rtype=rt)
json.dump([dict(id=p["id"], roof_type=p["roof_type"], zg=p["zg"], eave=p["eave"], ridge=p["ridge"],
                walls=[w.tolist() for w in p["walls"]], roofs=[r.tolist() for r in p["roofs"]],
                grounds=[g.tolist() for g in p["grounds"]]) for n, p in enumerate(parts)],
          open(out.replace(".npz", "_parts.json"), "w"))
print("columns with LoD2", (part >= 0).sum(), "voxels >=50%", (occ >= 128).sum(),
      "roof types", dict(zip(*np.unique(rt[part >= 0], return_counts=True))))

"""Stage A: build the raw voxel grid (1 stud x 1 stud x 1 plate) from the geodata.

Grid: i east, j north, k up.  Cell (i,j,k) spans
  x in [xa + i*s, xa + (i+1)*s], y in [ya + j*s, ...], z in [z0 + k*h, z0 + (k+1)*h], h = 0.4*s
Outputs work/vox.npz with
  G        bare-earth height per column (DGM1, bilinear at cell centers)
  mesh     solid fraction of the photo mesh per voxel (0..255), from 4x4 sub-rays x 4 sub-samples
  rgb/n    mean texture color + sample count of mesh surface points per voxel
  veg/bld  LiDAR vegetation / building-class point counts per voxel (above ground)
  dsm      LiDAR max z per column
"""
import json, os, sys, numpy as np
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import Frame

cfg = json.load(open(sys.argv[1])); out = sys.argv[2]
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
H = 0.4 * S; Z0, NZ = cfg["z0"], cfg["nz"]
SUB, SUBZ = 4, 4
FR = Frame(cfg)

# ---------------- ground (DGM1) ----------------
tiles = [np.asarray(Image.open(f), dtype=np.float64) for f in cfg["dgm"]]
grid = cfg.get("dgm_grid") or [[n] for n in range(len(tiles))]          # rows north -> south, columns west -> east
dgm = np.vstack([np.hstack([tiles[n] for n in row]) for row in grid])
gx0, gy0 = cfg["dgm_origin"]
def dgm_at(x, y):
    c = x - gx0 - 0.5; r = gy0 - y - 0.5
    c0 = np.floor(c).astype(int); r0 = np.floor(r).astype(int); fc = c - c0; fr = r - r0
    return (dgm[r0, c0] * (1 - fc) * (1 - fr) + dgm[r0, c0 + 1] * fc * (1 - fr)
            + dgm[r0 + 1, c0] * (1 - fc) * fr + dgm[r0 + 1, c0 + 1] * fc * fr)
ii, jj = np.meshgrid(np.arange(NX), np.arange(NY), indexing="ij")
G = dgm_at(*FR.to_world(XA + (ii + 0.5) * S, YA + (jj + 0.5) * S))
print("ground", G.min(), G.max())

# ---------------- mesh ray casting ----------------
cl = np.load(cfg["cloud"])
org = cl["origin"]
T = cl["tris"].astype(np.float64) + org            # (n,3,3) absolute
T = FR.xy_local(T.reshape(-1, 3)).reshape(-1, 3, 3)  # -> model frame
u = (T[..., 0] - XA) / S * SUB; v = (T[..., 1] - YA) / S * SUB; w = T[..., 2]
NA, NB = NX * SUB, NY * SUB
amin = np.ceil(u.min(1) - 0.5).astype(int); amax = np.floor(u.max(1) - 0.5).astype(int)
bmin = np.ceil(v.min(1) - 0.5).astype(int); bmax = np.floor(v.max(1) - 0.5).astype(int)
amin = np.maximum(amin, 0); bmin = np.maximum(bmin, 0); amax = np.minimum(amax, NA - 1); bmax = np.minimum(bmax, NB - 1)
area2 = (u[:, 1] - u[:, 0]) * (v[:, 2] - v[:, 0]) - (u[:, 2] - u[:, 0]) * (v[:, 1] - v[:, 0])
e1 = T[:, 1] - T[:, 0]; e2 = T[:, 2] - T[:, 0]
a3 = np.linalg.norm(np.cross(e1, e2), axis=1)
nz = np.cross(e1, e2)[:, 2] / np.maximum(a3, 1e-12)
ok = (amax >= amin) & (bmax >= bmin) & (np.abs(nz) > 0.02)
idx = np.nonzero(ok)[0]
print("triangles in grid", len(idx), "of", len(T), " up-facing share", (nz[idx] > 0).mean())
wa = (amax - amin + 1)[idx]; hb = (bmax - bmin + 1)[idx]
R, Zh, Sg = [], [], []
for da in range(wa.max()):
    sa = idx[wa > da]; hsa = hb[wa > da]
    for db in range(hsa.max() if len(hsa) else 0):
        t = sa[hsa > db]
        pa = amin[t] + da + 0.5; pb = bmin[t] + db + 0.5
        # barycentric
        d = area2[t]
        l1 = ((u[t, 2] - pa) * (v[t, 0] - pb) - (u[t, 0] - pa) * (v[t, 2] - pb)) / d
        l2 = ((u[t, 0] - pa) * (v[t, 1] - pb) - (u[t, 1] - pa) * (v[t, 0] - pb)) / d
        l0 = 1 - l1 - l2
        inside = (l0 >= -1e-9) & (l1 >= -1e-9) & (l2 >= -1e-9)
        t2 = t[inside]
        z = l0[inside] * w[t2, 0] + l1[inside] * w[t2, 1] + l2[inside] * w[t2, 2]
        R.append((bmin[t2] + db) * NA + (amin[t2] + da)); Zh.append(z); Sg.append(np.sign(nz[t2]).astype(np.int8))
R = np.concatenate(R); Zh = np.concatenate(Zh); Sg = np.concatenate(Sg)
o = np.lexsort((-Zh, R)); R, Zh, Sg = R[o], Zh[o], Sg[o]
print("hits", len(R), "rays hit", len(np.unique(R)), "/", NA * NB)
first = np.r_[True, R[1:] != R[:-1]]
print("topmost hit up-facing share", (Sg[first] > 0).mean())
# solid intervals: below an up-facing hit until the next hit (or to the bottom of the grid)
nxt_same = np.r_[R[1:] == R[:-1], False]
zt = Zh; zb = np.where(nxt_same, np.r_[Zh[1:], 0.0], Z0 - 1.0)
sel = Sg > 0
zt, zb, rr = zt[sel], zb[sel], R[sel]
dz = H / SUBZ; NQ = NZ * SUBZ
qlo = np.clip(np.ceil((zb - Z0) / dz - 0.5), 0, NQ).astype(int)
qhi = np.clip(np.floor((zt - Z0) / dz - 0.5), -1, NQ - 1).astype(int)
good = qhi >= qlo
ra, rb = rr % NA, rr // NA
cell = (ra // SUB) * NY + (rb // SUB)
diff = np.zeros((NX * NY, NQ + 1), np.int32)
np.add.at(diff, (cell[good], qlo[good]), 1)
np.add.at(diff, (cell[good], qhi[good] + 1), -1)
inside = np.cumsum(diff[:, :NQ], axis=1)              # number of sub-rays inside at each fine z
mesh = inside.reshape(NX * NY, NZ, SUBZ).sum(2).reshape(NX, NY, NZ) / (SUB * SUB * SUBZ)
mesh = np.clip(np.round(mesh * 255), 0, 255).astype(np.uint8)
print("mesh solid voxels (>=50%)", (mesh >= 128).sum())

# ---------------- surface colors ----------------
P = FR.xy_local(cl["pts"].astype(np.float64) + org); C = cl["col"]
pi = np.floor((P[:, 0] - XA) / S).astype(int); pj = np.floor((P[:, 1] - YA) / S).astype(int)
pk = np.floor((P[:, 2] - Z0) / H).astype(int)
m = (pi >= 0) & (pi < NX) & (pj >= 0) & (pj < NY) & (pk >= 0) & (pk < NZ)
lin = (pi[m] * NY + pj[m]) * NZ + pk[m]
cnt = np.bincount(lin, minlength=NX * NY * NZ)
rgb = np.stack([np.bincount(lin, weights=C[m, c].astype(np.float64), minlength=NX * NY * NZ) for c in range(3)], 1)
rgb = (rgb / np.maximum(cnt, 1)[:, None]).round().astype(np.uint8).reshape(NX, NY, NZ, 3)
cnt = np.minimum(cnt, 65535).astype(np.uint16).reshape(NX, NY, NZ)
# mean surface normal z per voxel (helps to tell roofs from facades)
Nz = cl["nrm"][m, 2].astype(np.float64)
nzs = (np.bincount(lin, weights=Nz, minlength=NX * NY * NZ) / np.maximum(cnt.ravel(), 1)).reshape(NX, NY, NZ).astype(np.float16)

# ---------------- LiDAR ----------------
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
lk = np.floor((L[:, 2] - Z0) / H).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY) & (lk >= 0) & (lk < NZ)
L, li, lj, lk = L[m], li[m], lj[m], lk[m]
hag = L[:, 2] - G[li, lj]
lin = (li * NY + lj) * NZ + lk
multi = (L[:, 5] > 1)
# NRW classes: 1 = vegetation (multi-return), 2 = ground, 20 = other non-ground (mixed:
# single returns are mostly masonry/roofs, multi returns are foliage)
isveg = ((L[:, 3] == 1) | ((L[:, 3] == 20) & multi)) & (hag > 0.8)
isbld = (L[:, 3] == 20) & ~multi & (hag > 0.8)
veg = np.bincount(lin[isveg], minlength=NX * NY * NZ).reshape(NX, NY, NZ).astype(np.uint16)
vegm = np.bincount(lin[isveg & multi], minlength=NX * NY * NZ).reshape(NX, NY, NZ).astype(np.uint16)
bld = np.bincount(lin[isbld], minlength=NX * NY * NZ).reshape(NX, NY, NZ).astype(np.uint16)
dsm = np.full(NX * NY, -np.inf); np.maximum.at(dsm, li * NY + lj, L[:, 2]); dsm = dsm.reshape(NX, NY)
dsm = np.where(np.isfinite(dsm), dsm, G)

lowveg = np.bincount(li[isveg & (hag < 4.0)] * NY + lj[isveg & (hag < 4.0)], minlength=NX * NY).reshape(NX, NY)
npts = np.bincount(li * NY + lj, minlength=NX * NY).reshape(NX, NY)
nzf = nzs.astype(np.float32)
np.savez_compressed(out, lowveg=lowveg, npts=npts, G=G, mesh=mesh, rgb=rgb, n=cnt, nz=nzs, veg=veg, vegm=vegm, bld=bld, dsm=dsm,
                    cfg=json.dumps(cfg))
print("saved", out)

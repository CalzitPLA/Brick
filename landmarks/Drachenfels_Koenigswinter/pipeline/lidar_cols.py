"""Per-column LiDAR statistics on the model grid (so stylize.py does not need the 13 M point crop).
Usage: lidar_cols.py config.json work/vox.npz work/lidar_cols.npz
NRW classes: 1 vegetation (non-last returns), 2 ground, 20 other non-ground (single returns = masonry / roofs,
multi returns = dense foliage), 17 bridge deck."""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import Frame
cfg = json.load(open(sys.argv[1])); G = np.load(sys.argv[2])["G"]; out = sys.argv[3]
XA, YA, NX, NY, S = cfg["xa"], cfg["ya"], cfg["nx"], cfg["ny"], cfg["stud_m"]
FR = Frame(cfg)
L = FR.xy_local(np.load(cfg["lidar"]))
li = np.floor((L[:, 0] - XA) / S).astype(int); lj = np.floor((L[:, 1] - YA) / S).astype(int)
m = (li >= 0) & (li < NX) & (lj >= 0) & (lj < NY); L, li, lj = L[m], li[m], lj[m]
hag = L[:, 2] - G[li, lj]; multi = L[:, 5] > 1; cls = L[:, 3].astype(int)
col = li * NY + lj; N = NX * NY
isb = (cls == 20) & ~multi & (hag > 1.0)
isv = ((cls == 1) | ((cls == 20) & multi)) & (hag > 1.0)
isg = cls == 2
isbr = cls == 17
def cnt(sel): return np.bincount(col[sel], minlength=N).reshape(NX, NY)
def pct(sel, q):
    z = np.full(N, np.nan)
    o = np.lexsort((L[sel, 2], col[sel])); cs = col[sel][o]; zs = L[sel, 2][o]
    st = np.searchsorted(cs, np.arange(N)); c = np.bincount(cs, minlength=N); ok = c > 0
    z[ok] = zs[np.minimum(st[ok] + np.floor(q * (c[ok] - 1)).astype(int), len(zs) - 1)]
    return z.reshape(NX, NY)
res = dict(nb=cnt(isb), nv=cnt(isv), ng=cnt(isg), nbr=cnt(isbr), npts=cnt(np.ones(len(L), bool)),
           zb50=pct(isb, 0.5), zb90=pct(isb, 0.9), zbmax=pct(isb, 1.0),
           zv10=pct(isv, 0.1), zv50=pct(isv, 0.5), zv95=pct(isv, 0.95), zvmax=pct(isv, 1.0),
           zg50=pct(isg, 0.5), zbr90=pct(isbr, 0.9), zall98=pct(np.ones(len(L), bool), 0.98))
# 1 m rasters of the masonry/roof points for the summit and Drachenburg windows (analysis / ruin detail)
for name, (u0, u1, v0, v1) in {"summit": (-60, 140, -90, 70), "burg": (-560, -400, -160, -10)}.items():
    sel = isb & (L[:, 0] >= u0) & (L[:, 0] < u1) & (L[:, 1] >= v0) & (L[:, 1] < v1)
    a = np.floor(L[sel, 0] - u0).astype(int); b = np.floor(L[sel, 1] - v0).astype(int)
    r = np.full((u1 - u0) * (v1 - v0), -np.inf); np.maximum.at(r, a * (v1 - v0) + b, L[sel, 2])
    res["r1_" + name] = r.reshape(u1 - u0, v1 - v0); res["r1_" + name + "_box"] = np.array([u0, u1, v0, v1])
    sel = isg & (L[:, 0] >= u0) & (L[:, 0] < u1) & (L[:, 1] >= v0) & (L[:, 1] < v1)
    a = np.floor(L[sel, 0] - u0).astype(int); b = np.floor(L[sel, 1] - v0).astype(int)
    r = np.full((u1 - u0) * (v1 - v0), np.inf); np.minimum.at(r, a * (v1 - v0) + b, L[sel, 2])
    res["g1_" + name] = r.reshape(u1 - u0, v1 - v0)
np.savez_compressed(out, **res)
print("bridge-class columns", int((res["nbr"] > 0).sum()), "masonry columns", int((res["nb"] >= 4).sum()))

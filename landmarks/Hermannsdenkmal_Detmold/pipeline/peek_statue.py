"""Diagnostic: side/top views of mesh points and LiDAR around the monument -> work/peek_statue.png"""
import sys, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
CX, CY, R = 488958.5, 5751224.0, float(sys.argv[1]) if len(sys.argv) > 1 else 16.0
cl = np.load("cache/cloud.npz"); P = cl["pts"].astype(np.float64) + cl["origin"]; C = cl["col"] / 255.0
m = (np.abs(P[:, 0] - CX) < R) & (np.abs(P[:, 1] - CY) < R) & (P[:, 2] > 380); P, C = P[m], C[m]
L = np.load("cache/lidar_crop.npy"); ml = (np.abs(L[:, 0] - CX) < R) & (np.abs(L[:, 1] - CY) < R) & (L[:, 2] > 380); L = L[ml]
print("mesh pts", len(P), "z", P[:, 2].min(), P[:, 2].max(), " lidar", len(L), "z max", L[:, 2].max())
top = L[np.argsort(-L[:, 2])[:15]]; print("lidar top pts (dx dy z cls):"); print(np.round(np.c_[top[:, 0] - CX, top[:, 1] - CY, top[:, 2], top[:, 3]], 2))
ix = np.random.default_rng(0).permutation(len(P))[:300000]; P, C = P[ix], C[ix]
f, ax = plt.subplots(2, 3, figsize=(18, 14))
for a, (u, v, lab) in zip(ax[0], [(0, 2, "x-z (from south)"), (1, 2, "y-z (from east)"), (0, 1, "top")]):
    o = np.argsort(P[:, 1] if lab.startswith("x-z") else (-P[:, 0] if lab.startswith("y-z") else P[:, 2]))
    a.scatter(P[o, u] - (CX if u == 0 else CY), P[o, v] - (0 if v == 2 else CY), c=C[o], s=1); a.set_title("mesh " + lab); a.set_aspect("equal"); a.grid(alpha=.3)
for a, (u, v, lab) in zip(ax[1], [(0, 2, "x-z"), (1, 2, "y-z"), (0, 1, "top")]):
    a.scatter(L[:, u] - (CX if u == 0 else CY), L[:, v] - (0 if v == 2 else CY), c=L[:, 2], s=1, cmap="viridis"); a.set_title("lidar " + lab); a.set_aspect("equal"); a.grid(alpha=.3)
plt.tight_layout(); plt.savefig("work/peek_statue.png", dpi=55)

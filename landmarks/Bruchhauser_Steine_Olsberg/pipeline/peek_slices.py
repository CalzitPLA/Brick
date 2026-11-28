"""Vertical slices (x-z) of mesh solidity through the four rocks with DGM and LiDAR ground points."""
import json, sys, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
v = np.load(sys.argv[1]); cfg = json.loads(str(v["cfg"]))
G = v["G"]; mesh = v["mesh"]; S = cfg["stud_m"]; H = 0.4 * S; Z0 = cfg["z0"]
L = np.load(cfg["lidar"]); x0, y0 = cfg["frame"]["x0"] + cfg["xa"], cfg["frame"]["y0"] + cfg["ya"]
rocks = [("Feld", 77, 28), ("Raven", 20, 118), ("Gold", 195, 138), ("Born", 173, 197)]
fig, ax = plt.subplots(4, 2, figsize=(16, 18))
for r, (nm, i, j) in enumerate(rocks):
    for c, axis in enumerate("xy"):
        a = ax[r, c]
        if axis == "x":
            sl = mesh[:, j, :].T; g = G[:, j]; lo, hi = max(i - 30, 0), min(i + 30, G.shape[0])
            m = (np.abs(L[:, 1] - (y0 + (j + 0.5) * S)) < 1.0); pos = (L[m, 0] - x0) / S
        else:
            sl = mesh[i, :, :].T; g = G[i, :]; lo, hi = max(j - 30, 0), min(j + 30, G.shape[1])
            m = (np.abs(L[:, 0] - (x0 + (i + 0.5) * S)) < 1.0); pos = (L[m, 1] - y0) / S
        kz = int((g[lo:hi].min() - 10 - Z0) / H); kt = int((g[lo:hi].max() + 15 - Z0) / H)
        a.imshow(sl[kz:kt, lo:hi], origin="lower", cmap="Greys", extent=(lo, hi, Z0 + kz * H, Z0 + kt * H), aspect=S / 1.0 * 0.5)
        a.plot(np.arange(lo, hi) + 0.5, g[lo:hi], "r-", lw=1)
        q = m & (L[:, 3] == 2); a.plot(((L[q, 0] if axis == "x" else L[q, 1]) - (x0 if axis == "x" else y0)) / S, L[q, 2], "b.", ms=1)
        q = m & (L[:, 3] == 1); a.plot(((L[q, 0] if axis == "x" else L[q, 1]) - (x0 if axis == "x" else y0)) / S, L[q, 2], "g.", ms=0.5)
        a.set_xlim(lo, hi); a.set_ylim(Z0 + kz * H, Z0 + kt * H); a.set_title(f"{nm} slice along {axis}")
plt.tight_layout(); plt.savefig(sys.argv[2], dpi=50)

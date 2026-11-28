"""Quick LiDAR stats in a rotated frame: probe.py lidar.npy x0 y0 theta  name:u0:u1:v0:v1 ..."""
import sys, numpy as np
L = np.load(sys.argv[1]); x0, y0, th = map(float, sys.argv[2:5]); c, s = np.cos(np.radians(th)), np.sin(np.radians(th))
dx, dy = L[:, 0] - x0, L[:, 1] - y0; u, v = dx * c + dy * s, -dx * s + dy * c
for a in sys.argv[5:]:
    n, u0, u1, v0, v1 = a.split(":"); m = (u >= float(u0)) & (u < float(u1)) & (v >= float(v0)) & (v < float(v1))
    z, cl = L[m, 2], L[m, 3]
    g = z[cl == 2]; b = z[cl == 20]
    print(n, "n", m.sum(), "ground p5/50/95", np.round(np.percentile(g, [5, 50, 95]), 2) if len(g) else "-",
          "bld p50/90/99/max", np.round(np.percentile(b, [50, 90, 99, 100]), 2) if len(b) else "-")
    if n.startswith("top"):
        sel = m & (L[:, 3] == 20); o = np.argsort(-L[sel, 2])[:8]
        print("   highest", np.round(np.c_[u[sel][o], v[sel][o], L[sel, 2][o]], 1).tolist())

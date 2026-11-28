"""Crop the NRW 3dm LiDAR tile(s) to the model area while reading (chunked, low RAM).

Usage: lidar_crop.py <config.json> <out.npy> <margin_m> <laz> [<laz> ...]
Writes an (n, 6) float64 array: x, y, z (EPSG:25832 / DHHN2016), classification, return number, number of returns.
The crop is the rotated model rectangle (cfg frame, xa/ya/nx/ny/stud_m) plus a margin.
"""
import json, os, sys, numpy as np, laspy
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import Frame

cfg = json.load(open(sys.argv[1])); out = sys.argv[2]; MARGIN = float(sys.argv[3])
FR = Frame(cfg)
XA, YA, S = cfg["xa"], cfg["ya"], cfg["stud_m"]
U0, U1 = XA - MARGIN, XA + cfg["nx"] * S + MARGIN
V0, V1 = YA - MARGIN, YA + cfg["ny"] * S + MARGIN
cx, cy = FR.to_world([U0, U1, U0, U1], [V0, V0, V1, V1])
X0, X1, Y0, Y1 = min(cx), max(cx), min(cy), max(cy)
parts = []
for f in sys.argv[4:]:
    with laspy.open(f) as r:
        n = 0
        for ch in r.chunk_iterator(1_500_000):
            x, y = np.asarray(ch.x), np.asarray(ch.y)
            m = (x >= X0) & (x <= X1) & (y >= Y0) & (y <= Y1)
            if m.any():
                u, v = FR.to_local(x[m], y[m])
                k = (u >= U0) & (u <= U1) & (v >= V0) & (v <= V1)
                idx = np.nonzero(m)[0][k]
                parts.append(np.c_[x[idx], y[idx], np.asarray(ch.z)[idx], np.asarray(ch.classification)[idx],
                                   np.asarray(ch.return_number)[idx], np.asarray(ch.number_of_returns)[idx]])
            n += len(x)
        print(f, "points read", n)
P = np.concatenate(parts).astype(np.float64)
np.save(out, P)
area = (U1 - U0) * (V1 - V0)
cls, cnt = np.unique(P[:, 3].astype(int), return_counts=True)
print("kept", len(P), "points, density/m2 %.1f" % (len(P) / area), "classes", dict(zip(cls.tolist(), cnt.tolist())),
      "z %.1f..%.1f" % (P[:, 2].min(), P[:, 2].max()))

"""Crop NRW 3dm LiDAR tiles to a box while reading them in chunks (low RAM).

Usage: lidar_crop.py <out.npy> <x0> <y0> <x1> <y1> <tile.laz> [<tile.laz> ...]
Output columns: x, y, z, classification, return_number, number_of_returns (float64).
"""
import sys, numpy as np, laspy

out = sys.argv[1]
X0, Y0, X1, Y1 = map(float, sys.argv[2:6])
parts = []
for f in sys.argv[6:]:
    with laspy.open(f) as r:
        print(f, "points", r.header.point_count, flush=True)
        for ch in r.chunk_iterator(2_000_000):
            x, y = np.asarray(ch.x), np.asarray(ch.y)
            m = (x >= X0) & (x < X1) & (y >= Y0) & (y < Y1)
            if m.any():
                parts.append(np.c_[x[m], y[m], np.asarray(ch.z)[m], np.asarray(ch.classification)[m],
                                   np.asarray(ch.return_number)[m], np.asarray(ch.number_of_returns)[m]].astype(np.float64))
P = np.concatenate(parts)
np.save(out, P)
import collections
print("kept", len(P), "density/m2 %.1f" % (len(P) / ((X1 - X0) * (Y1 - Y0))))
print(collections.Counter(P[:, 3].astype(int).tolist()).most_common())

"""Crop the LiDAR tiles to the (rotated) model area with chunked reading (low RAM).
Usage: crop_lidar.py config.json out.npy [margin_m]
Columns: x y z class return_no n_returns (float64, EPSG:25832 / DHHN2016)"""
import json, os, sys, collections, laspy, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from frame import Frame
cfg = json.load(open(sys.argv[1])); out = sys.argv[2]; MG = float(sys.argv[3]) if len(sys.argv) > 3 else 8.0
FR = Frame(cfg); XA, YA, S = cfg["xa"], cfg["ya"], cfg["stud_m"]
U1, V1 = XA + cfg["nx"] * S, YA + cfg["ny"] * S
parts = []
for src in cfg["lidar_tiles"]:
    with laspy.open(src) as f:
        print(src, f.header.point_format.id, f.header.point_count, flush=True)
        for ch in f.chunk_iterator(3_000_000):
            x, y = np.asarray(ch.x), np.asarray(ch.y)
            u, v = FR.to_local(x, y)
            m = (u >= XA - MG) & (u < U1 + MG) & (v >= YA - MG) & (v < V1 + MG)
            if m.any():
                parts.append(np.c_[x[m], y[m], np.asarray(ch.z)[m], np.asarray(ch.classification)[m],
                                   np.asarray(ch.return_number)[m], np.asarray(ch.number_of_returns)[m]])
P = np.vstack(parts).astype(np.float64)
np.save(out, P)
area = (U1 - XA + 2 * MG) * (V1 - YA + 2 * MG)
print("pts", len(P), "density/m2", len(P) / area)
print(collections.Counter(zip(P[:, 3].astype(int).tolist(), (P[:, 5] > 1).tolist())).most_common())

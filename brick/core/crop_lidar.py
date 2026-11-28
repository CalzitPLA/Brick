"""Crop the LiDAR tiles (comma-separated list) to the model area with chunked reading. Columns: x y z class return_no n_returns"""
import laspy, numpy as np, sys, collections
src, out = sys.argv[1], sys.argv[2]
X0, Y0, X1, Y1 = map(float, sys.argv[3:7])
parts = []
for fn in src.split(","):
  with laspy.open(fn) as f:
    print(fn, f.header.point_format.id, f.header.point_count)
    for ch in f.chunk_iterator(2_000_000):
        x, y = ch.x, ch.y
        m = (x >= X0) & (x < X1) & (y >= Y0) & (y < Y1)
        if m.any():
            parts.append(np.c_[np.asarray(x)[m], np.asarray(y)[m], np.asarray(ch.z)[m], np.asarray(ch.classification)[m],
                               np.asarray(ch.return_number)[m], np.asarray(ch.number_of_returns)[m]])
P = np.vstack(parts).astype(np.float64)
np.save(out, P)
print("pts", len(P), "density/m2", len(P) / ((X1 - X0) * (Y1 - Y0)))
print(collections.Counter(zip(P[:, 3].astype(int).tolist(), (P[:, 5] > 1).tolist())).most_common())

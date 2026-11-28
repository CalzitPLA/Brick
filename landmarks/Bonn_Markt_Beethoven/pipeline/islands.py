"""Diagnose parts without a stud path to the base (same rule as _tools/check_project.py).
islands.py output [n_report]"""
import json, os, sys, re, numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
OUT = sys.argv[1]
a = np.load(os.path.join(OUT, "parts.npy")).astype(np.int64); meta = json.load(open(os.path.join(OUT, "parts_meta.json")))
NX, NY, NZ = meta["dims"]; pt = meta["ptypes"]; pd = meta["pdesc"]
studless = np.array([bool(re.search(r"\bTile\b|Slope Brick 31", pd.get(p, ""))) and "Round" not in pd.get(p, "") for p in pt])
n = len(a); I, J, Kk, W, D, Hh = a[:, 2], a[:, 3], a[:, 4], a[:, 5], a[:, 6], a[:, 7]
bot = {}; rows, cols = [], []
for q in range(n):
    for jj in range(J[q], J[q] + D[q]):
        for ii in range(I[q], I[q] + W[q]):
            bot[(Kk[q], jj, ii)] = q
for q in range(n):
    if studless[a[q, 0]]:
        continue
    t = Kk[q] + Hh[q]
    for jj in range(J[q], J[q] + D[q]):
        for ii in range(I[q], I[q] + W[q]):
            b = bot.get((t, jj, ii))
            if b is not None:
                rows.append(q); cols.append(b)
g = coo_matrix((np.ones(len(rows)), (rows, cols)), shape=(n, n))
nc, lab = connected_components(g, directed=False)
grounded = set(lab[Kk == 0].tolist())
bad = ~np.isin(lab, list(grounded))
print("parts", n, "not grounded", int(bad.sum()))
# occupancy map of all parts (layer, j, i) -> part
occ = {}
for q in range(n):
    for k in range(Kk[q], Kk[q] + Hh[q]):
        for jj in range(J[q], J[q] + D[q]):
            for ii in range(I[q], I[q] + W[q]):
                occ[(k, jj, ii)] = q
ids, cnt = np.unique(lab[bad], return_counts=True)
order = np.argsort(-cnt)
for r in order[:int(sys.argv[2]) if len(sys.argv) > 2 else 5]:
    m = np.nonzero(lab == ids[r])[0]
    k0 = Kk[m].min()
    low = m[Kk[m] == k0]
    print(f"island {cnt[r]} parts, layers {k0}-{(Kk[m] + Hh[m]).max()}, i {I[m].min()}-{(I[m] + W[m]).max()}, j {J[m].min()}-{(J[m] + D[m]).max()}, group {np.bincount(a[m, 9]).argmax()}")
    for q in low[:6]:
        below = set()
        for jj in range(J[q], J[q] + D[q]):
            for ii in range(I[q], I[q] + W[q]):
                b = occ.get((k0 - 1, jj, ii))
                below.add(None if b is None else (pt[a[b, 0]], int(Kk[b]), int(Hh[b]), bool(studless[a[b, 0]])))
        print("   low part", pt[a[q, 0]], "col", a[q, 1], "at", int(I[q]), int(J[q]), int(Kk[q]), "size", int(W[q]), int(D[q]), int(Hh[q]), "below:", below)

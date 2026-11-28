"""Recolour the trunks that fix_connectivity.py added under the birch crowns: Reddish Brown -> White (birch bark).

Only colour changes (no geometry), so the stud paths stay as they are. Selection: parts that are new compared with the
backup (round 1x1 brick 3062b / round plate 6141, colour 70, group vegetation), in a column (i, j) within RMAX studs
of an original white birch trunk, with foliage directly above the column top.
Usage (from the project root): python3 -I work/birch_trunks.py BACKUP_DIR [--apply]
Rewrites output/parts.npy, output/<slug>.ldr (colour field of the same lines) and output/parts_list.csv;
the files before the change go to work/birch_trunks_backup/.
"""
import csv, json, os, shutil, sys
from collections import Counter, defaultdict
import numpy as np

BK, APPLY, RMAX = sys.argv[1], "--apply" in sys.argv, 4.5
m = json.load(open("output/parts_meta.json"))
a = np.load("output/parts.npy"); A = a.astype(int)
b = np.load(os.path.join(BK, "parts.npy")).astype(int); mb = json.load(open(os.path.join(BK, "parts_meta.json")))
pt, ct = np.array(m["ptypes"]), np.array([int(c) for c in m["ctypes"]])
ptb, ctb = np.array(mb["ptypes"]), np.array([int(c) for c in mb["ctypes"]])
old = set(zip(ptb[b[:, 0]], ctb[b[:, 1]], *(b[:, c] for c in range(2, 8))))
new = np.array([k not in old for k in zip(pt[A[:, 0]], ct[A[:, 1]], *(A[:, c] for c in range(2, 8)))])
birch = np.array(sorted({(r[2], r[3]) for r in b if ptb[r[0]] == "3062b" and ctb[r[1]] == 15}))
print("new parts", int(new.sum()), "birch trunk columns", len(birch))

NX, NY, NZ = [int(v) for v in m["dims"]]
own = np.full((NX, NY, NZ + 8), -1, np.int64)          # cell -> row index
for n, r in enumerate(A):
    own[r[2]:r[2] + r[5], r[3]:r[3] + r[6], r[4]:r[4] + r[7]] = n
cand = [n for n in np.nonzero(new)[0] if pt[A[n, 0]] in ("3062b", "6141") and ct[A[n, 1]] == 70 and A[n, 9] == 3]
cols = defaultdict(list)
for n in cand:
    cols[(A[n, 2], A[n, 3])].append(n)
pick = []
for (i, j), rows in cols.items():
    d = np.sqrt(((birch - (i, j)) ** 2).sum(axis=1)).min()
    top = max(rows, key=lambda n: A[n, 4])
    above = own[i, j, A[top, 4] + A[top, 7]]
    if os.environ.get("DBG"): print("DBG", round(d, 1), ct[A[above, 1]] if above >= 0 else None, len(rows))
    if d <= RMAX and above >= 0 and A[above, 9] == 3 and not new[above] and ct[A[above, 1]] in (10, 2):
        pick += rows
print(f"columns: {len(cols)} new trunk columns, {len({(A[n, 2], A[n, 3]) for n in pick})} under birch crowns, "
      f"{len(pick)} parts to recolour", Counter(pt[A[n, 0]] for n in pick))
if not APPLY:
    sys.exit("dry run")

slug = json.load(open("pipeline/config.json"))["slug"]
ldr = f"output/{slug}.ldr"
os.makedirs("work/birch_trunks_backup", exist_ok=True)
for f in ("output/parts.npy", ldr, "output/parts_list.csv"):
    shutil.copy2(f, "work/birch_trunks_backup/")
lines = open(ldr, encoding="utf-8").read().split("\n")
li = [n for n, l in enumerate(lines) if l.startswith("1 ")]
assert len(li) == len(A), (len(li), len(A))
for n, k in zip(range(len(A)), li):                    # line n belongs to row n: part and colour must match
    f = lines[k].split()
    assert f[-1].lower() == pt[A[n, 0]].lower() + ".dat" and int(f[1]) == ct[A[n, 1]], (n, lines[k])
white = int(np.nonzero(ct == 15)[0][0])
for n in pick:
    f = lines[li[n]].split(" ")
    f[1] = "15"
    lines[li[n]] = " ".join(f)
    a[n, 1] = white
open(ldr, "w", encoding="utf-8").write("\n".join(lines))
np.save("output/parts.npy", a)
cnt = Counter((pt[A[n, 0]], 70) for n in pick)
rows = list(csv.reader(open("output/parts_list.csv", encoding="utf-8")))
head, body = rows[0], rows[1:]
for (p, c), q in cnt.items():
    for r in body:
        if r[0] == p and int(r[2]) == c:
            r[4] = str(int(r[4]) - q)
        if r[0] == p and int(r[2]) == 15:
            r[4] = str(int(r[4]) + q)
body = sorted([r for r in body if int(r[4]) > 0], key=lambda r: -int(r[4]))
with open("output/parts_list.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, lineterminator="\n"); w.writerow(head); w.writerows(body)
print("applied: parts.npy, ldr, parts_list.csv; backup in work/birch_trunks_backup/")

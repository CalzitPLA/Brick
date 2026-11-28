"""Wall orientations of LoD2 parts around a point: probe_lod2.py x y r files..."""
import sys, os, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lod2
x, y, r = map(float, sys.argv[1:4])
for p in lod2.read(sys.argv[4:], (x - r, y - r, x + r, y + r)):
    hist = {}
    for w in p["walls"]:
        e = np.diff(w[:, :2], axis=0); L = np.hypot(e[:, 0], e[:, 1]); a = np.degrees(np.arctan2(e[:, 1], e[:, 0])) % 90
        for aa, ll in zip(a, L):
            if ll > 1.0: hist[round(aa)] = hist.get(round(aa), 0) + ll / 2
    top = sorted(hist.items(), key=lambda t: -t[1])[:4]
    P = np.concatenate(p["roofs"])
    print(p["id"][-12:], p["roof_type"], "zg %.1f eave %.1f ridge %.1f" % (p["zg"], p["eave"], p["ridge"]), "c", np.round(P[:, :2].mean(0), 1), "angles", top)

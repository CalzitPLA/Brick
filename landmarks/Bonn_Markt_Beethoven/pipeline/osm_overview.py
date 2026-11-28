"""OSM quick map in EPSG:25832: buildings, named streets, key features. osm_overview.py area.json named.json out.png"""
import json, sys, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pyproj import Transformer
T = Transformer.from_crs(4326, 25832, always_xy=True)
d = json.load(open(sys.argv[1])); nd = {e["id"]: (e["lon"], e["lat"]) for e in d["elements"] if e["type"] == "node" and "lat" in e}
ways = {e["id"]: e for e in d["elements"] if e["type"] == "way"}
def xy(w):
    p = np.array([nd[n] for n in w["nodes"] if n in nd]); return np.c_[T.transform(p[:, 0], p[:, 1])] if len(p) else None
key = {123651444: "red", 2005484: "blue", 566652810: "magenta", 170941184: "orange"}
fig, ax = plt.subplots(figsize=(14, 14))
for e in d["elements"]:
    t = e.get("tags", {})
    if e["type"] == "way" and "building" in t:
        P = xy(e)
        if P is not None:
            ax.fill(P[:, 0], P[:, 1], fc=key.get(e["id"], "#bbb"), ec="k", lw=0.3)
            if t.get("addr:housenumber"): ax.text(P[:, 0].mean(), P[:, 1].mean(), t.get("addr:street", "")[:4] + t["addr:housenumber"], fontsize=4.5, ha="center", clip_on=True)
    if e["type"] == "relation" and "building" in t:
        for m in e["members"]:
            if m["type"] == "way" and m["ref"] in ways:
                P = xy(ways[m["ref"]]); ax.fill(P[:, 0], P[:, 1], fc=key.get(e["id"], "#999"), ec="k", lw=0.5, alpha=.7)
    if e["type"] == "way" and ("highway" in t or "place" in t):
        P = xy(e)
        if P is None: continue
        ax.plot(P[:, 0], P[:, 1], "-", c="green" if t.get("area") == "yes" or "place" in t else "#c84", lw=0.8)
        if t.get("name"): ax.text(P[len(P)//2, 0], P[len(P)//2, 1], t["name"], fontsize=6, color="darkgreen", clip_on=True)
    if e["type"] == "node" and t.get("natural") == "tree":
        x, y = T.transform(e["lon"], e["lat"]); ax.plot(x, y, "o", c="g", ms=3)
for e in json.load(open(sys.argv[2]))["elements"]:
    t = e["tags"]; c = e.get("center", e)
    if t.get("name") and "stolperstein" not in t.get("memorial", "") and "lat" in c:
        x, y = T.transform(c["lon"], c["lat"]); ax.plot(x, y, "k*", ms=6); ax.text(x, y, t["name"], fontsize=7, color="purple", clip_on=True)
ax.set_aspect("equal"); ax.grid(True, lw=0.3); ax.xaxis.set_major_locator(plt.MultipleLocator(50)); ax.yaxis.set_major_locator(plt.MultipleLocator(50))
plt.xticks(fontsize=6, rotation=90); plt.yticks(fontsize=6)
x, y = T.transform(7.1022, 50.7357); ax.set_xlim(x - 150, x + 150); ax.set_ylim(y - 130, y + 190)
plt.tight_layout(); plt.savefig(sys.argv[3], dpi=110)

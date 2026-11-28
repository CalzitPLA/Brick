"""Plot OSM buildings/streets in a rotated model frame with a candidate extent.
frame_plot.py area.json out.png x0 y0 theta ua0 ua1 va0 va1 [ub0 ub1 vb0 vb1 = plot window]"""
import json, sys, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from pyproj import Transformer
from matplotlib.patches import Rectangle
T = Transformer.from_crs(4326, 25832, always_xy=True)
x0, y0, th = map(float, sys.argv[3:6]); ua0, ua1, va0, va1 = map(float, sys.argv[6:10]); W = list(map(float, sys.argv[10:14]))
c, s = np.cos(np.radians(th)), np.sin(np.radians(th))
def loc(g):
    x, y = T.transform([p["lon"] for p in g], [p["lat"] for p in g]); dx, dy = np.array(x) - x0, np.array(y) - y0
    return dx * c + dy * s, -dx * s + dy * c
fig, ax = plt.subplots(figsize=(12, 12 * (W[3] - W[2]) / (W[1] - W[0])))
for e in json.load(open(sys.argv[1]))["elements"]:
    t = e.get("tags", {})
    gs = [e["geometry"]] if e["type"] == "way" else [m["geometry"] for m in e.get("members", []) if "geometry" in m and m.get("role") == "outer"] if e["type"] == "relation" else []
    for g in gs:
        if len(g) < 2: continue
        u, v = loc(g)
        if "building" in t:
            ax.fill(u, v, fc="#ccc" if e["type"] == "way" else "#88f", ec="k", lw=0.4, alpha=0.8)
            if t.get("addr:housenumber"): ax.text(np.mean(u), np.mean(v), t.get("addr:street", "")[:5] + t["addr:housenumber"], fontsize=5, ha="center", clip_on=True)
        elif "highway" in t:
            ax.plot(u, v, c="#c84", lw=0.7)
            if t.get("name"): ax.text(u[len(u) // 2], v[len(v) // 2], t["name"], fontsize=6, color="darkgreen", clip_on=True)
    if e["type"] == "node" and t.get("natural") == "tree":
        u, v = loc([e]); ax.plot(u, v, "go", ms=3)
ax.add_patch(Rectangle((ua0, va0), ua1 - ua0, va1 - va0, fill=False, ec="r", lw=1.5))
ax.set_xlim(W[0], W[1]); ax.set_ylim(W[2], W[3]); ax.set_aspect("equal"); ax.grid(True, lw=0.3)
ax.xaxis.set_major_locator(plt.MultipleLocator(10)); ax.yaxis.set_major_locator(plt.MultipleLocator(10))
plt.xticks(fontsize=5, rotation=90); plt.yticks(fontsize=5); plt.tight_layout(); plt.savefig(sys.argv[2], dpi=100)

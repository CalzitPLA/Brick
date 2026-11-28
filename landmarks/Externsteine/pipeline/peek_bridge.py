"""Diagnostics: LiDAR + mesh points around the Externsteine bridge/stairs (top view coloured by z, two side views)."""
import json, sys, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pyproj import Transformer
L = np.load("cache/lidar_crop.npy")
cl = np.load("cache/cloud.npz"); P = cl["pts"].astype(np.float64) + cl["origin"]; C = cl["col"]
X0, X1, Y0, Y1 = 494262, 494370, 5746415, 5746515
m = (L[:, 0] > X0) & (L[:, 0] < X1) & (L[:, 1] > Y0) & (L[:, 1] < Y1); L = L[m]
mp = (P[:, 0] > X0) & (P[:, 0] < X1) & (P[:, 1] > Y0) & (P[:, 1] < Y1); P = P[mp]; C = C[mp]
print("lidar", len(L), "classes", np.unique(L[:, 3], return_counts=True), "mesh pts", len(P))
T = Transformer.from_crs(4326, 25832, always_xy=True)
osm = json.load(open("data/osm/area.json"))["elements"]
fig, ax = plt.subplots(1, 3, figsize=(27, 10))
o = np.argsort(L[:, 2])
ax[0].scatter(L[o, 0], L[o, 1], c=L[o, 2], s=1, cmap="turbo", vmin=250, vmax=300)
ax[0].set_title("LiDAR top view z (250-300)")
for e in osm:
    t = e.get("tags", {})
    if e["type"] == "way" and (t.get("highway") == "steps" or t.get("bridge") or t.get("natural") == "cliff"):
        g = [p for p in e["geometry"] if p]
        xs, ys = T.transform([p["lon"] for p in g], [p["lat"] for p in g])
        ax[0].plot(xs, ys, color="k" if t.get("natural") else ("m" if t.get("bridge") else "r"), lw=1.5 if not t.get("natural") else 0.5)
    if e["type"] == "node" and t.get("name") and X0 < T.transform(e["lon"], e["lat"])[0] < X1:
        x, y = T.transform(e["lon"], e["lat"])
        if Y0 < y < Y1: ax[0].text(x, y, t["name"], fontsize=8)
ax[0].set_xlim(X0, X1); ax[0].set_ylim(Y0, Y1); ax[0].set_aspect("equal"); ax[0].grid(alpha=.3)
# side view along the rock chain axis (NW->SE), mesh colours
d = np.array([0.74, -0.67]); d /= np.linalg.norm(d)
s = (P[:, 0] - 494300) * d[0] + (P[:, 1] - 5746470) * d[1]
q = (P[:, 0] - 494300) * -d[1] + (P[:, 1] - 5746470) * d[0]
k = (np.abs(q) < 14) & (np.abs(s) < 45); P, C, s, q = P[k], C[k], s[k], q[k]
o = np.argsort(q)    # far side first, near side (NE, q>0) last
ax[1].scatter(s[o], P[o, 2], c=C[o] / 255.0, s=0.5); ax[1].set_aspect("equal"); ax[1].set_title("mesh seen from NE (s along chain)")
ax[1].grid(alpha=.3)
o = np.argsort(-q)
ax[2].scatter(-s[o], P[o, 2], c=C[o] / 255.0, s=0.5); ax[2].set_aspect("equal"); ax[2].set_title("mesh seen from SW (-s)")
ax[2].grid(alpha=.3)
plt.tight_layout(); plt.savefig("work/peek_bridge.png", dpi=60)

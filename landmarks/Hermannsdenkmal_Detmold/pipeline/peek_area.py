"""Diagnostic: DGM hillshade + LiDAR canopy height + OSM around the monument -> work/peek_area.png"""
import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from PIL import Image; from pyproj import Transformer
CX, CY, R = 488958.5, 5751224.0, 110
d0 = np.asarray(Image.open("data/dgm1/dgm1_32_488_5751_1_nw_2022.tif"), float); d1 = np.asarray(Image.open("data/dgm1/dgm1_32_489_5751_1_nw_2022.tif"), float)
D = np.hstack([d0, d1])           # x 488000..490000, rows from y 5752000 down
c0, c1 = int(CX - R - 488000), int(CX + R - 488000); r0, r1 = int(5752000 - CY - R), int(5752000 - CY + R)
G = D[r0:r1, c0:c1]
print("DGM min/max in window", G.min(), G.max(), " at monument", D[int(5752000 - CY), int(CX - 488000)])
L = np.load("cache/lidar_crop.npy"); m = (np.abs(L[:, 0] - CX) < R) & (np.abs(L[:, 1] - CY) < R); L = L[m]
ci = (L[:, 0] - (CX - R)).astype(int); ri = ((CY + R) - L[:, 1]).astype(int)
ok = (ci >= 0) & (ci < G.shape[1]) & (ri >= 0) & (ri < G.shape[0])
dsm = np.full(G.shape, np.nan); np.fmax.at(dsm, (ri[ok], ci[ok]), L[ok, 2])
chm = dsm - G
gy, gx = np.gradient(G); hs = np.clip(0.6 - 0.5 * gx + 0.5 * gy, 0, 1)
T = Transformer.from_crs(4326, 25832, always_xy=True)
f, ax = plt.subplots(1, 2, figsize=(22, 11))
ext = (-R, R, -R, R)
ax[0].imshow(hs, cmap="gray", extent=ext); cs = ax[0].contour(np.flipud(G), levels=np.arange(340, 390, 2), extent=ext, colors="orange", linewidths=.5); ax[0].clabel(cs, fontsize=6)
ax[1].imshow(np.clip(chm, 0, 35), cmap="YlGn", extent=ext)
els = json.load(open("data/osm/area.json"))["elements"]
for e in els:
    if e["type"] != "way": continue
    t = e.get("tags", {}); g = [p for p in e["geometry"] if p]
    if not g or not t: continue
    xy = np.array([T.transform(p["lon"], p["lat"]) for p in g]) - [CX, CY]
    col = "red" if "building" in t or "height" in t else "blue" if "highway" in t else "magenta" if "barrier" in t else None
    if col:
        for a in ax: a.plot(xy[:, 0], xy[:, 1], color=col, lw=.8)
for a in ax:
    a.set_xlim(-R, R); a.set_ylim(-R, R); a.grid(alpha=.4); a.set_xticks(np.arange(-100, 101, 16)); a.set_yticks(np.arange(-100, 101, 16)); a.tick_params(labelsize=7)
plt.tight_layout(); plt.savefig("work/peek_area.png", dpi=60)

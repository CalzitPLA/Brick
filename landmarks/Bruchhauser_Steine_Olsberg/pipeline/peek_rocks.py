"""Diagnostics for the rock zones: DGM hillshade + OSM, rock relief over a rock-free base, mesh top - DGM, top colour."""
import json, sys, numpy as np, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import ndimage as ndi
v = np.load(sys.argv[1]); cfg = json.loads(str(v["cfg"]))
G = v["G"]; mesh = v["mesh"]; rgb = v["rgb"]; n = v["n"]; dsm = v["dsm"]
S = cfg["stud_m"]; H = 0.4 * S; Z0 = cfg["z0"]; NZ = cfg["nz"]
# rock-free base: grey opening with a large window (removes towers narrower than the window), then smoothing
base = ndi.grey_opening(G, size=(41, 41)); base = ndi.gaussian_filter(base, 6)
base = np.minimum(base, G)
rel = G - base
occ = mesh >= 128
mtop = np.where(occ.any(2), NZ - 1 - np.argmax(occ[:, :, ::-1], 2), 0)
mz = Z0 + (mtop + 1) * H
has = n > 0
kt = np.where(has.any(2), NZ - 1 - np.argmax(has[:, :, ::-1], 2), 0)
I, J = np.indices(G.shape)
top = rgb[I, J, kt]
gy, gx = np.gradient(G, S); slope = np.degrees(np.arctan(np.hypot(gx, gy)))
fig, ax = plt.subplots(2, 3, figsize=(18, 12))
ls = matplotlib.colors.LightSource(315, 40)
ax[0, 0].imshow(ls.hillshade(G.T, vert_exag=1, dx=S, dy=S), origin="lower", cmap="gray"); ax[0, 0].set_title("DGM hillshade")
c = ax[0, 1].imshow(rel.T, origin="lower", vmin=0, vmax=60, cmap="magma"); plt.colorbar(c, ax=ax[0, 1]); ax[0, 1].set_title("G - rockfree base")
c = ax[0, 2].imshow((mz - G).T, origin="lower", vmin=-5, vmax=35, cmap="viridis"); plt.colorbar(c, ax=ax[0, 2]); ax[0, 2].set_title("mesh top - G")
ax[1, 0].imshow(np.transpose(top, (1, 0, 2)), origin="lower"); ax[1, 0].set_title("mesh top colour")
c = ax[1, 1].imshow(slope.T, origin="lower", vmin=0, vmax=80, cmap="inferno"); plt.colorbar(c, ax=ax[1, 1]); ax[1, 1].set_title("DGM slope deg")
c = ax[1, 2].imshow((dsm - G).T, origin="lower", vmin=0, vmax=35, cmap="viridis"); plt.colorbar(c, ax=ax[1, 2]); ax[1, 2].set_title("LiDAR DSM - G")
for a in ax.ravel(): a.grid(alpha=0.3); a.set_xticks(range(0, G.shape[0], 20)); a.set_yticks(range(0, G.shape[1], 20))
plt.tight_layout(); plt.savefig(sys.argv[2], dpi=55)
print("G", G.min(), G.max(), "rel max", rel.max(), "cols rel>3", (rel > 3).sum(), ">8", (rel > 8).sum())
for nm, x, y in [("Feld", 468170, 5685618), ("Raven", 468057, 5685798), ("Gold", 468406, 5685837), ("Born", 468362, 5685955)]:
    i = int((x - cfg["frame"]["x0"] - cfg["xa"]) / S); j = int((y - cfg["frame"]["y0"] - cfg["ya"]) / S)
    w = (slice(max(i - 15, 0), i + 15), slice(max(j - 15, 0), j + 15))
    print(nm, i, j, "G max %.1f base min %.1f rel max %.1f dsm max %.1f" % (G[w].max(), base[w].min(), rel[w].max(), dsm[w].max()))
# corner heights
print("corners", G[0, 0], G[-1, 0], G[0, -1], G[-1, -1], "edge mins", G[0].min(), G[-1].min(), G[:, 0].min(), G[:, -1].min())

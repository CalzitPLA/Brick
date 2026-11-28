"""Load the I3S leaf nodes, build one triangle soup and sample a dense colored point cloud.

Also stores the raw triangle soup (absolute EPSG:25832 coords) with per-vertex colors,
so later stages can ray-cast for solid voxelization.
Usage: mesh_to_points.py <mesh_dir> <out.npz> <x0> <y0> <x1> <y1> [density_per_m2]
"""
import json, sys, numpy as np
from PIL import Image
Image.MAX_IMAGE_PIXELS = None

D, OUT = sys.argv[1], sys.argv[2]
X0, Y0, X1, Y1 = map(float, sys.argv[3:7])
DENS = float(sys.argv[7]) if len(sys.argv) > 7 else 64.0
rng = np.random.default_rng(1)

tris_all, cols_all, pts_all, pcol_all, pnrm_all = [], [], [], [], []
for n in json.load(open(f"{D}/leaves.json")):
    b = open(f"{D}/nodes/{n['index']}.geom", "rb").read()
    vc = int(np.frombuffer(b[:4], "<u4")[0])
    p = np.frombuffer(b[8:8 + vc * 12], "<f4").reshape(-1, 3).astype(np.float64) + n["obb"]["center"]
    uv = np.frombuffer(b[8 + vc * 12:8 + vc * 20], "<f4").reshape(-1, 2).astype(np.float64)
    T = p.reshape(-1, 3, 3); UV = uv.reshape(-1, 3, 2)
    c = T.mean(1)
    keep = (c[:, 0] > X0) & (c[:, 0] < X1) & (c[:, 1] > Y0) & (c[:, 1] < Y1)
    T, UV = T[keep], UV[keep]
    if not len(T):
        continue
    img = np.asarray(Image.open(f"{D}/nodes/{n['index']}.jpg").convert("RGB"))
    H, W = img.shape[:2]
    def tex(uvs):
        u = np.clip(uvs[..., 0] % 1.0 if False else uvs[..., 0], 0, 1)
        v = np.clip(uvs[..., 1], 0, 1)
        return img[np.minimum((v * H).astype(int), H - 1), np.minimum((u * W).astype(int), W - 1)]
    # per-vertex colors (for mesh export)
    cols_all.append(tex(UV))
    tris_all.append(T.astype(np.float32) - np.array([X0, Y0, 0], np.float32))
    # area-weighted surface sampling
    e1, e2 = T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]
    cr = np.cross(e1, e2); area = 0.5 * np.linalg.norm(cr, axis=1)
    nrm = cr / np.maximum(2 * area, 1e-12)[:, None]
    k = rng.poisson(area * DENS)
    idx = np.repeat(np.arange(len(T)), k)
    r1, r2 = rng.random(len(idx)), rng.random(len(idx))
    s = np.sqrt(r1); a, bb = 1 - s, s * (1 - r2); cc = s * r2
    P = T[idx, 0] * a[:, None] + T[idx, 1] * bb[:, None] + T[idx, 2] * cc[:, None]
    U = UV[idx, 0] * a[:, None] + UV[idx, 1] * bb[:, None] + UV[idx, 2] * cc[:, None]
    # also include the triangle vertices themselves
    pts_all.append(np.vstack([P, T.reshape(-1, 3)]).astype(np.float64) - [X0, Y0, 0])
    pcol_all.append(np.vstack([tex(U), tex(UV).reshape(-1, 3)]))
    pnrm_all.append(np.vstack([nrm[idx], np.repeat(nrm, 3, axis=0)]).astype(np.float32))

pts = np.vstack(pts_all).astype(np.float32); pcol = np.vstack(pcol_all).astype(np.uint8)
pnrm = np.vstack(pnrm_all)
tris = np.vstack(tris_all); vcol = np.vstack(cols_all).astype(np.uint8)
np.savez_compressed(OUT, pts=pts, col=pcol, nrm=pnrm, tris=tris, vcol=vcol, origin=np.array([X0, Y0, 0.0]))
print("points", len(pts), "triangles", len(tris), "z range", pts[:, 2].min(), pts[:, 2].max())

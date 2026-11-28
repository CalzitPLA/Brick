"""Painter's-algorithm voxel renderer (oblique/isometric) for quick looks.

render(occ, col, azim_deg, elev_deg, px) -> PIL image
occ: bool (NX,NY,NZ); col: uint8 (NX,NY,NZ,3). Plate height = 0.4 stud.
"""
import numpy as np
from PIL import Image, ImageDraw

def render(occ, col, azim=225.0, elev=30.0, px=4.0, hz=0.4, bg=(245, 243, 238), studs=False):
    NX, NY, NZ = occ.shape
    pad = np.pad(occ, 1)
    a = np.radians(azim); e = np.radians(elev)
    # camera looks along direction d (from camera towards scene)
    cam = np.array([np.sin(a) * np.cos(e), np.cos(a) * np.cos(e), np.sin(e)])  # towards camera
    d = -cam                                                                    # view direction
    right = np.array([d[1], -d[0], 0.0]); right /= np.linalg.norm(right)
    up = np.cross(right, d); up /= np.linalg.norm(up)
    faces = []  # (normal, offset corners)
    defs = [((1, 0, 0), [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)]),
            ((-1, 0, 0), [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)]),
            ((0, 1, 0), [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)]),
            ((0, -1, 0), [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)]),
            ((0, 0, 1), [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)])]
    light = np.array([-0.45, -0.25, 0.86]); light /= np.linalg.norm(light)
    polys = []
    for n, corners in defs:
        n = np.array(n)
        if np.dot(n, d) >= 0:   # back-facing
            continue
        nb = pad[1 + n[0]:1 + n[0] + NX, 1 + n[1]:1 + n[1] + NY, 1 + n[2]:1 + n[2] + NZ]
        vis = occ & ~nb
        I, J, K = np.nonzero(vis)
        c = np.array(corners, float)
        P = np.stack([I, J, K], 1)[:, None, :] + c[None]       # (m,4,3) in grid units
        P[..., 2] *= hz
        sx = P @ right; sy = -(P @ up); depth = (P.mean(1) @ d)
        shade = 0.62 + 0.38 * max(np.dot(n, light), 0) + (0.06 if n[2] else 0)
        cc = np.clip(col[I, J, K].astype(float) * shade, 0, 255).astype(np.uint8)
        polys.append((sx, sy, depth, cc))
    sx = np.concatenate([p[0] for p in polys]); sy = np.concatenate([p[1] for p in polys])
    dp = np.concatenate([p[2] for p in polys]); cc = np.concatenate([p[3] for p in polys])
    order = np.argsort(-dp)
    x0, y0 = sx.min(), sy.min()
    W = int((sx.max() - x0) * px) + 20; Hh = int((sy.max() - y0) * px) + 20
    img = Image.new("RGB", (W, Hh), bg); dr = ImageDraw.Draw(img)
    X = (sx - x0) * px + 10; Y = (sy - y0) * px + 10
    for t in order:
        dr.polygon(list(zip(X[t], Y[t])), fill=tuple(cc[t]))
    return img

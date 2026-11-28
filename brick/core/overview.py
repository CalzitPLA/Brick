"""Quick-look images of the colored point cloud: top-down color, height map, side views."""
import sys, numpy as np
from PIL import Image
d = np.load(sys.argv[1]); out = sys.argv[2]; res = float(sys.argv[3]) if len(sys.argv) > 3 else 0.25
P, C = d["pts"], d["col"]

def ortho(u, v, depth, ures, vres, flipv=True):
    iu = ((u - u.min()) / ures).astype(int); iv = ((v - v.min()) / vres).astype(int)
    W, H = iu.max() + 1, iv.max() + 1
    order = np.argsort(depth)  # last write wins -> largest depth on top
    img = np.zeros((H, W, 3), np.uint8); zb = np.full((H, W), np.nan, np.float32)
    img[iv[order], iu[order]] = C[order]; zb[iv[order], iu[order]] = depth[order]
    if flipv: img, zb = img[::-1], zb[::-1]
    return img, zb

img, zb = ortho(P[:, 0], P[:, 1], P[:, 2], res, res)
Image.fromarray(img).save(f"{out}_top.png")
z = np.nan_to_num(zb, nan=np.nanmin(zb)); zn = ((z - z.min()) / (z.max() - z.min()) * 255).astype(np.uint8)
Image.fromarray(zn).save(f"{out}_height.png")
# side views: looking from west (depth = -x), from south (depth = -y), from east
img, _ = ortho(P[:, 1], P[:, 2], -P[:, 0], res, res); Image.fromarray(img).save(f"{out}_fromwest.png")
img, _ = ortho(-P[:, 1], P[:, 2], P[:, 0], res, res); Image.fromarray(img).save(f"{out}_fromeast.png")
img, _ = ortho(P[:, 0], P[:, 2], -P[:, 1], res, res); Image.fromarray(img).save(f"{out}_fromsouth.png")
print("ok")

"""Diagnostic: sections and slices of the voxel grid around the monument -> work/peek_vox.png"""
import json, sys, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
v = np.load(sys.argv[1]); cfg = json.loads(str(v["cfg"]))
S = cfg["stud_m"]; H = 0.4 * S; Z0 = cfg["z0"]
G = v["G"]; M = v["mesh"]; RGB = v["rgb"]; N = v["n"]
ic, jc = int(round(-cfg["xa"] / S)), int(round(-cfg["ya"] / S))
print("G min/max", G.min(), G.max(), "G at monument", G[ic, jc])
sol = M >= 128
ks = np.nonzero(sol[ic - 24:ic + 24, jc - 24:jc + 24].any((0, 1)))[0]
print("mesh solid k range near monument", ks.min(), ks.max(), "z", Z0 + ks.max() * H)
col = np.where(N[..., None] > 0, RGB, 0)
f, ax = plt.subplots(2, 5, figsize=(26, 14))
kk = slice(int((384 - Z0) / H), int((441 - Z0) / H))
for a, (sec, lab) in zip(ax[0, :2], [(np.s_[ic - 26:ic + 26, jc, kk], "x-z at monument y"), (np.s_[ic, jc - 26:jc + 26, kk], "y-z at monument x")]):
    s = sol[sec]; c = col[sec]
    img = np.where(s[..., None], np.where(c.sum(-1, keepdims=True) > 0, c, 128), 255).astype(np.uint8)
    a.imshow(np.transpose(img, (1, 0, 2))[::-1], aspect=0.4, interpolation="nearest"); a.set_title(lab)
# side projections of the statue (k above dome) with max over depth
for a, (axis, lab) in zip(ax[0, 2:4], [(1, "proj along y (from south)"), (0, "proj along x (from east)")]):
    s = sol[ic - 16:ic + 16, jc - 16:jc + 16, kk].any(axis)
    a.imshow(s.T[::-1], aspect=0.4, cmap="gray_r", interpolation="nearest"); a.set_title(lab); a.grid(alpha=.3)
for a, z in zip(list(ax[0, 4:]) + list(ax[1]), [387, 395, 404, 408, 413, 418, 424, 429]):
    k = int((z - Z0) / H)
    s = sol[ic - 24:ic + 24, jc - 24:jc + 24, k]; c = col[ic - 24:ic + 24, jc - 24:jc + 24, k]
    img = np.where(s[..., None], np.where(c.sum(-1, keepdims=True) > 0, c, 128), 255).astype(np.uint8)
    a.imshow(np.transpose(img, (1, 0, 2))[::-1], interpolation="nearest", extent=(-12, 12, -12, 12)); a.set_title(f"z {z} (k {k})"); a.grid(alpha=.4)
plt.tight_layout(); plt.savefig("work/peek_vox.png", dpi=50)

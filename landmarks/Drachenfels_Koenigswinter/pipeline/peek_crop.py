"""Quick-look render of a crop of the stylized model: peek_crop.py model.npz out.png i0 i1 j0 j1 [px] [azim] [elev]
(indices in model-grid coordinates without the plinth margins)"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from preview import render
from palette import LEGO
m = np.load(sys.argv[1]); out = sys.argv[2]
i0, i1, j0, j1 = map(int, sys.argv[3:7]); px = float(sys.argv[7]) if len(sys.argv) > 7 else 8
az = float(sys.argv[8]) if len(sys.argv) > 8 else 225; el = float(sys.argv[9]) if len(sys.argv) > 9 else 35
MW, MS = 2, 10
code = m["code"][MW + i0:MW + i1, MS + j0:MS + j1]
occ = code >= 0
ks = np.nonzero(occ.any((0, 1)))[0]; k0 = max(int(ks.min()), 0)
kk = np.nonzero(occ.all((0, 1)))[0]
k0 = int(kk.max()) - 3 if len(kk) else k0
code = code[:, :, max(k0, 0):]; occ = code >= 0
lut = np.zeros((512, 3), np.uint8)
for c, (_, rgb) in LEGO.items(): lut[c] = rgb
render(occ, lut[np.clip(code, 0, 511)], azim=az, elev=el, px=px).save(out)

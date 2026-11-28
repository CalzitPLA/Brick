"""Close-up quick look of a stylized model: peek_crop.py model.npz out.png i0 i1 j0 j1 azim elev px"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from preview import render
from palette import LEGO
m = np.load(sys.argv[1]); outp = sys.argv[2]
i0, i1, j0, j1 = map(int, sys.argv[3:7]); az, el, px = map(float, sys.argv[7:10])
code = m["code"][i0:i1, j0:j1]; occ = code >= 0
lut = np.zeros((512, 3), np.uint8)
for c, (_, rgb) in LEGO.items(): lut[c] = rgb
render(occ, lut[np.clip(code, 0, 511)], azim=az, elev=el, px=px).save(outp)
print("ok")

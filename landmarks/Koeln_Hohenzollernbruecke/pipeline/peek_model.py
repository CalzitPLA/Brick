"""Preview a stylized model npz: renders from several angles to <prefix>_*.png"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from preview import render
from palette import LEGO
m = np.load(sys.argv[1]); prefix = sys.argv[2]; px = float(sys.argv[3]) if len(sys.argv) > 3 else 5
code = m["code"]; occ = code >= 0
lut = np.zeros((512, 3), np.uint8)
for c, (_, rgb) in LEGO.items(): lut[c] = rgb
col = lut[np.clip(code, 0, 511)]
for name, az, el in [("w", 270, 28), ("sw", 225, 32), ("ne", 45, 35), ("top", 270, 89), ("s", 180, 22), ("se", 140, 30)]:
    if len(sys.argv) > 4 and name not in sys.argv[4].split(","): continue
    render(occ, col, azim=az, elev=el, px=px).save(f"{prefix}_{name}.png")
print("ok")

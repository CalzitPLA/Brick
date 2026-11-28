"""Close-up previews of the monument from a model npz: work/peek_fig_<view>.png (front, side, back) + overview"""
import os, sys, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from preview import render
from palette import LEGO
m = np.load(sys.argv[1]); code = m["code"]; occ = code >= 0
cfg = json.loads(str(m["cfg"])); meta = json.loads(str(m["meta"])); o = m["origin"]
lut = np.zeros((512, 3), np.uint8)
for c, (_, rgb) in LEGO.items(): lut[c] = rgb
S = cfg["stud_m"]
ci = int(o[0] + (meta["centre_local"][0] - cfg["xa"]) / S); cj = int(o[1] + (meta["centre_local"][1] - cfg["ya"]) / S)
ks = int((meta["Z_DO"] - 6 - cfg["z0"]) / (0.4 * S)) - int(o[2])
sub = np.s_[ci - 14:ci + 15, cj - 14:cj + 15, ks:]
oc, cl = occ[sub], lut[np.clip(code[sub], 0, 511)]
for name, az in [("front", 255), ("side", 345), ("back", 75)]:
    render(oc, cl, azim=az, elev=8, px=7).save(f"work/peek_fig_{name}.png")
if len(sys.argv) > 2:
    render(occ, lut[np.clip(code, 0, 511)], azim=235, elev=30, px=2.2).save("work/peek_all_sw.png")
print("ok")

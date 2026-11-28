"""Build the showcase page assets: parts.bin, renders as JPEG, and the HTML with embedded metadata."""
import json, os, sys, csv, numpy as np
from collections import Counter, defaultdict
from PIL import Image
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from palette import LEGO
OUT = sys.argv[1]; WEB = os.path.join(OUT, "web"); os.makedirs(WEB, exist_ok=True)
arr = np.load(os.path.join(OUT, "parts.npy")).astype("<i2")
meta = json.load(open(os.path.join(OUT, "parts_meta.json")))
arr.tofile(os.path.join(WEB, "parts.bin"))
KIND = {"54200": "cheese", "6141": "rplate", "3062b": "rbrick"}
TILES = {"3070b", "3069b", "63864", "2431", "6636", "4162", "3068b", "26603", "87079", "69729"}
ptypes = []
for n, p in enumerate(meta["ptypes"]):
    sel = arr[arr[:, 0] == n]
    w, d, h = int(sel[0, 5]), int(sel[0, 6]), int(sel[0, 7])
    kind = KIND.get(p, "tile" if p in TILES else ("brick" if h == 3 else "plate"))
    ptypes.append(dict(id=p, desc=meta["pdesc"][p], long=max(w, d), short=min(w, d), h=h, kind=kind))
colors = [[c, LEGO[c][0], "#%02X%02X%02X" % LEGO[c][1]] for c in meta["ctypes"]]
NX, NY, NZ = meta["dims"]
# stats
per_part = Counter(); per_color = Counter()
for p, c in zip(arr[:, 0], arr[:, 1]):
    per_part[int(p)] += 1; per_color[int(c)] += 1
top_parts = [[ptypes[p]["id"], ptypes[p]["desc"], n] for p, n in per_part.most_common(12)]
col_tot = [[colors[c][1], colors[c][2], n] for c, n in per_color.most_common()]
groups = Counter(arr[:, 9].tolist())
kmax = int((arr[:, 4] + arr[:, 7]).max())
stats = dict(parts=int(len(arr)), types=len(ptypes), colors=len(colors), nx=NX, ny=NY, layers=kmax,
             width_cm=round(NX * 0.8, 1), length_cm=round(NY * 0.8, 1), height_cm=round(kmax * 0.32, 1),
             groups={"plinth": groups[0], "terrain": groups[1], "castle": groups[2], "trees": groups[3]},
             top_parts=top_parts, colors=col_tot, scale=125)
M = dict(ptypes=ptypes, colors=colors, dims=[NX, NY, NZ], plinth=meta["plinth"], stats=stats)
# renders -> jpeg
shots = []
for name in ["hero", "keep", "gate", "east", "north", "overview", "top"]:
    src = os.path.join(OUT, "renders", f"render_{name}.png")
    if os.path.exists(src):
        im = Image.open(src).convert("RGB"); im.thumbnail((1800, 1800))
        im.save(os.path.join(WEB, f"{name}.jpg"), quality=84, optimize=True, progressive=True)
        shots.append(name)
M["shots"] = shots
tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "web_template.html")).read()
html = tpl.replace("__META__", json.dumps(M, separators=(",", ":")))
open(os.path.join(WEB, "index.html"), "w").write(html)
print("web assets:", sorted(os.listdir(WEB)), "html bytes", len(html))
print(json.dumps(stats)[:600])

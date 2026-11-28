"""Layer-by-layer building guide (PDF, German): one A3 page per plate layer + cover + parts list.

Orientation on every page (Hermannsdenkmal): the builder stands on the south side (name plate side) and looks north,
so west is on the left, east on the right, south (name plate) at the bottom of the page. (The parts array is turned by
90 degrees before drawing, so the drawing code below still thinks "builder on the low-i side".)
Usage: layer_guide.py <out_dir> [hero.jpg]
"""
import json, os, sys, numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, Polygon, Circle
from matplotlib.collections import PatchCollection
from collections import Counter
from palette import LEGO

OUT = sys.argv[1]
arr = np.load(os.path.join(OUT, "parts.npy")).astype(int)
meta = json.load(open(os.path.join(OUT, "parts_meta.json")))
NX, NY, NZ = meta["dims"]; PL = meta["plinth"]
# turn the model so the south side (name plate) becomes the low-i side and west the left: i' = j, j' = NX - (i + w),
# w' = d, d' = w; slope directions N W S E (0 1 2 3) turn to E N W S
_i, _j, _w, _d = arr[:, 2].copy(), arr[:, 3].copy(), arr[:, 5].copy(), arr[:, 6].copy()
arr[:, 2] = _j; arr[:, 3] = NX - (_i + _w); arr[:, 5] = _d; arr[:, 6] = _w
arr[:, 8] = np.where(arr[:, 8] >= 0, (arr[:, 8] + 3) % 4, arr[:, 8])
NX, NY = NY, NX
ptypes, ctypes = meta["ptypes"], meta["ctypes"]
pdesc = meta["pdesc"]
hex_ = lambda c: "#%02X%02X%02X" % LEGO[c][1]
TILES = {"3070b", "3069b", "63864", "2431", "6636", "4162", "3068b", "26603", "87079", "69729"}
GERMAN = {"Slope Brick 31  1 x  1 x  0.667": "Schräge 30° 1 x 1", "Plate": "Platte", "Brick": "Stein", "Tile": "Fliese", "Round": "rund",
          "with Groove": "", "with Hollow Stud": "mit Hohlnoppe", "with Underside Ribs": "", "Cone": "Kegel"}
def de(desc):
    for a, b in GERMAN.items():
        desc = desc.replace(a, b)
    return " ".join(desc.split()).replace(" x ", " × ")
CDE = {"Black": "Schwarz", "Green": "Grün", "Bright Green": "Hellgrün", "Yellow": "Gelb", "White": "Weiß", "Tan": "Beige (Tan)",
       "Orange": "Orange", "Dark Tan": "Dunkelbeige (Dark Tan)", "Reddish Brown": "Rotbraun", "Light Bluish Gray": "Hellgrau (LBG)",
       "Dark Bluish Gray": "Dunkelgrau (DBG)", "Medium Lime": "Mittel-Limette", "Very Light Bluish Gray": "Sehr hellgrau",
       "Bright Light Orange": "Hellorange", "Dark Green": "Dunkelgrün", "Pearl Gold": "Perlgold", "Dark Brown": "Dunkelbraun",
       "Dark Red": "Dunkelrot", "Olive Green": "Olivgrün", "Dark Orange": "Dunkelorange", "Sand Green": "Sandgrün",
       "Lime": "Limette", "Yellowish Green": "Gelbgrün", "Medium Nougat": "Mittel-Nougat", "Red": "Rot", "Dark Blue": "Dunkelblau",
       "Dark Pink": "Dunkelpink"}
cname = lambda c: CDE.get(LEGO[c][0], LEGO[c][0])

# page coordinates: x = north->south (left->right), y = west->east (bottom->top)
def px(j, d): return NY - (j + d)
kmax = int((arr[:, 4] + arr[:, 7]).max())
occ_top = np.zeros((NX, NY, kmax + 1), bool)
for p, c, i, j, k, w, d, h, r, g in arr:
    occ_top[i:i + w, j:j + d, k:k + h] = True

A3 = (16.54, 11.69)
pdf_path = os.path.join(OUT, "layer_guide.pdf")
with PdfPages(pdf_path) as pdf:
    # ---------------- cover
    fig = plt.figure(figsize=A3)
    fig.text(0.05, 0.92, "Hermannsdenkmal · Stein auf Stein", fontsize=34, weight="bold", color="#1B2A34")
    fig.text(0.05, 0.885, f"Bauanleitung Lage für Lage · {len(arr):,} Teile · {NY} × {NX} Noppen · {kmax} Plattenlagen · Maßstab 1:62,5".replace(",", ".").replace("1:62.5", "1:62,5"),
             fontsize=14, color="#56636A")
    if len(sys.argv) > 2 and os.path.exists(sys.argv[2]):
        ax = fig.add_axes([0.05, 0.30, 0.9, 0.56]); ax.imshow(plt.imread(sys.argv[2])); ax.axis("off")
    txt = ("So liest man die Seiten: Jede Seite zeigt eine Plattenlage von oben. Man steht auf der Südseite (Seite mit dem Namensschild)\n"
           "und schaut nach Norden: Westen ist links, Osten rechts, das Namensschild unten. Farbig sind die Teile, die in dieser Lage neu gesetzt\n"
           "werden; hellgrau die Lage darunter, schraffiert Steine aus früheren Lagen, die hier noch hochragen. 1 Kästchen = 1 Noppe = 0,5 m.\n"
           "Das Denkmal steht hinten rechts; die Treppe führt nach vorn links zur Terrasse mit der Bandel-Gedenkstätte. Das Schwert\n"
           "ist eine Säule aus 1×1-Steinen auf der Faust, mit Parierstange (1×3-Platte) und einem 1×1-Kegel als Spitze.")
    fig.text(0.05, 0.22, txt, fontsize=12, color="#1B2A34", va="top", linespacing=1.6)
    # legend
    lx = 0.05
    for label, kind in [("Platte (1 Lage)", "plate"), ("Stein (3 Lagen hoch)", "brick"), ("Fliese (glatt)", "tile"),
                        ("Schräge 30° 1×1 (2 Lagen), Pfeil = abwärts", "cheese"), ("Rundplatte / Rundstein / Kegel 1×1", "round")]:
        ax = fig.add_axes([lx, 0.05, 0.035, 0.05]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
        if kind == "round":
            ax.add_patch(Circle((0.5, 0.5), 0.42, fc="#4B9F4A", ec="#1B2A34", lw=1))
        else:
            ax.add_patch(Rectangle((0.08, 0.08), 0.84, 0.84, fc="#A0A5A9", ec="#1B2A34", lw=2.2 if kind == "brick" else 1))
            if kind == "brick":
                ax.plot([0.08, 0.92], [0.08, 0.92], color="#1B2A34", lw=1)
            if kind == "tile":
                ax.add_patch(Rectangle((0.25, 0.25), 0.5, 0.5, fc="white", ec="none", alpha=0.55))
            if kind == "cheese":
                ax.add_patch(Polygon([(0.5, 0.2), (0.25, 0.7), (0.75, 0.7)], fc="#1B2A34"))
        fig.text(lx + 0.04, 0.075, label, fontsize=11, va="center")
        lx += 0.185
    pdf.savefig(fig); plt.close(fig)

    # ---------------- layers
    order = np.argsort(arr[:, 4], kind="stable")
    by_k = {}
    for n in order:
        by_k.setdefault(int(arr[n, 4]), []).append(n)
    for k in range(kmax):
        items = by_k.get(k, [])
        fig = plt.figure(figsize=A3)
        ax = fig.add_axes([0.03, 0.06, 0.74, 0.86])
        ax.set_xlim(-1, NY + 1); ax.set_ylim(-1, NX + 1); ax.set_aspect("equal"); ax.axis("off")
        # background: occupied cells of the layer below
        if k > 0:
            below = occ_top[:, :, k - 1]
            ax.imshow(np.where(below, 0.86, 1.0)[::1, ::-1], cmap="gray", vmin=0, vmax=1, extent=(0, NY, 0, NX),
                      origin="lower", interpolation="nearest", zorder=0)
        # continuing bricks from earlier layers
        cont = [n for n in range(len(arr)) if False]
        rects, cols, ecols, lws = [], [], [], []
        hatch_rects = []
        sel = (arr[:, 4] < k) & (arr[:, 4] + arr[:, 7] > k)
        for p, c, i, j, kk, w, d, h, r, g in arr[sel]:
            hatch_rects.append(Rectangle((px(j, d), i), d, w))
        if hatch_rects:
            ax.add_collection(PatchCollection(hatch_rects, fc="none", ec="#8C959A", lw=0.4, hatch="////", zorder=1))
        tris, circles, ccol, tcol = [], [], [], []
        brick_lines = []
        for n in items:
            p, c, i, j, kk, w, d, h, r, g = arr[n]
            pid = ptypes[p]; col = hex_(ctypes[c])
            x0, y0 = px(j, d), i
            if pid in ("6141", "3062b", "4589"):
                circles.append(Circle((x0 + 0.5, y0 + 0.5), 0.45)); ccol.append(col)
            else:
                rects.append(Rectangle((x0 + 0.04, y0 + 0.04), d - 0.08, w - 0.08)); cols.append(col)
                lws.append(0.9 if h == 3 else 0.35)
                if h == 3:
                    brick_lines.append(((x0 + 0.1, y0 + 0.1), (x0 + d - 0.1, y0 + w - 0.1)))
                if pid == "54200":
                    # arrow showing the downhill direction (turned frame: rot 0 = page left ... as in the west-side layout)
                    cx, cy = x0 + 0.5, y0 + 0.5
                    vec = {0: (-1, 0), 1: (0, -1), 2: (1, 0), 3: (0, 1)}[int(r)]
                    tip = (cx + 0.32 * vec[0], cy + 0.32 * vec[1])
                    perp = (-vec[1] * 0.22, vec[0] * 0.22)
                    base = (cx - 0.2 * vec[0], cy - 0.2 * vec[1])
                    tris.append(Polygon([tip, (base[0] + perp[0], base[1] + perp[1]), (base[0] - perp[0], base[1] - perp[1])]))
                if pid in TILES:
                    tcol.append(Rectangle((x0 + 0.3, y0 + 0.3), max(d - 0.6, 0.2), max(w - 0.6, 0.2)))
        if rects:
            ax.add_collection(PatchCollection(rects, fc=cols, ec="#111A20", lw=lws, zorder=2))
        if tcol:
            ax.add_collection(PatchCollection(tcol, fc="white", ec="none", alpha=0.45, zorder=3))
        if circles:
            ax.add_collection(PatchCollection(circles, fc=ccol, ec="#111A20", lw=0.35, zorder=3))
        if tris:
            ax.add_collection(PatchCollection(tris, fc="#111A20", ec="none", zorder=4))
        for (a, b) in brick_lines:
            ax.plot([a[0], b[0]], [a[1], b[1]], color="#111A20", lw=0.35, zorder=4)
        # frame, grid ticks every 8 studs
        for t in range(0, NY + 1, 8):
            ax.text(t, -0.8, str(t), fontsize=5, ha="center", va="top", color="#8C959A")
        for t in range(0, NX + 1, 8):
            ax.text(-0.8, t, str(t), fontsize=5, ha="right", va="center", color="#8C959A")
        ax.text(0, NX + 2, "◀ Westen", fontsize=9, color="#56636A"); ax.text(NY, NX + 2, "Osten ▶", fontsize=9, color="#56636A", ha="right")
        ax.text(NY / 2, -3.2, "Süden · Namensschild", fontsize=9, color="#56636A", ha="center")
        z_m = None
        label = "Sockel" if k < PL else "Modell"
        fig.text(0.03, 0.955, f"Lage {k + 1} von {kmax}", fontsize=22, weight="bold", color="#1B2A34")
        fig.text(0.03, 0.928, f"{label} · {len(items)} Teile neu in dieser Lage", fontsize=12, color="#56636A")
        # parts of this layer
        cnt = Counter((ptypes[arr[n, 0]], ctypes[arr[n, 1]]) for n in items)
        ax2 = fig.add_axes([0.79, 0.06, 0.19, 0.86]); ax2.axis("off")
        ax2.text(0, 1.0, "Teile dieser Lage", fontsize=11, weight="bold", va="top", transform=ax2.transAxes)
        y = 0.965
        rows = cnt.most_common()
        NR = 62
        for (pid, c), n in rows[:NR]:
            ax2.add_patch(Rectangle((0, y - 0.0105), 0.055, 0.0105, transform=ax2.transAxes, fc=hex_(c), ec="#111A20", lw=0.3))
            ax2.text(0.075, y - 0.005, f"{n:>4}× {pid:<6} {de(pdesc[pid])}", fontsize=6.4, va="center", transform=ax2.transAxes, family="monospace")
            y -= 0.0148
        if len(rows) > NR:
            ax2.text(0.075, y - 0.005, f"… und {len(rows) - NR} weitere Positionen", fontsize=6.4, transform=ax2.transAxes)
        ax2.text(0, 0.0, "Farbe = Kästchen links (siehe Teileliste am Ende)", fontsize=6, color="#56636A", transform=ax2.transAxes)
        pdf.savefig(fig); plt.close(fig)
        if k % 25 == 0:
            print("layer", k + 1, "/", kmax, flush=True)

    # ---------------- parts list
    cnt = Counter((ptypes[p], ctypes[c]) for p, c in zip(arr[:, 0], arr[:, 1]))
    rows = sorted(cnt.items(), key=lambda t: (ptypes.index(t[0][0]), -t[1]))
    per_page = 60
    for s in range(0, len(rows), per_page):
        fig = plt.figure(figsize=A3)
        fig.text(0.05, 0.95, "Teileliste" + (" (Fortsetzung)" if s else ""), fontsize=22, weight="bold", color="#1B2A34")
        if not s:
            fig.text(0.05, 0.925, f"{len(arr):,} Teile in {len(cnt)} Positionen. LDraw-Teilenummern; BrickLink Studio erzeugt daraus eine Wanted List.".replace(",", "."),
                     fontsize=11, color="#56636A")
        for n, ((pid, c), q) in enumerate(rows[s:s + per_page]):
            col, row = divmod(n, 30)
            x = 0.05 + col * 0.46; y = 0.88 - row * 0.027
            fig.patches.append(Rectangle((x, y - 0.008), 0.02, 0.016, transform=fig.transFigure, fc=hex_(c), ec="#111A20", lw=0.4))
            fig.text(x + 0.03, y, f"{q:>6,} ×  {pid:<6} {de(pdesc[pid]):<34} {cname(c)}".replace(",", "."), fontsize=9.5, va="center", family="monospace")
        pdf.savefig(fig); plt.close(fig)
print("wrote", pdf_path, os.path.getsize(pdf_path) // 1024, "KB")

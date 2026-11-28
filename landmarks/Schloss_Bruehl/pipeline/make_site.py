"""Assemble the standalone website (static files, no external requests) and the download package.

Usage: make_site.py <out_dir>   -> <out_dir>/website/  and  <out_dir>/<slug>_website.zip
Settings (author credit, licence, Impressum/Datenschutz links, public URL) come from pipeline/site_config.json.
"""
import base64, csv, io, json, os, shutil, sys, zipfile, numpy as np
from collections import Counter
from PIL import Image
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from palette import LEGO
from names_de import CDE, part_de, part_en

OUT = sys.argv[1]; SITE = os.path.join(OUT, "website")
cfg = json.load(open(os.path.join(HERE, "site_config.json")))
MC = json.load(open(os.path.join(HERE, "config.json")))
SLUG = MC["slug"]; NAME = MC["name"]
if os.path.exists(SITE):
    shutil.rmtree(SITE)
for d in ("assets/fonts", "data", "img/full", "downloads"):
    os.makedirs(os.path.join(SITE, d), exist_ok=True)

# ---------------- vendor assets (self-hosted: no requests to third parties)
V = os.path.join(ROOT, "data", "webvendor")
for f in ("three.min.js", "OrbitControls.js"):
    shutil.copy(os.path.join(V, f), os.path.join(SITE, "assets", f))
shutil.copy(os.path.join(V, "fonts", "fonts.css"), os.path.join(SITE, "assets", "fonts.css"))
for f in os.listdir(os.path.join(V, "fonts")):
    if f.endswith(".woff2"):
        shutil.copy(os.path.join(V, "fonts", f), os.path.join(SITE, "assets", "fonts", f))

# ---------------- model data
arr = np.load(os.path.join(OUT, "parts.npy")).astype("<i2")
meta = json.load(open(os.path.join(OUT, "parts_meta.json")))
open(os.path.join(SITE, "data", "parts.js"), "w").write(
    "/* " + NAME + ": 10 int16 per part (type, colour, i, j, k, w, d, h, rot, group) */\nwindow.PARTS_B64=\"" +
    base64.b64encode(arr.tobytes()).decode() + "\";\n")
KIND = {"54200": "cheese", "6141": "rplate", "3062b": "rbrick", "4589": "cone"}
TILES = {"3070b", "3069b", "63864", "2431", "6636", "4162", "3068b", "26603", "87079", "69729"}
ptypes = []
for n, p in enumerate(meta["ptypes"]):
    s = arr[arr[:, 0] == n][0]
    w, d, h = int(s[5]), int(s[6]), int(s[7])
    ptypes.append(dict(id=p, long=max(w, d), short=min(w, d), h=h,
                       kind=KIND.get(p, "tile" if p in TILES else ("brick" if h == 3 else "plate"))))
colors = [[c, LEGO[c][0], "#%02X%02X%02X" % LEGO[c][1]] for c in meta["ctypes"]]
NX, NY, NZ = meta["dims"]
per_part = Counter(arr[:, 0].tolist()); per_color = Counter(arr[:, 1].tolist()); groups = Counter(arr[:, 9].tolist())
kmax = int((arr[:, 4].astype(int) + arr[:, 7]).max())
stats = dict(parts=int(len(arr)), types=len(ptypes), ncolors=len(colors), nx=NX, ny=NY, layers=kmax,
             width_cm=round(NX * 0.8, 1), length_cm=round(NY * 0.8, 1), height_cm=round(kmax * 0.32, 1),
             groups={"plinth": groups[0], "terrain": groups[1], "castle": groups[2], "trees": groups[3]},
             top_parts=[[meta["ptypes"][p], [part_en(meta["pdesc"][meta["ptypes"][p]]), part_de(meta["pdesc"][meta["ptypes"][p]])], n]
                        for p, n in per_part.most_common(12)],
             colors=[[LEGO[meta["ctypes"][c]][0], CDE.get(LEGO[meta["ctypes"][c]][0], LEGO[meta["ctypes"][c]][0]),
                      "#%02X%02X%02X" % LEGO[meta["ctypes"][c]][1], n] for c, n in per_color.most_common()])

# ---------------- images
shots = []
for name in ["hero", "fassade", "parterre", "ehrenhof", "west", "overview", "top"]:
    src = os.path.join(OUT, "renders", f"render_{name}.png")
    if not os.path.exists(src):
        continue
    im = Image.open(src).convert("RGB")
    im.save(os.path.join(SITE, "img", "full", f"{name}.jpg"), quality=92, optimize=True, progressive=True)
    sm = im.copy(); sm.thumbnail((1800, 1800)); sm.save(os.path.join(SITE, "img", f"{name}.jpg"), quality=84, optimize=True, progressive=True)
    shots.append(name)
hero = Image.open(os.path.join(OUT, "renders", "render_hero.png")).convert("RGB")
W, H = hero.size; ch = int(W * 630 / 1200)
hero.crop((0, (H - ch) // 2, W, (H - ch) // 2 + ch)).resize((1200, 630), Image.LANCZOS).save(os.path.join(SITE, "img", "og.jpg"), quality=86)
open(os.path.join(SITE, "img", "favicon.svg"), "w").write(
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect width="32" height="32" rx="5" fill="#1B2A34"/>'
    '<rect x="5" y="12" width="22" height="14" rx="1.5" fill="#AA7F2E"/><rect x="8" y="7" width="6" height="5" rx="1" fill="#AA7F2E"/>'
    '<rect x="18" y="7" width="6" height="5" rx="1" fill="#AA7F2E"/></svg>')

# ---------------- downloads
DL = os.path.join(SITE, "downloads")
shutil.copy(os.path.join(OUT, f"{SLUG}.ldr"), os.path.join(DL, f"{SLUG}.ldr"))
shutil.copy(os.path.join(OUT, "layer_guide.pdf"), os.path.join(DL, f"{SLUG}_bauanleitung.pdf"))
with open(os.path.join(OUT, "parts_list.csv")) as f, open(os.path.join(DL, f"{SLUG}_teileliste.csv"), "w", newline="", encoding="utf-8-sig") as g:
    r = csv.DictReader(f); wr = csv.writer(g, delimiter=";")
    wr.writerow(["LDraw-Teil", "Bezeichnung", "Bezeichnung (englisch)", "LDraw-Farbe", "Farbe", "Farbe (BrickLink)", "Anzahl"])
    for row in r:
        wr.writerow([row["ldraw_part"], part_de(row["description"]), part_en(row["description"]), row["ldraw_color"],
                     CDE.get(row["color_name"], row["color_name"]), row["color_name"], row["quantity"]])
with zipfile.ZipFile(os.path.join(DL, f"{SLUG}_bilder.zip"), "w", zipfile.ZIP_STORED) as z:
    for n in shots:
        z.write(os.path.join(SITE, "img", "full", f"{n}.jpg"), f"{SLUG}_{n}.jpg")

licences = f"""{NAME} · Stein auf Stein – Quellen und Lizenzen
=====================================================

Geodaten
  Geobasis NRW (Bezirksregierung Köln): 3D-Mesh NRW, 3D-Gebäudemodell LoD2, Digitales Geländemodell DGM1,
  3D-Messdaten Laserscanning. Lizenz: Datenlizenz Deutschland – Zero – Version 2.0 (https://www.govdata.de/dl-de/zero-2-0).
  DGM1-Kachel 2022; 3D-Mesh, LoD2 und Laserscan in der bei opengeodata.nrw.de bzw. gis.nrw.de am 28.11.2026 abrufbaren Fassung.

  OpenStreetMap: Schlossumriss, Orangerien, Beete und Plates-bandes des Parterres, Wasserbecken, Weiher und Wege. © OpenStreetMap-Mitwirkende, Open Database License (ODbL),
  https://www.openstreetmap.org/copyright

Teilegeometrie (Bilder)
  LDraw Parts Library, https://library.ldraw.org – Creative Commons Attribution 4.0 (CC BY 4.0).

Software und Schriften der Website
  three.js r128 – MIT-Lizenz (Text unten).
  Bricolage Grotesque, Inter, JetBrains Mono – SIL Open Font License 1.1 (https://openfontlicense.org).

Marken
  LEGO® ist eine Marke der LEGO Gruppe, die dieses Projekt weder sponsert noch autorisiert oder unterstützt.

Modell
  {("Modell und Bilder: " + cfg["author"]) if cfg.get("author") else "Modell und Bilder: (Name eintragen)"}
  {("Lizenz der Modelldateien und Bilder: " + cfg["license"]) if cfg.get("license") else "Lizenz der Modelldateien und Bilder: (noch festzulegen)"}

----------------------------------------------------------------------
three.js – MIT License

{open(os.path.join(V, "three_LICENSE")).read()}
"""
open(os.path.join(SITE, "LIZENZEN.txt"), "w").write(licences)

de_num = lambda n: f"{n:,}".replace(",", ".")
de_dec = lambda x: f"{x:.1f}".replace(".", ",")
readme = f"""{NAME} · Stein auf Stein
====================================

Ein Modell von Schloss Augustusburg in Brühl mit dem Broderieparterre des Schlossgartens (UNESCO-Welterbe seit 1984) aus
{de_num(len(arr))} LEGO®-Teilen, berechnet aus offenen Geodaten des Landes NRW. Maßstab ca. 1:156 (1 Noppe = 1,25 m),
Grundfläche {NX} × {NY} Noppen ({de_dec(NX * 0.8)} × {de_dec(NY * 0.8)} cm, passt auf die Standard-Baustation), Höhe {de_dec(kmax * 0.32)} cm.

Inhalt
  {SLUG}.ldr               Das komplette Modell im LDraw-Format, ein Bauschritt pro Plattenlage.
                                Öffnen mit BrickLink Studio (https://www.bricklink.com/v3/studio/download.page)
                                oder LeoCAD (https://www.leocad.org). Studio kann daraus eine BrickLink-Bestellliste erzeugen.
  {SLUG}_teileliste.csv    Teile, Farben und Stückzahlen (Semikolon-getrennt, für Excel).
  {SLUG}_bauanleitung.pdf  Bauanleitung Lage für Lage (A3): {kmax} Lagen plus Teileliste.
  bilder/                       Bilder in voller Auflösung (2400 × 1350).
  website/                      Die Projektseite mit interaktivem 3D-Modell. index.html im Browser öffnen
                                oder den Ordner auf einen Webserver legen. Sie lädt nichts von fremden Servern.

Quellen und Lizenzen: siehe website/LIZENZEN.txt
"""
open(os.path.join(SITE, "downloads", "LIESMICH.txt"), "w").write(readme)

def human(p):
    b = os.path.getsize(p)
    return f"{b / 1e6:.1f} MB".replace(".", ",") if b > 1e6 else f"{b / 1e3:.0f} kB"

# full package (everything the city needs, including an offline copy of the website)
pkg = os.path.join(DL, f"{SLUG}_paket.zip")
files = [
    dict(href=f"downloads/{SLUG}.ldr", de="LDraw-Modell", en="LDraw model",
         de_sub="Das komplette Modell, ein Bauschritt pro Plattenlage. Für BrickLink Studio und LeoCAD.",
         en_sub="The complete model, one building step per plate layer. For BrickLink Studio and LeoCAD."),
    dict(href=f"downloads/{SLUG}_bauanleitung.pdf", de="Bauanleitung Lage für Lage", en="Layer-by-layer guide",
         de_sub=f"{kmax} Seiten im A3-Format, je Lage eine Karte mit allen neuen Teilen.",
         en_sub=f"{kmax} A3 pages, one map per layer with every new part (German)."),
    dict(href=f"downloads/{SLUG}_teileliste.csv", de="Teileliste", en="Parts list",
         de_sub="Teile, Farben und Stückzahlen als CSV für Excel.", en_sub="Parts, colours and quantities as CSV."),
    dict(href=f"downloads/{SLUG}_bilder.zip", de="Bilder in voller Auflösung", en="Full-resolution images",
         de_sub=f"{len(shots)} Ansichten mit 2400 × 1350 Pixeln.", en_sub=f"{len(shots)} views at 2400 × 1350 pixels."),
]
M = dict(ptypes=ptypes, colors=colors, dims=[NX, NY, NZ], stats=stats, shots=shots)
page_cfg = {k: cfg.get(k) for k in ("author", "license", "impressum_url", "datenschutz_url")}
og = (cfg["base_url"].rstrip("/") + "/img/og.jpg") if cfg.get("base_url") else "img/og.jpg"

def write_html(file_list):
    M["files"] = file_list
    html = open(os.path.join(HERE, "site_template.html")).read()
    html = (html.replace("__META__", json.dumps(M, ensure_ascii=False, separators=(",", ":")))
                .replace("__CFG__", json.dumps(page_cfg, ensure_ascii=False))
                .replace("__OG_IMAGE__", og).replace("__PARTS_DE__", f"{len(arr):,}".replace(",", ".")))
    open(os.path.join(SITE, "index.html"), "w").write(html)

for f in files:
    f["size"] = human(os.path.join(SITE, f["href"]))
write_html(files)   # first pass: page without the package link (goes into the package)
with zipfile.ZipFile(pkg, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(DL, "LIESMICH.txt"), f"{SLUG}/LIESMICH.txt")
    for f in (f"{SLUG}.ldr", f"{SLUG}_teileliste.csv", f"{SLUG}_bauanleitung.pdf"):
        z.write(os.path.join(DL, f), f"{SLUG}/" + f)
    for n in shots:
        z.write(os.path.join(SITE, "img", "full", f"{n}.jpg"), f"{SLUG}/bilder/{SLUG}_{n}.jpg")
    for root, _, fs in os.walk(SITE):
        for f in fs:
            p = os.path.join(root, f); rel = os.path.relpath(p, SITE)
            if rel.startswith("downloads"):
                continue
            z.write(p, f"{SLUG}/website/" + rel)
files.insert(0, dict(href=f"downloads/{SLUG}_paket.zip", de="Komplettpaket", en="Complete package", size=human(pkg),
                     de_sub="Alles in einem ZIP: Modell, Bauanleitung, Teileliste, Bilder und die Website zum Offline-Ansehen.",
                     en_sub="Everything in one ZIP: model, guide, parts list, images and an offline copy of this website."))
write_html(files)

# deployable archive of the whole site
site_zip = os.path.join(OUT, f"{SLUG}_website.zip")
with zipfile.ZipFile(site_zip, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, fs in os.walk(SITE):
        for f in fs:
            p = os.path.join(root, f); z.write(p, os.path.relpath(p, SITE))
tot = sum(os.path.getsize(os.path.join(r, f)) for r, _, fs in os.walk(SITE) for f in fs)
print("website:", SITE, f"{tot / 1e6:.1f} MB,", sum(len(fs) for _, _, fs in os.walk(SITE)), "files")
print("package:", human(pkg), " site zip:", human(site_zip))

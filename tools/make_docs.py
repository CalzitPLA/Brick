#!/usr/bin/env python3
"""Write landmarks/<slug>/README.md from each recipe, its notes and its renders, and the landmark table in
the main README (between the <!-- landmarks --> markers)."""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LM = os.path.join(ROOT, "landmarks")
ORDER = ["Unteres_Schloss_Siegen", "ENC_Uni_Siegen", "Schloss_Burg_Solingen", "Sparrenburg_Bielefeld",
         "Burg_Schnellenberg_Attendorn", "Wiesenkirche_Soest", "Burg_Altena"]
VIEW_NAMES = {"hero": "Hero", "overview": "Overview", "top": "From above"}


def n(x):
    return f"{x:,}"


def landmark_readme(slug, r):
    img = f"../../docs/images/{slug}"
    own = [k for k, v in r["pipeline"].items() if v["from"] == "landmark"]
    core = [k for k, v in r["pipeline"].items() if v["from"] == "core"]
    env = r["environment"]
    L = [f"# {r['name']}, {r['place']}", "",
         f'<p align="center"><img src="{img}/hero.jpg" width="900" alt="{r["name"]} as a brick model"></p>', "",
         "| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |",
         "|---:|---|---|---|---|---|",
         f"| **{n(r['parts'])}** | {r['scale']} | {r['size']} | {r['stud_m']} m | {r['region']} | {r['built']} |", "",
         f"**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - "
         f"{r['verified']['result']} (verified {r['verified']['date']}, {env['name']} environment: Python "
         f"{env['python']}, NumPy {env['numpy']}, SciPy {env['scipy']}; pins in [`{env['requirements']}`](../../{env['requirements']})).", "",
         "## Rebuild", "",
         "```sh",
         f"python -m brick show {slug}",
         f"python -m brick build {slug} ~/brick/{slug}        # tiles, mesh, LiDAR crop, model, renders, guide, web page",
         "```", ""]
    if r.get("note"):
        L += [f"> {r['note']}", ""]
    L += ["## Renders", "", "<table>"]
    views = [v for v in r["renders"] if v != "hero"]
    for i in range(0, len(views), 2):
        cells = "".join(f'<td><img src="{img}/{v}.jpg" width="440" alt="{r["name"]}: {v}"><br>'
                        f'<sub>{VIEW_NAMES.get(v, v.capitalize())}</sub></td>' for v in views[i:i + 2])
        L.append(f"<tr>{cells}</tr>")
    L += ["</table>", "",
          "## Data", "",
          "| Source | Files |", "|---|---|",
          f"| DGM1 terrain (1 m) | {', '.join(f'`{x}`' for x in r['data']['dgm1'])} |",
          f"| LoD2 buildings (CityGML) | {', '.join(f'`{x}`' for x in r['data']['lod2'])} |",
          f"| 3D-Messdaten LiDAR | {', '.join(f'`{x}`' for x in r['data']['lidar'])} |",
          "| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |",
          f"| OpenStreetMap snapshot | {', '.join(f'`osm/{x}.gz`' for x in r['data']['osm'])} (© OpenStreetMap contributors, ODbL) |",
          "", "Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.", "",
          "## Pipeline", "",
          f"{len(r['pipeline'])} files. Shared with [`brick/core`](../../brick/core): {', '.join(f'`{x}`' for x in core)}.",
          f"Its own, in [`pipeline/`](pipeline): {', '.join(f'`{x}`' for x in own)}.", "",
          "| Stage | Command |", "|---|---|"]
    for s in r["stages"]:
        L.append(f"| {s['name']} | " + (f"`{s['cmd']}`" if s["cmd"] else "by hand (see note)") + " |")
    notes = os.path.join(LM, slug, "NOTES.md")
    if os.path.exists(notes):
        text = open(notes, encoding="utf-8").read().strip()
        text = re.sub(r"(?m)^## ", "### ", text)
        L += ["", "## How it is modelled", "", text]
    return "\n".join(L) + "\n"


def main():
    recipes = {s: json.load(open(os.path.join(LM, s, "recipe.json"))) for s in ORDER}
    for s, r in recipes.items():
        open(os.path.join(LM, s, "README.md"), "w", encoding="utf-8").write(landmark_readme(s, r))
    rows = ["<table>"]
    items = list(recipes.items())
    for i in range(0, len(items), 2):
        cells = []
        for s, r in items[i:i + 2]:
            cells.append(f'<td width="50%"><a href="landmarks/{s}"><img src="docs/images/{s}/hero.jpg" '
                         f'alt="{r["name"]}, {r["place"]}"></a><br><b>{r["name"]}</b>, {r["place"]}<br>'
                         f'<sub>{n(r["parts"])} parts · {r["scale"]} · {r["size"]}</sub></td>')
        rows.append("<tr>" + "".join(cells) + "</tr>")
    rows.append("</table>")
    block = "<!-- landmarks -->\n" + "\n".join(rows) + "\n<!-- /landmarks -->"
    readme = os.path.join(ROOT, "README.md")
    if os.path.exists(readme):
        t = open(readme, encoding="utf-8").read()
        t = re.sub(r"<!-- landmarks -->.*?<!-- /landmarks -->", lambda _: block, t, flags=re.S)
        open(readme, "w", encoding="utf-8").write(t)
    print(f"{len(recipes)} landmark READMEs")


if __name__ == "__main__":
    main()

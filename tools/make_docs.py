#!/usr/bin/env python3
"""Write landmarks/<slug>/README.md from each recipe, its notes and its renders, and the landmark table in
the main README (between the <!-- landmarks --> markers)."""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LM = os.path.join(ROOT, "landmarks")
FIRST = ["Unteres_Schloss_Siegen", "Bonn_Markt_Beethoven", "Drachenfels_Koenigswinter"]


def order():
    """All recipes: three highlights first, then by name."""
    names = sorted(d for d in os.listdir(LM) if os.path.exists(os.path.join(LM, d, "recipe.json")))
    return [n for n in FIRST if n in names] + [n for n in names if n not in FIRST]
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
         (f"**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - "
          f"{r['verified']['result']} (verified {r['verified']['date']}, stages {', '.join(r.get('verify') or ['stylize', 'bricks'])}; "
          f"{env['name']} environment: Python {env['python']}, NumPy {env['numpy']}, SciPy {env['scipy']}; pins in "
          f"[`{env['requirements']}`](../../{env['requirements']})).") if r.get("verified") else
         "**Not verified yet.**", "",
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


def fill(path, marker, text):
    if not os.path.exists(path):
        return
    t = open(path, encoding="utf-8").read()
    t = re.sub(rf"<!-- {marker} -->.*?<!-- /{marker} -->", lambda _: f"<!-- {marker} -->\n{text}\n<!-- /{marker} -->", t, flags=re.S)
    open(path, "w", encoding="utf-8").write(t)


def fill_blocks(recipes):
    """Numbers and tables that follow from the recipes: badges, the verification table, the environments."""
    rs = list(recipes.values())
    parts = sum(r["parts"] or 0 for r in rs)
    ok = [r for r in rs if r.get("verified")]
    badges = (f'<img alt="{len(rs)} landmarks" src="https://img.shields.io/badge/landmarks-{len(rs)}-2b6cb0">\n'
              f'<img alt="{n(parts)} parts" src="https://img.shields.io/badge/parts-{n(parts).replace(",", "%2C")}-2b6cb0">\n'
              f'<img alt="rebuild: byte-identical" src="https://img.shields.io/badge/rebuild-{len(ok)}%2F{len(rs)}%20byte--identical-2f855a">')
    fill(os.path.join(ROOT, "README.md"), "badges", badges)
    rows = ["| Landmark | Parts | Stages re-run | Model arrays | LDraw file | Parts list | Environment |",
            "|---|---:|---|---|---|---|---|"]
    for s, r in sorted(recipes.items(), key=lambda kv: kv[1]["name"]):
        v = r.get("verified")
        mark = "identical" if v else "not yet verified"
        rows.append(f"| [{r['name']}, {r['place']}](landmarks/{s}) | {n(r['parts'] or 0)} | "
                    f"{', '.join(r.get('verify') or ['stylize', 'bricks'])} | {mark} | {mark} | {mark} | {r['environment']['name']} |")
    table = "\n".join(rows)
    fill(os.path.join(ROOT, "README.md"), "verified", table)
    fill(os.path.join(ROOT, "docs", "REPRODUCIBILITY.md"), "verified", table.replace("](landmarks/", "](../landmarks/"))
    envs = {}
    for s, r in recipes.items():
        envs.setdefault(r["environment"]["name"], (r["environment"], []))[1].append(r["name"])
    erows = ["| Environment | Python | NumPy | SciPy | Landmarks |", "|---|---|---|---|---|"]
    for name, (e, names) in sorted(envs.items()):
        erows.append(f"| {name} | {e['python']} | {e['numpy']} | {e['scipy']} | {', '.join(sorted(names))} |")
    fill(os.path.join(ROOT, "docs", "REPRODUCIBILITY.md"), "environments", "\n".join(erows))


def main():
    recipes = {s: json.load(open(os.path.join(LM, s, "recipe.json"))) for s in order()}
    for s, r in recipes.items():
        open(os.path.join(LM, s, "README.md"), "w", encoding="utf-8").write(landmark_readme(s, r))
    rows = ["<table>"]
    items = list(recipes.items())
    for i in range(0, len(items), 3):
        cells = []
        for s, r in items[i:i + 3]:
            cells.append(f'<td width="33%"><a href="landmarks/{s}"><img src="docs/images/{s}/hero.jpg" '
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
    fill_blocks(recipes)
    print(f"{len(recipes)} landmark READMEs")


if __name__ == "__main__":
    main()

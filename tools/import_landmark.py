#!/usr/bin/env python3
"""Import a finished landmark project into a Brick recipe.

    python3 tools/import_landmark.py SLUG [SLUG ...]     (or --all)

A project folder has the layout pipeline/ data/ work/ output/. The importer
- keeps every pipeline file that differs from brick/core/ in landmarks/SLUG/pipeline/,
- records the SHA-256 of every original pipeline file (brick assembles exactly these),
- stores the OpenStreetMap snapshot the model was built from (gzip),
- records reference hashes of the results (model arrays, LDraw file, parts list),
- writes recipe.json with the data tiles, the stages and the facts of the model.
The project folder is only read.
"""
import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORE = os.path.join(ROOT, "brick", "core")
HOME = os.path.expanduser("~")
SERIES = os.path.join(HOME, "Documents/Ing.B.NjH/Projekte/Acquise/NRW_in_Steinen/projects.json")

PY_TAIL = [
    ("voxelize", "$PY pipeline/voxelize.py pipeline/config.json work/vox.npz"),
    ("lod2", "$PY pipeline/lod2_raster.py pipeline/config.json work/lod2.npz"),
    ("stylize", "$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz"),
    ("bricks", "$PY pipeline/bricks.py work/model.npz output"),
]


def tail(views, samples, slug_dir, rename=True):
    st = PY_TAIL + [
        ("render", f"$BLENDER -b --python pipeline/render_blender.py -- output {views} {samples} 2400 1350"),
        ("guide", "$PY pipeline/layer_guide.py output output/renders/render_hero.png"),
        ("site", "$PY pipeline/make_site.py output" +
         (f" && rm -rf output/{slug_dir} && mv output/website output/{slug_dir}" if rename else "")),
    ]
    return st


# What the project READMEs (or, for the first two, the session logs) say about how each model was run.
LANDMARKS = {
    "Burg_Altena": dict(
        src="Documents/Me/Burg_Altena", built="2026-11-25",
        lidar=["3dm_32_407_5683_1_nw.laz", "3dm_32_407_5684_1_nw.laz"],
        head=[("lidar_crop", None), ("mesh", None)],
        views="hero,overview,keep,gate,east,north,top", samples=256,
        note="The first model. The LiDAR crop and the mesh download were run by hand in the session; "
             "work/lidar_crop.npy and work/cloud.npz are the inputs from there on."),
    "Wiesenkirche_Soest": dict(
        src="Documents/Me/Wiesenkirche_Soest", built="2026-11-25", site_dir="Wiesenkiche_Soest",
        lidar=["3dm_32_438_5714_1_nw.laz"],
        head=[("lidar_crop", None),
              ("mesh", "$PY pipeline/fetch_mesh.py data/mesh 438200 5714070 438360 5714220 && "
                       "$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 438200 5714070 438360 5714220 100")],
        views="hero,overview,portal,choir,north,south,towers,top", samples=256,
        note="The LiDAR crop was run by hand in the session; work/lidar_crop.npy is the input from there on."),
    "Burg_Schnellenberg_Attendorn": dict(
        src="Documents/Ing.B.NjH/Projekte/Acquise/Burg_Schnellenberg_Attendorn", built="2026-11-26",
        lidar=["3dm_32_424_5664_1_nw.laz"], extra={"work/crop_lidar.py": "pipeline/crop_lidar_schnellenberg.py"},
        head=[("lidar_crop", "$PY pipeline/crop_lidar_schnellenberg.py data/lidar/3dm_32_424_5664_1_nw.laz "
                             "work/lidar_crop.npy 424600 5664000 425000 5664330"),
              ("mesh", "$PY pipeline/fetch_mesh.py data/mesh 424640 5664000 424960 5664310 && "
                       "$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 424640 5664000 424960 5664310 40")],
        views="hero,oberburg,vorburg,overview,top,ridge,forest", samples=160),
    "Sparrenburg_Bielefeld": dict(
        src="Documents/Ing.B.NjH/Projekte/Acquise/Sparrenburg_Bielefeld", built="2026-11-26",
        lidar=["3dm_32_467_5762_1_nw.laz"],
        head=[("lidar_crop", "$PY pipeline/lidar_crop.py pipeline/config.json work/lidar_crop.npy 12 "
                             "data/lidar/3dm_32_467_5762_1_nw.laz"),
              ("mesh", "$PY pipeline/fetch_mesh.py data/mesh 467377 5762666 467662 5762947 && "
                       "$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 467377 5762666 467662 5762947 49")],
        views="hero,tower,overview,top,rondell,courtyard,west", samples=192,
        note="The original layer guide used a cropped hero render (work/hero_cover.jpg) as its cover."),
    "Schloss_Burg_Solingen": dict(
        src="Documents/Ing.B.NjH/Projekte/Acquise/Schloss_Burg_Solingen", built="2026-11-27", rename=False,
        lidar=["3dm_32_370_5666_1_nw.laz"],
        head=[("mesh", "$PY pipeline/fetch_mesh.py data/mesh 370560 5666610 370850 5666890 && "
                       "$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 370560 5666610 370850 5666890 40"),
              ("lidar_crop", "$PY pipeline/lidar_crop.py work/lidar_crop.npy 370540 5666600 370860 5666900 "
                             "data/lidar/3dm_32_370_5666_1_nw.laz")],
        views="hero,overview,top,palas,keep,gate,village", samples=192,
        note="The original layer guide used a cropped hero render (work/hero_cover.jpg) as its cover."),
    "ENC_Uni_Siegen": dict(
        src="Documents/Me/Uni_Siegen/ENC_Uni_Siegen", built="2026-11-27", env="cluster",
        lidar=["3dm_32_429_5636_1_nw.laz", "3dm_32_430_5636_1_nw.laz"],
        head=[("lidar_crop", "$PY pipeline/crop_lidar.py data/lidar/3dm_32_429_5636_1_nw.laz,"
                             "data/lidar/3dm_32_430_5636_1_nw.laz work/lidar_crop.npy 429900 5636170 430270 5636370"),
              ("mesh", "$PY pipeline/fetch_mesh.py data/mesh 429910 5636180 430260 5636360 && "
                       "$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 429910 5636180 430260 5636360 40")],
        views="hero,ostpavillon,westpavillon,suedhang,nord,overview,top", samples=160),
    "Unteres_Schloss_Siegen": dict(
        src="Documents/Me/Uni_Siegen/Unteres_Schloss_Siegen", built="2026-11-27", env="cluster",
        lidar=["3dm_32_431_5636_1_nw.laz"],
        head=[("lidar_crop", "$PY pipeline/crop_lidar.py data/lidar/3dm_32_431_5636_1_nw.laz "
                             "work/lidar_crop.npy 431000 5636100 431340 5636420"),
              ("mesh", "$PY pipeline/fetch_mesh.py data/mesh 431000 5636100 431340 5636420 && "
                       "$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 431000 5636100 431340 5636420 40")],
        views="hero,overview,top,schlossplatz,turm,corps,west,nord", samples=160),
}

ENVS = {
    "laptop": {"name": "laptop", "requirements": "env/laptop.txt", "python": "3.13.5", "blender": "4.3.2",
               "numpy": "2.5.5", "scipy": "1.18.1"},
    "cluster": {"name": "cluster", "requirements": "env/cluster.txt", "python": "3.11.2", "blender": "4.3.2",
                "numpy": "1.26.4", "scipy": "1.10.1"},
}

# Files in a pipeline folder that do not take part in building the model.
NOT_MODEL = {"make_praesentation.py", "praesentation_template.html"}

# Lines of the project READMEs that are about distribution, not the model.
SKIP = re.compile(r"e-?mail|verteilung|kontakt|recipient|stadtmarketing|newspaper|zeitung|pitch|README_UPLOAD|"
                  r"nothing was sent|\bUB\b|upload|hexascan|press", re.I)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def array_hashes(npz):
    z = np.load(npz)
    return {k: hashlib.sha256(np.ascontiguousarray(z[k]).tobytes()).hexdigest() + f":{z[k].dtype}:{list(z[k].shape)}"
            for k in sorted(z.files) if k != "cfg"}   # cfg is a copy of config.json, not part of the model


def readme_sections(path):
    """The model-describing sections of a project README, without distribution details."""
    if not os.path.exists(path):
        return ""
    text = open(path, encoding="utf-8").read()
    parts = re.split(r"(?m)^(## .*)$", text)
    out = []
    for i in range(1, len(parts), 2):
        head, body = parts[i], parts[i + 1]
        if re.search(r"run order|output|upload|email|kontakt", head, re.I):
            continue
        lines = [ln for ln in body.splitlines() if not SKIP.search(ln)]
        out.append(head + "\n" + "\n".join(lines).strip() + "\n")
    return "\n".join(out)


def import_one(slug, meta_by_slug):
    spec = LANDMARKS[slug]
    src = os.path.join(HOME, spec["src"])
    dst = os.path.join(ROOT, "landmarks", slug)
    if os.path.exists(dst):
        shutil.rmtree(dst)
    os.makedirs(os.path.join(dst, "pipeline"))
    os.makedirs(os.path.join(dst, "osm"))

    # pipeline: everything that differs from the core is kept with the landmark
    manifest = {}
    pdir = os.path.join(src, "pipeline")
    files = sorted(f for f in os.listdir(pdir) if os.path.isfile(os.path.join(pdir, f))
                   and not f.endswith(".pyc") and f not in NOT_MODEL)
    extra = spec.get("extra", {})
    for f in files + list(extra):
        p = os.path.join(src, f) if f in extra else os.path.join(pdir, f)
        name = os.path.basename(extra[f]) if f in extra else f
        h = sha(p)
        core = os.path.join(CORE, name)
        where = "core" if os.path.exists(core) and sha(core) == h else "landmark"
        if where == "landmark":
            shutil.copy2(p, os.path.join(dst, "pipeline", name))
        manifest[name] = {"sha256": h, "from": where}

    # OSM snapshot
    osm = {}
    for f in sorted(os.listdir(os.path.join(src, "data", "osm"))):
        if f.endswith(".json"):
            raw = open(os.path.join(src, "data", "osm", f), "rb").read()
            with gzip.GzipFile(os.path.join(dst, "osm", f + ".gz"), "wb", mtime=0) as g:
                g.write(raw)
            osm[f] = hashlib.sha256(raw).hexdigest()

    cfg = json.load(open(os.path.join(pdir, "config.json")))
    out = os.path.join(src, "output")
    ldr = [f for f in os.listdir(out) if f.endswith(".ldr")][0]
    meta = json.load(open(os.path.join(out, "parts_meta.json")))
    reference = {
        "model.npz": array_hashes(os.path.join(src, "work", "model.npz")),
        "output/" + ldr: sha(os.path.join(out, ldr)),
        "output/parts_list.csv": sha(os.path.join(out, "parts_list.csv")),
    }
    site = meta_by_slug.get(slug, {})
    stages = [{"name": n, "cmd": c} for n, c in spec["head"]] + [
        {"name": n, "cmd": c} for n, c in tail(spec["views"], spec["samples"], spec.get("site_dir", slug),
                                                spec.get("rename", True))]
    recipe = {
        "slug": slug,
        "name": site.get("name", cfg.get("name", slug)),
        "place": site.get("place", ""),
        "region": site.get("region", ""),
        "kind": site.get("kind", ""),
        "lat": site.get("lat"), "lon": site.get("lon"),
        "built": spec["built"],
        "parts": site.get("parts"),
        "scale": site.get("scale"),
        "size": site.get("size"),
        "stud_m": cfg.get("stud_m"),
        "grid": {k: cfg[k] for k in ("frame", "xa", "ya", "nx", "ny", "z0", "nz") if k in cfg},
        "data": {
            "dgm1": [os.path.basename(p) for p in cfg.get("dgm", [])],
            "lod2": [os.path.basename(p) for p in cfg.get("lod2", [])],
            "lidar": spec["lidar"],
            "osm": osm,
        },
        "stages": stages,
        "pipeline": manifest,
        "reference": reference,
        "ldr": ldr,
        "renders": sorted(f[7:-4] for f in os.listdir(os.path.join(out, "renders")) if f.startswith("render_")),
        "note": spec.get("note", ""),
        "environment": ENVS[spec.get("env", "laptop")],
        "verified": {"date": "2026-11-28", "stages": ["stylize", "bricks"],
                     "result": "byte-identical: every model array, the LDraw file and the parts list"},
        "web": f"https://hexascan.de/{spec.get('site_dir', slug)}/",
    }
    json.dump(recipe, open(os.path.join(dst, "recipe.json"), "w"), indent=1, ensure_ascii=False)
    open(os.path.join(dst, "NOTES.md"), "w").write(readme_sections(os.path.join(src, "README.md")))
    own = sum(1 for v in manifest.values() if v["from"] == "landmark")
    print(f"{slug}: {len(manifest)} pipeline files ({own} own), {len(osm)} OSM files, "
          f"{meta.get('parts', recipe['parts'])} parts")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slugs", nargs="*")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    slugs = list(LANDMARKS) if a.all else a.slugs
    if not slugs:
        sys.exit("name a landmark or --all: " + ", ".join(LANDMARKS))
    meta = {p["slug"]: p for p in json.load(open(SERIES))} if os.path.exists(SERIES) else {}
    for s in slugs:
        import_one(s, meta)


if __name__ == "__main__":
    main()

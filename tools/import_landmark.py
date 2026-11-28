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
import glob
import gzip
import hashlib
import json
import os
import re
import shutil
import sys
import time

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

ACQ = os.path.join(HOME, "Documents/Ing.B.NjH/Projekte/Acquise")
TOOLS = {"fix_connectivity.py": "connect", "add_buildup_play.py": "play"}
# finished after the first seven (and the two made buildable later): imported from their README run order
NEW = ["Schloss_Burg_Solingen", "ENC_Uni_Siegen", "Oberes_Schloss_Siegen", "Nikolaikirche_Siegen", "Schanze_Winterberg",
       "Drachenfels_Koenigswinter", "Bruchhauser_Steine_Olsberg", "Bonn_Markt_Beethoven", "Externsteine",
       "Hermannsdenkmal_Detmold", "Muengstener_Bruecke", "Aachen_Rathaus", "Koeln_Hohenzollernbruecke", "Schloss_Bruehl"]


# ENC: after the stud-path repair, work/birch_trunks.py recoloured the new trunks under the birches white (README,
# "Buildability"); it takes the repair's backup folder, whose name carries the time of the run
AFTER = {"ENC_Uni_Siegen": [("connect", "recolour",
                             "$PY pipeline/birch_trunks.py $(ls -d work/connectivity_backup_* | tail -1) --apply",
                             "work/birch_trunks.py")]}


def classify(cmd):
    for key, name in (("fix_connectivity", "connect"), ("add_buildup_play", "play"), ("render_blender", "render"),
                      ("layer_guide", "guide"), ("make_site", "site"), ("bricks.py", "bricks"), ("compose", "compose"),
                      ("stylize", "stylize"), ("voxelize", "voxelize"), ("lod2_raster", "lod2"),
                      ("mesh_to_points", "mesh"), ("fetch_mesh", "mesh"), ("crop", "lidar_crop")):
        if key in cmd:
            return name
    return "step"


def auto_spec(slug):
    """A landmark built after the first seven: read src, run order, tiles and environment from its project."""
    src = next(p for p in (os.path.join(ACQ, slug), os.path.join(HOME, "Documents/Me/Uni_Siegen", slug))
               if os.path.isdir(os.path.join(p, "pipeline")))
    text = open(os.path.join(src, "README.md"), encoding="utf-8").read()
    block = re.search(r"(?ms)^## Run order[^\n]*\n(.*?)(?=^## |\Z)", text).group(1)
    stages, lidar, extra, cluster, seen = [], [], {}, False, {}
    lines = []
    for raw in block.splitlines():
        line = raw.strip()
        m = re.match(r"(?:C ')?bash (pipeline/\S+\.sh)", line)
        if m and "get_data" not in m.group(1) and os.path.exists(os.path.join(src, m.group(1))):
            # a run script: its own lines become stages, with its VAR="..." values filled in
            body = open(os.path.join(src, m.group(1)), encoding="utf-8").read()
            cluster = cluster or "cluster" in body
            env = dict(re.findall(r'^([A-Z]\w*)="([^"]*)"\s*$', body, re.M))
            for bl in body.splitlines():
                bl = bl.strip()
                if not bl.startswith("$PY"):
                    continue
                bl = re.sub(r"\s*\|\s*(tail|grep|head)\b.*$", "", bl)
                bl = re.sub(r"\s*>\s*\S+\s*2>&1.*$", "", bl)
                for k, v in env.items():
                    bl = bl.replace("$" + k, v)
                lines.append(bl)
            continue
        lines.append(line)
    for line in lines:
        if not line or line.startswith(("```", "PY=", "#", "bash pipeline/get_data")) or "`" in line:
            continue
        cmd = line
        if line.startswith("C '") or "cluster.sh run" in line:
            cluster = True
            m = re.search(r"'(.*)'", line)
            if not m:
                continue
            cmd = m.group(1)
        cmd = re.sub(r"\s+#.*$", "", cmd).strip()
        cmd = re.sub(r"\s*2>&1\s*$", "", cmd)
        if not cmd or "curl " in cmd or cmd.startswith("B="):
            continue
        for tool in TOOLS:
            if tool in cmd:
                extra[os.path.join(ACQ, "_tools", tool)] = "pipeline/" + tool
                cmd = f"$PY pipeline/{tool}" + (" --apply ." if tool == "add_buildup_play.py" else " .")
        cmd = re.sub(r"^\(local\)\s*\.venv python( -I)? ", "$PY ", cmd)
        cmd = re.sub(r"\$PY -I ", "$PY ", cmd)
        cmd = re.sub(r"(^|&& |; )python3? (-I )?", r"\1$PY ", cmd)
        cmd = re.sub(r"(^|&& |; )blender ", r"\1$BLENDER ", cmd)
        if not re.search(r"pipeline/|\$BLENDER", cmd):
            continue
        lidar += [x for x in re.findall(r"(3dm_32_\d+_\d+_1_nw\.laz)", cmd) if x not in lidar]
        name = classify(cmd); seen[name] = seen.get(name, 0) + 1
        stages.append((name if seen[name] == 1 else f"{name}{seen[name]}", cmd))
    for after, name, cmd, script in AFTER.get(slug, []):          # steps that were run but are not in the run order
        i = next(k for k, (n, _) in enumerate(stages) if n == after) + 1
        stages.insert(i, (name, cmd)); extra[os.path.join(src, script)] = "pipeline/" + os.path.basename(script)
    out = os.path.join(src, "output")
    ldr = [f for f in os.listdir(out) if f.endswith(".ldr")]
    built = time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(os.path.join(out, ldr[0]))))
    verify = [n for n, _ in stages if re.match(r"(stylize|compose|bricks|connect|recolour)\d*$", n)]
    return dict(src=os.path.relpath(src, HOME), built=built, lidar=lidar, stages=stages, extra=extra,
                env="cluster" if cluster else "laptop", verify=verify, auto=True)


# Files in a pipeline folder that do not take part in building the model.
NOT_MODEL = {"make_praesentation.py", "praesentation_template.html"}

# Lines of the project READMEs that are about distribution, not the model.
SKIP = re.compile(r"e-?mail|\bmail\b|@|verteilung|kontakt|recipient|stadtmarketing|newspaper|zeitung|pitch|README_UPLOAD|"
                  r"nothing was sent|\bUB\b|upload|hexascan|press|business|tourist-info|quota|/data/", re.I)
# clauses that tie a modelling fact to the project's business side: the fact stays, the clause goes
SUBS = [(re.compile(r"\s*–[^–\n]*business plan[^\n]*"), ""), (re.compile(r" *Site and mail [^\n]*"), "")]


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
        for rx, rep in SUBS:
            body = rx.sub(rep, body)
        lines = [ln for ln in body.splitlines() if not SKIP.search(ln)]
        out.append(head + "\n" + "\n".join(lines).strip() + "\n")
    return "\n".join(out)


def import_one(slug, meta_by_slug):
    spec = LANDMARKS.get(slug) or auto_spec(slug)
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
    cfgs = [json.load(open(c)) for c in sorted(glob.glob(os.path.join(pdir, "config*.json")))]
    out = os.path.join(src, "output")
    ldr = [f for f in os.listdir(out) if f.endswith(".ldr")][0]
    meta = json.load(open(os.path.join(out, "parts_meta.json")))
    reference = {
        "model.npz": array_hashes(os.path.join(src, "work", "model.npz")),
        "output/" + ldr: sha(os.path.join(out, ldr)),
        "output/parts_list.csv": sha(os.path.join(out, "parts_list.csv")),
    }
    site = meta_by_slug.get(slug, {})
    if spec.get("auto"):
        stages = [{"name": n, "cmd": c} for n, c in spec["stages"]]
    else:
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
            "dgm1": sorted({os.path.basename(p) for c in cfgs for p in c.get("dgm", [])}),
            "lod2": sorted({os.path.basename(p) for c in cfgs for p in c.get("lod2", [])}),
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
        "verify": spec.get("verify", ["stylize", "bricks"]),
        "verified": None if spec.get("auto") else {"date": "2026-11-28", "stages": ["stylize", "bricks"],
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
    slugs = (list(LANDMARKS) + NEW) if a.all else a.slugs
    if not slugs:
        sys.exit("name a landmark or --all: " + ", ".join(LANDMARKS))
    meta = {p["slug"]: p for p in json.load(open(SERIES))} if os.path.exists(SERIES) else {}
    for s in slugs:
        import_one(s, meta)


if __name__ == "__main__":
    main()

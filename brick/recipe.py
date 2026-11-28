"""Recipes: what a landmark is built from, and how to put its pipeline back together.

A recipe (landmarks/<slug>/recipe.json) lists every pipeline file with its SHA-256 and where it lives
(brick/core/ or the landmark's own pipeline/ folder), the OpenStreetMap snapshot, the Geobasis tiles,
the stages, and the reference hashes of the finished model. Assembling a recipe writes exactly the files
the model was built with - a hash that does not match stops it.
"""
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

PKG = Path(__file__).resolve().parent
ROOT = PKG.parent
CORE = PKG / "core"
VENDOR = PKG / "vendor" / "web"
LANDMARKS = ROOT / "landmarks"
CACHE = Path(os.environ.get("BRICK_CACHE", Path.home() / ".cache" / "brick"))


class RecipeError(RuntimeError):
    pass


def sha256(path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def names():
    return sorted(p.name for p in LANDMARKS.iterdir() if (p / "recipe.json").exists())


def load(slug: str) -> dict:
    p = LANDMARKS / slug / "recipe.json"
    if not p.exists():
        raise RecipeError(f"no recipe '{slug}' (known: {', '.join(names())})")
    return json.loads(p.read_text(encoding="utf-8"))


def ldraw_dir(explicit=None):
    """The folder holding the LDraw library as ldraw/parts (the layout of the unpacked complete.zip):
    --ldraw, $BRICK_LDRAW, or the one `brick fetch-ldraw` puts in the cache."""
    for c in (explicit, os.environ.get("BRICK_LDRAW"), CACHE / "ldraw"):
        if c and (Path(c) / "ldraw" / "parts").is_dir():
            return Path(c).resolve()
    return None


def assemble(slug: str, dest, ldraw=None) -> Path:
    """Write the landmark's project folder: pipeline/, data/osm, data/webvendor, data/ldraw, work/, output/."""
    r = load(slug)
    dest = Path(dest)
    pdir = dest / "pipeline"
    pdir.mkdir(parents=True, exist_ok=True)
    for name, e in r["pipeline"].items():
        src = (LANDMARKS / slug / "pipeline" / name) if e["from"] == "landmark" else (CORE / name)
        if not src.exists() or sha256(src) != e["sha256"]:
            raise RecipeError(f"{slug}: {name} does not match the recipe ({src})")
        shutil.copy2(src, pdir / name)
    osm = dest / "data" / "osm"
    osm.mkdir(parents=True, exist_ok=True)
    for name, h in r["data"]["osm"].items():
        raw = gzip.decompress((LANDMARKS / slug / "osm" / (name + ".gz")).read_bytes())
        if hashlib.sha256(raw).hexdigest() != h:
            raise RecipeError(f"{slug}: OSM snapshot {name} does not match the recipe")
        (osm / name).write_bytes(raw)
    for sub in ("dgm1", "lod2", "lidar", "mesh"):
        (dest / "data" / sub).mkdir(parents=True, exist_ok=True)
    web = dest / "data" / "webvendor"
    if not web.exists():
        shutil.copytree(VENDOR, web)
    lib = ldraw_dir(ldraw)
    link = dest / "data" / "ldraw"
    if lib and not link.exists():
        link.symlink_to(lib, target_is_directory=True)
    for sub in ("work", "output"):
        (dest / sub).mkdir(exist_ok=True)
    return dest


def run(slug: str, dest, stages=None, start=None, py=None, blender=None, quiet=False) -> None:
    """Run the recipe's stages in an assembled folder (all of them, a list, or from one stage on)."""
    r = load(slug)
    dest = Path(dest)
    env = dict(os.environ, PY=f"{py or sys.executable} -I", BLENDER=blender or os.environ.get("BRICK_BLENDER", "blender"))
    todo = [s for s in r["stages"]]
    if start:
        idx = [s["name"] for s in todo].index(start)
        todo = todo[idx:]
    if stages:
        todo = [s for s in todo if s["name"] in stages]
    for s in todo:
        if not s["cmd"]:
            raise RecipeError(f"{slug}: stage '{s['name']}' was run by hand for this landmark - "
                              f"put its result in work/ (see the recipe note) and start after it")
        log = dest / "work" / f"brick_{s['name']}.log"
        t0 = time.time()
        if not quiet:
            print(f"  {s['name']:<10} {s['cmd']}", flush=True)
        with open(log, "w") as fh:
            rc = subprocess.call(["bash", "-c", s["cmd"]], cwd=dest, env=env, stdout=fh, stderr=subprocess.STDOUT)
        if rc != 0:
            raise RecipeError(f"{slug}: stage '{s['name']}' failed (exit {rc}), see {log}")
        if not quiet:
            print(f"  {'':<10} done in {time.time() - t0:.0f} s", flush=True)


def array_hashes(npz) -> dict:
    z = np.load(npz)
    return {k: hashlib.sha256(np.ascontiguousarray(z[k]).tobytes()).hexdigest() + f":{z[k].dtype}:{list(z[k].shape)}"
            for k in sorted(z.files) if k != "cfg"}   # cfg is a copy of config.json, not part of the model


def compare(slug: str, dest) -> list:
    """Compare an assembled folder's results with the recipe's reference. Returns (item, ok, detail) rows."""
    r = load(slug)
    dest = Path(dest)
    rows = []
    for item, ref in r["reference"].items():
        if item == "model.npz":
            p = dest / "work" / "model.npz"
            if not p.exists():
                rows.append((item, False, "missing"))
                continue
            got = array_hashes(p)
            bad = [k for k in ref if got.get(k) != ref[k]]
            rows.append((item, not bad, f"{len(ref) - len(bad)}/{len(ref)} arrays identical" +
                         (f", differ: {', '.join(bad)}" if bad else "")))
        else:
            p = dest / item
            if not p.exists():
                rows.append((item, False, "missing"))
            else:
                ok = sha256(p) == ref
                rows.append((item, ok, "byte-identical" if ok else "differs"))
    return rows


# the stages a verification reruns, and the inputs it needs from a finished project
VERIFY_STAGES = ("stylize", "bricks")
VERIFY_INPUTS = ("work/vox.npz", "work/lod2.npz", "work/lidar_crop.npy", "work/cloud.npz",
                 "work/lod2_parts.json", "data/dgm1", "data/lod2")


def verify(slug: str, inputs, dest, py=None, ldraw=None) -> list:
    """Rebuild a landmark from its recorded intermediates and compare with the reference.

    `inputs` is a folder holding work/vox.npz, work/lod2.npz, work/lidar_crop.npy (and data/dgm1, data/lod2),
    e.g. the original project or a folder that `brick build` filled. They are copied, never linked, so nothing
    in `inputs` can be written to."""
    inputs = Path(inputs)
    if ldraw is None and (inputs / "data" / "ldraw" / "ldraw" / "parts").is_dir():
        ldraw = (inputs / "data" / "ldraw").resolve()
    assemble(slug, dest, ldraw=ldraw)
    dest = Path(dest)
    for rel in VERIFY_INPUTS:
        src = inputs / rel
        if src.is_dir():
            for f in src.iterdir():
                if f.is_file():
                    shutil.copy2(f, dest / rel / f.name)
        elif src.is_file():
            shutil.copy2(src, dest / rel)
    if not (dest / "data" / "ldraw" / "ldraw" / "parts").is_dir():
        raise RecipeError("the LDraw library is missing: run `python -m brick fetch-ldraw` or pass --ldraw")
    run(slug, dest, stages=VERIFY_STAGES, py=py, quiet=True)
    return compare(slug, dest)

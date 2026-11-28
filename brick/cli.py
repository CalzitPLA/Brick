"""brick - landmark brick models from the Digitaler Zwilling NRW.

    python -m brick list                              the landmarks this repository can build
    python -m brick show SLUG                         facts, data and stages of one landmark
    python -m brick fetch-ldraw                       download the LDraw parts library once
    python -m brick build SLUG DIR [--from STAGE]     assemble, download the tiles and run every stage
    python -m brick assemble SLUG DIR                 only write the project folder
    python -m brick run SLUG DIR [--stages a,b]       run stages in an assembled folder
    python -m brick verify SLUG --inputs DIR          rebuild from recorded intermediates, compare with the reference
    python -m brick new NAME DIR                      start a new landmark from the core pipeline
"""
import argparse
import json
import shutil
import sys
import tempfile
from pathlib import Path

from . import fetch, recipe


def cmd_list(a):
    print(f"{'landmark':<30} {'place':<14} {'parts':>8}  {'scale':<6} size")
    for s in recipe.names():
        r = recipe.load(s)
        print(f"{s:<30} {r['place']:<14} {r['parts'] or 0:>8,}  {r['scale'] or '':<6} {r['size'] or ''}")


def cmd_show(a):
    r = recipe.load(a.slug)
    own = [n for n, e in r["pipeline"].items() if e["from"] == "landmark"]
    print(f"{r['name']}, {r['place']} ({r['region']}) - built {r['built']}")
    print(f"  {r['parts']:,} parts, scale {r['scale']}, {r['size']}, 1 stud = {r['stud_m']} m")
    print(f"  grid: {json.dumps(r['grid'])}")
    print(f"  tiles: DGM1 {', '.join(r['data']['dgm1'])}; LoD2 {', '.join(r['data']['lod2'])}; "
          f"LiDAR {', '.join(r['data']['lidar'])}; OSM snapshot {', '.join(r['data']['osm'])}")
    print(f"  pipeline: {len(r['pipeline'])} files, {len(own)} of them its own: {', '.join(own)}")
    print("  stages:")
    for s in r["stages"]:
        print(f"    {s['name']:<11} {s['cmd'] or '(run by hand, see note)'}")
    if r.get("note"):
        print(f"  note: {r['note']}")


def cmd_assemble(a):
    d = recipe.assemble(a.slug, a.dir, ldraw=a.ldraw)
    print(f"assembled {a.slug} in {d}")


def cmd_build(a):
    d = recipe.assemble(a.slug, a.dir, ldraw=a.ldraw)
    if not (Path(d) / "data" / "ldraw").exists():
        lib = fetch.fetch_ldraw()
        (Path(d) / "data" / "ldraw").symlink_to(lib, target_is_directory=True)
    fetch.fetch_tiles(a.slug, d)
    recipe.run(a.slug, d, start=a.start, py=a.python, blender=a.blender)
    for item, ok, detail in recipe.compare(a.slug, d):
        print(f"  {'OK ' if ok else '-- '} {item}: {detail}")


def cmd_run(a):
    recipe.run(a.slug, a.dir, stages=a.stages.split(",") if a.stages else None, start=a.start,
               py=a.python, blender=a.blender)


def cmd_verify(a):
    slugs = recipe.names() if a.slug == "all" else [a.slug]
    failed = 0
    for s in slugs:
        inputs = Path(a.inputs.replace("{slug}", s))
        tmp = Path(tempfile.mkdtemp(prefix=f"brick_{s}_"))
        try:
            rows = recipe.verify(s, inputs, tmp, py=a.python, ldraw=a.ldraw)
            ok = all(r[1] for r in rows)
            failed += not ok
            print(f"{'IDENTICAL' if ok else 'DIFFERENT':<10} {s}")
            for item, good, detail in rows:
                print(f"    {'ok' if good else '!!'}  {item}: {detail}")
        finally:
            if a.keep:
                print(f"    kept {tmp}")
            else:
                shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(1 if failed else 0)


def cmd_fetch_ldraw(a):
    print(f"LDraw library in {fetch.fetch_ldraw()}")


def cmd_new(a):
    d = Path(a.dir)
    (d / "pipeline").mkdir(parents=True, exist_ok=False)
    for f in recipe.CORE.iterdir():
        if f.is_file():
            shutil.copy2(f, d / "pipeline" / f.name)
    ref = recipe.LANDMARKS / "Unteres_Schloss_Siegen" / "pipeline"
    for f in ("stylize.py", "config.json", "site_config.json", "site_template.html"):
        shutil.copy2(ref / f, d / "pipeline" / f)
    for sub in ("data/osm", "data/dgm1", "data/lod2", "data/lidar", "data/mesh", "work", "output"):
        (d / sub).mkdir(parents=True, exist_ok=True)
    shutil.copytree(recipe.VENDOR, d / "data" / "webvendor")
    print(f"new landmark '{a.name}' in {d}: the core pipeline plus the Unteres Schloss stylize.py and config.json "
          "as a starting point - set the frame, the tiles and the OSM ids in pipeline/config.json, then adapt "
          "stylize.py to the building (see docs/PIPELINE.md).")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="brick", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(f=cmd_list)
    p = sub.add_parser("show"); p.add_argument("slug"); p.set_defaults(f=cmd_show)
    sub.add_parser("fetch-ldraw").set_defaults(f=cmd_fetch_ldraw)
    for name, f in (("assemble", cmd_assemble), ("build", cmd_build), ("run", cmd_run)):
        p = sub.add_parser(name)
        p.add_argument("slug"); p.add_argument("dir")
        p.add_argument("--ldraw"); p.add_argument("--python"); p.add_argument("--blender")
        p.add_argument("--from", dest="start"); p.add_argument("--stages")
        p.set_defaults(f=f)
    p = sub.add_parser("verify")
    p.add_argument("slug", help="a landmark, or 'all'")
    p.add_argument("--inputs", required=True, help="folder with work/vox.npz etc.; {slug} is replaced")
    p.add_argument("--ldraw"); p.add_argument("--python"); p.add_argument("--keep", action="store_true")
    p.set_defaults(f=cmd_verify)
    p = sub.add_parser("new"); p.add_argument("name"); p.add_argument("dir"); p.set_defaults(f=cmd_new)
    a = ap.parse_args(argv)
    try:
        a.f(a)
    except recipe.RecipeError as e:
        sys.exit(f"brick: {e}")


if __name__ == "__main__":
    main()

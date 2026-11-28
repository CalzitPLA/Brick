#!/usr/bin/env python3
"""Fetch the Geobasis NRW 3D-Mesh (I3S IntegratedMesh, EPSG:25832) for a bounding box.  Central copy (2026-11-28).

Usage (from the project root):
    python3 -I /home/nemo/Documents/Ing.B.NjH/Projekte/Acquise/_tools/fetch_mesh.py OUT X0 Y0 X1 Y1 [MAXD] [dry]
      OUT    output folder, normally data/mesh
      X0..Y1 axis-parallel box in EPSG:25832 that contains the whole (rotated) model footprint plus a few metres
      MAXD   optional tree depth at which to stop (coarser LOD for landscape scales, e.g. 20 at 5 m per stud)
      dry    only walk the tree and write leaves.json, no geometry/texture download
Then check the result:  python3 -I .../_tools/check_mesh_coverage.py <project folder>

Walks the node-page tree from the root, keeps the nodes whose oriented bounding box (OBB) reaches into the box and
downloads geometry (uncompressed buffer 0) and JPEG texture of the deepest (leaf) nodes.
Output: OUT/nodes/<index>.geom, OUT/nodes/<index>.jpg, OUT/leaves.json (list of node dicts, as before, plus a
"depth" key), OUT/fetch_meta.json (box, MAXD, service version, date), OUT/pages/<n>.json (node-page cache).

BUG FIXED HERE (the copies in the project folders up to 2026-11-28 had it):
The old test replaced the horizontal extent of a rotated OBB by r = hypot(hx, hy), i.e. it assumed that the box's
local z axis stays vertical.  In this service the quaternions often permute the axes: the local y (or x) axis points
up and the local z axis lies in the ground plane (e.g. halfSize [28, 10.5, 27] with the 10.5 m axis vertical).  Then
hz is a horizontal half-length that the old test ignored, and a box turned by ~45 deg reaches up to
(hx + hz) / sqrt(2) > hypot(hx, hy).  Nodes whose centre lies just outside the box were rejected although they reach
into it; when that happened to an inner node, its whole subtree was lost (Bruchhauser Steine: 43 leaf tiles, a 40 m
strip along the south edge).  It hits every project, rotated model frame or not (the box is always axis-parallel;
what matters is the orientation of the I3S node boxes, which is steepest on slopes, rocks and towers).
The Bruchhauser fix used the 3D radius |h| (safe, but loads extra tiles); this version computes the exact
axis-parallel extent of the rotated box:  ex = sum_j |R[0, j]| * h_j,  ey = sum_j |R[1, j]| * h_j.
The quaternion convention (I3S [x, y, z, w], world = centre + R @ local) was verified against real tile geometry.
"""
import concurrent.futures as cf, datetime, gzip, json, os, sys, time, urllib.request

BASE = "https://www.gis.nrw.de/geobasis/3D_mesh/SceneServer/layers/0"
UA = {"User-Agent": "Mozilla/5.0 (compatible; mesh-fetch/1.0)"}


def get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                b = r.read()
            return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(1.5 * (i + 1))


def obb_xy_extent(obb):
    """Exact half extents (ex, ey) of the axis-parallel xy box around a (possibly rotated) I3S OBB."""
    hx, hy, hz = obb["halfSize"]
    x, y, z, w = obb.get("quaternion", (0, 0, 0, 1))
    r0 = (1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w))   # first two rows of R
    r1 = (2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w))
    return (abs(r0[0]) * hx + abs(r0[1]) * hy + abs(r0[2]) * hz,
            abs(r1[0]) * hx + abs(r1[1]) * hy + abs(r1[2]) * hz)


def main():
    out = sys.argv[1]
    X0, Y0, X1, Y1 = map(float, sys.argv[2:6])
    maxd = int(sys.argv[6]) if len(sys.argv) > 6 else 99
    dry = len(sys.argv) > 7 and sys.argv[7] == "dry"
    os.makedirs(f"{out}/nodes", exist_ok=True)
    os.makedirs(f"{out}/pages", exist_ok=True)

    page_cache = {}

    def node(i):
        p = i // 64
        if p not in page_cache:
            fn = f"{out}/pages/{p}.json"
            if os.path.exists(fn):
                page_cache[p] = json.load(open(fn))
            else:
                d = json.loads(get(f"{BASE}/nodepages/{p}"))
                json.dump(d, open(fn, "w"))
                page_cache[p] = d
        for n in page_cache[p]["nodes"]:
            if n["index"] == i:
                return n
        raise KeyError(i)

    def hits(n):
        c = n["obb"]["center"]
        ex, ey = obb_xy_extent(n["obb"])
        return c[0] + ex >= X0 and c[0] - ex <= X1 and c[1] + ey >= Y0 and c[1] - ey <= Y1

    leaves, frontier, depth = [], [0], 0
    while frontier:
        nxt = []
        for i in frontier:
            n = node(i)
            if not hits(n):
                continue
            ch = n.get("children") or []
            if ch and depth < maxd:
                nxt += ch
            elif "mesh" in n:
                leaves.append(dict(n, depth=depth))
        print(f"depth {depth}: {len(frontier)} nodes examined, {len(nxt)} children, {len(leaves)} leaves", flush=True)
        frontier, depth = nxt, depth + 1

    json.dump(leaves, open(f"{out}/leaves.json", "w"))
    try:
        version = json.loads(get(BASE)).get("version")
    except Exception:
        version = None
    json.dump({"bbox": [X0, Y0, X1, Y1], "maxd": maxd, "service": BASE, "service_version": version,
               "date": datetime.date.today().isoformat(), "leaves": len(leaves), "tool": "_tools/fetch_mesh.py"},
              open(f"{out}/fetch_meta.json", "w"), indent=1)
    if dry:
        print("dry run:", len(leaves), "leaves")
        return

    def save(fn, url):          # write to a temp name first: an interrupted run must not leave a truncated file
        if not os.path.exists(fn):
            b = get(url)
            open(fn + ".part", "wb").write(b)
            os.replace(fn + ".part", fn)

    def dl(n):
        g, t = n["mesh"]["geometry"]["resource"], n["mesh"]["material"]["resource"]
        save(f"{out}/nodes/{n['index']}.geom", f"{BASE}/nodes/{g}/geometries/0")
        save(f"{out}/nodes/{n['index']}.jpg", f"{BASE}/nodes/{t}/textures/0")
        return n["index"]

    with cf.ThreadPoolExecutor(8) as ex:
        for k, _ in enumerate(ex.map(dl, leaves)):
            if k % 20 == 0:
                print("downloaded", k + 1, "/", len(leaves), flush=True)
    print("done", len(leaves))


if __name__ == "__main__":
    main()

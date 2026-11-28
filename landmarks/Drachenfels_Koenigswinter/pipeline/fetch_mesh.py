"""Fetch the Geobasis NRW 3D-Mesh (I3S IntegratedMesh, EPSG:25832) for a bounding box.

Walks the node-page tree from the root, keeps nodes whose OBB intersects the bbox,
and downloads geometry (uncompressed buffer 0) and JPEG texture of the deepest
(leaf) nodes. Output: data/mesh/nodes/<id>.geom, <id>.jpg, and data/mesh/leaves.json
"""
import concurrent.futures as cf, gzip, json, os, sys, time, urllib.request

BASE = "https://www.gis.nrw.de/geobasis/3D_mesh/SceneServer/layers/0"
OUT = sys.argv[1]
X0, Y0, X1, Y1 = map(float, sys.argv[2:6])
MAXD = int(sys.argv[6]) if len(sys.argv) > 6 else 99   # stop at this tree depth (coarser LOD for landscape scales)
DRY = len(sys.argv) > 7 and sys.argv[7] == "dry"
os.makedirs(f"{OUT}/nodes", exist_ok=True)
os.makedirs(f"{OUT}/pages", exist_ok=True)

def get(url, tries=5):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "lego-model-script/0.1"}), timeout=60) as r:
                b = r.read()
            return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except Exception as e:
            if i == tries - 1: raise
            time.sleep(1.5 * (i + 1))

page_cache = {}
def node(i):
    p = i // 64
    if p not in page_cache:
        fn = f"{OUT}/pages/{p}.json"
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
    c, h = n["obb"]["center"], n["obb"]["halfSize"]
    # quaternion is identity at the top; for safety use the bounding radius in xy
    r = (h[0] ** 2 + h[1] ** 2) ** 0.5 if n["obb"]["quaternion"] != [0, 0, 0, 1] else None
    hx, hy = (r, r) if r else (h[0], h[1])
    return c[0] + hx >= X0 and c[0] - hx <= X1 and c[1] + hy >= Y0 and c[1] - hy <= Y1

leaves, frontier, depth = [], [0], 0
while frontier:
    nxt = []
    for i in frontier:
        n = node(i)
        if not hits(n):
            continue
        ch = n.get("children") or []
        if ch and depth < MAXD:
            nxt += ch
        elif "mesh" in n:
            leaves.append(n)
    hs = sorted(node(i)["obb"]["halfSize"][0] for i in frontier)
    print(f"depth {depth}: {len(frontier)} nodes examined (median half size {hs[len(hs)//2]:.0f} m), {len(nxt)} children, {len(leaves)} leaves", flush=True)
    frontier, depth = nxt, depth + 1

json.dump(leaves, open(f"{OUT}/leaves.json", "w"))
if DRY: sys.exit(0)

def dl(n):
    g = n["mesh"]["geometry"]["resource"]; t = n["mesh"]["material"]["resource"]
    fg, ft = f"{OUT}/nodes/{n['index']}.geom", f"{OUT}/nodes/{n['index']}.jpg"
    if not os.path.exists(fg):
        open(fg, "wb").write(get(f"{BASE}/nodes/{g}/geometries/0"))
    if not os.path.exists(ft):
        open(ft, "wb").write(get(f"{BASE}/nodes/{t}/textures/0"))
    return n["index"]

with cf.ThreadPoolExecutor(8) as ex:
    for k, _ in enumerate(ex.map(dl, leaves)):
        if k % 20 == 0: print("downloaded", k + 1, "/", len(leaves), flush=True)
print("done", len(leaves))

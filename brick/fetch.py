"""Downloads: the Geobasis NRW tiles a recipe names, and the LDraw parts library.

Tiles come from opengeodata.nrw.de (Datenlizenz Deutschland - Zero - 2.0), found by their exact file name in
each product's index.json, so a recipe gets the very survey it was built from. Tiles that TwinBrick-it already
downloaded (~/.cache/twinbrick-it/nrw/) are reused.
"""
import json
import shutil
import urllib.request
import zipfile
from pathlib import Path

from .recipe import CACHE, load

AGENT = "brick/1.0 (+https://github.com/CalzitPLA/Brick)"
NRW = "https://www.opengeodata.nrw.de/produkte/geobasis"
PRODUCTS = {"dgm1": "hm/dgm1_tiff/dgm1_tiff", "lod2": "3dg/lod2_gml/lod2_gml", "lidar": "hm/3dm_l_las/3dm_l_las"}
TWINBRICK = Path.home() / ".cache" / "twinbrick-it" / "nrw"
LDRAW_ZIP = "https://library.ldraw.org/library/updates/complete.zip"


def _get(url, dest: Path, timeout=600):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as r, open(tmp, "wb") as fh:
        shutil.copyfileobj(r, fh, 1 << 20)
    tmp.rename(dest)
    return dest


def _index(product):
    p = CACHE / "nrw" / f"{product}_index.json"
    if not p.exists():
        _get(f"{NRW}/{PRODUCTS[product]}/index.json", p)
    d = json.loads(p.read_text())
    return {f["name"]: int(f.get("size", 0) or 0) for ds in d.get("datasets", []) for f in ds.get("files", [])}


def tile(product, name) -> Path:
    """One tile by its exact name, from the cache, TwinBrick-it's cache, or the server."""
    mine = CACHE / "nrw" / product / name
    if mine.exists():
        return mine
    theirs = TWINBRICK / product / name
    if theirs.exists():
        return theirs
    idx = _index(product)
    if name not in idx:
        raise FileNotFoundError(f"{name} is no longer offered by Geobasis NRW (replaced by a newer survey?); "
                                "the model will not come out identical without it")
    print(f"  download {name} ({idx[name] / 1e6:.0f} MB)", flush=True)
    return _get(f"{NRW}/{PRODUCTS[product]}/{name}", mine)


def fetch_tiles(slug, dest):
    """Put the recipe's DGM1, LoD2 and LiDAR tiles into dest/data/ (as links into the cache)."""
    r = load(slug)
    dest = Path(dest)
    for product, folder in (("dgm1", "dgm1"), ("lod2", "lod2"), ("lidar", "lidar")):
        for name in r["data"][product]:
            src = tile(product, name)
            link = dest / "data" / folder / name
            link.parent.mkdir(parents=True, exist_ok=True)
            if not link.exists():
                link.symlink_to(src)


def fetch_ldraw():
    """The LDraw parts library (about 90 MB zipped) into the cache."""
    target = CACHE / "ldraw"            # the zip unpacks to ldraw/parts, ldraw/p ... inside it
    if (target / "ldraw" / "parts").is_dir():
        return target
    z = _get(LDRAW_ZIP, CACHE / "ldraw_complete.zip")
    with zipfile.ZipFile(z) as zf:
        zf.extractall(target)
    z.unlink()
    return target

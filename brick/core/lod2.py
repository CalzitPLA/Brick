"""Read LoD2 CityGML 1.0 buildings (NRW).

read(files, bbox) -> list of building *parts* (a Building without parts counts as one part), each:
  dict(id, roof_type, roofs=[(n,3) arrays], walls=[...], grounds=[...], zg, eave, ridge)
"""
from lxml import etree
import numpy as np
NS = {"bldg": "http://www.opengis.net/citygml/building/1.0", "gml": "http://www.opengis.net/gml"}
B = "{%s}" % NS["bldg"]; GML = "{%s}" % NS["gml"]

def _polys(el, kind, skip_parts=True):
    out = []
    for bb in el.findall(B + "boundedBy"):
        for s in bb.iter(B + kind):
            for p in s.iter(GML + "posList"):
                out.append(np.array(p.text.split(), float).reshape(-1, 3))
    return out

def read(files, bbox):
    X0, Y0, X1, Y1 = bbox
    out = []
    for f in files:
        for ev, b in etree.iterparse(f, tag=B + "Building"):
            units = [b] + [bp for bp in b.iter(B + "BuildingPart")]
            for u in units:
                roofs = _polys(u, "RoofSurface"); walls = _polys(u, "WallSurface"); grounds = _polys(u, "GroundSurface")
                if not roofs:
                    continue
                P = np.concatenate(roofs + walls + grounds)
                cx, cy = P[:, 0].mean(), P[:, 1].mean()
                if not (X0 < cx < X1 and Y0 < cy < Y1):
                    continue
                rt = u.find(B + "roofType")
                rz = np.concatenate(roofs)[:, 2]
                zg = np.concatenate(grounds)[:, 2].min() if grounds else P[:, 2].min()
                out.append(dict(id=u.get(GML + "id"), roof_type=rt.text if rt is not None else "",
                                roofs=roofs, walls=walls, grounds=grounds, zg=zg, eave=rz.min(), ridge=rz.max()))
            b.clear()
    return out

"""List OSM features near the monument in EPSG:25832 (diagnostic)."""
import json, sys, numpy as np
from pyproj import Transformer
T = Transformer.from_crs(4326, 25832, always_xy=True)
els = json.load(open(sys.argv[1]))["elements"]
cx, cy = T.transform(8.8394790, 51.9116510)
print("monument", round(cx, 1), round(cy, 1))
for e in els:
    t = e.get("tags", {})
    if not t: continue
    if e["type"] == "node":
        x, y = T.transform(e["lon"], e["lat"]); d = np.hypot(x - cx, y - cy)
        if d < 250: print("N", e["id"], round(x - cx), round(y - cy), {k: v for k, v in t.items() if k in ("name","tourism","amenity","historic","natural","ele","man_made","leisure","information")})
    elif e["type"] == "way":
        g = [p for p in e["geometry"] if p]
        if not g: continue
        xy = np.array([T.transform(p["lon"], p["lat"]) for p in g])
        d = np.hypot(xy[:, 0] - cx, xy[:, 1] - cy).min()
        if d < 250:
            ext = np.ptp(xy, axis=0)
            print("W", e["id"], "dmin", round(d), "c", np.round(xy.mean(0) - [cx, cy]).astype(int).tolist(), "ext", np.round(ext).astype(int).tolist(), len(xy),
                  {k: v for k, v in t.items() if k in ("name","building","highway","landuse","amenity","tourism","historic","man_made","natural","barrier","leisure","area","surface","height","building:levels","parking")})
    else:
        print("R", e["id"], {k: v for k, v in t.items() if k in ("name","type","boundary","landuse","natural","historic","tourism")})

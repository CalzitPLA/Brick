"""Convert an OSM API .osm (XML) download into Overpass-style JSON ("out body geom"): ways carry geometry [{lat,lon}],
relations carry members with geometry. Usage: osm_to_json.py map.osm area.json"""
import json, sys
from lxml import etree
root = etree.parse(sys.argv[1]).getroot()
nodes, ways, els = {}, {}, []
for n in root.iter("node"):
    nodes[n.get("id")] = (float(n.get("lat")), float(n.get("lon")))
def tags(e): return {t.get("k"): t.get("v") for t in e.findall("tag")}
for n in root.iter("node"):
    t = tags(n)
    if t:
        lat, lon = nodes[n.get("id")]
        els.append({"type": "node", "id": int(n.get("id")), "lat": lat, "lon": lon, "tags": t})
for w in root.iter("way"):
    refs = [nd.get("ref") for nd in w.findall("nd")]
    geom = [{"lat": nodes[r][0], "lon": nodes[r][1]} if r in nodes else None for r in refs]
    ways[w.get("id")] = geom
    els.append({"type": "way", "id": int(w.get("id")), "nodes": [int(r) for r in refs], "geometry": geom, "tags": tags(w)})
for r in root.iter("relation"):
    mem = []
    for m in r.findall("member"):
        d = {"type": m.get("type"), "ref": int(m.get("ref")), "role": m.get("role")}
        if d["type"] == "way" and m.get("ref") in ways: d["geometry"] = ways[m.get("ref")]
        if d["type"] == "node" and m.get("ref") in nodes: d["lat"], d["lon"] = nodes[m.get("ref")]
        mem.append(d)
    els.append({"type": "relation", "id": int(r.get("id")), "members": mem, "tags": tags(r)})
json.dump({"elements": els}, open(sys.argv[2], "w"))
print(len(els), "elements")

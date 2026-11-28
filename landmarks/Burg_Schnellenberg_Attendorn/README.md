# Burg Schnellenberg, Attendorn

<p align="center"><img src="../../docs/images/Burg_Schnellenberg_Attendorn/hero.jpg" width="900" alt="Burg Schnellenberg as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **95,316** | 1:125 | 178 × 106 × 52 cm | 1.0 m | Sauerland | 2026-11-26 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks; laptop environment: Python 3.13.5, NumPy 2.5.5, SciPy 1.18.1; pins in [`env/laptop.txt`](../../env/laptop.txt)).

## Rebuild

```sh
python -m brick show Burg_Schnellenberg_Attendorn
python -m brick build Burg_Schnellenberg_Attendorn ~/brick/Burg_Schnellenberg_Attendorn        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Burg_Schnellenberg_Attendorn/forest.jpg" width="440" alt="Burg Schnellenberg: forest"><br><sub>Forest</sub></td><td><img src="../../docs/images/Burg_Schnellenberg_Attendorn/oberburg.jpg" width="440" alt="Burg Schnellenberg: oberburg"><br><sub>Oberburg</sub></td></tr>
<tr><td><img src="../../docs/images/Burg_Schnellenberg_Attendorn/overview.jpg" width="440" alt="Burg Schnellenberg: overview"><br><sub>Overview</sub></td><td><img src="../../docs/images/Burg_Schnellenberg_Attendorn/ridge.jpg" width="440" alt="Burg Schnellenberg: ridge"><br><sub>Ridge</sub></td></tr>
<tr><td><img src="../../docs/images/Burg_Schnellenberg_Attendorn/top.jpg" width="440" alt="Burg Schnellenberg: top"><br><sub>From above</sub></td><td><img src="../../docs/images/Burg_Schnellenberg_Attendorn/vorburg.jpg" width="440" alt="Burg Schnellenberg: vorburg"><br><sub>Vorburg</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_424_5664_1_nw_2021.tif`, `dgm1_32_424_5663_1_nw_2021.tif` |
| LoD2 buildings (CityGML) | `LoD2_32_424_5664_1_NW.gml` |
| 3D-Messdaten LiDAR | `3dm_32_424_5664_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/castle.json.gz`, `osm/paths.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

23 files. Shared with [`brick/core`](../../brick/core): `bricks.py`, `fetch_mesh.py`, `frame.py`, `ldraw_lib.py`, `lod2.py`, `lod2_raster.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_model.py`, `preview.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `config.json`, `layer_guide.py`, `make_site.py`, `names_de.py`, `palette.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `voxelize.py`, `crop_lidar_schnellenberg.py`.

| Stage | Command |
|---|---|
| lidar_crop | `$PY pipeline/crop_lidar_schnellenberg.py data/lidar/3dm_32_424_5664_1_nw.laz work/lidar_crop.npy 424600 5664000 425000 5664330` |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 424640 5664000 424960 5664310 && $PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 424640 5664000 424960 5664310 40` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json work/vox.npz` |
| lod2 | `$PY pipeline/lod2_raster.py pipeline/config.json work/lod2.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,oberburg,vorburg,overview,top,ridge,forest 160 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output && rm -rf output/Burg_Schnellenberg_Attendorn && mv output/website output/Burg_Schnellenberg_Attendorn` |

## How it is modelled

### Result
- **95,316 parts**, 62 part types in 22 colours (19,211 castle, 30,697 hill, 40,966 trees and bushes, 4,442 plinth)
- **Scale 1 stud = 1 m (approx. 1:125)**, grid rotated 38.86° to the ridge (`pipeline/frame.py`, cfg `frame`)
- Footprint 222 × 132 studs = **177.6 × 105.6 cm**, height 161 plate layers = **51.5 cm** (incl. 6-layer plinth)
- Model area: 218 × 120 m around the castle (origin 424800 E / 5664150 N, EPSG:25832), hill cut at the 297 m contour
- Outputs in `output/`: `burg_schnellenberg_attendorn.ldr`, `parts_list.csv`, `layer_guide.pdf` (161 layers + parts
  list, German), `renders/` (hero, overview, top, oberburg, vorburg, ridge, forest; 2400 × 1350),
  website `output/Burg_Schnellenberg_Attendorn/` + `output/burg_schnellenberg_attendorn_website.zip`,

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S SceneServer, 107 leaf nodes, bbox 424640–424960 / 5664000–5664310) → colours (`data/mesh`)
- LoD2 `LoD2_32_424_5664_1_NW.gml` → footprints and ground heights only (the Oberburg incl. courtyard and the
  Vorburg ranges are generalised to flat boxes there)
- DGM1 `dgm1_32_424_5664_1_nw_2021.tif`, `dgm1_32_424_5663_1_nw_2021.tif` → terrain
- 3D-Messdaten `3dm_32_424_5664_1_nw.laz` (cropped with chunked reading to `work/lidar_crop.npy`, 4.0 M points,
  30 pts/m²) → building heights (class 20 single returns), towers, spire, trees (class 1 / class 20 multi-return)
- OSM: castle outline (way 330282802), buildings, paths, meadows (`data/osm/castle.json`, `paths.json`)

### How the castle is modelled (`pipeline/stylize.py`)
- Building columns = LiDAR class-20 single-return points (≥ 4 per m², more than half of the foliage count) inside
  the OSM castle outline / buildings, each column filled up to the 90th-percentile laser height → real hipped
  roofs, the Oberburg courtyard, garden walls and four towers (Vorburg 338.5 m, Oberburg 357.0 m and 353 m + spire).
- Side faces between building columns with steps ≤ 2.6 m are roof (slate, cheese slopes), larger steps are walls.
- Facade colours from the photo mesh (shadow-corrected per direction, ranked): dark/brown/light stone mix.
- Trees: individual crowns from the laser CHM (Soest/Altena code), conifers as cones; bushes and garden hedges.

### Artistic additions (disclosed on the website)
- Window rows (1 stud, 4 plates, dark glass, white sill) on the inhabited ranges every 3 studs; slit windows in
  the towers. The spire of the Oberburg corner tower is a 1×1 round shaft with a gold cone up to the highest laser
  point (358.6 m). Dormers and chimneys are flattened by the 1 m grid. Rock strata on the cut faces are invented.

### Limitations / to check by hand
- 95k parts is slightly above the 20–90k guideline (trees and terrain colour texture account for ~70k).
- Roofs are stepped at 1 m resolution; small roof details (dormers, tower helmet curves) are not resolved.
- The south-west Vorburg (garden courtyard, low ranges) reads lumpy at this scale; LiDAR shows them only 3–10 m high.
- The chapel (St. Georg, 4 × 4 m inside the Oberburg) and the gate passage are not visible from outside and are
  not modelled separately.

# Hermannsdenkmal, Detmold

<p align="center"><img src="../../docs/images/Hermannsdenkmal_Detmold/hero.jpg" width="900" alt="Hermannsdenkmal as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **45,642** | 1:63 | 154 × 102 × 109 cm | 0.5 m | Lippe | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks, connect; cluster environment: Python 3.11.2, NumPy 1.26.4, SciPy 1.10.1; pins in [`env/cluster.txt`](../../env/cluster.txt)).

## Rebuild

```sh
python -m brick show Hermannsdenkmal_Detmold
python -m brick build Hermannsdenkmal_Detmold ~/brick/Hermannsdenkmal_Detmold        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Hermannsdenkmal_Detmold/figur.jpg" width="440" alt="Hermannsdenkmal: figur"><br><sub>Figur</sub></td><td><img src="../../docs/images/Hermannsdenkmal_Detmold/ost.jpg" width="440" alt="Hermannsdenkmal: ost"><br><sub>Ost</sub></td></tr>
<tr><td><img src="../../docs/images/Hermannsdenkmal_Detmold/overview.jpg" width="440" alt="Hermannsdenkmal: overview"><br><sub>Overview</sub></td><td><img src="../../docs/images/Hermannsdenkmal_Detmold/sockel.jpg" width="440" alt="Hermannsdenkmal: sockel"><br><sub>Sockel</sub></td></tr>
<tr><td><img src="../../docs/images/Hermannsdenkmal_Detmold/top.jpg" width="440" alt="Hermannsdenkmal: top"><br><sub>From above</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_488_5751_1_nw_2022.tif` |
| LoD2 buildings (CityGML) |  |
| 3D-Messdaten LiDAR | `3dm_32_488_5751_1_nw.laz`, `3dm_32_489_5751_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/area.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

33 files. Shared with [`brick/core`](../../brick/core): `crop_lidar.py`, `frame.py`, `ldraw_lib.py`, `lod2.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_crop.py`, `peek_model.py`, `preview.py`, `voxelize.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `bricks.py`, `config.json`, `fetch_mesh.py`, `layer_guide.py`, `lidar_crop.py`, `lod2_raster.py`, `make_site.py`, `names_de.py`, `osm_list.py`, `osm_to_json.py`, `palette.py`, `peek_area.py`, `peek_fig.py`, `peek_statue.py`, `peek_vox.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `fix_connectivity.py`, `add_buildup_play.py`.

| Stage | Command |
|---|---|
| lidar_crop | `$PY pipeline/crop_lidar.py data/lidar/3dm_32_488_5751_1_nw.laz,data/lidar/3dm_32_489_5751_1_nw.laz cache/lidar_crop.npy 488850 5751130 489110 5751320` |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 488870 5751150 489090 5751300` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh cache/cloud.npz 488870 5751150 489090 5751300 64` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json cache/vox.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json cache/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| connect | `$PY pipeline/fix_connectivity.py .` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,figur,sockel,ost,overview,top 128 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output` |
| play | `$PY pipeline/add_buildup_play.py --apply .` |

## How it is modelled

### Result
- **45,642 parts**, 63 part types in 17 colours (trees, bushes, hedges 19,844; hilltop terrain 13,582; monument, plaza, stairs and paths 9,914; plinth and name plate 2,302)
- **Scale 1:62.5 (1 stud = 0.5 m, plate = 0.2 m)**, true vertical proportions; grid not rotated (x east, y north)
- Footprint **192 × 128 studs = 154 × 102 cm** incl. plinth and name plate (south side), height 341 plate layers =
  **109 cm** (block cut at 372.4 m; terrain 372.9–385.7 m; sword tip at 439.1 m = 385.65 + 53.46 m)
- **Normstation: fits the standard station 192 × 128 studs exactly** (6 × 4 modules, 3 × 2 sections).
- Model area 94 × 58.5 m: x 488894.5–488988.5, y 5751184.5–5751243.0 (EPSG:25832); monument (OSM node 241929305) at
  488958.5 / 5751224.0 = **51.91165 N, 8.83948 E**; model centre 488941.5 / 5751213.75 = **51.91156 N, 8.83923 E**
- The monument itself is 53.46 m / 62.5 = 85.5 cm tall in the model.
- Outputs in `output/`: `hermannsdenkmal_detmold.ldr`, `parts_list.csv`, `layer_guide.pdf` (German, builder on the
  south/name-plate side), `renders/` (hero, figur, sockel, ost, overview, top; 2400 × 1350), website

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S) via `_tools/fetch_mesh.py` (copy in `pipeline/fetch_mesh.py`), box 488870–489090 / 5751150–5751300:
  21 leaf tiles (depth 21 is the finest level here, ~3k triangles per 50 m tile) → `cache/cloud.npz` on mahler.
  `_tools/check_mesh_coverage.py`: 6 leaves needed, 0 missing.
- DGM1 `dgm1_32_488_5751_1_nw_2022.tif` (and 489_5751, not needed); 3D-Messdaten `3dm_32_488_5751_1_nw.laz`,
  `3dm_32_489_5751_1_nw.laz` → `cache/lidar_crop.npy` (1.24 M points, 25 /m²). Big files live only on mahler in
  `~/acquise/Hermannsdenkmal_Detmold/{data,cache}/`.
- OSM: Overpass not used; the area was read once from the OSM API (`data/osm/map.osm`, bbox 8.8350–8.8445 E /
  51.9085–51.9145 N) and converted with `pipeline/osm_to_json.py` to `data/osm/area.json`.
- Dimensions: hermannsdenkmal.de „Zahlen und Fakten“ (Unterbau 19.86 m, Kuppel 7.03 m, Unterbau gesamt 26.89 m,
  Standbild bis zur Schwertspitze 26.57 m, Gesamthöhe 53.46 m, Schwert 7.00 m).
- Reference photos (comparison only): `work/ref/` from Wikimedia Commons.

### How the monument is modelled (`pipeline/stylize.py`)
- **Base**: centre from the mesh-solid voxels at 392–402 m (0.85 m north of the OSM node). For every plate layer the
  solid cross-section of the 3D-Mesh (vertical ray casting with several hits per ray = true 3D, `voxelize.py`) gives a
  radius; walls = median 7.99 m. The base is rebuilt from that profile as a regular rotunda: plinth (2.20 m, OSM
  outline 207366382, walkway tiles on top), walls with ten pillars (Tan faces) and 2-stud-deep niches with pointed
  arches (Dark Tan), cornice/walkway band 0.5 m wider, dome (Medium Nougat, cheese slopes) between the mesh profile and
  an analytic dome. Heights from hermannsdenkmal.de with ground 385.65 m (DGM).
- **Figure (true 3D, sculpted)**: the mesh holds only a coarse 17 m body (to 429.9 m) and neither the mesh nor the laser
  scan contains the sword (laser maximum 432.1 m = the raised fist). The figure is built from primitives in a
  figure frame facing 195° (WSW; Wikipedia: sword arm stretched towards the west): base plate, standing right leg,
  bent left leg on eagle and fasces, tunic, torso, shoulders, neck, head, helmet with swept wings, cloak on the back and
  left side, left arm resting on the 10 m shield, and the raised right arm whose fist is placed on the highest laser
  point (forward 1.1 m, right 3.2 m, 19.5 m above the figure base). Sand Green (copper patina). Overlap with the mesh
  body: about 54 %.
- **Sword (stud-connected)**: a 1 × 1 column on the top fist cell: 1 × 3 cross-guard plate across the arm plane, 1 × 1
  bricks/plates up to the documented 53.46 m, the top 3 plates as a 1 × 1 cone. Every element sits on studs of the one
  below (checked by the connectivity pass).
- **Plaza** from OSM: sett (pedestrian lines 4.5 m, pedestrian areas), stairs (area:highway=steps), gravel paths,
  lawns, walls (1 m, Tan cap tiles), hedges (1.2 m, Dark Green), curved stone bench, fence posts, benches, information
  boards, the memorial stone (OSM „Ernst von Bandel“), the small canopy (building=roof).
- **Forest**: laser canopy model; tree tops = local maxima (4.5 m window, 7 m above 18 m height); round broadleaf
  crowns, conifer cones; crowns snapped to 3-plate layers, solid, rounded off towards the model edge and the canopy
  edge; trunks (Reddish Brown round 1 × 1) run one brick layer into the crown. No tree within 7 m of the monument wall.
- **Name plate** HERMANNSDENKMAL (Pearl Gold tiles) on the south side, read from the south.
- **Buildability**: the figure is packed in plates only (`mat` 11, excluded from bricks in `bricks.py`) so every
  layer spans its cross-section; `_tools/fix_connectivity.py` then added 26 support parts (hidden column under the
  dome shell, a few bridges at the cornice and plinth; 4 visible). Checker: all 45,642 parts stud-connected to layer 0.

### Artistic additions (disclosed on the website)
Figure re-modelled from primitives (face, armour, chain belt, eagle details and inscriptions omitted; winged helmet
simplified); base regularised to ten pillars with pointed-arch niches; dome colour Medium Nougat, figure Sand Green;
stylised trees, crowns that look brown in the aerial imagery shown mostly green (15 % kept in autumn colours);
simplified benches, boards, walls, hedges, canopy and memorial; invented rock layers on the cut faces.

### Limitations / to check by hand
- The figure is an interpretation fitted to coarse data (mesh body + one laser point for the fist); compare
  `output/renders/render_figur.png` with a photo before publishing.
- Pillar azimuth (a pillar faces the staircase, 195°) and the niche/arch heights are estimates from photos.
- Hermanneum, restaurant, visitor centre and car park lie outside the 94 × 58.5 m area.

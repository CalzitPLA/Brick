# Externsteine, Horn-Bad Meinberg

<p align="center"><img src="../../docs/images/Externsteine/hero.jpg" width="900" alt="Externsteine as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **48,179** | 1:250 | 154 × 102 × 35 cm | 2.0 m | Lippe | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks; cluster environment: Python 3.11.2, NumPy 1.26.4, SciPy 1.10.1; pins in [`env/cluster.txt`](../../env/cluster.txt)).

## Rebuild

```sh
python -m brick show Externsteine
python -m brick build Externsteine ~/brick/Externsteine        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Externsteine/bruecke.jpg" width="440" alt="Externsteine: bruecke"><br><sub>Bruecke</sub></td><td><img src="../../docs/images/Externsteine/overview.jpg" width="440" alt="Externsteine: overview"><br><sub>Overview</sub></td></tr>
<tr><td><img src="../../docs/images/Externsteine/teich.jpg" width="440" alt="Externsteine: teich"><br><sub>Teich</sub></td><td><img src="../../docs/images/Externsteine/top.jpg" width="440" alt="Externsteine: top"><br><sub>From above</sub></td></tr>
<tr><td><img src="../../docs/images/Externsteine/wiese.jpg" width="440" alt="Externsteine: wiese"><br><sub>Wiese</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_494_5746_1_nw_2022.tif` |
| LoD2 buildings (CityGML) |  |
| 3D-Messdaten LiDAR | `3dm_32_494_5746_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/area.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

30 files. Shared with [`brick/core`](../../brick/core): `crop_lidar.py`, `frame.py`, `ldraw_lib.py`, `lod2.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_crop.py`, `peek_model.py`, `preview.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `bricks.py`, `config.json`, `fetch_mesh.py`, `layer_guide.py`, `lidar_crop.py`, `lod2_raster.py`, `make_site.py`, `names_de.py`, `osm_to_json.py`, `palette.py`, `peek_bridge.py`, `peek_rocks.py`, `peek_slices.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `voxelize.py`, `add_buildup_play.py`.

| Stage | Command |
|---|---|
| lidar_crop | `$PY pipeline/crop_lidar.py data/lidar/3dm_32_494_5746_1_nw.laz cache/lidar_crop.npy 494030 5746305 494470 5746655` |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 494030 5746305 494470 5746655` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh cache/cloud.npz 494030 5746305 494470 5746655 48` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json cache/vox.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json cache/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,teich,bruecke,wiese,overview,top 128 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output` |
| play | `$PY pipeline/add_buildup_play.py --apply .` |

## How it is modelled

### Result
- **48,179 parts**, 57 part types in 20 colours (rocks, stairs and bridge 5.6k, terrain with pond and paths 19.4k,
  trees and bushes 20.9k, plinth and name plate 2.2k)
- **Scale 1 stud = 2.0 m (≈ 1:250)**, plate = 0.8 m, true vertical proportions; grid turned by 10°
- Footprint **192 × 128 studs = 153.6 × 102.4 cm incl. plinth** (name plate on the west side), height 108 plate
  layers = **35 cm** (block cut at 240.6 m)
- **Fits the standard Normstation exactly (3 × 2 sections, 192 × 128 studs)**, aligned to the 32-stud module grid.
- Model area 362 × 248 m, frame centre 494250 / 5746481 (EPSG:25832) = **51.86909 N, 8.91649 E**, θ = 10°
  (data grid 181 × 124 studs + plinth 9 W / 2 E / 2 S / 2 N)
- Heights: pond water level 251.4 m (DGM); rock heads in the model: Grottenfels 285 m, Turmfels 292 m,
  Treppenfels 282 m (platform), Wackelsteinfels ≈ 298 m; terrain 243–301 m.
- Outputs in `output/`: `externsteine.ldr`, `parts_list.csv`, `layer_guide.pdf` (108 layers, German, builder on the
  west/name-plate side), `renders/` (hero, bruecke, teich, wiese, overview, top; 2400 × 1350), website

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S): 338 leaf tiles for 494030–494470 / 5746305–5746655 (`pipeline/fetch_mesh.py` with the 3D-radius
  fix from Bruchhausen) → `cache/cloud.npz` on mahler (48 pts/m²). `_tools/check_mesh_coverage.py`: 195 leaves needed,
  0 missing.
- DGM1 `dgm1_32_494_5746_1_nw_2022.tif`; 3D-Messdaten `3dm_32_494_5746_1_nw.laz` → `cache/lidar_crop.npy`. Big files
  stay on mahler in `~/acquise/Externsteine/cache/` and `data/`.
- The rocks **are in DGM1** (DGM max 299 m in the rock area). LoD2 is not used.
- OSM: read once from the OSM API (`data/osm/map.osm`, bbox 8.9095–8.9245 E / 51.8650–51.8730 N), converted with
  `pipeline/osm_to_json.py` to `data/osm/area.json`: Externsteine relation 10524800 and the named cliffs, Oberer Teich /
  Wiembecketeich relation 9161569, Wiembecke streams, steps, bridge way 319322443, Kreuzabnahmerelief node 5538729862,
  kiosk building, paths, benches, boards.
- Reference photos (comparison only): `work/ref/` from Wikimedia Commons.

### How the subject is modelled (`pipeline/stylize.py`, config in `pipeline/config.json`)
- **Rock zones**: DGM relief over a rock-free base slope, but only along the mapped chain (`chain`, 25 m either side
  of the line Grottenfels → south-eastern rocks) and touching OSM rock/cliff polygons; the quarry cliffs of the
  Holzhauser Steinbruch and the steep slopes at the edge stay terrain.
- **True 3D**: inside the rock zones the DGM columns are carved where the photo mesh is empty and no laser point lies
  (vertical runs, so 1-stud clefts survive) and grown where the mesh is solid next to laser returns; loose bits dropped.
- **Colours**: photo lightness and warmth from the mesh, first balanced per facing direction (the mesh photos are lit
  from one side), then smoothed and mapped to Tan / Dark Tan sandstone, Light / Dark Bluish Gray weathering, Sand Green
  lichen, Medium Nougat iron stains; moss/heath on the rock heads. No per-voxel photo colours.
- **Pond**: OSM polygon as Dark Blue tiles with Sand Blue ripples, reed/mud on the shore; streams as blue tiles.
- **Stairs** (`stairs`): an even flight from the ground to the viewing platform along a cell path chosen from the OSM
  steps and the rock heights (Treppenfels from the east, Grottenfels on its east side); support below, carved above,
  Light Bluish Gray tiles on the steps.
- **Bridge** (`bridge_cells`, `bridge_k`): one black 1 × 3 plate from the Treppenfels platform across the cleft to the
  Turmfels, resting with its studs on the Treppenfels top (stud-connected), black round plates as railing; the cleft
  under it (`cleft_cells`, floor k 46) is kept open.
- **Platforms**: railing posts (black round plates) on every other edge cell of the Grottenfels and Treppenfels tops.
- **Kreuzabnahme relief**: a 3-stud Tan panel with a Reddish Brown cross on the Grottenfels face next to the OSM node.
- **Forest**: laser canopy model, trunks ≥ 7 m and crowns ≥ 4 m from the rock columns, crowns cleared above paths,
  80 % of the autumn-coloured crowns (mesh flown in autumn) shown green.
- **bricks.py**: as Bruchhausen (deep terrain skin, global connectivity check, small vegetation islands dropped) plus a
  new **support-column pass**: every remaining floating island gets a 1 × 1 round column down to a grounded stud
  (≈ 150 round parts) → **0 parts without a stud path to the base**.

### Artistic additions (disclosed on the website)
Rock colours smoothed and reduced to sandstone/grey tones; stylised trees, mostly green; forest thinned at the rock
faces and above the paths; stairs simplified to an even flight (the real steps partly run inside clefts); bridge as a
1 × 3 plate, railings as posts; the relief only hinted at; kiosk as a block; plinth strata and pond ripples invented.

### Limitations / to check by hand
- At 2 m per stud the Höhenkammer, the grotto and the Wackelstein are not resolved; the bridge spans one stud.
- The stair and bridge cell paths are hand-picked in `config.json` for this grid; they must be re-chosen if the frame
  or scale changes.
  predate it. The information centre, Felsenwirt and car park lie east outside the model.
- The hero view looks across the forecourt from the north-east; the classic photo view across the pond is the
  `teich` render.

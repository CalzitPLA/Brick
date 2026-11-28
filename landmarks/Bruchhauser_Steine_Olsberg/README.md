# Bruchhauser Steine, Olsberg

<p align="center"><img src="../../docs/images/Bruchhauser_Steine_Olsberg/hero.jpg" width="900" alt="Bruchhauser Steine as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **120,141** | 1:260 | 176 × 180 × 76 cm | 2.1 m | Hochsauerland | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks; cluster environment: Python 3.11.2, NumPy 1.26.4, SciPy 1.10.1; pins in [`env/cluster.txt`](../../env/cluster.txt)).

## Rebuild

```sh
python -m brick show Bruchhauser_Steine_Olsberg
python -m brick build Bruchhauser_Steine_Olsberg ~/brick/Bruchhauser_Steine_Olsberg        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Bruchhauser_Steine_Olsberg/bornstein.jpg" width="440" alt="Bruchhauser Steine: bornstein"><br><sub>Bornstein</sub></td><td><img src="../../docs/images/Bruchhauser_Steine_Olsberg/feldstein.jpg" width="440" alt="Bruchhauser Steine: feldstein"><br><sub>Feldstein</sub></td></tr>
<tr><td><img src="../../docs/images/Bruchhauser_Steine_Olsberg/goldstein.jpg" width="440" alt="Bruchhauser Steine: goldstein"><br><sub>Goldstein</sub></td><td><img src="../../docs/images/Bruchhauser_Steine_Olsberg/overview.jpg" width="440" alt="Bruchhauser Steine: overview"><br><sub>Overview</sub></td></tr>
<tr><td><img src="../../docs/images/Bruchhauser_Steine_Olsberg/ravenstein.jpg" width="440" alt="Bruchhauser Steine: ravenstein"><br><sub>Ravenstein</sub></td><td><img src="../../docs/images/Bruchhauser_Steine_Olsberg/sued.jpg" width="440" alt="Bruchhauser Steine: sued"><br><sub>Sued</sub></td></tr>
<tr><td><img src="../../docs/images/Bruchhauser_Steine_Olsberg/top.jpg" width="440" alt="Bruchhauser Steine: top"><br><sub>From above</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_468_5685_1_nw_2021.tif`, `dgm1_32_468_5686_1_nw_2021.tif` |
| LoD2 buildings (CityGML) |  |
| 3D-Messdaten LiDAR | `3dm_32_468_5685_1_nw.laz`, `3dm_32_468_5686_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/area.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

29 files. Shared with [`brick/core`](../../brick/core): `crop_lidar.py`, `frame.py`, `ldraw_lib.py`, `lod2.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_crop.py`, `peek_model.py`, `preview.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `bricks.py`, `config.json`, `fetch_mesh.py`, `layer_guide.py`, `lidar_crop.py`, `lod2_raster.py`, `make_site.py`, `names_de.py`, `osm_to_json.py`, `palette.py`, `peek_rocks.py`, `peek_slices.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `voxelize.py`, `add_buildup_play.py`.

| Stage | Command |
|---|---|
| lidar_crop | `$PY pipeline/crop_lidar.py data/lidar/3dm_32_468_5685_1_nw.laz,data/lidar/3dm_32_468_5686_1_nw.laz cache/lidar_crop.npy 468000 5685545 468485 5686025` |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 468000 5685545 468485 5686025` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh cache/cloud.npz 468000 5685545 468485 5686025 40` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json cache/vox.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json cache/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,overview,top,feldstein,bornstein,ravenstein,goldstein,sued 128 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output` |
| play | `$PY pipeline/add_buildup_play.py --apply .` |

## How it is modelled

### Result
- **120,141 parts**, 58 part types in 18 colours (rocks 14.8k, hill and paths 54.0k, trees and bushes 47.0k,
  plinth and name plate 4.4k)
- **Scale 1 stud = 2.1 m (≈ 1:260)**, plate = 0.84 m, true vertical proportions; grid not rotated
- Footprint **220 × 225 studs = 176 × 180 cm** incl. plinth (name plate on the north side), height 238 plate layers
  = **76 cm** (block cut at 569.2 m; the hill falls from 756 m on the Feldstein to 570 m in the north-west corner)
- Model area 453.6 × 449.4 m: x 468015–468469, y 5685560–5686010 (EPSG:25832); centre 468242 / 5685785 =
  **51.32248 N, 8.54424 E**
- Rocks (OSM peaks, DGM/laser heights): Feldstein 756 m (summit cross: laser top 763.2 m, 10 plates above the rock),
  Goldstein 712 m, Ravenstein 701 m, Bornstein 700 m.
- Outputs in `output/`: `bruchhauser_steine_olsberg.ldr`, `parts_list.csv`, `layer_guide.pdf` (238 layers, German,
  builder on the north/name-plate side), `renders/` (hero, overview, top, feldstein, bornstein, ravenstein,
  goldstein, sued; 2400 × 1350), website `output/Bruchhauser_Steine_Olsberg/` +

### Normstation
The model does not fit the standard station (192 × 128 studs). At 220 × 225 studs it **needs an extended station of
4 × 4 sections (256 × 256 studs, 2048 × 2048 mm)** – the maximum. The standard field would need ≈ 3.6 m per stud,
at which the rocks lose their clefts and the cross; cropping would cut off one of the four rocks.

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S, `https://www.gis.nrw.de/geobasis/3D_mesh/SceneServer`): 265 leaf tiles for 468000–468485 /
  5685545–5686025 → `cache/cloud.npz` on mahler (34.9 M points, 2.5 M triangles). **Fixed a bug in
  `fetch_mesh.py`**: rotated node boxes were tested with the xy radius only, which skipped 43 tiles (a 40 m strip in
  the south); the test now uses the full 3D radius.
- DGM1 `dgm1_32_468_5685_1_nw_2021.tif`, `dgm1_32_468_5686_1_nw_2021.tif`; 3D-Messdaten `3dm_32_468_5685_1_nw.laz`,
  `3dm_32_468_5686_1_nw.laz` → `cache/lidar_crop.npy` (9.4 M points, 40 /m²). Big files live only on mahler in
  `~/acquise/Bruchhauser_Steine_Olsberg/cache/` (not pulled; keeps the laptop copy small).
- The rocks **are in DGM1** (classified as ground: DGM max 755.9 m on the Feldstein). LoD2 is not used.
- OSM: Overpass returned "at capacity" on all mirrors, so the area was read once from the OSM API
  (`data/osm/map.osm`, bbox 8.5330–8.5540 E / 51.3170–51.3275 N) and converted with `pipeline/osm_to_json.py`
  to `data/osm/area.json`: rock outlines (bare_rock ways), peaks, paths and stairs, summit fence, benches,
  boards, the reconstructed Celtic rampart (way 1198611357).
- Reference photos (comparison only): `work/ref/` from Wikimedia Commons.

### How the rocks are modelled (`pipeline/stylize.py`)
- **Rock zones**: DGM relief over a rock-free base slope (grey opening 41 × 41 cells + smoothing); components rising
  > 10 m, or > 4 m and touching an OSM bare_rock polygon, are rock (4 components, one per rock).
- **True 3D**: inside the rock zones every voxel comes from the solid ray casting of the photo mesh (`voxelize.py`,
  several hits per ray): DGM-solid voxels are carved where the mesh is clearly empty and no laser point lies, and
  mesh-solid voxels above the DGM are added next to laser ground/solid returns and below the local rock top (9.6k
  voxels added; nothing needed carving – at 2.1 m per stud the cliffs are near-vertical without real overhangs).
  Pieces not connected to the ground block are dropped.
- **Colours**: photo brightness and greenness smoothed over the rock surface (σ ≈ 5 m), then mapped to Dark /
  Light Bluish Gray porphyry with Sand Green lichen patches (coarse, constant per brick layer), and Olive / Dark
  Green / Dark Tan heath on green rock heads with a sprinkle of Dark Pink heather. No per-voxel photo colours.
- **Forest**: laser canopy model; trees ≥ 7 m get a trunk and a crown (broadleaf round, conifers as cones), younger
  growth becomes shrubs. Trunks stand ≥ 7 m from the rock columns, crowns ≥ 4 m; crowns are cleared above the hiking
  paths and stairs. Crowns are snapped to the 3-plate brick layers, solid inside and coloured like their rims; the
  trunk runs one brick layer into the crown so every crown has a stud path to the base.
- **Tourist details**: summit cross on the Feldstein at the laser maximum (10 plates, Reddish Brown, 1 × 3 crossbar),
  railing posts along the summit fence and the stairs, stairs as Light Bluish Gray tiles, forest paths in Tan/Dark
  Tan, 8 benches/picnic tables, 6 information boards, the reconstructed Celtic rampart as a 3-plate dry-stone wall,
  gold name plate BRUCHHAUSER STEINE on the north side.
- **bricks.py** changes: pillars every 16 studs; terrain/rock skin 6 plates deep (and under every trunk/bush) so the
  thin skin of the steep slope stays stud-connected; tree crowns not hollowed; a global stud-connectivity pass (same
  rule as `_tools/check_project.py`) drops small floating vegetation islands (3.9k parts: crown pieces cut off by the
  path aisles and the rock clearance). Remaining floating: 1,020 parts (0.8 %).

### Artistic additions (disclosed on the website)
Rock colours reduced to a few greys with lichen, moss and heath patches; heather hinted; stylised trees; forest thinned
at the rock faces and above the paths; simplified cross, railings, benches, boards and rampart; slate strata on the
cut faces.

### Limitations / to check by hand
- **120k parts is above the 90k guideline**: the subject is a forested hill of 454 × 449 m; every one of the 567
  trees is built, and the steep slope needs a stepped terrain skin (hill 54k, trees 47k). A smaller extent would cut
  off a rock; a coarser grid would lose the clefts and the cross.
- The information centre with the car park lies ≈ 240 m west of the model area and is not included.
- The summit cross is modelled from the laser height only (its form follows photos loosely); the railing is posts only.
- The `site_template.html` footer no longer says "privates, nicht-kommerzielles Projekt" (trademark line kept).

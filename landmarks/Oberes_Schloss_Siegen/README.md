# Oberes Schloss, Siegen

<p align="center"><img src="../../docs/images/Oberes_Schloss_Siegen/hero.jpg" width="900" alt="Oberes Schloss as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **95,258** | 1:100 | 163 × 162 × 58 cm | 0.8 m | Siegerland | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks, connect; cluster environment: Python 3.11.2, NumPy 1.26.4, SciPy 1.10.1; pins in [`env/cluster.txt`](../../env/cluster.txt)).

## Rebuild

```sh
python -m brick show Oberes_Schloss_Siegen
python -m brick build Oberes_Schloss_Siegen ~/brick/Oberes_Schloss_Siegen        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Oberes_Schloss_Siegen/nord.jpg" width="440" alt="Oberes Schloss: nord"><br><sub>Nord</sub></td><td><img src="../../docs/images/Oberes_Schloss_Siegen/ost.jpg" width="440" alt="Oberes Schloss: ost"><br><sub>Ost</sub></td></tr>
<tr><td><img src="../../docs/images/Oberes_Schloss_Siegen/overview.jpg" width="440" alt="Oberes Schloss: overview"><br><sub>Overview</sub></td><td><img src="../../docs/images/Oberes_Schloss_Siegen/schloss.jpg" width="440" alt="Oberes Schloss: schloss"><br><sub>Schloss</sub></td></tr>
<tr><td><img src="../../docs/images/Oberes_Schloss_Siegen/top.jpg" width="440" alt="Oberes Schloss: top"><br><sub>From above</sub></td><td><img src="../../docs/images/Oberes_Schloss_Siegen/turm.jpg" width="440" alt="Oberes Schloss: turm"><br><sub>Turm</sub></td></tr>
<tr><td><img src="../../docs/images/Oberes_Schloss_Siegen/west.jpg" width="440" alt="Oberes Schloss: west"><br><sub>West</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_431_5636_1_nw_2021.tif` |
| LoD2 buildings (CityGML) | `LoD2_32_431_5636_1_NW.gml` |
| 3D-Messdaten LiDAR | `3dm_32_431_5636_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/area.json.gz`, `osm/castle.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

26 files. Shared with [`brick/core`](../../brick/core): `crop_lidar.py`, `fetch_mesh.py`, `frame.py`, `layer_guide.py`, `ldraw_lib.py`, `lod2.py`, `lod2_raster.py`, `make_web.py`, `mesh_to_points.py`, `names_de.py`, `overview.py`, `palette.py`, `peek_crop.py`, `peek_model.py`, `preview.py`, `voxelize.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `bricks.py`, `config.json`, `make_site.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `fix_connectivity.py`, `add_buildup_play.py`.

| Stage | Command |
|---|---|
| lidar_crop | `$PY pipeline/crop_lidar.py data/lidar/3dm_32_431_5636_1_nw.laz work/lidar_crop.npy 431560 5636220 431940 5636580` |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 431560 5636220 431940 5636580` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 431560 5636220 431940 5636580 40` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json work/vox.npz` |
| lod2 | `$PY pipeline/lod2_raster.py pipeline/config.json work/lod2.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| connect | `$PY pipeline/fix_connectivity.py .` |
| render | `EXPOSURE=-0.15 $BLENDER -b --python pipeline/render_blender.py -- output hero,schloss,turm,overview,top,ost,nord,west 128 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output && rm -rf output/Oberes_Schloss_Siegen && mv output/website output/Oberes_Schloss_Siegen` |
| play | `$PY pipeline/add_buildup_play.py --apply .` |

## How it is modelled

### Result (polished 2026-11-28; the first version's renders are in `work/renders_v1/`)
- **95,258 parts**, 64 part types in 16 colours (v1: 115,540; 93,784 before the connectivity pass)
- **Scale 1 stud = 0.8 m (1:100)**, plate = 0.32 m; grid **turned 14°** (frame origin 431768 / 5636434) so the walls of
  the main wing and the west building run straight along the studs; the Grafenhaus lies at 45° (regular zigzag)
- Footprint 204 × 202 studs = **163 × 162 cm** (incl. plinth margins), height 180 plate layers = **58 cm**
- Model area 160 × 152 m around 431772 / 5636438 (EPSG:25832) = **50.87559 N, 8.03025 E**; block cut at 283 m
  (Schlosshof ~308 m, Burgstraße ~285 m); tower: block eave 323.6 m, hood to 329 m, lantern to 332 m, cap 334 m,
  finial 338.5 m (= laser max, weather vane)
- Outputs in `output/`: `oberes_schloss_siegen.ldr`, `parts_list.csv`, `layer_guide.pdf` (180 layers, German),
  `renders/` (hero = courtyard from the south-west, schloss, turm, ost, nord = old-town side, west, overview, top;
  2400 × 1350), website `output/Oberes_Schloss_Siegen/` + `output/oberes_schloss_siegen_website.zip` (with the

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S) for bbox 431560–431940 / 5636220–5636580 → `work/cloud.npz` (17 M points) → colours
- LoD2 `LoD2_32_431_5636_1_NW.gml`, DGM1 `dgm1_32_431_5636_1_nw_2021.tif`, 3D-Messdaten `3dm_32_431_5636_1_nw.laz`
  → `work/lidar_crop.npy` (1.88 M points, 13.7 /m²). Same 1-km tile as Nikolaikirche/Unteres Schloss; on mahler the
  tiles are hard links to the Unteres_Schloss_Siegen copies (only the DGM tile is local).
- OSM: castle way 43223249 and the other `historic=castle` ways (`data/osm/castle.json`), everything in
  50.8735–50.8780 N / 8.0255–8.0335 E (`data/osm/area.json`: buildings, walls/city walls, courtyard square 1584148509,
  park, paths, roads).
- Reference photos (comparison only): `work/ref/` from Wikimedia Commons.

### How the castle is modelled (`pipeline/stylize.py`, parameters in `config.json` → `castle`)
- Castle footprints = the straight OSM outlines (stone 43223249, 319031308, 319031309, 143484213; slate 249176516;
  plaster 249176499, 43223939), other buildings from the laser mask.
- Roofs: the LoD2 roof of the main block is a generalised flat box (type 1000), so every castle building gets a
  the laser points within 3.6 m of the walls, one ridge height per building (97th percentile of the laser). Fit
  Context buildings: LoD2 roof where sloped and within 0.8 m of the laser (7 of 8), else the laser roof median-filtered.
  Slate roofs one tone (Dark Bluish Grey) with cheese slopes on the steps.
- Tower: a square slate-clad block (turned 40° in the world, half-width 6.4 m, inside the OSM outline) up to the eave
  323.6 m with a white cornice; the wings hip down against it, so its silver-grey shaft shows above them. Welsche Haube
  from the laser profile on a squircle plan, 3 × 3 lantern with four red clock faces, slate cap, gold finial.
- Façades: uniform per material – masonry Dark Tan (stone buildings, fortress walls, Grafenhaus ground storey), slate
  Dark Bluish Grey (Grafenhaus upper storeys), Light Bluish Grey (tower block), white plaster (buildings on the north
  slope), context very light grey. Windows 1 × 6 plates on a 4-stud (3.2 m) axis, storeys of 3.6 m from 308 m, with
  Tan surrounds on masonry and white frames on slate; on the 45° Grafenhaus walls every second stud of the diagonal.
  White eave cornices, dormers on every second axis in the second roof row.
- Ground: courtyard grey setts with a 6-stud joint grid, park paths tan gravel, steep banks/retaining walls grey.
- Trees from the LiDAR CHM (77 of 115 kept): left out within 10 m of the castle, in the courtyard and in three view
  cones (courtyard/south-west 45 m, east 22 m, north 20 m). `bricks.py`: hidden shell, layer-regular bricks, pillars.

### Artistic additions (disclosed on the website)
- Windows with surrounds, cornices, dormers; lantern with clock faces, cap and finial after photos; regularised window
  axes and storeys; smoothed hip roofs (chimneys left out); simplified tower block; trees in the courtyard and in
  front of the main façades removed, the rest stylised; context buildings in light grey; assumed 1 m parapets where
  walls have no laser points; rock strata on the cut faces.

### Limitations / to check by hand
- 95.3k parts is slightly above the 20k–90k guideline (trees and bushes are still the largest group).
- Buildability: `_tools/fix_connectivity.py` (2026-11-28) gives every part a stud path to the plinth (checker 0 floating,
  before 36.1 %): 1,204 hidden bridging plates and 360 support columns (1x1x5 / 1x1x3 / 1x1 bricks in dark bluish gray
  inside the hollow hill and buildings), trunks of round reddish-brown bricks extended up into the crowns, 1,613 parts
  of tiny foliage islands dropped. Log: `work/fix_connectivity.log`, originals in `work/connectivity_backup_*`.
- Normstation: the extent stays 204 × 202 studs (163 × 162 cm); it does not fit the standard station (192 × 128
  studs) and needs an extended station of 4 × 4 sections (256 × 256 studs).
- The Grafenhaus runs at 45° to the grid: its walls and roof are a regular zigzag, fewer windows than on the photos.
- The hood is a stepped squircle dome; the stair turret at the wing junction and the Alte Kapelle are not modelled
  separately. The tower block is plain (no windows), the courtyard-side arched ground-floor windows are not shown.
- The Großer Krebs and the other batteries are built from DGM terrain + OSM wall lines, not as separate towers.
- The south half of the Schlosspark (with the bunkers) and the Nikolaikirche/old town core lie outside the model area.

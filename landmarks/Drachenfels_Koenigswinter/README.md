# Drachenfels & Drachenfelsbahn, Königswinter

<p align="center"><img src="../../docs/images/Drachenfels_Koenigswinter/hero.jpg" width="900" alt="Drachenfels & Drachenfelsbahn as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **67,138** | 1:625 | 154 × 102 × 48 cm | 5.0 m | Siebengebirge | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks; cluster environment: Python 3.11.2, NumPy 1.26.4, SciPy 1.10.1; pins in [`env/cluster.txt`](../../env/cluster.txt)).

## Rebuild

```sh
python -m brick show Drachenfels_Koenigswinter
python -m brick build Drachenfels_Koenigswinter ~/brick/Drachenfels_Koenigswinter        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Drachenfels_Koenigswinter/bahn.jpg" width="440" alt="Drachenfels & Drachenfelsbahn: bahn"><br><sub>Bahn</sub></td><td><img src="../../docs/images/Drachenfels_Koenigswinter/bergstation.jpg" width="440" alt="Drachenfels & Drachenfelsbahn: bergstation"><br><sub>Bergstation</sub></td></tr>
<tr><td><img src="../../docs/images/Drachenfels_Koenigswinter/burg.jpg" width="440" alt="Drachenfels & Drachenfelsbahn: burg"><br><sub>Burg</sub></td><td><img src="../../docs/images/Drachenfels_Koenigswinter/gipfel.jpg" width="440" alt="Drachenfels & Drachenfelsbahn: gipfel"><br><sub>Gipfel</sub></td></tr>
<tr><td><img src="../../docs/images/Drachenfels_Koenigswinter/mittelstation.jpg" width="440" alt="Drachenfels & Drachenfelsbahn: mittelstation"><br><sub>Mittelstation</sub></td><td><img src="../../docs/images/Drachenfels_Koenigswinter/overview.jpg" width="440" alt="Drachenfels & Drachenfelsbahn: overview"><br><sub>Overview</sub></td></tr>
<tr><td><img src="../../docs/images/Drachenfels_Koenigswinter/rhein.jpg" width="440" alt="Drachenfels & Drachenfelsbahn: rhein"><br><sub>Rhein</sub></td><td><img src="../../docs/images/Drachenfels_Koenigswinter/top.jpg" width="440" alt="Drachenfels & Drachenfelsbahn: top"><br><sub>From above</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_372_5613_1_nw_2021.tif`, `dgm1_32_372_5614_1_nw_2021.tif`, `dgm1_32_373_5613_1_nw_2021.tif`, `dgm1_32_373_5614_1_nw_2021.tif` |
| LoD2 buildings (CityGML) | `LoD2_32_372_5614_1_NW.gml`, `LoD2_32_373_5613_1_NW.gml`, `LoD2_32_373_5614_1_NW.gml` |
| 3D-Messdaten LiDAR |  |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/area.json.gz`, `osm/drachen.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

28 files. Shared with [`brick/core`](../../brick/core): `frame.py`, `ldraw_lib.py`, `lod2.py`, `lod2_raster.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_model.py`, `preview.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `bricks.py`, `config.json`, `crop_lidar.py`, `fetch_mesh.py`, `get_data.sh`, `layer_guide.py`, `lidar_cols.py`, `make_site.py`, `names_de.py`, `palette.py`, `peek_crop.py`, `render_blender.py`, `run_all.sh`, `site_config.json`, `site_template.html`, `stylize.py`, `voxelize.py`, `add_buildup_play.py`.

| Stage | Command |
|---|---|
| lidar_crop | `$PY pipeline/crop_lidar.py pipeline/config.json data/lidar_crop.npy 8` |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 372800 5613750 373775 5614890 20` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh data/cloud.npz 372800 5613750 373775 5614890 4` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json work/vox.npz` |
| lod2 | `$PY pipeline/lod2_raster.py pipeline/config.json work/lod2.npz` |
| step | `$PY pipeline/lidar_cols.py pipeline/config.json work/vox.npz work/lidar_cols.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,bahn,gipfel,bergstation,burg,mittelstation,rhein,overview,top 128 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output` |
| play | `$PY pipeline/add_buildup_play.py --apply .` |

## How it is modelled

### Result
- **67,138 parts**, 60 part types in 15 colours (44,269 terrain incl. track and trains, 19,686 trees,
  837 ruin + buildings, 2,346 plinth with name plate)
- **Scale 1 stud = 5 m (approx. 1:625)**, grid rotated −65° (long side along the Rhine bank and the upper railway),
  origin = summit 373515 E / 5614121 N (EPSG:25832), model area u −750…+190 m, v −410…+170 m (940 × 580 m)
- Footprint **192 × 128 studs = 153.6 × 102.4 cm incl. plinth = exactly the standard building station
  (Normstation, 3 × 2 sections of 64 × 64 studs)**; height 151 plate layers = **48.3 cm** (plinth 6 layers, base at
  50 m above sea level, summit ruin up to 340.6 m)
- Model centre: 50.66696 N, 7.20695 E
- Outputs in `output/`: `drachenfels_koenigswinter.ldr`, `parts_list.csv`, `layer_guide.pdf` (151 layers, German),
  `renders/` (hero, bahn, gipfel, bergstation, burg, mittelstation, rhein, overview, top; 2400 × 1350),
  website `output/Drachenfels_Koenigswinter/` + `output/drachenfels_koenigswinter_website.zip`,

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- DGM1 2021 tiles 372_5613/5614, 373_5613/5614 (`data/dgm1`, 1 m) → terrain
- 3D-Messdaten LAZ 372_5614, 373_5613, 373_5614 (cluster only, `data/lidar`); cropped to the rotated model area
  (`data/lidar_crop.npy`, 13 M points, 23 pts/m²) and reduced to per-stud statistics (`work/lidar_cols.npz`):
  canopy heights (veg returns), masonry heights (class 20 single returns), bridge deck (class 17) for the viaduct
- 3D-Mesh NRW I3S, tree depth 20 (288 nodes, half size ~39 m; enough for colours at 5 m/stud) → colours
- LoD2 CityGML 372_5614, 373_5613, 373_5614 → Drachenburg, Vorburg, plateau house + glass cube, other houses.
  The LoD2 parts `DENW46AL1000YHwx` (whole summit ruin as one 114 × 128 m "Mischform" block) and
  `DENW46AL1000WnyU` (keep as a gabled house) are ignored; the ruin comes from LiDAR masonry instead.
- OSM (`data/osm/area.json`, `drachen.json`): Drachenfelsbahn ways (incl. viaduct way 26378209), platforms, roads,
  paths, plateau area, vineyard, cliffs, ruin outline (relation 11198453), Drachenburg outline (way 118449146)

### How the landscape is modelled (`pipeline/stylize.py`)
- Terrain = DGM1 at stud centres, 1 plate = 2 m; top two layers coloured (meadow, forest floor, light rock on
  cliffs/steep faces, paved plateau, roads, paths); cut faces with invented strata.
- Railway: OSM track rasterised to one stud, ordered by distance from the Bergstation; heights from DGM1 (bridge
  class 17 points on the viaduct) fitted to a monotonic profile (isotonic regression), track = black tiles, track bed
  beside it light ballast tiles, bridges as masonry with one arch. Platforms at track level.
- Trains: Doppel-ET (2 × 3 studs) at the Bergstation, one ET (3 studs) at the Mittelstation passing loop; green
  body, black window band, very light grey roof (livery after photos; Wikipedia: "Hausfarben von 4711").
- Buildings: LoD2 occupancy, roofs raised to the LiDAR roof where dense; one facade and one roof colour per
  building (median photo colour, Drachenburg ensemble fixed to light stone + slate after the photo); window rows;
  Drachenburg main tower as 2 × 2 shaft + spire to the LiDAR maximum (252.4 m), two turrets to 243.6 / 236.1 m.
- Ruin: LiDAR masonry columns inside the OSM ruin outline (dilated 10 m), heights from 90th percentile / maximum
  (keep remnant to 340.6 m), rubble stone colours and broken wall tops.
- Forest: canopy from LiDAR; ~1,650 individual trees (tree tops + Voronoi segments ≤ 13 m radius), each with one
  colour from the photo, a flat crown base (≥ 2 plates of foliage) and one trunk → every crown has a stud path.

### Buildability (`pipeline/bricks.py`)
Hollow interior with pillar grid every 12 studs; every column reaches 4 plates below its lowest neighbour's surface
so the skin overlaps; after packing a union-find over stud contacts finds parts without a path to the base:
tiny tree islands are dropped, larger ones get an extra trunk/support column (8 passes). Result: `_tools/check_project.py`
reports all 67,138 parts connected to layer 0 through studs.

### Artistic additions (disclosed on the website)
Stylised trains (1 stud wide, 3 studs per car), railway corridor wider than real with light ballast, trees cleared
next to Drachenburg, ruin, plateau and track, regular window rows, the viaduct arch, simplified vine rows, invented
rock strata on the cut faces, stylised trees; roofs and towers on a 5 m grid.

### Limitations / to check by hand
- At 1:625 the ruin is a few studs wide and the railcars are 1 stud wide: recognisable, but small; the close-up
  renders (bergstation, mittelstation, burg) show them best. The track is hidden by the summit in the hero view.
- The lower railway (Talstation, Nibelungenhalle) lies outside the model (track leaves at the left edge, ~159 m).
- Plateau buildings: house and glass cube are taken from LoD2 roof types (flat = glass); their shapes are coarse.
- The task named "Bergbahnen im Siebengebirge AG"; the imprint says GmbH (used in the contacts).

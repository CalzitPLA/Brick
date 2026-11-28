# Markt und Beethoven-Haus, Bonn

<p align="center"><img src="../../docs/images/Bonn_Markt_Beethoven/hero.jpg" width="900" alt="Markt und Beethoven-Haus as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **70,364** | 1:100 | 190 × 154 × 38 cm | 0.8 m | Rheinland | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, compose, bricks; cluster environment: Python 3.11.2, NumPy 1.26.4, SciPy 1.10.1; pins in [`env/cluster.txt`](../../env/cluster.txt)).

## Rebuild

```sh
python -m brick show Bonn_Markt_Beethoven
python -m brick build Bonn_Markt_Beethoven ~/brick/Bonn_Markt_Beethoven        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Bonn_Markt_Beethoven/beethovenhaus.jpg" width="440" alt="Markt und Beethoven-Haus: beethovenhaus"><br><sub>Beethovenhaus</sub></td><td><img src="../../docs/images/Bonn_Markt_Beethoven/brunnen.jpg" width="440" alt="Markt und Beethoven-Haus: brunnen"><br><sub>Brunnen</sub></td></tr>
<tr><td><img src="../../docs/images/Bonn_Markt_Beethoven/diorama.jpg" width="440" alt="Markt und Beethoven-Haus: diorama"><br><sub>Diorama</sub></td><td><img src="../../docs/images/Bonn_Markt_Beethoven/overview.jpg" width="440" alt="Markt und Beethoven-Haus: overview"><br><sub>Overview</sub></td></tr>
<tr><td><img src="../../docs/images/Bonn_Markt_Beethoven/rathaus.jpg" width="440" alt="Markt und Beethoven-Haus: rathaus"><br><sub>Rathaus</sub></td><td><img src="../../docs/images/Bonn_Markt_Beethoven/top.jpg" width="440" alt="Markt und Beethoven-Haus: top"><br><sub>From above</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_365_5622_1_nw_2021.tif`, `dgm1_32_366_5622_1_nw_2021.tif` |
| LoD2 buildings (CityGML) | `LoD2_32_365_5622_1_NW.gml`, `LoD2_32_366_5622_1_NW.gml` |
| 3D-Messdaten LiDAR | `3dm_32_365_5622_1_nw.laz`, `3dm_32_366_5622_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/area.json.gz`, `osm/area_skel.json.gz`, `osm/named.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

34 files. Shared with [`brick/core`](../../brick/core): `crop_lidar.py`, `fetch_mesh.py`, `frame.py`, `layer_guide.py`, `ldraw_lib.py`, `lod2.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_crop.py`, `peek_model.py`, `preview.py`, `voxelize.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `bricks.py`, `compose.py`, `config.json`, `config_A.json`, `config_B.json`, `frame_plot.py`, `islands.py`, `lod2_raster.py`, `make_site.py`, `names_de.py`, `osm_overview.py`, `palette.py`, `probe.py`, `probe_lod2.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `stylize_bonn.py`, `add_buildup_play.py`.

| Stage | Command |
|---|---|
| lidar_crop | `$PY pipeline/crop_lidar.py data/lidar/3dm_32_365_5622_1_nw.laz,data/lidar/3dm_32_366_5622_1_nw.laz work/lidar_crop.npy 365950 5622010 366210 5622340` |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 365950 5622010 366210 5622340` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 365950 5622010 366210 5622340 40` |
| voxelize | `for P in A B; do $PY pipeline/voxelize.py pipeline/config_$P.json work/vox_$P.npz; $PY pipeline/lod2_raster.py pipeline/config_$P.json work/lod2_$P.npz; done` |
| stylize | `for P in A B; do $PY pipeline/stylize_bonn.py pipeline/config_$P.json work/vox_$P.npz work/model_$P.npz; done` |
| compose | `$PY pipeline/compose.py pipeline/config.json work/model_A.npz work/model_B.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,rathaus,beethovenhaus,diorama,brunnen,overview,top 128 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output && rm -rf output/Bonn_Markt_Beethoven && mv output/website output/Bonn_Markt_Beethoven` |
| play | `$PY pipeline/add_buildup_play.py --apply .` |

## How it is modelled

### Result
- **70,364 parts**, 62 part types in 18 colours (incl. Bright Pink for the Beethoven-Haus, Pearl Gold for railing,
  capitals, shells, crest and the obelisk tip)
- **Scale 1 stud = 0.8 m (1:100)**, plate = 0.32 m
- **Two-part diorama on one L-shaped plinth**, footprint 237 × 192 studs = **190 × 154 cm**, height 119 plates = **38 cm**
  (flagpole; roofs ~27 cm). Plinth 6 plates, gold 5×7 letters „BONN · ALTES RATHAUS“ and „BEETHOVEN“ on the west edge.
  - Part A, Markt: frame x0 366142 / y0 5622080, rotated −29.8° (Rathaus facade), u −152…28, v −48…48 m
    (180 × 96 m = 225 × 120 studs); centre 366088 / 5622111 = **50.73533 N, 7.10230 E**
  - Part B, Bonngasse: frame x0 366010 / y0 5622285, rotated −1.5° (house fronts), u −10…42, v −27…25 m
    (52 × 52 m = 65 × 65 studs); centre 366026 / 5622284 = 50.73687 N, 7.10136 E
  - Part B sits behind the west end of part A (3-stud gap). Both main facades (Rathaus, Beethoven-Haus) face west,
    the side with the name plates.
- **Why two parts:** Rathaus and Beethoven-Haus are ~240 m apart (NW–N via the Bonngasse); one rectangle at 1:100
  would be ~2.0 × 2.8 m, and at a scale small enough to fit (1:156 or less) the 26 m Rathaus facade and the 7 m
  birthplace would no longer read. The stretch of the Bonngasse between them (Friedrichstraße–Markt) is left out, and
  Part B stops at the street in front of the Beethoven-Haus (the houses opposite would hide its facade).
- **Normstation:** 237 × 192 studs does not fit the standard station (192 × 128). It needs an **extended station
  256 × 192 (4 × 3 sections of 64 × 64 studs)**; the L-shape leaves the top-right 2 × 1 sections of that field empty
  (Part B with its margins covers only the west 77 studs of the top 70-stud strip). A 192 × 128 version would need ~1.25 m per stud.
- Floating-parts check (rule of `_tools/check_project.py`): 1,872 of 70,364 parts (2.7 %) have no stud path to the
  base, largest island 36 parts (a wall piece behind the Beethoven-Haus); checker result: 0 FAIL, 2 WARN.
- Outputs in `output/`: `bonn_markt_beethoven.ldr`, `parts_list.csv`, `layer_guide.pdf` (119 layers, German),
  `renders/` (hero, rathaus, beethovenhaus, diorama, brunnen, overview, top; 2400 × 1350),

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S, 72 leaf nodes, bbox 365950–366210 / 5622010–5622340) → plaster and roof colours
- LoD2 `LoD2_32_365_5622_1_NW.gml`, `LoD2_32_366_5622_1_NW.gml` → footprints and roof faces
- DGM1 `dgm1_32_365_5622_1_nw_2021.tif`, `dgm1_32_366_5622_1_nw_2021.tif`
- 3D-Messdaten `3dm_32_365_5622_1_nw.laz`, `3dm_32_366_5622_1_nw.laz` → `work/lidar_crop.npy` (0.98 M points in the bbox)
- OSM (`data/osm/area.json`, converted from an Overpass `out body; >; out skel` fetch, `area_skel.json`; `named.json`):
  Rathaus relation 2005484, Beethoven-Haus way 123651444, Marktbrunnen way 566652810, Im Mohren 170939638.
- Tiles live on mahler in ~/acquise/Bonn_Markt_Beethoven/data (not copied back, except OSM).
- Reference photos (comparison only, not published): Wikimedia Commons, in `work/ref/`.

### How it is modelled (`pipeline/stylize_bonn.py`, per part; `compose.py` joins them)
- Footprints: OSM houses (one id per house, relations included) ∪ LoD2 coverage ≥ 50 %; buildings < 50 % inside a
  frame are dropped. Roofs: every LoD2 roof face is refitted to the single-return class-20 laser points on it
  (robust least squares; near-flat faces levelled; faces with few points keep the LoD2 plane shifted by the median
  offset); patches ≥ 15 columns where the laser differs > 1.5 m (higher) / 2.5 m (lower) take the laser height;
  chimney spikes flattened; 3×3 nan-median per building (not on the Rathaus). Steep mansard slopes above the LoD2
  eave become roof. Party walls above lower neighbours get no windows.
- One plaster colour per house: median Lab of the brighter half of its facade samples in the photo mesh, white-balanced
  against all houses of the part, snapped to White / Very Light Bluish Gray / Light Bluish Gray / Tan / Light Yellow /
  Light Nougat (reddish → Light Nougat / Sand Red / Dark Red, never chosen here). Overrides after photos: Rathaus,
  Beethoven-Haus (Bright Pink), Bonngasse 18 „Im Mohren“ (Tan), Bonngasse 22 (Light Nougat). Roofs slate (DBG with
  a few black slates), flat roofs LBG.
- Windows: per facade run of one house, upper windows 1 stud × 5 plates on a 3-stud (2.4 m) axis, centred on the
  run, white (or LBG) sill and lintel; shop windows on the ground floor between 1-stud pillars; dormers above every
  second window axis.
  VLBG axis fields, rusticated ground floor, piano nobile windows 10 plates with white sill/hood and gold shell, square
  second-floor windows, clock cartouche over the central door, white cornice with gold capitals, mansard windows
  (white sill and head), crest 6 × 12 (gold/white/black/red) on the cornice in front of the mansard, double flight of
  steps (landing 3 × 6 at 4.2 m, flights 6 studs each side, black + gold railing, arched door under the landing),
  flagpole 1×1 round white to 92.8 m (laser maximum) with a gold cone.
- Marktbrunnen at its laser position: 1 m stone ring, sand-blue water, 3×3 pedestal (3.8 m), 2×2 then 1×1 shaft,
  gold cone at 71.6 m (laser maximum of the obelisk).
- Beethoven-Haus (8-stud front): Bright Pink; upper floors „S W W P P W W S“ (green shutters, window pairs with VLBG
  sill/lintel); ground floor grey frames, closed green shutter (2 studs) and the green door (2 studs); one dormer.
- Terrain: DGM1 smoothed on open ground (σ 2.5 studs), grey setts (LBG, 1 % DBG), lawn from the mesh hue in gardens;
  cut faces: dark-brown soil, then Dark Tan / Tan / DBG bands. Trees from the laser CHM; none within 7 m of the
  Rathaus and Beethoven-Haus, none in the view cone in front of the Rathaus, no thin trees against facades
  (5 trees remain).
- bricks.py addition: in columns with a building or tree, hidden layers between the plinth and the lowest kept voxel
  are kept (support), and stylize turns tiles with something on top into plates.

### Artistic additions (disclosed on the website)
Two cut-outs (Bonngasse middle and the houses opposite the Beethoven-Haus left out); window grid, shop windows, sills,
lintels, dormers, pilasters, cornice, gold capitals and shells, clock, steps and railing, crest, mansard windows,
flagpole without flag, shutters and doors after photos; fountain basin and obelisk shape; sand-blue water; plaster
colours rounded; market stalls omitted; trees in front of the Rathaus removed; soil strata on the cut faces.

### Limitations / to check by hand
- The task mentioned a roof turret on the Rathaus: photos (Commons 2016) and the laser scan show no Dachreiter, only
  the crest and a flagpole on the ridge, so none was built.
- The photo mesh is poor on narrow-street facades; most plaster colours come out white/grey/beige. Only the four
  houses named above follow photos. The yellow „Apotheke“ house on the Markt (photo) is not identified by address.
- Roof shapes are stepped on the 0.8 m grid; complex modern roofs (department-store blocks NW of the Markt) look busy.
- 2.7 % of the parts (largest island 36 parts, wall/roof pieces) have no stud path to the base by the checker's rule
  (bricks.py only checks local contact); no building piece > 100 parts floats.
- Rathaus window axes, storey heights and the stair geometry are regularised from photos, not measured; the crest is
  a free design in its colours.

# Hohenzollernbrücke, Köln

<p align="center"><img src="../../docs/images/Koeln_Hohenzollernbruecke/hero.jpg" width="900" alt="Hohenzollernbrücke as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **23,216** | 1:250 | 205 × 102 × 21 cm | 2.0 m | Rheinland | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks, connect; cluster environment: Python 3.11.2, NumPy 1.26.4, SciPy 1.10.1; pins in [`env/cluster.txt`](../../env/cluster.txt)).

## Rebuild

```sh
python -m brick show Koeln_Hohenzollernbruecke
python -m brick build Koeln_Hohenzollernbruecke ~/brick/Koeln_Hohenzollernbruecke        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Koeln_Hohenzollernbruecke/bogen.jpg" width="440" alt="Hohenzollernbrücke: bogen"><br><sub>Bogen</sub></td><td><img src="../../docs/images/Koeln_Hohenzollernbruecke/deutz.jpg" width="440" alt="Hohenzollernbrücke: deutz"><br><sub>Deutz</sub></td></tr>
<tr><td><img src="../../docs/images/Koeln_Hohenzollernbruecke/overview.jpg" width="440" alt="Hohenzollernbrücke: overview"><br><sub>Overview</sub></td><td><img src="../../docs/images/Koeln_Hohenzollernbruecke/reiter.jpg" width="440" alt="Hohenzollernbrücke: reiter"><br><sub>Reiter</sub></td></tr>
<tr><td><img src="../../docs/images/Koeln_Hohenzollernbruecke/schloesser.jpg" width="440" alt="Hohenzollernbrücke: schloesser"><br><sub>Schloesser</sub></td><td><img src="../../docs/images/Koeln_Hohenzollernbruecke/top.jpg" width="440" alt="Hohenzollernbrücke: top"><br><sub>From above</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_356_5645_1_nw_2022.tif`, `dgm1_32_357_5645_1_nw_2022.tif` |
| LoD2 buildings (CityGML) |  |
| 3D-Messdaten LiDAR | `3dm_32_356_5645_1_nw.laz`, `3dm_32_357_5645_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/area.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

26 files. Shared with [`brick/core`](../../brick/core): `crop_lidar.py`, `frame.py`, `ldraw_lib.py`, `lod2.py`, `lod2_raster.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_crop.py`, `preview.py`, `voxelize.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `bricks.py`, `config.json`, `fetch_mesh.py`, `layer_guide.py`, `make_site.py`, `names_de.py`, `palette.py`, `peek_model.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `fix_connectivity.py`, `add_buildup_play.py`.

| Stage | Command |
|---|---|
| lidar_crop | `$PY pipeline/crop_lidar.py data/lidar/3dm_32_356_5645_1_nw.laz,data/lidar/3dm_32_357_5645_1_nw.laz data/lidar_crop.npy 356790 5645120 357375 5645445` |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 356805 5645140 357360 5645425` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh data/cloud.npz 356815 5645148 357350 5645418 16` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json work/vox.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| connect | `$PY pipeline/fix_connectivity.py .` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,overview,top,schloesser,reiter,bogen,deutz 128 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output && mv output/website output/Koeln_Hohenzollernbruecke` |
| play | `$PY pipeline/add_buildup_play.py --apply .` |

## How it is modelled

### Result
- **23,216 parts**, 26 colours (8,149 bridge, piers, trains, ships, statues, locks; 10,536 terrain + Rhine; 2,547 trees;
  1,984 plinth). The part count is low for the footprint because two thirds of the area is river (two plates of water tiles
  on a hollow plinth).
- **Scale 1:250 (1 stud = 2.0 m, plate = 0.8 m)**. 1:150 (the truss scale of the Müngsten model) would need 333 studs for
  the arches alone; 1:250 is the largest scale at which the whole bridge plus the statues at both ends fits 256 studs.
- Grid rotated **−2.0°** (`pipeline/frame.py`), origin = centre of the middle arch between the river piers,
  357079.00 / 5645282.07 (EPSG:25832) = **50.94143 N, 6.96568 E**; u along the bridge (Altstadt −u, Deutz +u), v across
  (front = south = −v: love locks, Rheinboulevard, name plate)
- Model area 504 × 232 m (u ±252, v −117…+115)
- Footprint **256 × 128 studs = 204.8 × 102.4 cm incl. plinth = 4 × 2 sections of 64 × 64 studs. This needs an extended
  Normstation (4 × 2 sections) instead of the standard 3 × 2 (192 × 128)**; it stays within the 256 × 192 limit.
  Height 65 plate layers ≈ 21 cm (block cut at 37.6 m, Rhine 39.2 m, deck 54.2 m, middle arch 84.1 m).
- Outputs: `output/koeln_hohenzollernbruecke.ldr`, `parts_list.csv`, `layer_guide.pdf` (65 layers, German),
  `renders/` (hero, overview, top, schloesser, reiter, bogen, deutz; 2400 × 1350), website `output/Koeln_Hohenzollernbruecke/`

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- DGM1 `dgm1_32_356_5645_1_nw_2022.tif`, `dgm1_32_357_5645_1_nw_2022.tif` (mahler only) → banks and ramps
- 3D-Messdaten `3dm_32_356_5645_1_nw.laz`, `3dm_32_357_5645_1_nw.laz` (mahler only) → `data/lidar_crop.npy` (1.3 M points,
  ~7 pts/m², mahler only): bridge geometry (`work/ana_bridge.py`, plots `work/ana_side.png`, `work/ana_cross.png`,
  points `work/bridge_pts.npz`), statue heights, tree CHM, building heights
- 3D-Mesh NRW I3S (163 leaves, `_tools/fetch_mesh.py`; `check_mesh_coverage.py`: 144 needed, 0 missing) → colours
  (steel: median of up-facing samples on the top chords 130/144/145 → Light Bluish Gray by CIELAB distance; piers Dark
  Bluish Gray), the moored ships at the Altstadt landing stages (mesh solids on the water)
- LoD2: not used (no bridge in it; the few buildings in the frame are LiDAR-height blocks)
- OSM `data/osm/area.json` (Overpass, route/boundary relations stripped): bridge outline 258521129, fences 256156997 (south,
  love_locks) / 256157138 (north), statues 1051286498 (Wilhelm II.), 3656972154 (Friedrich III.), 3656972156 (Friedrich
  Wilhelm IV.), way 375760757 (unnamed fourth statue), Rhine (natural=water), paths, plazas, Rheinboulevard bleachers
  360111604, railway lines on the ramps, buildings 176387719 / 361209249
- Measured geometry (`pipeline/config.json` "bridge"; u relative to the frame origin):
  top chords z = a − b (u − c)²: west 74.78 / 0.003492 / −145.1, middle 84.09 / 0.003065 / 0.16, east 74.77 / 0.003269 / 147.55
  (rms 1–3 cm on the 98th-percentile profile); lower chords west 69.9 / 0.0042, middle 78.6 / 0.00355, east 70.0 / 0.0040
  (meeting the deck near the arch ends); arch ends −206.5 / −85.0 / +84.7 / +210.5 m (river piers at −84.5 / +84.8,
  9 m long, −24…+25 m across); six truss planes at v = −14.3, −5.2, −3.0, 6.0, 8.0, 17.6 m (three bridges);
  tracks at −12.3/−8.4, −1.1/2.6, 10.3/13.7 (OSM); deck top 54.2 m, walkways 54.6 m; Rhine 39.2 m (laser class 9)

### How the bridge is built (`pipeline/stylize.py`)
- Deck: three plates over the full width (south railing to north railing, 44 m), resting on the two river piers and the
  abutments; tiles on top: dark tan ballast inside the three bridges, dark grey track bands, light grey walkways.
- Six truss planes (cells snapped to the 2 m grid; the plane pair at 6.0 / 8.0 m becomes two adjacent studs), each with a
  two-plate tie band along the deck, per stud column a top-chord and a bottom-chord band (thickness ≥ slope step + 1 plate,
  so neighbouring columns overlap), a Warren web (apex at the top chord, ~10 m panels: 12 / 16 / 12), hangers from the
  bottom-chord panel points down to the tie, end posts at the arch ends, wind bracing (one plate across all six planes on
  top of the chords at every web apex higher than 63.5 m). All members are stud-connected voxel lines (`seg()`).
- Love locks: the south fence cell (v −16 m), three plates of 1 × 1/1 × 2 plates in random lock colours (brass, red, tan,
  silver, dark red, blue, pink, yellow, …) under a steel top rail.
- Statues: OSM position, pedestal (3 × 2 studs, tan, light top) from the ramp level up to LiDAR top − 6.4 m, horse and rider
  in Sand Green (bronze patina, as in the reference photo) as an 8-plate silhouette facing the river.
- Trains: ICE (white, red band, black windows) on the south bridge, double-deck regional train (red) in the middle,
  S-Bahn (red, white doors) on the north bridge (the S-Bahn tracks per Stadt Köln).
- `bricks.py`: unchanged rules from Müngsten (no bricks in steel; plates only for steel, stone, locks and statues, so
  members bond); result: all 23,216 parts have a stud path to the base (`fix_connectivity.py --dry-run`: nothing to do).

### Artistic additions (disclosed on the website)
Truss stylised (1-stud members, Warren web, planes snapped to the grid), one steel colour, lock fence 3 plates high
(slightly taller than real) with random colours, stylised trains and statues, no overhead lines, an added container ship on
the Rhine and a few people on the Rheinboulevard steps, trees within 7 m of steel/buildings removed, buildings as plain blocks,
buildings cut by the model edge (Hyatt Regency at the SE corner) left out, invented strata on the cut faces.

### Limitations / to check by hand
- Footprint 256 × 128 needs the extended Normstation (4 × 2 sections), not the standard 192 × 128.
- The laser scan has only ~7 points/m²: the panel count of the arch web (12/16/12) follows the hanger spacing seen in the
  scan and photos, not a measured member list. The six truss planes are approximations on a 2 m grid.
- Official spans (Stadt Köln) 111.88 – 167.75 – 122.56 m; in the scan the arch ends lie 121.5 – 169.7 – 125.8 m apart
  (centre to centre).
- Steel colour: the user's description says "pale green-grey"; the mesh median of the sunlit chords maps to Light Bluish
  Gray (Sand Green is further away in CIELAB). Swap `STEEL` in stylize.py if Sand Green is preferred.
- The fourth statue (Deutz, south) has no name in OSM; the site does not name the individual riders.

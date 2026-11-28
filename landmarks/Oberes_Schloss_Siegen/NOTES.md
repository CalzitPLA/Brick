## Result (polished 2026-11-28; the first version's renders are in `work/renders_v1/`)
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

## Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S) for bbox 431560–431940 / 5636220–5636580 → `work/cloud.npz` (17 M points) → colours
- LoD2 `LoD2_32_431_5636_1_NW.gml`, DGM1 `dgm1_32_431_5636_1_nw_2021.tif`, 3D-Messdaten `3dm_32_431_5636_1_nw.laz`
  → `work/lidar_crop.npy` (1.88 M points, 13.7 /m²). Same 1-km tile as Nikolaikirche/Unteres Schloss; on mahler the
  tiles are hard links to the Unteres_Schloss_Siegen copies (only the DGM tile is local).
- OSM: castle way 43223249 and the other `historic=castle` ways (`data/osm/castle.json`), everything in
  50.8735–50.8780 N / 8.0255–8.0335 E (`data/osm/area.json`: buildings, walls/city walls, courtyard square 1584148509,
  park, paths, roads).
- Reference photos (comparison only): `work/ref/` from Wikimedia Commons.

## How the castle is modelled (`pipeline/stylize.py`, parameters in `config.json` → `castle`)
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

## Artistic additions (disclosed on the website)
- Windows with surrounds, cornices, dormers; lantern with clock faces, cap and finial after photos; regularised window
  axes and storeys; smoothed hip roofs (chimneys left out); simplified tower block; trees in the courtyard and in
  front of the main façades removed, the rest stylised; context buildings in light grey; assumed 1 m parapets where
  walls have no laser points; rock strata on the cut faces.

## Limitations / to check by hand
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

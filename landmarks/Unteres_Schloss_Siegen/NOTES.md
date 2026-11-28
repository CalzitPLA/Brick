## Result
- **104,493 parts**, 63 part types in 17 colours (incl. Sand Red 335 for the window surrounds)
- **Scale 1 stud = 0.8 m (1:100)**, plate = 0.32 m; grid rotated by 32° to the palace wings (`frame.py`)
- Footprint 229 × 200 studs = **183 × 160 cm** (incl. plinth margins), height 144 plate layers = **46 cm**
- Model area 180 × 150.4 m (u −64…116, v −84…66.4 around x0 431160 / y0 5636260, EPSG:25832);
  centre 431186.7 / 5636266.3 = **50.87398 N, 8.02197 E**; block cut at 245 m (square 257 m, street north 246 m),
  tower finial 289 m (laser max 288.2 m class 20, DSM 289.3 m)
- Outputs in `output/`: `unteres_schloss_siegen.ldr`, `parts_list.csv`, `layer_guide.pdf` (144 layers, German),
  `renders/` (hero, schlossplatz, corps, turm, west, nord, overview, top; 2400 × 1350),

## Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S, 69 leaf nodes, bbox 431000–431340 / 5636100–5636420) → colours (roof classes of the context)
- LoD2 `LoD2_32_431_5636_1_NW.gml` → flat-roof type; DGM1 `dgm1_32_431_5636_1_nw_2021.tif`;
  3D-Messdaten `3dm_32_431_5636_1_nw.laz` → `work/lidar_crop.npy` (1.08 M points, 9.9 /m²).
  The three tiles were copied from `../Nikolaikirche_Siegen/data` (same 1-km tile) to mahler.
- OSM: palace way 28822252 + campus area 317778545 (`data/osm/castle.json`), everything else in the bbox
  (`data/osm/area.json`: buildings, US-C 1018520074, square 1584146293/1584147415, roads, paths).
- Data live on mahler in ~/acquise/Unteres_Schloss_Siegen/data (not copied back, except OSM).

## How the palace is modelled (`pipeline/stylize.py`, parameters in `config.json` → `palace`)
- Every building column is filled to the 90th percentile of the class-20 single returns (stepped hipped roofs).
  Palace = OSM way 28822252; US-C = Hörsaalzentrum (white, glass bands, flat roof); all other buildings = quiet
  light-grey context with one roof colour per building from the photo mesh. Buildings < 50 % inside the frame dropped.
- Dicker Turm from its laser profile: shaft r = 6.4 m (white) to 276 m, hood ring by ring (276 → 280.7 m),
  bell lantern r 2.1 m with eight openings and white bands (280.7–284.3 m), two-tier cap to 287 m, pearl-gold
  shaft + cone to 289 m; eight window axes × four rows with Sand Red surrounds. Columns under the hood overhang are
  capped at the wing roof (267.2 m).
- Palace facades: Tan plaster, Dark Tan socle, windows 1 stud × 7 plates on a 5-stud (4 m) axis with Sand Red jambs,
  lintel and sill, storeys of 5 m from the square (256.6 m), Sand Red string course at 261.6 m, white eaves cornice,
  dormers (black / white / slate) on every axis of the second roof row.
- Corps de Logis courtyard side: arcade of round-arched openings (3 studs, crown 1 stud, 4 m high) with recessed
  Dark Tan wall and dark doors; central risalit (1 stud proud, 13 studs wide) over the Fürstengruft with Sand Red
  outlined pediment and a white clock.
- Square: light grey with a 12-stud grid of very light grey slab bands; steep terrain steps = grey masonry; cut faces
  = soil band + slate/greywacke strata; trees from the LiDAR CHM (54 trees).

## Artistic additions (disclosed on the website)
- Window grid, surrounds, string course, cornice, dormers, arcade, pediment, clock; tower lantern/cap/finial after
  photos; paving bands; context buildings simplified in light grey; retaining walls and strata; stylised trees.

## Limitations / to check by hand
- 104k parts is above the 20k–90k guideline; 183 cm is slightly over the 1.8 m guideline (plinth margins incl.).
- The river Sieg (≈ 60 m beyond the north edge) and the Martinikirche (west) are outside the model area.
- US-C and the neighbours are shown as massing only; roofs are stepped on the 0.8 m grid, chimneys are flattened.

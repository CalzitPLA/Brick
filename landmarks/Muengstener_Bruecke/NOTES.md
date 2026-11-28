## Result
- **75,610 parts**, 18–19 colours (7,877 bridge + train + footings, 33,128 terrain + river, 33,068 trees, 1,537 plinth)
- **Scale 1:150 (1 stud = 1.2 m, plate = 0.48 m)**
- Grid rotated **−35.67°** (`pipeline/frame.py`), origin = arch crown 369495.79 / 5669317.75 (EPSG:25832),
  u along the bridge (Solingen −u / WNW, Remscheid +u / ESE), v across (front = SSW, Brückenpark side)
- Model area 225.6 × 139.2 m (u ±112.8, v ±69.6): the arch and the two towers at its springings; the deck runs out
  over both cut edges (the whole bridge is 465 m; the four outer towers and the Schwebefähre lie outside)
- Footprint **192 × 128 studs = 153.6 × 102.4 cm incl. plinth = exactly the standard Normstation (3 × 2 sections)**;
  height **243 plate layers ≈ 78 cm** (block cut at 96.16 m, deck top 205.6 m, train top ≈ 210 m)
- Model centre (arch crown): **51.16040 N, 7.13365 E**
- Outputs: `output/muengstener_bruecke.ldr`, `parts_list.csv`, `layer_guide.pdf` (243 layers, German),
  `renders/` (hero, overview, top, bogen, turm, tal, remscheid; 2400 × 1350), website `output/Muengstener_Bruecke/`

## Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- DGM1 `dgm1_32_369_5669_1_nw_2020.tif` → valley terrain (river surface flattened to the median water level 98.2 m)
- 3D-Messdaten `3dm_32_369_5669_1_nw.laz` (mahler only) → `data/lidar_crop.npy` (11.3 M points, 34 /m², mahler only):
  bridge dimensions (work/ana_bridge.py, work/ana2.py, plots `work/ana*.png`) and the forest CHM
- 3D-Mesh NRW I3S (342 leaves, `_tools/fetch_mesh.py`, `check_mesh_coverage.py`: 0 missing) → colours (steel median
  RGB 71/84/83 → Dark Bluish Gray, light ballast on the deck, meadows, crowns)
- LoD2: not used (no bridge in it)
- OSM `data/osm/area.json`: bridge outline 519119935, tower footprints 1523680517–522, two tracks 14265683/61479855,
  Wupper (natural=water), paths, park lawn, two huts, Brückensteig 1317078668/1523064048
- Measured geometry (pipeline/config.json "bridge"): deck top 205.6 m, girder bottom 198.5 m, girder planes |v| 4.3 m,
  panels 7.5 m; arch intrados z = 192.761 − 0.011056 u² − 9.12e−8 u⁴ (fit to class-20 laser points), springings |u| 77.5 m,
  rib depth 4.6 m (tapering to the bearings), rib |v| = 3.5 + 0.128 (193 − z) (25 m apart at the springings, 7 m at the
  crown); towers: legs at |u| 74.5 / 90 m, |v| 15.4 m at 127 m → 4.5 m at 187 m, struts at 141.25/152/162.25/173.75/185.75 m

## How the truss is built (`pipeline/stylize.py`, `seg()`)
Every member is a voxel line drawn by z-slabs: at each layer change the cells before and after the change go into both
layers, and diagonal steps in u and v are filled, so two consecutive plate layers of a member always share a stud column.
- Deck girder: two lattice planes (bottom chord 2 plates, verticals and alternating diagonals every 7.5 m, top chord),
  deck slab 2 plates (light ballast tiles, two dark track bands), railings, cross beams hanging under the bottom chord.
- Arch ribs: per stud column a lower and an upper chord band (vertical thickness ≥ slope step + 2 plates), radial posts
  and diagonals at the 7.5 m panel points, ribs leaning inwards (both cells bonded in the step layer), wind bracing as
  two plates resting on top of both upper chords, short posts at the crown, Pendelstützen at |u| 27/43 m (estimated
  from photos – the laser does not resolve them; config "posts_u" = 30/45).
- Towers: 4 legs (straight to the knee where they reach the girder plane), struts and X bracing in all four faces,
  concrete pedestals; concrete blocks under the four rib feet; Brückensteig treads (light grey tiles) on the Solingen half.
- `bricks.py` changes: no bricks in steel (plates only, they bond the members), elsewhere a brick needs a part directly
  above/below in its own column; flipped layers pack mirrored so seams of 1-stud runs alternate; repair of truss islands by a
  2-cell cleat above/below the joint, small loose truss pieces (< 12 parts) are dropped, no support stilts longer than 12
  plates under steel. Result: all 75,610 parts have a stud path to the base.

## Trees and terrain
Forest from the laser CHM of vegetation points (bridge envelope excluded), tree tops ≥ 4 studs apart, ellipsoid crowns
(depth 0.55 × height, 4–14 m, hanging lower on the downhill side), one colour per tree from the photo mesh, trunk under the
crown. Trees within 7 m of the steel and within 4 m of the cut edges are left out (disclosed on the website).
Meadows from OSM/photo colour, paths tan tiles, roads dark grey tiles, the Wupper dark blue tiles; cut faces with invented strata.

## Artistic additions (disclosed on the website)
Truss stylised (1-stud members, one diagonal per 7.5 m deck panel instead of the fine X lattice), Pendelstützen positions
from photos, one steel colour, stylised railcar (no real livery), tracks as dark tile bands, Brückensteig treads, cleared
trees near the steel and at the edges, simplified crowns, invented rock strata.

## Limitations / to check by hand
- Only the arch section: the outer four towers and the Schwebefähre (≈ 200 m upstream) are outside the 192 × 128 frame.
- Pendelstützen above the arch and the rib depth near the springings are estimates (laser too sparse on thin members).
- Some crown fragments (≈ 330 small islands) were dropped by the stud-path repair → small gaps in the canopy.

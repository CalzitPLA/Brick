## Result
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

## Normstation
The model does not fit the standard station (192 × 128 studs). At 220 × 225 studs it **needs an extended station of
4 × 4 sections (256 × 256 studs, 2048 × 2048 mm)** – the maximum. The standard field would need ≈ 3.6 m per stud,
at which the rocks lose their clefts and the cross; cropping would cut off one of the four rocks.

## Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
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

## How the rocks are modelled (`pipeline/stylize.py`)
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

## Artistic additions (disclosed on the website)
Rock colours reduced to a few greys with lichen, moss and heath patches; heather hinted; stylised trees; forest thinned
at the rock faces and above the paths; simplified cross, railings, benches, boards and rampart; slate strata on the
cut faces.

## Limitations / to check by hand
- **120k parts is above the 90k guideline**: the subject is a forested hill of 454 × 449 m; every one of the 567
  trees is built, and the steep slope needs a stepped terrain skin (hill 54k, trees 47k). A smaller extent would cut
  off a rock; a coarser grid would lose the clefts and the cross.
- The information centre with the car park lies ≈ 240 m west of the model area and is not included.
- The summit cross is modelled from the laser height only (its form follows photos loosely); the railing is posts only.
- The `site_template.html` footer no longer says "privates, nicht-kommerzielles Projekt" (trademark line kept).

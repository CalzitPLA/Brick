## Result
- **71,624 parts**, 62 part types in 17 colours (11,005 buildings, 28,198 terrain, 29,112 trees/bushes, 3,309 plinth);
  68,990 before the buildability fix of 2026-11-28 (see below)
- **Scale 1 stud = 1.5 m (approx. 1:190)**, plate = 0.6 m; grid not rotated (the central range B runs exactly E-W)
- Footprint 214 × 109 studs = **171.2 × 87.2 cm**, height 101 plate layers = **32.3 cm** (incl. 6-layer plinth)
- Model area 315 × 145.5 m, x 429926.5–430241.5, y 5636195–5636340.5 (EPSG:25832); centre 50.87386 N, 8.00630 E;
  block cut at 271 m (terrain 271.6 m at the road in the south to 312.2 m in the forest to the north-east)
- Outputs in `output/`: `enc_uni_siegen.ldr`, `parts_list.csv`, `layer_guide.pdf` (101 layers, German),
  `renders/` (hero, ostpavillon, westpavillon, suedhang, nord, overview, top; 2400 × 1350),

## Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S SceneServer, 59 leaf nodes, bbox 429910–430260 / 5636180–5636360) → colours
- LoD2 `LoD2_32_429_5636_1_NW.gml`, `LoD2_32_430_5636_1_NW.gml` → which columns belong to the campus, flat-roof type
  (the whole range C–B–A + D wing is one LoD2 part with a generalised roof; east wing heights off by > 5 m)
- DGM1 `dgm1_32_429_5636_1_nw_2021.tif`, `dgm1_32_430_5636_1_nw_2021.tif` (side by side: `"dgm_hstack": true`)
- 3D-Messdaten `3dm_32_429_5636_1_nw.laz`, `3dm_32_430_5636_1_nw.laz` → `work/lidar_crop.npy` (1.09 M points, 14.7 /m²)
- OSM: campus area way 146978706 + its buildings (`data/osm/campus.json`), roads, paths, car parks, all buildings
  (`data/osm/area.json`)
- Data live on mahler in ~/acquise/ENC_Uni_Siegen/data (not copied back, except OSM).

## How the campus is modelled (`pipeline/stylize.py`)
- Campus columns = OSM campus buildings ∪ LoD2 parts touching them; heights = 90th percentile of LiDAR class-20
  single returns per column → low hipped roofs of the range, taller corner pavilions with curved roofs, D wing,
  flat lecture hall. Neighbouring houses outside the campus are left out (garden lawn instead).
- Two roof lanterns detected in the laser heights (west i=51, east i=136): 3×3 slate body up to 313.6 m, white top,
  black cap plate, 1×1 black round "dome" (3 plates) and a pearl-gold cone; laser maxima 320.7 m / 319.0 m.
- Side faces with steps > 2.6 m are walls (Tan plaster, white cornice under the eaves), the rest roof (dark bluish
  grey slate with black streaks, light grey on LoD2 flat roofs, dark blue where the photo mesh shows the blue area
  on the south roof of B).
- Windows: every 2 studs, 3 plates of glass per 6-plate storey counted from the ground in front of each facade,
  white sill; continuous bands on the flat modern building.
- Trees: Soest/Altena crown segmentation from the LiDAR CHM; trees on the south meadow between road and range are
  birches (white trunks with black marks, slimmer and higher crowns).

## Buildability (`_tools/fix_connectivity.py`, 2026-11-28)
- bricks.py only checks local contact: 13,893 parts (20.1 %, largest building island 102 parts) had no stud path to
  the base, mostly tree crowns lifted off their trunks and terrain carpets over the hollow hill.
- The tool added trunks of round 1x1 bricks up into the crowns (1,967 visible vegetation parts), hidden bridging
  plates and support columns in the hill and buildings, and dropped 735
  parts of foliage crumbs: 0 floating, 68,990 -> 71,624 parts. Log `work/fix_connectivity.log`, originals in
  `work/connectivity_backup_20261128_101604/`.
- The new trunks are Reddish Brown; the 933 new trunk parts under the birch crowns of the south meadow (145 columns)
  were then recoloured White by `work/birch_trunks.py` (colour only; before: `work/birch_trunks_backup/`), so the
  birches now stand as clumps of several white stems. Renders, layer guide and site were rebuilt afterwards.

## Artistic additions (disclosed on the website)
- Window grid, sills and cornices; lantern caps and tips; white birch trunks (after Commons photos); rock strata on
  the cut faces; houses around the campus replaced by lawn.

## Limitations / to check by hand
- Roofs are stepped at 1.5 m; dormers, chimneys and the bell shape of the pavilion roofs are only hinted at.
- The blue roof area is taken from the photo mesh colour; what it is (e.g. solar panels) was not verified.
- The cut faces on the north and west sides are up to 41 m (≈ 68 plates) high because the terrain rises steeply.

## Result
- **68,985 parts**, 60 part types in 21 colours (incl. 4,936 1×1 cheese slopes on the in-run, landing hill and roofs)
- **Scale 1 stud = 1 m (approx. 1:125)**, plate = 0.4 m; grid rotated **14.7°** to the jump axis (`pipeline/frame.py`,
  origin 466156.62 / 5671494.45 = take-off area, in-run centre line at v = 0)
- Footprint **224 × 124 studs = 179.2 × 99.2 cm** (incl. plinth margins), height **253 plate layers ≈ 81 cm**
- Model area 220 × 112 m along the axis (u −125…95, v −50.5…61.5); block cut at 652.4 m; out-run low 654.5 m, take-off
  table 708.4 m, top of in-run 744.4 m, viewing platform 746.0 m (laser max 747.4 m incl. railing)
- Model centre **51.19387 N, 8.51544 E** (EPSG:25832 466140.7 / 5671496.0); arch apex 51.19401 N, 8.51658 E
- **Station size:** 224 × 124 studs does not fit the standard Normstation (192 × 128). At 1 m per stud the jump alone
  (out-run to the foot of the rear leg) is 200 m long, so it **needs an extended station of 4 × 2 sections = 256 × 128
  studs** (7 × 4 modules of 32 studs are used, 4 studs spare across). A 192 × 128 version would need ~1.25 m per stud.
- Outputs in `output/`: `schanze_winterberg.ldr`, `parts_list.csv`, `layer_guide.pdf` (253 layers, German),
  `renders/` (hero, bogen, springer, anlauf, auslauf, nord, overview, top; 2400 × 1350), website

## Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S, 102 leaf nodes, bbox 466000–466310 / 5671390–5671690) → `work/cloud.npz` → colours
  (arch concrete median → Light Bluish Gray, one roof + one facade colour per building)
- DGM1 `dgm1_32_466_5671_1_nw_2021.tif` → terrain (the 465 tile and the LoD2 tiles were downloaded but are not needed;
  LoD2 only has generalised boxes here and is not used)
- 3D-Messdaten `3dm_32_466_5671_1_nw.laz` → `work/lidar_crop.npy` (1.41 M points, 15 /m²) → in-run profile, back leg,
  building heights, pylon heights, canopy
- OSM (`data/osm/area.json`, `nodes.json`): in-run way 189582369 (architect Fritz Gladen, 1959), landing area
  274235198, restaurant 189582370 (Herrlohweg 100), buildings, chairlift 48598963 and pylon nodes, roads and paths

## How the jump is modelled (`pipeline/stylize.py`, cfg `jump`)
- **In-run:** laser points (class 20/26, |v| < 1.6 m) per stud; straight part fitted at 39.6° (u 36–62 m) and built as
  an exact staircase of 2 plates per stud (38.7°), mat 11 → `bricks.py` puts 1×1 cheese slopes on every step, forced to
  face down the hill. Transition curve and take-off table from the smoothed laser profile (steps 0–2 plates), the last
  stud flat (sharp take-off edge at u = 4 m). 3 studs wide (white track, light-grey edges), 5 studs from u = 56 m.
- **Arch:** the photo mesh drapes over the open arch, so the opening is constructed: intrados = soft minimum of the
  in-run line − 3.8 m and a parabola from the crown (u 61 m, 737 m) to the rear foot at u 77 m (span 34–77 m = 43 m as
  given by SK Winterberg), rounded crown at ~736 m. Two triangular openings with a diagonal strut under the deck and
  platform (after photos). Rear leg from the laser: 1.21 m/m down to the restaurant (slopes forced to +u).
- **Platform** at 746.0 m with dark floor tiles, white 2-plate railing and a light mast (photos).
- **Landing hill:** OSM area levelled across from the DGM centre profile; groomed snow tiles, cheese slopes on 2-plate
  steps; K-point line in red at 81 m profile length (u −67.5 m), spruce-twig marks at the edges, advertising boards
  (2 plates) along both sides.
- **Buildings:** LiDAR columns inside OSM outlines, one label per OSM building, roof fitted per building (flat or hip,
  the eave ring, one facade colour, windows every 2 studs per 3 m storey.
- **Lifts:** chairlift pylons at their OSM nodes, height from the laser (6–14 m), cross arm across the line; no cables.
- **Trees:** laser CHM; the dense spruce canopy has few local maxima at 1 m, so tops are added greedily (highest
  first, ≥ 3.5 m apart) → 189 snowy spruces; trunks run up into the crowns. Trees on the landing hill (+2 m), under the
  arch (u 18–95, |v| < 10) and at the pylons are left out.

## Buildability (stud paths)
- `bricks.py` keeps ground and building columns solid down to 4 plates below the lowest neighbouring top, keeps tree
  crowns solid, keeps the plinth full, and then runs the same stud-path test as `_tools/check_project.py`: tiny
  vegetation islands (< 60 parts, crown crumbs) are dropped, every other island gets the shortest support column down
  to a grounded part. Result: 130 of 68,985 parts (0.19 %, 13 small islands) remain without a stud path.
- Buildings and the jump stand on the terrain (columns below ground are terrain), every trunk ends under the lowest
  crown layer of its tree.

## Mesh fetch check (coordinator note 2026-11-28)
- The rotated-OBB bug in `fetch_mesh.py` (2D instead of 3D radius) is fixed here too. The fetch used an axis-aligned
  world box much larger than the model; `work/vox.npz` has mesh samples in all 24,640 columns, so no tiles were missing
  and nothing had to be re-fetched.

## Artistic additions (disclosed on the website)
- Winter scene (the aerial imagery is summer): snow on the terrain, roofs and trees, groomed tiles, K-point line,
  spruce twigs, coloured boards, 74 spectators (5 round plates each) in the finish area, a V-style ski jumper about
  2.8 × life size on a Trans-Clear stand (9 plates) at ~45 m from the take-off edge.
- Arch opening shape, triangular openings, railing and mast after photos; in-run straightened to 38.7°.
- All trees as snowy spruces; lift cables omitted (1 m thick at this scale); rock strata on the cut faces invented.

## Limitations / to check by hand
- The forest band north of the landing hill is sparser than in the (newer?) photo mesh: the laser scan has canopy on
  only ~31 % of it, and the model follows the laser.
- The building beside the landing hill (Herrlohweg 100 a, u −28 m) reads 12 m in the laser (capped); its use
  (judges' tower?) is not verified, so the site calls it "Gebäude am Aufsprunghang".
- The four small mat jumps of SK Winterberg lie 110–150 m north of the axis, outside the model area.
- The 1959 arch is concrete; rendered in Light Bluish Gray from the mesh median (photos show a lighter, almost white
  finish since the renovation).
- 224 × 124 studs: needs the extended 4 × 2-section station (see above).

## Result
- **43,500 parts** (after `_tools/fix_connectivity.py`, +29 bridging/support parts), 60 part types in 18 colours
- **Scale 1 stud = 0.6 m (1:75)**, plate = 0.24 m; grid rotated by −3.5° to the town-hall axis (`frame.py`)
- Footprint **192 × 128 studs = 154 × 102 cm** incl. plinth (margins W/E/S 2, N 10 for the name plate), height
  267 plate layers = **85 cm**. **Fits the standard Normstation (192 × 128)**: 6 × 4 modules, 3 × 2 sections.
- Model area 112.8 × 69.6 m (u −56.0…56.8, v −33.5…36.1 around x0 294404 / y0 5628990, EPSG:25832);
  centre 294404.5 / 5628991.3 = **50.77619 N, 6.08377 E**; block cut at 169.0 m, Markt 173–175 m, eaves 196.2 m,
  main ridge 209.7 m, both spire tips 231.3–231.4 m (laser), model tops 231.5 m.
- The cathedral (Pfalzkapelle) lies ~150 m south of the town hall; at a scale where the Rathaus fills the station it
  does not fit (it would need ~1 m per stud), so it is not part of the model.
- Outputs in `output/`: `aachen_rathaus.ldr`, `parts_list.csv`, `layer_guide.pdf` (267 layers, German, north up),
  `renders/` (hero, brunnen, granus, marktturm, katschhof, overview, top; 2400 × 1350), website

## Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S, 17 leaf nodes, box 294340–294469 / 5628947–5629036, `_tools/fetch_mesh.py`; coverage check OK)
  → `work/cloud.npz` (only used for terrain/tree colours)
- LoD2 `data/lod2/LoD2_32_294_5628_1_NW.gml` → ground polygons of the town hall (DENW39AL100045O6) and the Postwagen
  (DENW39AL10005WDu). Its roof is one two-facet block, ridge 209.8 m, **no towers** (laser: 231 m) → roofs and
  towers rebuilt from the laser scan
- DGM1 `dgm1_32_294_5628_1_nw_2022.tif` + `dgm1_32_294_5629_1_nw_2022.tif` (the Markt crosses the tile edge)
- 3D-Messdaten `3dm_32_294_5628_1_nw.laz` + `3dm_32_294_5629_1_nw.laz` → `work/lidar_crop.npy` (137,568 points)
- OSM (`data/osm/area.json`, one Overpass query): town hall way 8068434, Granusturm 179396823, Postwagen 58458695,
  Karlsbrunnen 214484174, neighbouring buildings, steps

## How the town hall is modelled
- `rathaus_geom.py`: walls = LoD2 ground polygon (the two Freitreppe flights in front of the Markt facade are cut
  off; the central bay keeps its 2.6 m projection); roofs = sequential RANSAC planes on the laser points (12 cm),
  grouped into units (main roof 55°, east hips, south wing, flat walks); the round west end gets a fitted cone
  (z = 212.47 − 2.04 r); the Granusturm is the OSM outline up to its walk at 202 m.
- `stylize.py` (parameters in `config.json` → `rathaus`): crenellated parapet ring with a walk behind it at the
  eaves; Markt facade with five bays between pinnacle buttresses (pier positions from the laser points above the
  parapet), two tall two-light windows per bay (transom, pointed head), ground-floor windows, two figure rows
  (1×1 round bricks in Dark Tan niches), portal; NE corner turret; Katschhof side with two pointed arcades, windows
  between six pinnacle piers, stair tower with portal, windows, corbelled oriel and two pinnacles; small windows in
  the round west end, slits in the Granusturm; 25 red dormers; Marktturm: octagonal slate shaft r 3.1 m → gallery
  211.3 m → open lantern r 2.0 m (211.6–216.2) → cornice → flared spire 216.7–227.5 m with red lucarnes → iron
  finial to 231.3 m (laser profile); Granusturm: crenellation, corner turrets with slate cones to 208.6 m, steep slate
  roof to 209.6 m, drum, then the same top; SW stair turret with cone; Postwagen (Dark Brown, Dark Red columns,
  Pearl Gold brackets); Karlsbrunnen (OSM basin, water, pedestal, bronze bowl, Charlemagne, laser heights).
- Colours: one per material – Tan for the dressed stone (2.5 % darker stones), Dark Bluish Gray Blaustein plinth,
  Dark Tan rubble for the Granusturm, Dark Bluish Gray slate with a few black slates.
- Trees from the LiDAR CHM; the four trees within 7 m of the town hall are dropped (user rule), columnar artefacts
  next to the omitted houses dropped; 3 trees remain. Neighbouring houses are omitted and paved like the Markt
  (Markt: studded dark setts, which also avoids tile glare in the renders; Katschhof: light grey tiles with a grid of
  light bands).

## Artistic additions (disclosed on the website)
- Windows, figures, buttresses, pinnacles, battlements, dormers, arcades, oriel, Postwagen front after photos;
  windows regular, figures suggested as rows. Tower galleries, lanterns, cornices, spires, finials after photos and
  the laser height profile. Karlsbrunnen simplified (statue crown as one gold plate). Houses omitted, paving unified,
  terrain cut faces freely designed.

## Limitations / to check by hand
- Part count 43,500 is below the "footprint × 2.3–3" estimate (57–74k) because about half of the station is the
  open, flat Markt/Katschhof (large tiles), not because detail is missing.
- Figure rows, window counts and the oriel are stylised, not counted from the building. The real facade has more
  figures than the model's 30.
- The finials are modelled as dark iron crosses after the 2 m wide laser blob at 229–231 m; their exact form is not
  verified. The Granusturm lantern sits on the box centre (laser tip is 0.6 m off).
- fix_connectivity added 29 visible parts (bridges/short supports at the tower cornices and above windows of the
  round west end). Checker WARNs are explained in the final report.
- Checker (`_tools/check_project.py`): 53 pass, 1 warn (author null, set by the user), 0 fail.

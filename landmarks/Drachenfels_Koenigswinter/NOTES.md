## Result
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

## Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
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

## How the landscape is modelled (`pipeline/stylize.py`)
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

## Buildability (`pipeline/bricks.py`)
Hollow interior with pillar grid every 12 studs; every column reaches 4 plates below its lowest neighbour's surface
so the skin overlaps; after packing a union-find over stud contacts finds parts without a path to the base:
tiny tree islands are dropped, larger ones get an extra trunk/support column (8 passes). Result: `_tools/check_project.py`
reports all 67,138 parts connected to layer 0 through studs.

## Artistic additions (disclosed on the website)
Stylised trains (1 stud wide, 3 studs per car), railway corridor wider than real with light ballast, trees cleared
next to Drachenburg, ruin, plateau and track, regular window rows, the viaduct arch, simplified vine rows, invented
rock strata on the cut faces, stylised trees; roofs and towers on a 5 m grid.

## Limitations / to check by hand
- At 1:625 the ruin is a few studs wide and the railcars are 1 stud wide: recognisable, but small; the close-up
  renders (bergstation, mittelstation, burg) show them best. The track is hidden by the summit in the hero view.
- The lower railway (Talstation, Nibelungenhalle) lies outside the model (track leaves at the left edge, ~159 m).
- Plateau buildings: house and glass cube are taken from LoD2 roof types (flat = glass); their shapes are coarse.
- The task named "Bergbahnen im Siebengebirge AG"; the imprint says GmbH (used in the contacts).

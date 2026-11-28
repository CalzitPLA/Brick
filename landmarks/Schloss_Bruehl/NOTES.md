## Result
- **30,965 parts** (30,575 from bricks.py + 390 supports from fix_connectivity.py, 0 floating), 62 part types,
  19 colours
- **Scale 1 stud = 1.25 m (approx. 1:156)**, plate = 0.5 m; grid rotated by 14.2° to the garden front (`frame.py`),
  x0 352678.9 / y0 5632794.5 (EPSG:25832, centre of the OSM south facade), garden axis u = 2.5 m on a cell boundary
- Footprint **128 × 192 studs = 102.4 × 153.6 cm** incl. plinth (124 × 180 model + 2/2/10/2 plinth margins), height
  77 plate layers = 24.6 cm. **Fits the standard Normstation exactly (3 × 2 sections, 4 × 6 modules of 32 studs).**
- Model area 155 × 225 m (u −75…80, v −161.5…63.5); centre 352693.3 / 5632747.6 = **50.82768 N, 6.90835 E**;
  block cut at 57 m, parterre 62.25 m, palace floor/terrace 65.5 m, eave 81.7 m, mansard ridge ~90 m, chimneys ~92 m
- Estimate before bricks was 22k columns × 2.3 ≈ 51k; the flat garden needs far fewer parts (tiles), hence 31k.
- Outputs: `output/schloss_bruehl.ldr`, `parts_list.csv`, `layer_guide.pdf` (77 layers, German, A3), `renders/`
  (hero, fassade, parterre, ehrenhof, west, overview, top; 2400 × 1350, 128 samples), website `output/Schloss_Bruehl/`

## Why Falkenlust is not in the model
Jagdschloss Falkenlust (OSM way 34994545) lies 1.78 km ESE of Augustusburg (OSM centroids). A two-part layout on one
plinth would need ~8 m per stud on 192 studs or a second loose block, and the 1.5 km Falkenluster Allee between them
carries no detail. The model therefore shows Augustusburg + parterre; the website names Falkenlust and its distance.

## Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S) via `_tools/fetch_mesh.py`, box 352570 5632600 352820 5632900 (49 leaves); check_mesh_coverage:
  24 leaves needed, 0 missing
- LoD2 `LoD2_32_352_5632_1_NW.gml`, DGM1 `dgm1_32_352_5632_1_nw_2022.tif`, 3D-Messdaten `3dm_32_352_5632_1_nw.laz`
  → crop 769k points (10.3 /m²). Big files only on mahler: `data/cloud.npz`, `data/lidar_crop.npy`, `data/mesh`,
  `data/lidar`, `data/lod2`, `data/dgm1` (config points there; laptop disk rule 2026-11-28).
- OSM (Overpass, 2026-11-28): `data/osm/area.json` (bbox 50.82–50.832 / 6.899–6.916), `data/osm/named.json`.
  Palace 25187730, orangeries 183824593 (south) + 779288285 (north), flowerbeds (plates-bandes) 7946621xx/12290387xx,
  basins 1250410827/29 + 43395227/28, ponds 25191870 (Spiegelweiher), 23632658/223758024 (Oberförsterweiher).
- Reference photos (comparison only, not published): `work/ref/` (Wikimedia Commons).

## How it is modelled (`pipeline/stylize.py`, parameters in `config.json` → `palace`)
- Buildings: every column filled to the 90th percentile of the class-20 single returns; the outer ring of the palace is
  capped at the eave (81.7 m), so the mansard rises behind the white cornice; steep mansard faces above the eave are
  slate with a dormer window on every bay; chimneys where the scan has spikes (16).
- Garden front: one-stud scan protrusions in front of the south wing (portico bits) dropped; the central risalit
  studs centred on the palace axis (u = 0), three storeys (glass 66.4–69.9, 71.4–75.4, 77.2–80.2 m), white heads and
  sills, white string courses at 70.9/76.5 m, white quoins on all corners, Dark Tan socle. Orangeries: one row of
  tall windows (66–71 m).
- Terrace: raised parts from the median of the hard-surface returns (classes 2/20/26) in the terrace box, paved in
  light grey; ochre retaining walls with a 2-plate white balustrade wherever the drop is ≥ 3 plates; stairs from data.
- Parterre: levelled to k 14 (62.25 m), plates-bandes (OSM flowerbeds) one plate up in dark green with red flowers.
  Broderie: per stud greenness/brightness of the mesh photo, averaged over 4 symmetric positions (garden axis
  u = 2.5, bed axes u = −15.6 / 20.6) → lawn ribbons (top 18 % greenness, Green/Bright Green), box scrolls (darkest
  30 %, Dark Green), white gravel; isolated single studs removed. Basins one plate below, Blue/Medium Blue, white
  fountain jet (4 plates) in each.
- Hedge walls: columns in the garden (v < −45 m) with 3–9.5 m canopy height (raw and 3×3-median CHM), components
  ≥ 12 columns, flat top at the component's median laser height, solid to the ground.
- Trees (2 left in the area) from the LiDAR CHM; trees within 7 m of the palace/orangeries removed.
- Cut faces: soil band, then Dark Tan/Tan/Medium Nougat sand and gravel layers (free design).

## Artistic additions (disclosed on the website)
Window grid, heads/sills, cornices, string courses, quoins, pilasters, dormers, risalit ornament; risalit set one stud
proud; symmetric averaging of the broderie; red flowers in the plates-bandes; stylised fountains; level hedge tops;
trees near the facades removed; South Orangery cut at the west edge; sand/gravel strata.

## Limitations / to check by hand
- The Spiegelweiher appears only with its northern end at the south edge; Falkenlust is outside the model.
- Window bays (13 on the garden front) and storey heights are regularised after a photo, not measured; the north and
  courtyard facades use the same grid. The risalit ornament is a simple stepped block.
- The broderie is a 1.25 m abstraction of scrolls that are finer in reality; box scrolls show as broken lines.

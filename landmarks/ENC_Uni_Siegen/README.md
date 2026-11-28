# Emmy-Noether-Campus, Siegen

<p align="center"><img src="../../docs/images/ENC_Uni_Siegen/hero.jpg" width="900" alt="Emmy-Noether-Campus as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **71,624** | 1:190 | 171 × 87 × 32 cm | 1.5 m | Siegerland | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks, connect, recolour; cluster environment: Python 3.11.2, NumPy 1.26.4, SciPy 1.10.1; pins in [`env/cluster.txt`](../../env/cluster.txt)).

## Rebuild

```sh
python -m brick show ENC_Uni_Siegen
python -m brick build ENC_Uni_Siegen ~/brick/ENC_Uni_Siegen        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/ENC_Uni_Siegen/nord.jpg" width="440" alt="Emmy-Noether-Campus: nord"><br><sub>Nord</sub></td><td><img src="../../docs/images/ENC_Uni_Siegen/ostpavillon.jpg" width="440" alt="Emmy-Noether-Campus: ostpavillon"><br><sub>Ostpavillon</sub></td></tr>
<tr><td><img src="../../docs/images/ENC_Uni_Siegen/overview.jpg" width="440" alt="Emmy-Noether-Campus: overview"><br><sub>Overview</sub></td><td><img src="../../docs/images/ENC_Uni_Siegen/suedhang.jpg" width="440" alt="Emmy-Noether-Campus: suedhang"><br><sub>Suedhang</sub></td></tr>
<tr><td><img src="../../docs/images/ENC_Uni_Siegen/top.jpg" width="440" alt="Emmy-Noether-Campus: top"><br><sub>From above</sub></td><td><img src="../../docs/images/ENC_Uni_Siegen/westpavillon.jpg" width="440" alt="Emmy-Noether-Campus: westpavillon"><br><sub>Westpavillon</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_429_5636_1_nw_2021.tif`, `dgm1_32_430_5636_1_nw_2021.tif` |
| LoD2 buildings (CityGML) | `LoD2_32_429_5636_1_NW.gml`, `LoD2_32_430_5636_1_NW.gml` |
| 3D-Messdaten LiDAR | `3dm_32_429_5636_1_nw.laz`, `3dm_32_430_5636_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/area.json.gz`, `osm/campus.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

25 files. Shared with [`brick/core`](../../brick/core): `bricks.py`, `crop_lidar.py`, `fetch_mesh.py`, `frame.py`, `layer_guide.py`, `ldraw_lib.py`, `lod2.py`, `lod2_raster.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_model.py`, `preview.py`, `voxelize.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `config.json`, `make_site.py`, `names_de.py`, `palette.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `fix_connectivity.py`, `birch_trunks.py`.

| Stage | Command |
|---|---|
| lidar_crop | `$PY pipeline/crop_lidar.py data/lidar/3dm_32_429_5636_1_nw.laz,data/lidar/3dm_32_430_5636_1_nw.laz work/lidar_crop.npy 429900 5636170 430270 5636370` |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 429910 5636180 430260 5636360` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 429910 5636180 430260 5636360 40` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json work/vox.npz` |
| lod2 | `$PY pipeline/lod2_raster.py pipeline/config.json work/lod2.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| connect | `$PY pipeline/fix_connectivity.py .` |
| recolour | `$PY pipeline/birch_trunks.py $(ls -d work/connectivity_backup_* | tail -1) --apply` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,ostpavillon,westpavillon,suedhang,nord,overview,top 160 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output && rm -rf output/ENC_Uni_Siegen && mv output/website output/ENC_Uni_Siegen` |

## How it is modelled

### Result
- **71,624 parts**, 62 part types in 17 colours (11,005 buildings, 28,198 terrain, 29,112 trees/bushes, 3,309 plinth);
  68,990 before the buildability fix of 2026-11-28 (see below)
- **Scale 1 stud = 1.5 m (approx. 1:190)**, plate = 0.6 m; grid not rotated (the central range B runs exactly E-W)
- Footprint 214 × 109 studs = **171.2 × 87.2 cm**, height 101 plate layers = **32.3 cm** (incl. 6-layer plinth)
- Model area 315 × 145.5 m, x 429926.5–430241.5, y 5636195–5636340.5 (EPSG:25832); centre 50.87386 N, 8.00630 E;
  block cut at 271 m (terrain 271.6 m at the road in the south to 312.2 m in the forest to the north-east)
- Outputs in `output/`: `enc_uni_siegen.ldr`, `parts_list.csv`, `layer_guide.pdf` (101 layers, German),
  `renders/` (hero, ostpavillon, westpavillon, suedhang, nord, overview, top; 2400 × 1350),

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S SceneServer, 59 leaf nodes, bbox 429910–430260 / 5636180–5636360) → colours
- LoD2 `LoD2_32_429_5636_1_NW.gml`, `LoD2_32_430_5636_1_NW.gml` → which columns belong to the campus, flat-roof type
  (the whole range C–B–A + D wing is one LoD2 part with a generalised roof; east wing heights off by > 5 m)
- DGM1 `dgm1_32_429_5636_1_nw_2021.tif`, `dgm1_32_430_5636_1_nw_2021.tif` (side by side: `"dgm_hstack": true`)
- 3D-Messdaten `3dm_32_429_5636_1_nw.laz`, `3dm_32_430_5636_1_nw.laz` → `work/lidar_crop.npy` (1.09 M points, 14.7 /m²)
- OSM: campus area way 146978706 + its buildings (`data/osm/campus.json`), roads, paths, car parks, all buildings
  (`data/osm/area.json`)
- Data live on mahler in ~/acquise/ENC_Uni_Siegen/data (not copied back, except OSM).

### How the campus is modelled (`pipeline/stylize.py`)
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

### Buildability (`_tools/fix_connectivity.py`, 2026-11-28)
- bricks.py only checks local contact: 13,893 parts (20.1 %, largest building island 102 parts) had no stud path to
  the base, mostly tree crowns lifted off their trunks and terrain carpets over the hollow hill.
- The tool added trunks of round 1x1 bricks up into the crowns (1,967 visible vegetation parts), hidden bridging
  plates and support columns in the hill and buildings, and dropped 735
  parts of foliage crumbs: 0 floating, 68,990 -> 71,624 parts. Log `work/fix_connectivity.log`, originals in
  `work/connectivity_backup_20261128_101604/`.
- The new trunks are Reddish Brown; the 933 new trunk parts under the birch crowns of the south meadow (145 columns)
  were then recoloured White by `work/birch_trunks.py` (colour only; before: `work/birch_trunks_backup/`), so the
  birches now stand as clumps of several white stems. Renders, layer guide and site were rebuilt afterwards.

### Artistic additions (disclosed on the website)
- Window grid, sills and cornices; lantern caps and tips; white birch trunks (after Commons photos); rock strata on
  the cut faces; houses around the campus replaced by lawn.

### Limitations / to check by hand
- Roofs are stepped at 1.5 m; dormers, chimneys and the bell shape of the pavilion roofs are only hinted at.
- The blue roof area is taken from the photo mesh colour; what it is (e.g. solar panels) was not verified.
- The cut faces on the north and west sides are up to 41 m (≈ 68 plates) high because the terrain rises steeply.

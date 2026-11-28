# Schloss Burg, Solingen

<p align="center"><img src="../../docs/images/Schloss_Burg_Solingen/hero.jpg" width="900" alt="Schloss Burg as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **120,596** | 1:125 | 142 × 163 × 59 cm | 1.0 m | Bergisches Land | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks, connect; laptop environment: Python 3.13.5, NumPy 2.5.5, SciPy 1.18.1; pins in [`env/laptop.txt`](../../env/laptop.txt)).

## Rebuild

```sh
python -m brick show Schloss_Burg_Solingen
python -m brick build Schloss_Burg_Solingen ~/brick/Schloss_Burg_Solingen        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Schloss_Burg_Solingen/gate.jpg" width="440" alt="Schloss Burg: gate"><br><sub>Gate</sub></td><td><img src="../../docs/images/Schloss_Burg_Solingen/keep.jpg" width="440" alt="Schloss Burg: keep"><br><sub>Keep</sub></td></tr>
<tr><td><img src="../../docs/images/Schloss_Burg_Solingen/overview.jpg" width="440" alt="Schloss Burg: overview"><br><sub>Overview</sub></td><td><img src="../../docs/images/Schloss_Burg_Solingen/palas.jpg" width="440" alt="Schloss Burg: palas"><br><sub>Palas</sub></td></tr>
<tr><td><img src="../../docs/images/Schloss_Burg_Solingen/top.jpg" width="440" alt="Schloss Burg: top"><br><sub>From above</sub></td><td><img src="../../docs/images/Schloss_Burg_Solingen/village.jpg" width="440" alt="Schloss Burg: village"><br><sub>Village</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_370_5666_1_nw_2020.tif` |
| LoD2 buildings (CityGML) | `LoD2_32_370_5666_1_NW.gml` |
| 3D-Messdaten LiDAR | `3dm_32_370_5666_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/castle.json.gz`, `osm/extras.json.gz`, `osm/paths.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

24 files. Shared with [`brick/core`](../../brick/core): `bricks.py`, `fetch_mesh.py`, `frame.py`, `ldraw_lib.py`, `lod2.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_model.py`, `preview.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `config.json`, `layer_guide.py`, `lidar_crop.py`, `lod2_raster.py`, `make_site.py`, `names_de.py`, `palette.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `voxelize.py`, `fix_connectivity.py`.

| Stage | Command |
|---|---|
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 370560 5666610 370850 5666890` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 370560 5666610 370850 5666890 40` |
| lidar_crop | `$PY pipeline/lidar_crop.py work/lidar_crop.npy 370540 5666600 370860 5666900 data/lidar/3dm_32_370_5666_1_nw.laz` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json work/vox.npz` |
| lod2 | `$PY pipeline/lod2_raster.py pipeline/config.json work/lod2.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| connect | `$PY pipeline/fix_connectivity.py .` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,overview,top,palas,keep,gate,village 192 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output work/hero_cover.jpg` |
| site | `$PY pipeline/make_site.py output` |

## How it is modelled

### Result
| | |
|---|---|
| Scale | 1 stud = 1 m, 1 plate = 0.4 m → **≈ 1:125**, true vertical proportions |
| Footprint | 178 × 204 studs incl. plinth = 142 × 163 cm (166 m × 200 m of ground) |
| Height | 183 plates ≈ 59 cm (block cut at 167 m a.s.l., keep roof 231 m) |
| Parts | **120,596** (castle and houses, hill, trees, plinth – see the website for the split; 118,397 before the buildability fix of 2026-11-28) |
| Grid | rotated 13° to the axis of the Palas / chapel wing / keep (`pipeline/frame.py`, cfg `frame`) |
| Centre | 51.13752 N, 7.15219 E (EPSG:25832 370728 / 5666741) |

Outputs in `output/`: `schloss_burg_solingen.ldr` (one step per plate layer), `parts_list.csv`, `layer_guide.pdf`
(German, A3, west/name-plate side at the bottom), `renders/` (hero, overview, top, palas, keep, gate, village),

### Data (Geobasis NRW, Datenlizenz Deutschland – Zero – 2.0; OSM ODbL)
| Dataset | Use | Source |
|---|---|---|
| 3D-Mesh NW (I3S) | colours, curtain/ring walls | `https://www.gis.nrw.de/geobasis/3D_mesh/SceneServer` – 108 leaf tiles, box 370560–370850 / 5666610–5666890 |
| LoD2 CityGML | 74 building parts (Palas, Kemenate, chapel wing, keep, gates, Batterieturm, St. Martinus, houses) | `opengeodata.nrw.de/produkte/geobasis/3dg/lod2_gml/lod2_gml/LoD2_32_370_5666_1_NW.gml` |
| DGM1 | hill | `.../hm/dgm1_tiff/dgm1_tiff/dgm1_32_370_5666_1_nw_2020.tif` |
| 3dm LiDAR | trees, turret/roof heights, wall check | `.../hm/3dm_l_las/3dm_l_las/3dm_32_370_5666_1_nw.laz`, cropped while reading to `work/lidar_crop.npy` (27 pts/m²) |
| OSM | castle outline (relation 10223099), walls, paths, car parks, Engelbert statue, church | Overpass, `data/osm/*.json` |

### How the castle is made (`pipeline/stylize.py`)
* **LoD2** gives all building volumes; foundations are filled down to the terrain on the slope.
* **Laser-scan roof lift**: where the robust top of single-return class-20 points rises > 1.6 m above the LoD2 roof
  in a cluster of ≥ 4 cells (or a single cell > 3 m, e.g. chimneys), the roof grows to the measured height – this
  gives the conical roof of the Batterieturm, the pointed turrets and dormers. 26 turret peaks get a 1×1 cone.
  The keep matches the scan (LoD2 ridge 231.0 m, LiDAR 231.1 m).
* **Walls not in LoD2** (ring wall, Zwinger, terraces): photo-mesh solid inside the OSM castle outline (+3 m) and OSM
  `barrier=wall` lines, only where the LiDAR shows solid single returns and no foliage, capped at the scan height.
* **Facades**: castle parts = Grauwacke rubble (fine mix of Dark Tan / Dark Bluish Gray / Light Bluish Gray with
  Medium Nougat and Tan) with sandstone quoins, recessed windows with tan lintels; houses outside the castle are
  Bergisch half-timbering (black frame, white infill, braces, windows with green shutters) when their facade is
  bright in the aerial photo, otherwise slate-clad with white frames and green shutters; St. Martinus white plaster.
  The Palas/keep group is forced to stone (`stone_parts` in config).
* **Details**: keep with wooden gallery, arrow slits, flagpole and red/white flag; Engelbert equestrian statue on its
  pedestal (OSM node); cobbled courtyards, asphalt roads and car parks with bay lines, gravel footpaths, meadows with
  flowers, forest floor under trees; folded greywacke/slate strata on the cut faces; gold name plate SCHLOSS BURG on
  the west side.
* **Trees**: individual crowns from the LiDAR canopy model (75 trees), trunks and branches, foliage colour from the mesh.
* **Buildability** (`_tools/fix_connectivity.py`, 2026-11-28, log `work/fix_connectivity.log`, originals in
  `work/connectivity_backup_20261128_101034/`): bricks.py only checks local contact, so 9,337 parts (7.9 %, largest
  building island 119 parts) had no stud path to the base. The tool added hidden bridging plates and support columns
  (inside the hill and buildings), trunks up into the crowns, and dropped 352 parts of foliage crumbs: 0 floating,
  118,397 -> 120,596 parts. 25 added building parts are visible (1x1 supports in the facade colour under overhangs;
  a higher `--visible-cost` finds no hidden alternative). Renders, layer guide and site were rebuilt afterwards.

### Artistic additions (listed on the website)
Windows, quoins and lintels, the half-timber pattern and shutters, slate claddings, the keep's gallery, slits and flag,
the simplified statue, turret cones, parking lines, cut-face strata, stylised trees. Cars and market stalls are left out.

### Limitations
* **Part count 121k is above the ~90k guideline**: the castle complex with Vorburg, Burgfreiheit and the upper slopes
  needs 166 × 200 m at 1 m/stud. The Wupper valley itself (≈ 100 m lower, > 200 m west) does not fit at this scale.
* Which houses are half-timbered vs. slate-clad is estimated from facade brightness (the aerial photo cannot resolve
  timbers); some may be wrong. The timber pattern is a stylised Bergisch frame, not the real one.
* The ring wall tops and some terrace walls from the photo mesh are a little ragged; the car parks are large flat
  grey areas.
* Roughly 40 % of the parts are hidden support inside the hill and buildings (two-stud shell + pillars), as in the reference models.

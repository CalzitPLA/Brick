# Wiesenkirche, Soest

<p align="center"><img src="../../docs/images/Wiesenkirche_Soest/hero.jpg" width="900" alt="Wiesenkirche as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **56,945** | 1:63 | 123 × 93 × 123 cm | 0.5 m | Börde | 2026-11-25 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks; laptop environment: Python 3.13.5, NumPy 2.5.5, SciPy 1.18.1; pins in [`env/laptop.txt`](../../env/laptop.txt)).

## Rebuild

```sh
python -m brick show Wiesenkirche_Soest
python -m brick build Wiesenkirche_Soest ~/brick/Wiesenkirche_Soest        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

> The LiDAR crop was run by hand in the session; work/lidar_crop.npy is the input from there on.

## Renders

<table>
<tr><td><img src="../../docs/images/Wiesenkirche_Soest/choir.jpg" width="440" alt="Wiesenkirche: choir"><br><sub>Choir</sub></td><td><img src="../../docs/images/Wiesenkirche_Soest/north.jpg" width="440" alt="Wiesenkirche: north"><br><sub>North</sub></td></tr>
<tr><td><img src="../../docs/images/Wiesenkirche_Soest/overview.jpg" width="440" alt="Wiesenkirche: overview"><br><sub>Overview</sub></td><td><img src="../../docs/images/Wiesenkirche_Soest/portal.jpg" width="440" alt="Wiesenkirche: portal"><br><sub>Portal</sub></td></tr>
<tr><td><img src="../../docs/images/Wiesenkirche_Soest/south.jpg" width="440" alt="Wiesenkirche: south"><br><sub>South</sub></td><td><img src="../../docs/images/Wiesenkirche_Soest/top.jpg" width="440" alt="Wiesenkirche: top"><br><sub>From above</sub></td></tr>
<tr><td><img src="../../docs/images/Wiesenkirche_Soest/towers.jpg" width="440" alt="Wiesenkirche: towers"><br><sub>Towers</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_438_5714_1_nw_2024.tif` |
| LoD2 buildings (CityGML) | `LoD2_32_438_5714_1_NW.gml` |
| 3D-Messdaten LiDAR | `3dm_32_438_5714_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/church.json.gz`, `osm/paths.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

22 files. Shared with [`brick/core`](../../brick/core): `bricks.py`, `fetch_mesh.py`, `frame.py`, `ldraw_lib.py`, `lod2.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_model.py`, `preview.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `config.json`, `layer_guide.py`, `lod2_raster.py`, `make_site.py`, `names_de.py`, `palette.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `voxelize.py`.

| Stage | Command |
|---|---|
| lidar_crop | by hand (see note) |
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 438200 5714070 438360 5714220 && $PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 438200 5714070 438360 5714220 100` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json work/vox.npz` |
| lod2 | `$PY pipeline/lod2_raster.py pipeline/config.json work/lod2.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,overview,portal,choir,north,south,towers,top 256 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output && rm -rf output/Wiesenkiche_Soest && mv output/website output/Wiesenkiche_Soest` |

## How it is modelled



# Burg Altena, Altena

<p align="center"><img src="../../docs/images/Burg_Altena/hero.jpg" width="900" alt="Burg Altena as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **79,298** | 1:125 | 86 × 182 × 60 cm | 1.0 m | Sauerland | 2026-11-25 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks; laptop environment: Python 3.13.5, NumPy 2.5.5, SciPy 1.18.1; pins in [`env/laptop.txt`](../../env/laptop.txt)).

## Rebuild

```sh
python -m brick show Burg_Altena
python -m brick build Burg_Altena ~/brick/Burg_Altena        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

> The first model. The LiDAR crop and the mesh download were run by hand in the session; work/lidar_crop.npy and work/cloud.npz are the inputs from there on.

## Renders

<table>
<tr><td><img src="../../docs/images/Burg_Altena/east.jpg" width="440" alt="Burg Altena: east"><br><sub>East</sub></td><td><img src="../../docs/images/Burg_Altena/gate.jpg" width="440" alt="Burg Altena: gate"><br><sub>Gate</sub></td></tr>
<tr><td><img src="../../docs/images/Burg_Altena/keep.jpg" width="440" alt="Burg Altena: keep"><br><sub>Keep</sub></td><td><img src="../../docs/images/Burg_Altena/north.jpg" width="440" alt="Burg Altena: north"><br><sub>North</sub></td></tr>
<tr><td><img src="../../docs/images/Burg_Altena/overview.jpg" width="440" alt="Burg Altena: overview"><br><sub>Overview</sub></td><td><img src="../../docs/images/Burg_Altena/top.jpg" width="440" alt="Burg Altena: top"><br><sub>From above</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_407_5684_1_nw_2021.tif`, `dgm1_32_407_5683_1_nw_2021.tif` |
| LoD2 buildings (CityGML) | `LoD2_32_407_5683_1_NW.gml`, `LoD2_32_407_5684_1_NW.gml` |
| 3D-Messdaten LiDAR | `3dm_32_407_5683_1_nw.laz`, `3dm_32_407_5684_1_nw.laz` |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/castle.json.gz`, `osm/paths.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

21 files. Shared with [`brick/core`](../../brick/core): `fetch_mesh.py`, `ldraw_lib.py`, `lod2.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_model.py`, `preview.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `bricks.py`, `config.json`, `layer_guide.py`, `lod2_raster.py`, `make_site.py`, `names_de.py`, `palette.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `voxelize.py`.

| Stage | Command |
|---|---|
| lidar_crop | by hand (see note) |
| mesh | by hand (see note) |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json work/vox.npz` |
| lod2 | `$PY pipeline/lod2_raster.py pipeline/config.json work/lod2.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,overview,keep,gate,east,north,top 256 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output && rm -rf output/Burg_Altena && mv output/website output/Burg_Altena` |

## How it is modelled



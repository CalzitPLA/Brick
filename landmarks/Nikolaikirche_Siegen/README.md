# Nikolaikirche mit Krönchen, Siegen

<p align="center"><img src="../../docs/images/Nikolaikirche_Siegen/hero.jpg" width="900" alt="Nikolaikirche mit Krönchen as a brick model"></p>

| Parts | Scale | Size (W × D × H) | 1 stud | Region | Built |
|---:|---|---|---|---|---|
| **69,245** | 1:50 | 154 × 102 × 119 cm | 0.4 m | Siegerland | 2026-11-28 |

**Reproducible:** rebuilding from the recorded inputs gives the same model, byte for byte - byte-identical: every model array, the LDraw file and the parts list (verified 2026-11-28, stages stylize, bricks; cluster environment: Python 3.11.2, NumPy 1.26.4, SciPy 1.10.1; pins in [`env/cluster.txt`](../../env/cluster.txt)).

## Rebuild

```sh
python -m brick show Nikolaikirche_Siegen
python -m brick build Nikolaikirche_Siegen ~/brick/Nikolaikirche_Siegen        # tiles, mesh, LiDAR crop, model, renders, guide, web page
```

## Renders

<table>
<tr><td><img src="../../docs/images/Nikolaikirche_Siegen/apse.jpg" width="440" alt="Nikolaikirche mit Krönchen: apse"><br><sub>Apse</sub></td><td><img src="../../docs/images/Nikolaikirche_Siegen/crown.jpg" width="440" alt="Nikolaikirche mit Krönchen: crown"><br><sub>Crown</sub></td></tr>
<tr><td><img src="../../docs/images/Nikolaikirche_Siegen/north.jpg" width="440" alt="Nikolaikirche mit Krönchen: north"><br><sub>North</sub></td><td><img src="../../docs/images/Nikolaikirche_Siegen/overview.jpg" width="440" alt="Nikolaikirche mit Krönchen: overview"><br><sub>Overview</sub></td></tr>
<tr><td><img src="../../docs/images/Nikolaikirche_Siegen/portal.jpg" width="440" alt="Nikolaikirche mit Krönchen: portal"><br><sub>Portal</sub></td><td><img src="../../docs/images/Nikolaikirche_Siegen/top.jpg" width="440" alt="Nikolaikirche mit Krönchen: top"><br><sub>From above</sub></td></tr>
<tr><td><img src="../../docs/images/Nikolaikirche_Siegen/tower.jpg" width="440" alt="Nikolaikirche mit Krönchen: tower"><br><sub>Tower</sub></td></tr>
</table>

## Data

| Source | Files |
|---|---|
| DGM1 terrain (1 m) | `dgm1_32_431_5636_1_nw_2021.tif` |
| LoD2 buildings (CityGML) | `LoD2_32_431_5636_1_NW.gml` |
| 3D-Messdaten LiDAR |  |
| 3D-Mesh NRW (I3S) | the leaf tiles over the model area, fetched by the `mesh` stage |
| OpenStreetMap snapshot | `osm/church.json.gz`, `osm/paths.json.gz` (© OpenStreetMap contributors, ODbL) |

Geobasis NRW data: Datenlizenz Deutschland – Zero – 2.0.

## Pipeline

25 files. Shared with [`brick/core`](../../brick/core): `frame.py`, `ldraw_lib.py`, `lod2.py`, `make_web.py`, `mesh_to_points.py`, `overview.py`, `peek_model.py`, `preview.py`, `web_template.html`.
Its own, in [`pipeline/`](pipeline): `bricks.py`, `church_geom.py`, `config.json`, `fetch_mesh.py`, `kroenchen.py`, `layer_guide.py`, `lod2_raster.py`, `make_site.py`, `names_de.py`, `palette.py`, `render_blender.py`, `site_config.json`, `site_template.html`, `stylize.py`, `voxelize.py`, `add_buildup_play.py`.

| Stage | Command |
|---|---|
| mesh | `$PY pipeline/fetch_mesh.py data/mesh 431400 5636270 431580 5636450` |
| mesh2 | `$PY pipeline/mesh_to_points.py data/mesh work/cloud.npz 431400 5636270 431580 5636450` |
| voxelize | `$PY pipeline/voxelize.py pipeline/config.json work/vox.npz` |
| step | `$PY pipeline/church_geom.py pipeline/config.json work/church.npz` |
| stylize | `$PY pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz` |
| bricks | `$PY pipeline/bricks.py work/model.npz output` |
| render | `$BLENDER -b --python pipeline/render_blender.py -- output hero,tower,portal,apse,north,overview,top 128 2400 1350` |
| render2 | `BG=0.16,0.32,0.66 SKY=0.35 EXPOSURE=0.05 $BLENDER -b --python pipeline/render_blender.py -- output crown 128 2400 1350` |
| guide | `$PY pipeline/layer_guide.py output output/renders/render_hero.png` |
| site | `$PY pipeline/make_site.py output && rm -rf output/Nikolaikirche_Siegen && mv output/website output/Nikolaikirche_Siegen` |
| play | `$PY pipeline/add_buildup_play.py --apply .` |

## How it is modelled

### Result
- **69,245 parts**, 62 part types in 19 colours
- **Scale 1 stud = 0.4 m (1:50)**, plate = 0.16 m; grid rotated by 13.85° to the tower–choir axis (`frame.py`)
- Footprint **192 × 128 studs = 154 × 102 cm** (incl. plinth margins), height 371 plate layers = **119 cm**.
  **Fits the standard Normstation (192 × 128)** exactly: 6 × 4 modules of 32 × 32 studs, 3 × 2 sections
  (Baustation rules 2026-11-28). The first build was 174 × 130; the extent was widened by 3.6 m east and west and
  trimmed by 0.8 m in the south (paving only) to match the grid; old config in `work/dev/config_174x130.json`.
- Model area 75.2 × 46.4 m (u −43.5…31.7, v −23.8…22.6 around x0 431489 / y0 5636359, EPSG:25832);
  centre 431483.4 / 5636357.0 = **50.87483 N, 8.02617 E**; block cut at 278.3 m, tower ground 282.3 m,
  gallery 315.3 m, crown rim 334.4 m, top of the vane star 336.7 m (laser max 336.8 m)
- Outputs in `output/`: `nikolaikirche_siegen.ldr`, `parts_list.csv`, `layer_guide.pdf` (371 layers, German),
  `renders/` (hero, crown, tower, portal, apse, north, overview, top; 2400 × 1350; crown on a blue sky backdrop),

### Data sources (Geobasis NRW, Datenlizenz Deutschland – Zero 2.0; OSM © contributors, ODbL)
- 3D-Mesh NRW (I3S, 27 leaf nodes, bbox ≈ 431400–431580 / 5636270–5636450, as reconstructed from the point cloud) → `work/cloud.npz` (colours of roofs, paving, foliage)
- LoD2 `data/lod2/LoD2_32_431_5636_1_NW.gml` → church ground polygon (cadastre footprint); its roof is far too
  generalised (ridge 7 m too low, tower a plain pyramid), so roofs and tower come from the laser scan
- DGM1 `data/dgm1/dgm1_32_431_5636_1_nw_2021.tif` (terrain)
- 3D-Messdaten `data/lidar/3dm_32_431_5636_1_nw.laz` → `work/lidar_crop.npy` (614k points, 431370–431610 /
  5636240–5636480, chunked laspy crop as in Soest)
- OSM: church way 43225921 (`data/osm/church.json`), streets/paths/squares/buildings (`data/osm/paths.json`)

### How the church is modelled
- `church_geom.py`: walls = LoD2 ground polygon, vertical from the DGM; roofs = RANSAC planes fitted to the laser scan
  (12 cm tolerance), grouped into units (hexagonal pyramid roof, choir, apse, annexes); tower shaft to the cornice.
- `stylize.py`: white render with oxblood-red pilaster strips and eave cornice, round-arched windows, arched frieze
  under the apse eaves; tower with red corner strips, arched friezes, four clocks, sound openings, west portal;
  cornice + gallery floor (2-stud band so the overhang is tied to the shaft), black railing, white drum with crosses,
  slate dome (solid core), white octagonal lantern, sand-green copper cap.
- `kroenchen.py` (tower top above the cap): copper neck, gilded ball, gilded star (3 crossing layers), mast; the
  Krönchen as a 3 → 5 → 7-stud bowl, a 2-stud band, eight round-brick posts with openings, band + outline rim, eight
  cone fleurons (tall on the axes, short on the diagonals); a 7-stud wind arrow of two staggered plates with a tail,
  and a cone star on top. Every shape was checked to pack into an interlocking structure (all layer parities).
- West steps: DGM1 smooths them into a ramp, so their heights come from the laser scan.
- Trees from the LiDAR CHM; trees whose trunk stands within 7 m of the church are dropped (user rule: facades visible).
  4 trees remain (one slim columnar tree in the widened east strip). Neighbouring houses are left out and their ground paved (Markt setts, flagstones, asphalt from OSM).

### Buildability (bricks.py changes, 2026-11-28)
- The packer's scan-order flip kept the same orientation preference (2×3 before 3×2) in every layer, so narrow
  details (crown ring, ball, railing) stacked without interlocking. The preference now alternates per layer.
- New global check `islands()`: parts without a stud path to the base. `support()` restores the hollowed voxels
  under an island's lowest part (terrain shells, tree bases), drops tiny or sliver foliage islands (crowns of trees
  outside the area) and gives a large floating crown a trunk. Before: 10,214 parts (13.6 %) unconnected; after:
  132 parts (0.2 %) in 9 eave-cornice strips (≤ 17 parts each) that hang one stud outside the wall and are held only
  sideways. The tower top, gallery, dome, lantern, ball, star and Krönchen are fully connected.

### Artistic additions (disclosed on the website)
- Windows, pilaster strips, cornices, arched friezes, clocks, sound openings after photos; gallery, dome, lantern,
  ball, star and Krönchen after photos and the laser-scan height profile; the Krönchen is 2.8 m wide instead of
  2.35 m so the openwork reads; neighbouring houses omitted and paved; trees near the church omitted, the others
  stylised; rock strata on the cut faces freely designed.

### Limitations / to check by hand
- 132 parts (9 eave-cornice strips) still have no stud path to the base (checker WARN).
- The real Krönchen is 2.35 m across (2.38 m per the city); the model's is 2.8 m. The gilded ball is shown gold
  (it looks dark in daylight photos).
- Window positions and the annexes' details are regularised, not measured.

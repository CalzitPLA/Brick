# The pipeline

From open geodata to a buildable brick model in nine stages. Every stage is a plain Python (or Blender) script in
the assembled project's `pipeline/` folder, reads and writes files under `data/`, `work/` and `output/`, and can be
run on its own (`brick run SLUG DIR --stages stylize,bricks`).

<p align="center"><img src="images/pipeline_strip.jpg" width="900" alt="Outline, laser heights, colours, bricks, render for the Unteres Schloss"></p>

## Data

| Product | Resolution | Used for |
|---|---|---|
| **DGM1** – digital terrain model (GeoTIFF, 1 km tiles) | 1 m | the ground under every stud column; terraces, ramparts, slopes |
| **LoD2** – 3D building models (CityGML) | roof surfaces | footprints, roof types, ridge and eave heights |
| **3D-Messdaten** – airborne laser scan (LAZ) | 10–20 points/m² | true roof heights, towers and spires, walls LoD2 does not know, single trees |
| **3D-Mesh NRW** – textured photo mesh (I3S SceneServer) | ~10 cm texture | solid volume of everything above ground, and the colours |
| **OpenStreetMap** (snapshot per landmark) | – | the outline of the landmark, walls, paths, water, named features |

All Geobasis NRW products are published under Datenlizenz Deutschland – Zero – 2.0 on opengeodata.nrw.de. Brick
fetches the tiles by their exact file name (with the survey year), so a rebuild uses the same survey.

## The grid

One cell = 1 stud × 1 stud × 1 plate. A stud is `stud_m` metres on the ground (0.5 m for the Wiesenkirche, 1 m for
the hill castles), a plate is 0.4 of a stud, so heights stay in true proportion. The grid is rotated to the main
axis of the building (`frame.py`, `theta_deg` in the config), so walls become straight rows of bricks instead of
staircases. Grid: *i* east along the axis, *j* north across it, *k* up.

## Stages

| Stage | Script | In → out |
|---|---|---|
| `lidar_crop` | `crop_lidar.py` / `lidar_crop.py` | LAZ tiles → `work/lidar_crop.npy` (x, y, z, class, return number), cropped while reading in chunks, so a 1 km tile never sits in RAM whole |
| `mesh` | `fetch_mesh.py`, `mesh_to_points.py` | the finest I3S nodes whose (rotated) bounding sphere touches the area → `data/mesh` → `work/cloud.npz`, a dense coloured point cloud sampled from the textured triangles |
| `voxelize` | `voxelize.py` | DGM1, cloud and LiDAR → `work/vox.npz`: bare-earth height per column, solid fraction of the mesh per voxel (4 × 4 sub-rays), mean texture colour, LiDAR vegetation and building counts, surface max |
| `lod2` | `lod2_raster.py`, `lod2.py` | CityGML → `work/lod2.npz`: building id, roof type, eave and ridge height per column |
| `stylize` | `stylize.py` (per landmark) | everything above → `work/model.npz`: a colour (LDraw code) and a kind per voxel |
| `bricks` | `bricks.py` | `model.npz` → `output/<slug>.ldr`, `parts_list.csv`, `parts.npy`, `parts_meta.json` |
| `render` | `render_blender.py` (Blender) | the parts → `output/renders/*.png`, Cycles, 2400 × 1350 |
| `guide` | `layer_guide.py` | the parts → `output/layer_guide.pdf`, one page per plate layer |
| `site` | `make_site.py`, `make_web.py` | → a self-contained web page with a Three.js viewer, layer slider and build-up animation, plus its zip |

## Stylize: the landmark itself

`stylize.py` is the one stage that is written for each landmark - it is where a voxel cloud becomes Burg Altena and
not just "a hill with buildings". The scripts share a toolbox:

- **Roofs from the laser.** Every building column is filled up to the 90th percentile of the single-return
  building-class points over it, so hipped, stepped and conical roofs come out of the measurement. Where the laser
  rises clearly above the LoD2 roof in a cluster of cells, the roof grows to it (turrets, dormers, chimneys).
- **Walls or roof.** Side faces between columns with a step of more than ~2.5 m are walls, smaller steps are roof
  (slopes on the slate, cheese slopes on 2-plate steps).
- **Towers from their profile.** Round towers are rebuilt ring by ring from the laser heights: shaft radius, hood,
  lantern, cap and finial up to the highest laser point (the Dicker Turm, the Sparrenburg tower and flagpole, the
  Wiesenkirche spires).
- **Façades.** Window axes on a fixed pitch, storeys counted from the ground in front of each façade, sills,
  surrounds, string courses, cornices; half-timbering in the Bergisch style for Schloss Burg; recessed arcades.
- **Colours from the photo mesh,** shadow-corrected per façade direction and mapped onto a palette of real brick
  colours, with fine mixes for rubble masonry and sandstone.
- **Trees from the canopy model.** Crowns are segmented from the LiDAR canopy height, each tree gets a trunk and a
  round or conical crown (birches with white trunks on the campus).
- **Terrain and plinth.** Cut faces at the model edge show soil and rock strata, the model stands on a dark plinth
  with the landmark's name in tiles.

Everything that is added rather than measured (windows, flags, clocks, strata, stylised trees) is listed as an
artistic addition in the landmark's README and on its web page.

## Bricks

`bricks.py` turns the voxel model into parts:

1. hollows the hidden interior, keeping a 2-stud shell, a 3-plate skin under the surfaces and 2 × 2 pillars;
2. puts 1 × 1 cheese slopes on 2-plate steps of terrain and roofs, tiles on smooth tops, round parts for trunks and
   finials;
3. packs bricks (3 plates high) where possible, then plates, alternating the packing direction per layer so the
   seams are staggered and the layers hold together;
4. writes the LDraw file with one step per plate layer, the parts list with LDraw ids and colours, and the data for
   the web viewer.

## A new landmark

```sh
python -m brick new Muenster_Prinzipalmarkt ~/brick/muenster
```

copies the core pipeline and the Unteres Schloss `stylize.py` and `config.json` as a starting point. Set the frame
(origin, rotation, extent, stud size), the tile names and the OSM ids in `pipeline/config.json`, download the tiles,
run the stages up to `lod2`, then work on `stylize.py` with the quick previews (`preview.py`, `peek_model.py`) until
it looks like the building. To make it a recipe, add it to `tools/import_landmark.py` and import it.

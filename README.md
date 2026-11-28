<p align="center"><img src="docs/images/collage.jpg" width="900" alt="Seven brick models of landmarks in North Rhine-Westphalia: the Unteres Schloss in Siegen large on top; below the Sparrenburg, Schloss Burg, the Wiesenkirche in Soest, Burg Altena, Burg Schnellenberg and the Emmy-Noether-Campus"></p>

<h1 align="center">Brick</h1>

<p align="center"><b>Landmarks as brick models, computed from the Digitaler Zwilling NRW - and rebuilt byte for byte.</b></p>

<p align="center">
<img alt="7 landmarks" src="https://img.shields.io/badge/landmarks-7-2b6cb0">
<img alt="637,000 parts" src="https://img.shields.io/badge/parts-637%2C000-2b6cb0">
<img alt="reproducible: byte-identical" src="https://img.shields.io/badge/rebuild-byte--identical-2f855a">
<img alt="Python 3.11+" src="https://img.shields.io/badge/python-3.11%2B-444">
<img alt="Blender 4.3" src="https://img.shields.io/badge/render-Blender%204.3-444">
<img alt="Licence GPL-3.0" src="https://img.shields.io/badge/licence-GPL--3.0-444">
</p>

Brick turns open geodata of North Rhine-Westphalia - laser scans, 3D buildings, the photo mesh and the terrain -
into stud-and-tube brick models of real landmarks: castles, a palace, a Gothic church, a university campus. Each model
comes out as an LDraw file, a parts list, photo-real renders, a building guide with one page per layer, and an
interactive 3D web page.

Every landmark is a **recipe**: the exact pipeline it was built with, the data tiles, the OpenStreetMap snapshot and
the hashes of the finished model. `brick` puts the pipeline back together and runs it - and the result is the same
model, down to the last brick.

## Landmarks

<!-- landmarks -->
<table>
<tr><td width="50%"><a href="landmarks/Unteres_Schloss_Siegen"><img src="docs/images/Unteres_Schloss_Siegen/hero.jpg" alt="Unteres Schloss, Siegen"></a><br><b>Unteres Schloss</b>, Siegen<br><sub>104,493 parts · 1:100 · 183 × 160 × 46 cm</sub></td><td width="50%"><a href="landmarks/ENC_Uni_Siegen"><img src="docs/images/ENC_Uni_Siegen/hero.jpg" alt="Emmy-Noether-Campus, Siegen"></a><br><b>Emmy-Noether-Campus</b>, Siegen<br><sub>68,990 parts · 1:190 · 171 × 87 × 32 cm</sub></td></tr>
<tr><td width="50%"><a href="landmarks/Schloss_Burg_Solingen"><img src="docs/images/Schloss_Burg_Solingen/hero.jpg" alt="Schloss Burg, Solingen"></a><br><b>Schloss Burg</b>, Solingen<br><sub>118,397 parts · 1:125 · 142 × 163 × 59 cm</sub></td><td width="50%"><a href="landmarks/Sparrenburg_Bielefeld"><img src="docs/images/Sparrenburg_Bielefeld/hero.jpg" alt="Sparrenburg, Bielefeld"></a><br><b>Sparrenburg</b>, Bielefeld<br><sub>113,561 parts · 1:125 · 176 × 138 × 67 cm</sub></td></tr>
<tr><td width="50%"><a href="landmarks/Burg_Schnellenberg_Attendorn"><img src="docs/images/Burg_Schnellenberg_Attendorn/hero.jpg" alt="Burg Schnellenberg, Attendorn"></a><br><b>Burg Schnellenberg</b>, Attendorn<br><sub>95,316 parts · 1:125 · 178 × 106 × 52 cm</sub></td><td width="50%"><a href="landmarks/Wiesenkirche_Soest"><img src="docs/images/Wiesenkirche_Soest/hero.jpg" alt="Wiesenkirche, Soest"></a><br><b>Wiesenkirche</b>, Soest<br><sub>56,945 parts · 1:63 · 123 × 93 × 123 cm</sub></td></tr>
<tr><td width="50%"><a href="landmarks/Burg_Altena"><img src="docs/images/Burg_Altena/hero.jpg" alt="Burg Altena, Altena"></a><br><b>Burg Altena</b>, Altena<br><sub>79,298 parts · 1:125 · 86 × 182 × 60 cm</sub></td></tr>
</table>
<!-- /landmarks -->

## From data to bricks

<p align="center"><img src="docs/images/pipeline_strip.jpg" width="900" alt="Five steps for the Unteres Schloss: the OpenStreetMap outline, the laser heights on the rotated grid, the photo-mesh colours from above, the voxel preview in bricks, and the final render"></p>

| Stage | What happens |
|---|---|
| `lidar_crop` | the 3D-Messdaten point cloud (10-20 points per m²), cropped to the model area while reading |
| `mesh` | the 3D-Mesh NRW leaf tiles (I3S) over the area, turned into a coloured point cloud |
| `voxelize` | terrain from DGM1 and solid volume from the mesh on a stud grid - rotated to the main building axis, 1 stud = 0.5-1 m |
| `lod2` | LoD2 CityGML buildings rasterised onto the same grid: footprints, roof types, ridge heights |
| `stylize` | the landmark itself: roofs from the laser heights, façades with window axes and string courses, towers from their laser profile, trees from the canopy model, terrain cut faces, the name plate |
| `bricks` | voxels to parts: bricks, plates, slopes and tiles laid layer by layer so the layers interlock, then the LDraw file and the parts list |
| `render` | Blender Cycles: hero, overview, top view and details at 2400 × 1350 |
| `guide` | the building guide: a PDF page per plate layer with the new parts and a parts list |
| `site` | a self-contained web page with a Three.js viewer, a layer slider and a build-up animation |

More in [docs/PIPELINE.md](docs/PIPELINE.md).

## Exactly the same model, every time

A rebuild is only worth something if it is the *same* model. For every landmark, Brick re-ran the modelling and brick
stages from the recorded inputs and compared the results with the originals:

| Landmark | Model arrays | LDraw file | Parts list | Environment |
|---|---|---|---|---|
| Burg Altena | identical | identical | identical | laptop |
| Wiesenkirche Soest | identical | identical | identical | laptop |
| Burg Schnellenberg | identical | identical | identical | laptop |
| Sparrenburg | identical | identical | identical | laptop |
| Schloss Burg | identical | identical | identical | laptop |
| Emmy-Noether-Campus | identical | identical | identical | cluster |
| Unteres Schloss | identical | identical | identical | cluster |

How: each recipe lists every pipeline file with its SHA-256, so `brick` assembles exactly the code that made the
model (shared modules from [`brick/core`](brick/core), landmark-specific ones from `landmarks/<slug>/pipeline/`). The
OpenStreetMap data is stored as the snapshot that was used, the Geobasis tiles are fetched by their exact file name
(survey year included), and the numeric environment is pinned in [`env/`](env): floating-point results differ
slightly between NumPy versions (29 of 7 million voxels for the Unteres Schloss), so a model is reproduced in the
environment it was built in. Details in [docs/REPRODUCIBILITY.md](docs/REPRODUCIBILITY.md).

```text
$ python -m brick verify Unteres_Schloss_Siegen --inputs ~/acquise/Unteres_Schloss_Siegen
IDENTICAL  Unteres_Schloss_Siegen
    ok  model.npz: 11/11 arrays identical
    ok  output/unteres_schloss_siegen.ldr: byte-identical
    ok  output/parts_list.csv: byte-identical
```

## Quick start

```sh
git clone https://github.com/CalzitPLA/Brick && cd Brick
python3 -m venv .venv && .venv/bin/pip install -r env/laptop.txt   # or env/cluster.txt, see the landmark
.venv/bin/python -m brick list
.venv/bin/python -m brick fetch-ldraw                                 # LDraw parts library, once
.venv/bin/python -m brick build Sparrenburg_Bielefeld ~/brick/sparrenburg
```

`build` assembles the project folder, downloads the DGM1, LoD2 and LiDAR tiles from opengeodata.nrw.de (reusing
tiles TwinBrick-it already has), fetches the mesh and runs every stage; at the end it compares the model with the
recipe's reference. Rendering needs Blender 4.3 (`--blender PATH`); the heavy stages want 8+ GB of RAM and a GPU
for Cycles.

| Command | |
|---|---|
| `brick list` | the landmarks, their part counts, scales and sizes |
| `brick show SLUG` | data, grid, pipeline files and stages of one landmark |
| `brick build SLUG DIR [--from STAGE]` | everything, from the tiles to the web page |
| `brick assemble SLUG DIR` / `brick run SLUG DIR --stages a,b` | only the project folder / single stages |
| `brick verify SLUG --inputs DIR` | rebuild from recorded intermediates and compare with the reference |
| `brick new NAME DIR` | start a new landmark from the core pipeline |

## What you get

<table>
<tr>
<td width="50%"><img src="docs/images/guide_page.jpg" alt="A page of the building guide: layer 61 of 144 of the Unteres Schloss, the new parts drawn on a stud grid, with the parts of this layer listed on the right"><br><sub><b>Building guide</b> - one page per plate layer, the new parts on the stud grid, the layer's parts list beside it</sub></td>
<td width="50%"><img src="docs/images/Unteres_Schloss_Siegen/turm.jpg" alt="The Dicker Turm of the Unteres Schloss in bricks: white shaft, hood, bell lantern and golden finial"><br><sub><b>Renders</b> - Blender Cycles, every detail view of the recipe; here the Dicker Turm, rebuilt ring by ring from its laser profile</sub></td>
</tr>
</table>

- `<slug>.ldr` - the model in LDraw, one step per plate layer (opens in LDView, LeoCAD, Stud.io, BrickLink Studio)
- `parts_list.csv` - every part with its LDraw id, colour and quantity
- `layer_guide.pdf` - the building guide (German)
- `renders/` - hero, overview, top view and details
- a web page with an interactive 3D viewer, a layer slider and „▶ Aufbau abspielen“

## The build station

<table>
<tr>
<td width="50%"><img src="docs/images/station/station_gesamt.jpg" alt="The build station in CAD: a wooden table with the Wiesenkirche model on a modular base plate, a projector on a gantry above it"><br><sub>A transportable table with a projector on a gantry that lights up, layer by layer, where each brick goes</sub></td>
<td width="50%"><img src="docs/images/station/sektion_explosion.jpg" alt="Exploded view of one table section: base plates on a wooden frame with 3D-printed connectors"><br><sub>Modular base plates on a wooden frame with 3D-printed connectors, so groups build sections in parallel</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/images/station/projector_layer_151.jpg" alt="Projector slice: layer 151 of the Wiesenkirche, the parts of this layer outlined on black"><br><sub>The projector image for one layer, computed from the model</sub></td>
<td width="50%"><img src="docs/images/station/transportkiste.jpg" alt="The transport crate with the finished model inside, held by braces"><br><sub>The model travels in a crate on its own base</sub></td>
</tr>
</table>

Designed in FreeCAD, with the projector slices and pick lists computed from the model; prototyped for the
Wiesenkirche Soest. In development.

## Family

Brick is the landmark edition of two open tools:

- **[TwinBrick it](https://github.com/CalzitPLA/TwinBrick-it)** - any place on earth as a brick tile, automatically:
  a GPS point, a shape and a scale. Same data (Digitaler Zwilling NRW), shared tile cache.
- **[Legolize it](https://github.com/CalzitPLA/Legolize-it)** - any STL or STEP part as a brick model, with FreeCAD
  export, STL for 3D printing and a building manual. TwinBrick it uses it to lay its bricks.

Where TwinBrick it makes a tile of any place in minutes, Brick spends the effort on one building: its roof shapes,
window axes and towers are modelled by hand in the landmark's `stylize.py`, checked against the laser scan.

## Development

Seven landmarks in four days, each one adding to the pipeline: Burg Altena brought the terrain and the trees,
the Wiesenkirche the rotated grid and the tracery spires, Burg Schnellenberg the LiDAR-built walls, Schloss Burg the
half-timbering, the Unteres Schloss the window axes and façade details. The story, with what each model added and
how it was built with Claude Code, is in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Data and licences

- Geobasis NRW, Bezirksregierung Köln: DGM1, 3D-Gebäudemodell LoD2, 3D-Messdaten (LiDAR), 3D-Mesh NRW -
  [Datenlizenz Deutschland – Zero – 2.0](https://www.govdata.de/dl-de/zero-2-0).
- OpenStreetMap snapshots in `landmarks/*/osm/`: © OpenStreetMap contributors,
  [ODbL](https://opendatacommons.org/licenses/odbl/).
- Three.js (`brick/vendor/web`): MIT licence. LDraw parts library: downloaded at run time, CC BY 2.0 / CC BY 4.0.
- Brick itself: [GPL-3.0](LICENSE).

LEGO® is a trademark of the LEGO Group, which does not sponsor, authorise or endorse this project. The models use
the common stud-and-tube 8 mm system and can be built with compatible bricks.

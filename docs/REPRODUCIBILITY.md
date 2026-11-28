# Reproducibility

A landmark in Brick is not a description of how a model *could* be made: it is the record of how it *was* made,
complete enough to make it again - the same voxels, the same parts, the same LDraw file.

## What a recipe holds

`landmarks/<slug>/recipe.json`:

| Field | |
|---|---|
| `pipeline` | every file of the original pipeline folder with its SHA-256, and whether it is the shared version in `brick/core/` or the landmark's own in `landmarks/<slug>/pipeline/` |
| `data` | the exact DGM1, LoD2 and LiDAR file names (survey year included) and the hashes of the OpenStreetMap snapshot in `osm/` |
| `stages` | the commands, in order, as they were run |
| `environment` | where it was built - laptop or cluster - with Python, NumPy and SciPy versions; the full pins are in `env/` |
| `reference` | SHA-256 of every array in `work/model.npz`, of the LDraw file and of the parts list |
| `verified` | when the rebuild was last checked and what came out |

`brick assemble` writes the pipeline only if every file matches its hash, so the code that runs is the code that
made the model. OpenStreetMap changes every day; the snapshot does not.

## The check

`brick verify SLUG --inputs DIR` copies the recorded intermediates (`vox.npz`, `lod2.npz`, `lidar_crop.npy`,
`cloud.npz` and the like, from `work/`, `cache/` and `data/`) from a finished project, re-runs the modelling with the
recipe's code and OSM snapshot, and compares. The stages it re-runs are the recipe's `verify` list: the modelling (`stylize`, for Bonn also `compose`),
`bricks`, and for the models made buildable afterwards the stud-path repair `connect` (`fix_connectivity.py`).

<!-- verified -->
| Landmark | Parts | Stages re-run | Model arrays | LDraw file | Parts list | Environment |
|---|---:|---|---|---|---|---|
| [Bruchhauser Steine, Olsberg](../landmarks/Bruchhauser_Steine_Olsberg) | 120,141 | stylize, bricks | identical | identical | identical | cluster |
| [Burg Altena, Altena](../landmarks/Burg_Altena) | 79,298 | stylize, bricks | identical | identical | identical | laptop |
| [Burg Schnellenberg, Attendorn](../landmarks/Burg_Schnellenberg_Attendorn) | 95,316 | stylize, bricks | identical | identical | identical | laptop |
| [Drachenfels & Drachenfelsbahn, Königswinter](../landmarks/Drachenfels_Koenigswinter) | 67,138 | stylize, bricks | identical | identical | identical | cluster |
| [Emmy-Noether-Campus, Siegen](../landmarks/ENC_Uni_Siegen) | 71,624 | stylize, bricks, connect, recolour | identical | identical | identical | cluster |
| [Externsteine, Horn-Bad Meinberg](../landmarks/Externsteine) | 48,179 | stylize, bricks | identical | identical | identical | cluster |
| [Hermannsdenkmal, Detmold](../landmarks/Hermannsdenkmal_Detmold) | 45,642 | stylize, bricks, connect | identical | identical | identical | cluster |
| [Hohenzollernbrücke, Köln](../landmarks/Koeln_Hohenzollernbruecke) | 23,216 | stylize, bricks, connect | identical | identical | identical | cluster |
| [Markt und Beethoven-Haus, Bonn](../landmarks/Bonn_Markt_Beethoven) | 70,364 | stylize, compose, bricks | identical | identical | identical | cluster |
| [Müngstener Brücke, Solingen / Remscheid](../landmarks/Muengstener_Bruecke) | 75,610 | stylize, bricks | identical | identical | identical | cluster |
| [Nikolaikirche mit Krönchen, Siegen](../landmarks/Nikolaikirche_Siegen) | 69,245 | stylize, bricks | identical | identical | identical | cluster |
| [Oberes Schloss, Siegen](../landmarks/Oberes_Schloss_Siegen) | 95,258 | stylize, bricks, connect | identical | identical | identical | cluster |
| [Rathaus am Markt, Aachen](../landmarks/Aachen_Rathaus) | 43,500 | stylize, bricks, connect | identical | identical | identical | cluster |
| [Schloss Augustusburg, Brühl](../landmarks/Schloss_Bruehl) | 30,965 | bricks, connect | identical | identical | identical | cluster |
| [Schloss Burg, Solingen](../landmarks/Schloss_Burg_Solingen) | 120,596 | stylize, bricks, connect | identical | identical | identical | laptop |
| [Sparrenburg, Bielefeld](../landmarks/Sparrenburg_Bielefeld) | 113,561 | stylize, bricks | identical | identical | identical | laptop |
| [St.-Georg-Schanze, Winterberg](../landmarks/Schanze_Winterberg) | 68,985 | stylize, bricks | identical | identical | identical | cluster |
| [Unteres Schloss, Siegen](../landmarks/Unteres_Schloss_Siegen) | 104,493 | stylize, bricks | identical | identical | identical | cluster |
| [Wiesenkirche, Soest](../landmarks/Wiesenkirche_Soest) | 56,945 | stylize, bricks | identical | identical | identical | laptop |
<!-- /verified -->

The array `cfg` in `model.npz` is a copy of `config.json` and is not compared: Schloss Burg's config gained a key for
its web page after the model was built.

## The environment matters

Floating-point results depend on the library versions. Rebuilding the Unteres Schloss (made on the cluster with
NumPy 1.26 / SciPy 1.10) on the laptop with NumPy 2.5 / SciPy 1.18 changes one cell of the building segmentation,
and with it 29 of 7 million voxels - the model looks the same, but it is not the same file. So each recipe names
its environment, and `env/laptop.txt` and `env/cluster.txt` pin the packages:

<!-- environments -->
| Environment | Python | NumPy | SciPy | Landmarks |
|---|---|---|---|---|
| cluster | 3.11.2 | 1.26.4 | 1.10.1 | Bruchhauser Steine, Drachenfels & Drachenfelsbahn, Emmy-Noether-Campus, Externsteine, Hermannsdenkmal, Hohenzollernbrücke, Markt und Beethoven-Haus, Müngstener Brücke, Nikolaikirche mit Krönchen, Oberes Schloss, Rathaus am Markt, Schloss Augustusburg, St.-Georg-Schanze, Unteres Schloss |
| laptop | 3.13.5 | 2.5.5 | 1.18.1 | Burg Altena, Burg Schnellenberg, Schloss Burg, Sparrenburg, Wiesenkirche |
<!-- /environments -->

## From raw data

`brick build` goes further back: it downloads the tiles by name, fetches the photo mesh and runs every stage. That
reproduces the model as long as the inputs are the same:

- **Geobasis tiles** are versioned by survey year in their file names, and the recipes' tiles were all still
  offered on 2026-11-28. If a tile is replaced by a newer survey, `brick` says so instead of using the new one.
- **The photo mesh** is read from the live I3S service; a new flight would change colours and volumes.
- **Burg Altena and the Wiesenkirche** were the first two models: their LiDAR crop (and Altena's mesh download)
  were run by hand in the session, not with a script, so for them the rebuild starts from the recorded
  `lidar_crop.npy` and `cloud.npz`.

Renders (Cycles noise, GPU), PDFs and zips (time stamps) are rebuilt but not compared byte for byte; they follow
from the parts, which are.

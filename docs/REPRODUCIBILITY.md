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
`cloud.npz`) from a finished project, re-runs `stylize` and `bricks` with the recipe's code and OSM snapshot, and
compares. On 2026-11-28 all seven landmarks came out identical: every model array, the LDraw file and the parts
list, byte for byte.

```text
IDENTICAL  Burg_Altena                     8/8 arrays · LDraw · parts list      laptop
IDENTICAL  Wiesenkirche_Soest              8/8 arrays · LDraw · parts list      laptop
IDENTICAL  Burg_Schnellenberg_Attendorn   12/12 arrays · LDraw · parts list     laptop
IDENTICAL  Sparrenburg_Bielefeld           9/9 arrays · LDraw · parts list      laptop
IDENTICAL  Schloss_Burg_Solingen           8/8 arrays · LDraw · parts list      laptop
IDENTICAL  ENC_Uni_Siegen                 11/11 arrays · LDraw · parts list     cluster
IDENTICAL  Unteres_Schloss_Siegen         11/11 arrays · LDraw · parts list     cluster
```

The array `cfg` in `model.npz` is a copy of `config.json` and is not compared: Schloss Burg's config gained a key for
its web page after the model was built.

## The environment matters

Floating-point results depend on the library versions. Rebuilding the Unteres Schloss (made on the cluster with
NumPy 1.26 / SciPy 1.10) on the laptop with NumPy 2.5 / SciPy 1.18 changes one cell of the building segmentation,
and with it 29 of 7 million voxels - the model looks the same, but it is not the same file. So each recipe names
its environment, and `env/laptop.txt` and `env/cluster.txt` pin the packages:

| Environment | Python | NumPy | SciPy | Landmarks |
|---|---|---|---|---|
| laptop | 3.13.5 | 2.5.5 | 1.18.1 | Burg Altena, Wiesenkirche Soest, Burg Schnellenberg, Sparrenburg, Schloss Burg |
| cluster | 3.11.2 | 1.26.4 | 1.10.1 | Emmy-Noether-Campus, Unteres Schloss |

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

# Development

Brick grew model by model in four days, from a first castle to nineteen landmarks and a pipeline that rebuilds each of
them exactly. Every model added something the next one could use.

| Date | Landmark | What it added |
|---|---|---|
| 25.11. | **Burg Altena** | The pipeline itself: the photo mesh as a coloured point cloud, the voxel grid on DGM1 terrain, a hill castle at 1 stud = 1 m, single trees from the laser canopy, the building guide and the 3D web page. The brief: *„make it really detailed and artsy“*. |
| 25.11. | **Wiesenkirche Soest** | The rotated grid (`frame.py`) so the church axis runs along the studs, 1 stud = 0.5 m, the openwork tracery spires up to the measured tips, Soest green sandstone. |
| 26.11. | **Burg Schnellenberg** | Buildings from the laser scan where LoD2 is too coarse: every column filled to the 90th percentile of the roof returns; the chunked LiDAR crop; conifers as cones. |
| 26.11. | **Sparrenburg** | A tower rebuilt from its laser profile up to the flagpole tip; battered walls and the four Rondelle from the terrain model; rotated I3S bounding boxes. |
| 27.11. | **Schloss Burg** | LoD2 volumes with a laser roof lift (turrets, dormers, the conical roof of the battery tower); Bergisch half-timbering; grauwacke rubble masonry. |
| 27.11. | – | Heavy stages on the cluster: 32 cores, 377 GB RAM, two RTX 5000 Ada; models in parallel. |
| 27.11. | **Emmy-Noether-Campus** | A university campus: roof lanterns found in the laser maxima, window bands per storey, birches on the meadow. |
| 27.11. | **Unteres Schloss** | Palace façades: window axes with sandstone surrounds, string course, cornice, dormers, the arcade, the risalit with pediment and clock; the Dicker Turm ring by ring. |
| 28.11. | – | The build-up animation on the web page; the build station in FreeCAD with projector slices; Brick: recipes, assembly by hash, verification. |
| 28.11. | – | The stud-path repair `fix_connectivity.py`: every part gets a path of studs down to the base; trunks of round bricks up into lifted tree crowns, hidden bridging plates and columns in hills and buildings. |
| 28.11. | **Oberes Schloss** | A palace on a hilltop on a turned grid: the pavilion tower with its welsche Haube, Grafenhaus, chapel and courtyard. |
| 28.11. | **Nikolaikirche** | The hexagonal nave, the white and red tower with its gallery and the golden Krönchen at 1:50. |
| 28.11. | **St.-Georg-Schanze** | A ski jump on the jump axis: in-run, take-off table and landing hill in cheese slopes, under snow. |
| 28.11. | **Drachenfels** | A whole hill at 1 stud = 5 m: castle ruin, plateau, Schloss Drachenburg and the rack railway with its trains. |
| 28.11. | **Bruchhauser Steine** | Rock as true 3D from the photo mesh and the laser scan instead of a height field: four porphyry crags in the forest. |
| 28.11. | **Bonn, Markt and Beethoven-Haus** | Two partial models, 240 m apart, composed on one L-shaped plinth (`compose`). |
| 28.11. | **Externsteine** | Sandstone towers in true 3D from mesh and laser together, with stairs and the bridge; the pond as a water level. |
| 28.11. | **Hermannsdenkmal** | A statue from the photo mesh: the figure with the raised sword on its domed base, 85 cm tall in the model. |
| 28.11. | **Müngstener Brücke**, **Hohenzollernbrücke** | Steel truss bridges: arches and truss planes measured in the laser scan, piers, trains and ships. |
| 28.11. | **Rathaus Aachen** | A Gothic façade with two rows of figures in niches and the Granusturm, on the walls of Charlemagne's hall. |
| 28.11. | **Schloss Augustusburg** | A baroque garden: the broderie parterre in tiles in front of the garden front and its mansard roofs. |

## Built with Claude Code

Every model was developed in conversation with Claude Code (Claude Opus 5.5): the prompts set the goal and the
taste, Claude wrote and ran the pipeline, looked at its own renders and iterated. Long builds ran as background
agents, several in parallel. The numbers below cover the sessions in which the models and the build station were
made.

<!-- stats:start -->
**Snapshot 28.11.2026 20:51:** 102 user prompts · 56 subagents · 5 989 model requests · 1,548 M tokens (97% cache reads) · **$632.24 API-equivalent** · 5-hour limit reached 8× in 82 h. Details in [`development/STATS.md`](development/STATS.md).

<picture><source media="(prefers-color-scheme: dark)" srcset="development/img/cumulative_dark.png"><img alt="Cumulative API-equivalent cost over time" src="development/img/cumulative_light.png" width="100%"></picture>
<!-- stats:end -->

- [All prompts](development/PROMPTS.md), as typed, in time order
- [Token usage](development/STATS.md) by day, session, agent and tool, with the method
- Raw data: [`requests.csv`](development/requests.csv) (one row per model request), [`summary.json`](development/summary.json)

Regenerate with `python3 tools/devlog/extract.py && python3 tools/devlog/report.py`.

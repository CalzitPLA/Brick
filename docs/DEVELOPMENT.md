# Development

Brick grew model by model in four days, from a first castle to seven landmarks and a pipeline that rebuilds each of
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

In progress, in the same pipeline: the Oberes Schloss in Siegen, the Nikolaikirche with its crown, the Drachenfels
with its rack railway, the Bruchhauser Steine (rock as true 3D from the mesh), the ski jump in Winterberg, and the
Markt in Bonn with the Altes Rathaus and the Beethoven-Haus.

## Built with Claude Code

Every model was developed in conversation with Claude Code (Claude Opus 5.5): the prompts set the goal and the
taste, Claude wrote and ran the pipeline, looked at its own renders and iterated. Long builds ran as background
agents, several in parallel. The numbers below cover the sessions in which the models and the build station were
made.

<!-- stats:start -->
**Snapshot 28.11.2026 09:47:** 55 user prompts · 21 subagents · 2 458 model requests · 579 M tokens (97% cache reads) · **$265.28 API-equivalent** · 5-hour limit reached 8× in 71 h. Details in [`development/STATS.md`](development/STATS.md).

<picture><source media="(prefers-color-scheme: dark)" srcset="development/img/cumulative_dark.png"><img alt="Cumulative API-equivalent cost over time" src="development/img/cumulative_light.png" width="100%"></picture>
<!-- stats:end -->

- [All prompts](development/PROMPTS.md), as typed, in time order
- [Token usage](development/STATS.md) by day, session, agent and tool, with the method
- Raw data: [`requests.csv`](development/requests.csv) (one row per model request), [`summary.json`](development/summary.json)

Regenerate with `python3 tools/devlog/extract.py && python3 tools/devlog/report.py`.

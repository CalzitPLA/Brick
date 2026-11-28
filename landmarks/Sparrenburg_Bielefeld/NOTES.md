## Result
| | |
|---|---|
| Scale | 1 stud = 1 m, 1 plate = 0.4 m → **approx. 1:125**, true vertical proportions |
| Footprint | 220 × 172 studs incl. plinth = **176 × 138 cm** (model area 216 × 160 m) |
| Height | 209 plates = **67 cm** (plinth to the tip of the flagpole) |
| Parts | **113,561** – plinth 5,118 · hill/terrain 52,387 · castle and walls 20,183 · trees 35,873; 61 part types, 18 colours |
| Orientation | grid rotated 137.5° so the studs follow the long north-east wall (city side); the name plate faces the city (NE) |
| Model centre | 52.01495 N, 8.52671 E (EPSG:25832 467519.4 / 5762806.8) |

The part count is above the brief's rough 20k–90k range: at 1 m per stud the fortress alone is 195 m long, and the
wooded slopes around it are a large terrain surface. Every part is attached (floater check: 0 unconnected).

Outputs in `output/`: `sparrenburg_bielefeld.ldr` (one STEP per plate layer), `parts_list.csv`, `layer_guide.pdf`
(German, A3, 209 layers + parts list), `renders/` (hero, tower, rondell, courtyard, west, overview, top; 2400 × 1350,

## Data (Geobasis NRW, Datenlizenz Deutschland – Zero – 2.0)
| Dataset | Use | Source |
|---|---|---|
| 3D-Mesh NW (I3S) | masonry above ground, colours | `https://www.gis.nrw.de/geobasis/3D_mesh/SceneServer` – 92 leaf tiles (67 MB) |
| DGM1 | the hill incl. fortress platform, Rondelle, Scherpentiner | `opengeodata.nrw.de/produkte/geobasis/hm/dgm1_tiff/dgm1_tiff/dgm1_32_467_5762_1_nw_2022.tif` |
| LoD2 CityGML | restaurant (7 parts), garage; tower footprint/axis | `.../3dg/lod2_gml/lod2_gml/LoD2_32_467_5762_1_NW.gml` |
| 3dm LiDAR | trees, tower and flagpole heights, canopy removal | `.../hm/3dm_l_las/3dm_l_las/3dm_32_467_5762_1_nw.laz` (cropped while reading, 17 pts/m²) |
| OpenStreetMap (ODbL) | castle outline (way 19789175), walls, paths, statue node | Overpass API |

Tower check against the laser scan: battlements 207.8 m, flagpole tip 221.65 m, courtyard 176.5 m → 31.3 / 45.2 m,
matching the official 31.5 m / 45.2 m on bielefeld.jetzt/sparrenburg. LoD2 ends the tower flat at 206.8 m.

## How the castle is built (`stylize.py`)
* Terrain = DGM1, which already contains the fortress platform and the four Rondelle as steep steps. Steps taller
  than 2.4 m inside the fortress (castle outline + 3 m, OSM walls) are faced with masonry; on battered faces the
  whole face is stone. Smaller steps on the slopes keep the surface colour; cut faces at the model edge get soil and
  invented tilted strata.
* Masonry above ground = photo-mesh solid inside the fortress zone, at least 2 plates above the bare earth; tree
  canopies are removed with the LiDAR vegetation counts, isolated tall pillars (trunk remnants) are dropped.
* Restaurant from LoD2 (hipped clay-tile roofs, light rendered walls, window rows).
* Tower rebuilt from LiDAR: round base r 6.6 m to 188.5 m with crenellated parapet, shaft r 4.7 m, corbel and
  crenellation to 207.8 m, platform with stair hatch, flagpole to 221.65 m with a red-white chevron flag hanging
  from one plate gripped by the pole.
* 97 trees from the LiDAR canopy (Altena logic), bushes, lawn/forest floor/paving from the aerial colours and OSM paths.
* Plinth with gold name plate SPARRENBURG BIELEFELD on the city side.

## Artistic additions (also listed on the website)
Restaurant windows, slit windows in the tower, the stair hatch on the platform, the flag, the stylised monument to
the Great Elector (statue position from OSM), stylised trees, invented strata on the cut faces. Wall colours use
the brightness of the aerial texture only (its hue on vertical faces is shadowed and blue-tinted) mapped to a dark
tan / light grey sandstone mosaic. Clinic and residential buildings at the edge of the area are left out.

## Limitations
* The excavated foundations, gate house, bridge and visitor centre come from the photo mesh at 1 m resolution:
  recognisable as low walls and blocks, not detailed.
* The battered south-west wall shows the 1 m staircase of the terrain model as diagonal bands of stone.
* The Kasematten (underground passages) are not in the data and not modelled.
* At 113,561 parts the model is larger than the brief's guideline; a smaller extent or 1.25 m per stud would bring it
  below 90k.
* Wikimedia reference photos in `work/ref/` were used for comparison only (CC BY-SA), not in any output.

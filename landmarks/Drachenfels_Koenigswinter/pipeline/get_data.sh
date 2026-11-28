#!/usr/bin/env bash
# Download LiDAR + LoD2 tiles (into data/ on the cluster) and walk the 3D-mesh tree (dry run).
set -e
mkdir -p data/lidar data/lod2
B=https://www.opengeodata.nrw.de/produkte/geobasis
for t in 372_5614 373_5613 373_5614; do
  [ -s data/lidar/3dm_32_${t}_1_nw.laz ] || curl -s -m 900 -A "brick-model-research/1.0" -o data/lidar/3dm_32_${t}_1_nw.laz $B/hm/3dm_l_las/3dm_l_las/3dm_32_${t}_1_nw.laz
  [ -s data/lod2/LoD2_32_${t}_1_NW.gml ] || curl -s -m 300 -A "brick-model-research/1.0" -o data/lod2/LoD2_32_${t}_1_NW.gml $B/3dg/lod2_gml/lod2_gml/LoD2_32_${t}_1_NW.gml
done
ls -la data/lidar data/lod2

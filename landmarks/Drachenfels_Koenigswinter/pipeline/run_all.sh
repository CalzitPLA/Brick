#!/usr/bin/env bash
# Full model pipeline on the cluster (run from the project root): data crops -> voxels -> model -> parts
set -e
B="372800 5613750 373775 5614890"
$PY -I pipeline/crop_lidar.py pipeline/config.json data/lidar_crop.npy 8
$PY -I pipeline/fetch_mesh.py data/mesh $B 20 | tail -2
$PY -I pipeline/mesh_to_points.py data/mesh data/cloud.npz $B 4 | tail -2
$PY -I pipeline/voxelize.py pipeline/config.json work/vox.npz | tail -3
$PY -I pipeline/lod2_raster.py pipeline/config.json work/lod2.npz | tail -2
$PY -I pipeline/lidar_cols.py pipeline/config.json work/vox.npz work/lidar_cols.npz
$PY -I pipeline/stylize.py pipeline/config.json work/vox.npz work/model.npz > work/stylize.log 2>&1 || { tail -20 work/stylize.log; exit 1; }
grep -vE "Warning|astype" work/stylize.log | tail -30
$PY -I pipeline/bricks.py work/model.npz output 2>&1 | grep -E "^parts|stud-path|wrote|top parts"

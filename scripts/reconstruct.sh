#!/usr/bin/env bash
# Build a textured 3D model from the photos that `kit park photos` laid out, with
# OpenDroneMap in a container. The model comes out as 3D Tiles, which the simulator loads.
#
# `kit park mesh` runs this.
#
#   scripts/reconstruct.sh                 a quick model: about 35 minutes on a laptop
#   QUALITY=high scripts/reconstruct.sh    a detailed one: wants many cores and 100 GB of memory
#
# It needs Docker, or Apptainer on a cluster. The result is in
# data/graz_survey/odm/odm_texturing_25d and odm_3dtiles.
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
odm="${PERCEPTION_KIT_DATA:-$here/data}/graz_survey/odm"
[ -f "$odm/gcp_list.txt" ] || { echo "Run: kit park photos"; exit 1; }
case "${QUALITY:-medium}" in
    high) options=(--feature-quality high --pc-quality high --mesh-octree-depth 12 --mesh-size 3000000) ;;
    *)    options=(--feature-quality medium --pc-quality medium --mesh-octree-depth 11 --mesh-size 600000) ;;
esac
options+=(--gcp /datasets/code/gcp_list.txt --min-num-features 10000 --sfm-algorithm incremental
    --use-3dmesh --3d-tiles --orthophoto-resolution 3 --max-concurrency "$(getconf _NPROCESSORS_ONLN)")
if docker info >/dev/null 2>&1; then
    docker run --rm -v "$odm:/datasets/code" opendronemap/odm --project-path /datasets code "${options[@]}"
else
    image="$(dirname "$odm")/odm.sif"
    [ -f "$image" ] || apptainer pull "$image" docker://opendronemap/odm:latest
    apptainer run --bind "$odm:/datasets/code" --writable-tmpfs "$image" --project-path /datasets code "${options[@]}"
fi

#!/usr/bin/env bash
# Download a dataset from its owner. Nothing is redistributed.
#
#   scripts/fetch.sh graz [folder]            the labeled photos, 4 GB
#   scripts/fetch.sh graz_survey [folder]     the survey photos `kit scene` builds from, 12.8 GB
#   scripts/fetch.sh graz_scene [folder]      the scene `kit scene` builds, already built, 1 GB
#
# The default folder is data/NAME, where the kit looks. graz_scene goes beside the survey,
# and needs the terms on https://huggingface.co/EthanMBoos/graz-park-splat agreed to and
# `uv run hf auth login`.
set -euo pipefail
name=${1:?usage: scripts/fetch.sh graz|graz_survey|graz_scene [folder]}
data=${PERCEPTION_KIT_DATA:-$(dirname "$0")/../data}

# TU Graz serves a file slowly on one connection, so it is fetched in 32 MB parts, 16 at a time.
graz_file() {
    local url=https://cloud.tugraz.at/public.php/webdav/$1 out=$2 part=$((32 << 20))
    local share=csxYfaKmie6LyqA  # the public share token on the dataset's page
    local size
    size=$(curl -sI -u "$share:" "$url" | tr -d '\r' | awk 'tolower($1) == "content-length:" {print $2}')
    if [ -f "$out" ] && [ "$(wc -c < "$out")" -eq "$size" ]; then
        echo "$out is already here"
        return
    fi
    mkdir -p "$out.parts"
    seq 0 $(((size - 1) / part)) | xargs -P 16 -I{} sh -c '
        to=$(printf "%s/%05d" "$0.parts" {})
        [ -f "$to" ] || { curl -sf --retry 6 -u "$1:" -r $(({} * $3))-$((({} + 1) * $3 - 1)) -o "$to.tmp" "$2" && mv "$to.tmp" "$to"; }
    ' "$out" "$share" "$url" "$part"
    cat "$out.parts"/[0-9]* > "$out"
    [ "$(wc -c < "$out")" -eq "$size" ] || { echo "$out came out the wrong size; run this again" >&2; exit 1; }
    rm -r "$out.parts"
    echo "$out: $((size >> 20)) MB"
}

case $name in
graz)
    graz_file semantic_drone_dataset_semantics_v1.1.zip "${2:-$data/graz}/semantic_drone_dataset.zip" ;;
graz_survey)
    graz_file drone_dataset_3d_reconstruction_v1.0.zip "${2:-$data/graz_survey}/survey.zip" ;;
graz_scene)
    uv run hf download EthanMBoos/graz-park-splat scene.ply --local-dir "${2:-$data/graz_survey}" ;;
*)
    echo "no dataset called $name" >&2
    exit 2 ;;
esac

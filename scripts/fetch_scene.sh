#!/usr/bin/env bash
# Download the Graz park scene, already built, in place of running `kit scene`.
#
#   scripts/fetch_scene.sh [folder]
#
# The default folder is where `kit sim` and `kit view` look. Agree to the terms on
# https://huggingface.co/EthanMBoos/graz-park-splat and run `uv run hf auth login` first.
set -euo pipefail
uv run hf download EthanMBoos/graz-park-splat scene.ply \
    --local-dir "${1:-${PERCEPTION_KIT_DATA:-data}/graz_survey}"

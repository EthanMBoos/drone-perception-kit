#!/usr/bin/env bash
# Run on Georgia Tech PACE ICE. See docs/PACE.md.
#
#   scripts/pace.sh setup                  install uv and the environment, as a job on a CPU node
#   scripts/pace.sh cpu CMD...             run CMD as a job on a CPU node (downloads, preparing data)
#   scripts/pace.sh gpu [CARD] CMD...      run CMD as a job on a GPU node
#   scripts/pace.sh cards                  the card types and what is free right now
#   scripts/pace.sh results                one line per finished run
#   scripts/pace.sh space                  quota, and the size of the data
#
# CARD is l40s (default), h100, h200, a100 or v100. Run these on a login node.
# Each job's log is in scratch. One more runs inside a job, on its node:
#
#   scripts/pace.sh run CMD...             run CMD with the environment set
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# Everything big lives here: the environment, the datasets and the runs.
ROOT="${PERCEPTION_KIT_SCRATCH:-$HOME/scratch/drone-perception-kit}"
CARDS="l40s h100 h200 a100 v100"

environment() {
    mkdir -p "$ROOT"/{uv/bin,uv/cache,uv/python,hf,data,runs,logs}
    export PATH="$ROOT/uv/bin:$PATH"
    export UV_CACHE_DIR="$ROOT/uv/cache"
    export UV_PYTHON_INSTALL_DIR="$ROOT/uv/python"
    export UV_PROJECT_ENVIRONMENT="$ROOT/venv"
    export UV_HTTP_TIMEOUT=600
    export HF_HOME="$ROOT/hf" # home is 30 GB; model weights go to scratch
    export PERCEPTION_KIT_DATA="$ROOT/data"
    export PERCEPTION_KIT_RUNS="$ROOT/runs"
}

# Queue `scripts/pace.sh ARGS` as a job. SBATCH holds the job's own options.
submit() {
    local job
    job="$(sbatch --parsable --cpus-per-task="${CPUS:-8}" "${SBATCH[@]}" \
        --chdir="$REPO" --output="$ROOT/logs/%j.log" \
        --wrap="scripts/pace.sh $(printf '%q ' "$@")")"
    job="${job%%;*}" # --parsable can print "id;cluster"
    echo "Submitted job $job. Log: $ROOT/logs/$job.log"
}

command="${1:-}"
[ $# -eq 0 ] || shift
environment
case "$command" in
setup)
    SBATCH=(--job-name=kit-setup --mem=32G --time=01:00:00)
    submit install
    ;;
cpu)
    # CPUS=24 MEM=180G HOURS=12 scripts/pace.sh cpu ... for a big job such as a reconstruction.
    SBATCH=(--job-name=kit-cpu --mem="${MEM:-64G}" --time="${HOURS:-4}:00:00")
    submit run "$@"
    ;;
gpu)
    card=l40s
    case " $CARDS " in *" ${1:-none} "*) card="$1"; shift ;; esac
    [ $# -gt 0 ] || { echo "Nothing to run. See: scripts/pace.sh" >&2; exit 1; }
    # ICE caps the GPU time a user has reserved at once, so a short limit lets
    # more jobs run side by side. HOURS=8 scripts/pace.sh gpu ... for a long one.
    # The partition must be named. Otherwise ICE adds partitions with no
    # matching node and the job stays at BadConstraints.
    SBATCH=(--job-name="kit-$card" --partition=ice-gpu --constraint="gpu-$card"
        --gres=gpu:1 --mem=64G --time="${HOURS:-2}:00:00")
    submit run "$@"
    ;;
cards)
    # Node counts by state. An idle or mixed node may have a free card.
    for card in $CARDS; do
        states="$(sinfo -h -N -p ice-gpu -o "%N %T %f" | grep -w "gpu-$card" |
            awk '{print $2}' | sort | uniq -c | awk '{printf "%s %s  ", $1, $2}')"
        printf '%-6s %s\n' "$card" "$states"
    done
    ;;
results)
    for f in "$ROOT"/runs/*/result.json; do
        [ -f "$f" ] || continue
        printf '%s %s\n' "$(basename "$(dirname "$f")")" "$(tr -d '\n' <"$f" | tr -s ' ')"
    done
    ;;
space)
    pace-quota 2>/dev/null | grep -E "Usage|Home|Scratch" || true
    du -sh "$ROOT"/data/* 2>/dev/null || true
    ;;
# The steps that the jobs above run on their node.
install)
    if [ ! -x "$ROOT/uv/bin/uv" ]; then
        curl -LsSf https://astral.sh/uv/install.sh |
            env UV_INSTALL_DIR="$ROOT/uv/bin" UV_NO_MODIFY_PATH=1 sh
    fi
    uv sync
    echo "Setup done. Everything is under $ROOT"
    ;;
run)
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || true
    "$@"
    ;;
*)
    sed -n '2,15p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac

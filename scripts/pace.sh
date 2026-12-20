#!/usr/bin/env bash
# Run on Georgia Tech PACE ICE. See docs/PACE.md.
#
#   scripts/pace.sh setup                  install uv and the environment, as a job on a CPU node
#   scripts/pace.sh cpu [options] CMD...   run CMD as a job on a CPU node (downloads)
#   scripts/pace.sh gpu [options] CMD...   run CMD as a job on a GPU node
#   scripts/pace.sh results                one line per finished run
#   scripts/pace.sh pull NAME              from a laptop: copy runs/NAME there to runs/NAME here
#
# The options come before CMD:
#
#   --hours N     the job's time limit; 4 on a CPU node and 2 on a GPU node without it
#   --cpus N      cores; 8 without it
#   --card NAME   the GPU: l40s (default), h100, h200, a100 or v100
#
# Run these on a login node. Each job's log is in scratch. One more runs inside a job,
# on its node:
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
    # So that runs/NAME and data/NAME mean the same here as on a laptop.
    ln -sfn "$ROOT/runs" "$REPO/runs"
    ln -sfn "$ROOT/data" "$REPO/data"
}

# Queue `scripts/pace.sh ARGS` as a job. SBATCH holds the job's own options.
submit() {
    local job
    job="$(sbatch --parsable --cpus-per-task="$cpus" "${SBATCH[@]}" \
        --chdir="$REPO" --output="$ROOT/logs/%j.log" \
        --wrap="scripts/pace.sh $(printf '%q ' "$@")")"
    job="${job%%;*}" # --parsable can print "id;cluster"
    echo "Submitted job $job. Log: $ROOT/logs/$job.log"
}

command="${1:-}"
[ $# -eq 0 ] || shift
if [ "$command" = pull ]; then
    # The one command for a laptop. PACE_HOST is how ssh reaches ICE from it.
    : "${PACE_HOST:?Set PACE_HOST, such as YOUR_USERNAME@login-ice.pace.gatech.edu}"
    mkdir -p "$REPO/runs/$1"
    rsync -a "$PACE_HOST:scratch/drone-perception-kit/runs/$1/" "$REPO/runs/$1/"
    echo "runs/$1"
    exit
fi
environment
# The options of cpu and gpu. The first word that is not one starts the command to run.
hours="" cpus=8 card=l40s
while [[ "${1:-}" == --* ]]; do
    case "$1" in
    --hours) hours="$2" ;;
    --cpus) cpus="$2" ;;
    --card) card="$2" ;;
    *) echo "No option called $1. See: scripts/pace.sh" >&2; exit 1 ;;
    esac
    shift 2
done
case "$command" in
setup)
    SBATCH=(--job-name=kit-setup --mem=32G --time=01:00:00)
    submit install
    ;;
cpu)
    SBATCH=(--job-name=kit-cpu --mem=64G --time="${hours:-4}:00:00")
    submit run "$@"
    ;;
gpu)
    case " $CARDS " in *" $card "*) ;; *) echo "No card called $card. One of: $CARDS" >&2; exit 1 ;; esac
    [ $# -gt 0 ] || { echo "Nothing to run. See: scripts/pace.sh" >&2; exit 1; }
    # ICE caps the GPU time a user has reserved at once, so a short limit lets
    # more jobs run side by side.
    # The partition must be named. Otherwise ICE adds partitions with no
    # matching node and the job stays at BadConstraints.
    SBATCH=(--job-name="kit-$card" --partition=ice-gpu --constraint="gpu-$card"
        --gres=gpu:1 --mem=64G --time="${hours:-2}:00:00")
    submit run "$@"
    ;;
results)
    for f in "$ROOT"/runs/*/result.json; do
        [ -f "$f" ] || continue
        printf '%s %s\n' "$(basename "$(dirname "$f")")" "$(tr -d '\n' <"$f" | tr -s ' ')"
    done
    ;;
# The steps that the jobs above run on their node.
install)
    if [ ! -x "$ROOT/uv/bin/uv" ]; then
        curl -LsSf https://astral.sh/uv/install.sh |
            env UV_INSTALL_DIR="$ROOT/uv/bin" UV_NO_MODIFY_PATH=1 sh
    fi
    uv sync --group scene
    echo "Setup done. Everything is under $ROOT"
    ;;
run)
    nvidia-smi --query-gpu=name,memory.total --format=csv,noheader 2>/dev/null || true
    # gsplat compiles its CUDA code the first time kit scene or kit sim uses it.
    module load cuda/12.6.1 gcc/12.3.0 2>/dev/null || true
    "$@"
    ;;
*)
    sed -n '2,13p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
    exit 1
    ;;
esac

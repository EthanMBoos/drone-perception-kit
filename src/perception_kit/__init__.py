"""Depth estimation and semantic segmentation for drones."""

import os
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
# Datasets and prepared arrays. On PACE this is in scratch; see scripts/pace.sh.
DATA = Path(os.environ.get("PERCEPTION_KIT_DATA", REPO / "data"))
# One folder per run, each with a result.json.
RUNS = Path(os.environ.get("PERCEPTION_KIT_RUNS", REPO / "runs"))


def device() -> str:
    import torch

    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"

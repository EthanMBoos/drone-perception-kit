# drone-perception-kit

Depth estimation and semantic segmentation for drones, trained on open data.
This phase tries many models and datasets to find the ones worth building on.

## Gut check

This works on any computer. It trains a small segmentation model for two epochs
on small photos, which takes a few minutes and scores poorly.

```bash
uv sync
uv run pytest
uv run python -m perception_kit.fetch graz          # 4 GB
uv run python -m perception_kit.graz --width 768
uv run python -m perception_kit.seg --name gut --width 768 --crop 384 --epochs 2
```

## Train

Real runs need a GPU, and use Georgia Tech's PACE ICE cluster:
[docs/PACE.md](docs/PACE.md).

What has been measured: [docs/RESULTS.md](docs/RESULTS.md). The datasets, and
what each is good for: [docs/DATASETS.md](docs/DATASETS.md).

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

## Use a model

A finished model is a folder with `model.onnx` and `model.json`. It needs no
PyTorch and none of this repo's training code, so it can be loaded by ONNX
Runtime, TensorRT, or a simulator. The file takes a camera frame as it comes
(RGB, 0 to 255) and returns a class or a depth for every pixel. `model.json`
gives the frame size it expects, and the name and color of each class.

```bash
uv run python -m perception_kit.export --name depth-small --model depth-anything/Depth-Anything-V2-Small-hf
uv run python -m perception_kit.predict runs/depth-small photo.jpg --out out
```

Segmentation models are exported when they finish training. From code:

```python
from perception_kit.predict import Model

model = Model("runs/seg-dinov2-s")
labels = model(frame)  # frame: (rows, columns, 3) uint8 RGB, any size
```

## Simulator

`sim/` is a small Unreal Engine project that moves a camera along a route and
hands each frame to the models. See `sim/README.md`.

## Train

Real runs need a GPU, and use Georgia Tech's PACE ICE cluster:
[docs/PACE.md](docs/PACE.md).

What has been measured: [docs/RESULTS.md](docs/RESULTS.md). The datasets, and
what each is good for: [docs/DATASETS.md](docs/DATASETS.md).

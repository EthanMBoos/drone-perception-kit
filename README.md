# drone-perception-kit

Depth estimation and semantic segmentation for drones, on open data. This phase
tries many models and datasets to find the ones worth building on.

Where it stands: segmentation trains and scores well on photos from the flights
it was trained on, and has not been tried anywhere else. Depth is not learned
yet. The depth models here either give no distances or are about a third off.
That is the next thing to work on.

Every step is a `kit` command. `uv run kit` lists them, and says which need a
GPU.

## Gut check

This works on any computer. It trains a small segmentation model for two epochs
on small photos, which takes a few minutes and scores poorly.

```bash
uv sync
uv run pytest
uv run kit fetch graz          # 4 GB
uv run kit prepare graz --width 768
uv run kit train seg --name gut --width 768 --crop 384 --epochs 2
```

## Use a model

A finished model is a folder with `model.onnx` and `model.json`. It needs no
PyTorch and none of this repo's training code. The file takes a camera frame
(RGB, 0 to 255) at the one size given in `model.json`, and returns a number for
every pixel: a class, or the depth model's output, which for the model below is
not meters. `kit predict` resizes any photo to that size.

```bash
uv run kit export --name depth-small --model depth-anything/Depth-Anything-V2-Small-hf
uv run kit predict runs/depth-small photo.jpg --out out
```

That leaves a picture in `out/` of the photo beside what the model gave.

Segmentation models are exported when they finish training. From code:

```python
from perception_kit.model.predict import Model

model = Model("runs/gut")
labels = model(frame)  # frame: (rows, columns, 3) uint8 RGB, any size
```

## Train

Real runs need a GPU, and use Georgia Tech's PACE ICE cluster. `scripts/pace.sh`
queues a job there and runs the same `kit` command on the node:

```bash
scripts/pace.sh gpu uv run kit train seg --name b0
```

A finished run is copied back to look at, and to use here, with
`scripts/pace.sh pull NAME`. Setup and the rest: [docs/PACE.md](docs/PACE.md).

## Simulator

Optional. `sim/` is a small Unreal Engine project that flies a camera over a
scene and hands each frame to the models, with the true depth beside it.
Nothing is scored there yet. It has only been run on a Mac. See [sim/README.md](sim/README.md).

`notebooks/look.ipynb` is for looking at what a run saved: the depth model's
picture beside the true depth, and the labels.

## More

What has been measured, and the commands behind it:
[docs/RESULTS.md](docs/RESULTS.md). The datasets, and what each is good for:
[docs/DATASETS.md](docs/DATASETS.md). What is not done:
[docs/TODO.md](docs/TODO.md).

The papers behind the models are listed in
[paper/references/paper_catalog.json](paper/references/paper_catalog.json).
`paper/references/build_paper_sources.py` downloads each one with its code into
`paper/references/papers/`, for reading beside the kit.

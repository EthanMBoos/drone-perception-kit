# drone-perception-kit

Depth estimation and semantic segmentation for drones, trained on open data,
with a simulator to try the models in. This phase tries many models and datasets
to find the ones worth building on.

Everything is one command, `kit`. `uv run kit` lists every step and what it
needs.

## What runs where

A laptop is enough for everything except real training, which takes a few
minutes on one GPU. How long it takes without one has not been measured.

| Step | Laptop | GPU |
|---|---|---|
| Download and prepare data | yes | |
| Train a segmentation model | only the gut check: 2 epochs on small photos | 3 to 27 minutes on an L40S |
| Score or fine-tune a depth model | not tried | yes |
| Export a model, run it on photos | yes, about 1 s a photo | not measured |
| Simulator (optional) | yes, about 3 s a frame with both models | not set up yet |

The GPU here is Georgia Tech's PACE ICE cluster. `scripts/pace.sh` queues a job
there and runs the same `kit` command on the node:

```bash
uv run kit train seg --name b0                        # here
scripts/pace.sh gpu uv run kit train seg --name b0    # on PACE
```

Setup, storage and the card types are in [docs/PACE.md](docs/PACE.md).

## Segmentation

**1. Install and check.**

```bash
uv sync
uv run pytest
```

**2. Get the labeled photos.** 400 photos of houses and yards with 22 classes,
shrunk to two widths: 768 for the gut check and 1536 for a real run.

```bash
uv run kit fetch graz               # 4 GB
uv run kit prepare graz --width 768
uv run kit prepare graz             # 1536
```

**3. Train.** The first line is the gut check for any computer: a few minutes,
and a poor score. The second is a real run, for a GPU. Both leave a folder in
`runs/` with `result.json`, pictures of the held-out photos, and the exported
model.

```bash
uv run kit train seg --name gut --width 768 --crop 384 --epochs 2
uv run kit train seg --name seg-dinov2-s-tune --model facebook/dinov2-small --tune
```

**4. Run the model on a photo.**

```bash
uv run kit predict runs/seg-dinov2-s-tune photo.jpg --out out
```

## Depth

Depth models are used as downloaded, so steps 1 and 2 here are enough to have
one. Scoring is a separate, larger job.

**1. Export a model from the Hugging Face hub.**

```bash
uv run kit export --name depth-small --model depth-anything/Depth-Anything-V2-Small-hf
```

**2. Run it on a photo.**

```bash
uv run kit predict runs/depth-small photo.jpg --out out
```

**3. Score it on real photos with known depth.** This has only been run on
PACE. The dataset is 40 GB.

```bash
uv run kit fetch aerialmetric
uv run kit prepare aerialmetric
uv run kit train depth --name depth-rel-s --relative --model depth-anything/Depth-Anything-V2-Small-hf
```

## Simulator (optional)

Nothing above needs this. It is a small Unreal Engine project that flies a
camera over a scene and hands each frame to the models, with the true depth
beside it. Setup and the details are in [sim/README.md](sim/README.md).

```bash
uv run kit sim sim/runs/example.json --out runs/sim/yard --window   # a test yard: no data, no models
uv run kit park build                                               # a real park as a scene: 12.8 GB, Docker
uv run kit sim sim/runs/park.json --out runs/sim/park \
    --labels runs/seg-dinov2-s-tune --depth runs/depth-small
uv run kit sim score runs/sim/park --relative                       # depth guesses against the truth
```

## Where the code is

| Folder | What is in it |
|---|---|
| `src/perception_kit/data/` | Downloading datasets and preparing them |
| `src/perception_kit/train/` | Training, scoring, and the metrics |
| `src/perception_kit/model/` | Exporting a model and running it |
| `src/perception_kit/sim/` | Driving the simulator, scoring a run, and building the park |
| `src/perception_kit/cli.py` | The list of `kit` commands |
| `sim/` | The Unreal project, which only renders |
| `scripts/` | `pace.sh` for the cluster, and the two shell steps `kit` calls |

## A model as a file

A finished model is a folder with `model.onnx` and `model.json`. It needs no
PyTorch and none of this repo's training code, so it can be loaded by ONNX
Runtime, TensorRT, or a simulator. The file takes a camera frame as it comes
(RGB, 0 to 255) and returns a class or a depth for every pixel. `model.json`
gives the frame size it expects, and the name and color of each class.

The file works at one frame size, 1008x672, and any frame is resized to it.
Training scores a model at 1536x1024 in PyTorch, so the numbers in
`result.json` are not the exported file's. The exported file has not been
scored on its own, and has only run on a CPU.

```python
from perception_kit.model.predict import Model

model = Model("runs/seg-dinov2-s-tune")
labels = model(frame)         # frame: (rows, columns, 3) uint8 RGB, any size
scores = model.scores(frame)  # (classes, rows, columns): the probability of each class
```

## More

What has been measured: [docs/RESULTS.md](docs/RESULTS.md). The datasets, and
what each is good for: [docs/DATASETS.md](docs/DATASETS.md).

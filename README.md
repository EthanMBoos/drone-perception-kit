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
| Score or fine-tune a depth model | no | yes |
| Export a model, run it on photos | yes, about 1 s a photo | 2 to 12 ms a photo |
| Simulator | yes, about 3 s a frame with both models | not set up yet |
| Build the park scene | yes, 35 minutes, needs Docker | the detailed version is a cluster job (CPUs and memory, no GPU) |

The GPU here is Georgia Tech's PACE ICE cluster. `scripts/pace.sh` queues a job
there and runs the same `kit` command on the node:

```bash
uv run kit train seg --name b0                        # here
scripts/pace.sh gpu uv run kit train seg --name b0    # on PACE
```

Setup, storage and the card types are in [docs/PACE.md](docs/PACE.md).

## The steps, in order

Step 3 needs step 2, and step 8 needs the models from 3 and 4 and the scene
from 7. Steps 4, 6 and 7 need only step 1.

**1. Install and check.**

```bash
uv sync
uv run pytest
```

**2. Get the labeled photos.** 400 photos of houses and yards with 22 classes.

```bash
uv run kit fetch graz               # 4 GB
uv run kit prepare graz --width 768
```

**3. Train a segmentation model.** The first line is the gut check for any
computer: a few minutes, and a poor score. The second is a real run, for a GPU.
Both leave a folder in `runs/` with `result.json`, pictures of the held-out
photos, and the exported model.

```bash
uv run kit train seg --name gut --width 768 --crop 384 --epochs 2
uv run kit train seg --name seg-dinov2-s-tune --model facebook/dinov2-small --tune
```

The real run uses photos prepared at the default width: `kit prepare graz`.

**4. Get a depth model.** Nothing is trained. This downloads one and exports it.

```bash
uv run kit export --name depth-small --model depth-anything/Depth-Anything-V2-Small-hf
```

**5. Run a model on a photo.**

```bash
uv run kit predict runs/depth-small photo.jpg --out out
```

**6. Fly the test yard in the simulator.** This needs Unreal Engine, set up as
in [sim/README.md](sim/README.md), but no data and no model.

```bash
uv run kit sim sim/runs/example.json --out runs/sim/yard --window
```

**7. Build the park scene.** A 3D model of the park the labeled photos come
from, made from 245 survey photos. It downloads 12.8 GB and needs Docker.

```bash
uv run kit park build
```

**8. Fly the park with both models.**

```bash
uv run kit sim sim/runs/park.json --out runs/sim/park \
    --labels runs/seg-dinov2-s-tune --depth runs/depth-small
```

## Where the code is

| Folder | What is in it |
|---|---|
| `src/perception_kit/data/` | Downloading datasets and preparing them (steps 2 and 7) |
| `src/perception_kit/train/` | Training, scoring, and the metrics (step 3) |
| `src/perception_kit/model/` | Exporting a model and running it (steps 4 and 5) |
| `src/perception_kit/sim/` | Driving the simulator, and building the park (steps 6 to 8) |
| `src/perception_kit/cli.py` | The list of `kit` commands |
| `sim/` | The Unreal project, which only renders |
| `scripts/` | `pace.sh` for the cluster, and the two shell steps `kit` calls |

## A model as a file

A finished model is a folder with `model.onnx` and `model.json`. It needs no
PyTorch and none of this repo's training code, so it can be loaded by ONNX
Runtime, TensorRT, or a simulator. The file takes a camera frame as it comes
(RGB, 0 to 255) and returns a class or a depth for every pixel. `model.json`
gives the frame size it expects, and the name and color of each class.

```python
from perception_kit.model.predict import Model

model = Model("runs/seg-dinov2-s-tune")
labels = model(frame)  # frame: (rows, columns, 3) uint8 RGB, any size
```

## More

What has been measured: [docs/RESULTS.md](docs/RESULTS.md). The datasets, and
what each is good for: [docs/DATASETS.md](docs/DATASETS.md).

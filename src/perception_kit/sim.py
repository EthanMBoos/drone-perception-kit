"""Fly a camera along a route through a scene, and run the models on what it sees.

kit sim scenes/graz/park.json --out runs/sim/park \\
    --labels runs/seg-dinov2-s-tune --depth runs/depth-small

The route file names the scene, the camera and the poses. The choice of the next pose is
made here, so a policy that steers the camera is a change to the loop at the bottom of
this file.

Each frame leaves NNNN_color.jpg and NNNN_depth.npy (true meters, sky as infinity) and,
with models, NNNN_guess.npy (the depth model's output as it came) and NNNN_labels.png.
frames.jsonl has one line per frame. Nothing is scored here: notebooks/look.ipynb is for
looking at a run.
"""

import argparse
import json
import math
import time
from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image

from perception_kit import DATA

Pose = list[float]  # east, north, up in meters, then heading and pitch in degrees


def along(poses: list[Pose], meters: float) -> Pose:
    """The pose `meters` along the straight lines between `poses`."""
    for a, b in pairwise(poses):
        leg = math.dist(a[:3], b[:3])
        if meters <= leg or b is poses[-1]:
            t = min(max(meters / leg, 0.0), 1.0) if leg else 1.0
            turn = (b[3] - a[3] + 180) % 360 - 180  # the short way round
            return [*(a[i] + (b[i] - a[i]) * t for i in range(3)), a[3] + turn * t, a[4] + (b[4] - a[4]) * t]
        meters -= leg
    return list(poses[0])


def stops(route: dict) -> Iterator[Pose]:
    """Where to take frames: at each pose, or every speed / rate meters along the route."""
    poses = route["poses"]
    if route.get("stops") or len(poses) == 1:
        yield from poses
        return
    length = sum(math.dist(a[:3], b[:3]) for a, b in pairwise(poses))
    step = route.get("speed", 5.0) / route.get("rate", 1.0)
    for i in range(int(length / step + 1e-6) + 1):
        yield along(poses, i * step)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("run", type=Path, help="a route file, such as scenes/graz/park.json")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--labels", help="an exported segmentation model")
    p.add_argument("--depth", help="an exported depth model")
    p.add_argument("--frames", type=int, default=0, help="stop after this many")
    a = p.parse_args(argv)
    from perception_kit.model.predict import Model
    from perception_kit.scene.render import Scene

    run = json.loads(a.run.read_text())
    if not (DATA / run["scene"]).exists():
        raise SystemExit(f"{DATA / run['scene']} is missing. See scripts/fetch.sh.")
    scene = Scene(DATA / run["scene"])
    models = {k: Model(v) for k, v in (("labels", a.labels), ("guess", a.depth)) if v}
    a.out.mkdir(parents=True, exist_ok=True)
    count = 0
    with open(a.out / "frames.jsonl", "w") as log:
        for pose in stops(run["route"]):
            color, depth = scene.frame(pose, run.get("camera", {}))
            name = f"{count:04d}"
            Image.fromarray(color).save(a.out / f"{name}_color.jpg", quality=95)
            np.save(a.out / f"{name}_depth.npy", depth.astype(np.float16))
            start = time.time()
            if "guess" in models:
                np.save(a.out / f"{name}_guess.npy", models["guess"](color).astype(np.float16))
            if "labels" in models:
                # Each pixel is the number of its class, shown in that class's color.
                picture = Image.fromarray(models["labels"](color), "P")
                picture.putpalette([v for c in models["labels"].info["classes"] for v in c["color"]])
                picture.save(a.out / f"{name}_labels.png")
            keys = ("east", "north", "up", "heading", "pitch")
            line = dict(zip(keys, pose, strict=True)) | {"model_ms": round(1000 * (time.time() - start))}
            log.write(json.dumps({"step": count} | line) + "\n")
            log.flush()
            count += 1
            if a.frames and count >= a.frames:
                break
    print(f"{count} frames in {a.out}")

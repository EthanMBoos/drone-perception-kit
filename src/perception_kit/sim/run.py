"""Drive the simulator in sim/ and run the models on what it sees. Needs no PyTorch.

kit sim sim/routes/example.json --out runs/sim/try \\
    --labels runs/seg-dinov2-s-tune --depth runs/depth-small

This starts the Unreal app, tells it what scene to load, then asks for one frame at a
time: go to this pose, send the color image and the true depth. Unreal only renders. The
route file and the choice of the next pose are all here, so a policy that steers
the camera is a change to the loop at the bottom of this file.

Each frame leaves NNNN_color.jpg and NNNN_depth.npy (true meters, sky as infinity) and,
with models, NNNN_guess.npy (the depth model's output as it came) and NNNN_labels.png.
frames.jsonl has one line per frame. Nothing is scored here: notebooks/look.ipynb is for
looking at a run.
"""

import argparse
import json
import math
import socket
import subprocess
import time
from collections.abc import Iterator
from itertools import pairwise
from pathlib import Path

import numpy as np
from PIL import Image

from perception_kit import REPO

Pose = list[float]  # east, north, up in meters from the origin, then heading and pitch in degrees


class Sim:
    """The Unreal app, as something to send commands to. See SimCamera.cpp for the commands."""

    def __init__(self, port: int = 5757, window: bool = False, log: Path | None = None):
        server = socket.create_server(("127.0.0.1", port))
        server.settimeout(1)
        flags = [f"-SimPort={port}"] + ([] if window else ["-RenderOffscreen"])
        self.log = open(log, "w") if log else subprocess.DEVNULL
        script = REPO / "scripts" / "sim.sh"
        self.app = subprocess.Popen([script, "run", *flags], stdout=self.log, stderr=subprocess.STDOUT)
        for _ in range(300):
            try:
                self.connection, _ = server.accept()
                break
            except TimeoutError:
                if self.app.poll() is not None:  # it has already given up, such as when not built
                    raise SystemExit(f"The simulator did not start. See {log or 'its log'}.") from None
        else:
            self.app.kill()
            raise SystemExit(f"The simulator did not connect. See {log or 'its log'}.")
        # Long enough for a city's tiles to load, and short enough to notice a hang.
        self.connection.settimeout(300)
        self.stream = self.connection.makefile("rb")

    def ask(self, *words) -> list[str]:
        self.connection.sendall((" ".join(str(w) for w in words) + "\n").encode())
        answer = self.stream.readline().decode().split()
        if not answer:
            raise ConnectionError("the simulator went away")
        if answer[0] == "error":
            raise ValueError("the simulator did not understand: " + " ".join(answer[1:]))
        return answer

    def scene(self, tileset: Path | None) -> None:
        """Load a mesh saved as a 3D Tiles tileset, or with none the test yard of boxes."""
        if tileset is None:
            self.ask("test_scene")
        elif not tileset.exists():
            raise SystemExit(f"{tileset} is missing. For the park: kit park")
        else:
            self.ask("scene", tileset.resolve().as_uri())

    def camera(self, camera: dict) -> None:
        lit = int(camera.get("lit", True))
        size = camera.get("width", 1008), camera.get("height", 672)
        self.ask("camera", *size, camera.get("fov", 73.7), lit, camera.get("exposure", 14.5))

    def frame(self, pose: Pose) -> tuple[np.ndarray, np.ndarray]:
        """Go to `pose` and return the color image and the true depth in meters from there."""
        _, columns, rows = self.ask("frame", *pose)
        rows, columns = int(rows), int(columns)
        color = np.frombuffer(self.stream.read(rows * columns * 3), np.uint8).reshape(rows, columns, 3)
        depth = np.frombuffer(self.stream.read(rows * columns * 4), np.float32).reshape(rows, columns)
        return color, depth

    def close(self) -> None:
        try:
            self.ask("quit")
        except (OSError, ValueError):
            pass
        try:
            self.app.wait(timeout=60)
        except subprocess.TimeoutExpired:
            self.app.kill()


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
    p.add_argument("run", type=Path, help="a route file, such as sim/routes/example.json")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--labels", help="an exported segmentation model")
    p.add_argument("--depth", help="an exported depth model")
    p.add_argument("--frames", type=int, default=0, help="stop after this many")
    p.add_argument("--window", action="store_true", help="show the simulator's window")
    p.add_argument("--port", type=int, default=5757)
    a = p.parse_args(argv)

    run = json.loads(a.run.read_text())
    route = run["route"]
    models = {}
    if a.labels or a.depth:
        from perception_kit.model.predict import Model

        models = {k: Model(v) for k, v in (("labels", a.labels), ("guess", a.depth)) if v}
    a.out.mkdir(parents=True, exist_ok=True)

    sim = Sim(a.port, window=a.window, log=a.out / "unreal.log")
    count = 0
    try:
        sim.scene(a.run.parent / run["scene"] if "scene" in run else None)
        sim.camera(run.get("camera", {}))
        with open(a.out / "frames.jsonl", "w") as log:
            for pose in stops(route):
                color, depth = sim.frame(pose)
                name = f"{count:04d}"
                Image.fromarray(color).save(a.out / f"{name}_color.jpg", quality=95)
                # Sky comes back as a huge number. Store it as infinity.
                truth = np.where(depth > 60000, np.inf, depth)
                np.save(a.out / f"{name}_depth.npy", truth.astype(np.float16))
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
    except (ConnectionError, TimeoutError):
        raise SystemExit(f"The simulator stopped answering. See {a.out / 'unreal.log'}.") from None
    finally:
        sim.close()  # also when a model fails, so that Unreal is not left running
    print(f"{count} frames in {a.out}")

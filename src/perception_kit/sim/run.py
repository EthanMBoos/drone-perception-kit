"""Drive the simulator in sim/ and run the models on what it sees. Needs no PyTorch.

kit sim sim/runs/example.json --out runs/sim/try \\
    --labels runs/seg-dinov2-s-tune --depth runs/depth-small

This starts the Unreal app, tells it what world to load, then asks for one frame at a
time: go to this pose, send the color image and the true depth. Unreal only renders. The
run file, the route and the choice of the next pose are all here, so a policy that steers
the camera is a change to the loop at the bottom of this file.

Each frame leaves NNNN_color.jpg and NNNN_depth.npy (true meters, sky as infinity) and,
with models, NNNN_labels.png and NNNN_guess.npy. frames.jsonl has one line per frame.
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

    def world(self, world: dict, folder: Path) -> None:
        """Load the "world" part of a run file. Paths to tilesets are taken from `folder`."""
        self.ask("origin", *world.get("origin", [0, 0, 0]))
        self.ask("sun", world.get("solar_time", 13.0), world.get("month", 6), world.get("day", 21))
        coarse = world.get("screen_space_error", 8.0)
        for tiles in world.get("tilesets", []):
            if "ion_asset" in tiles:
                self.ask("ion", tiles["ion_asset"], coarse)
                continue
            url = tiles["url"]
            if "://" not in url:
                if not (folder / url).exists():
                    raise SystemExit(f"{(folder / url).resolve()} is missing. For the park: kit park build")
                url = (folder / url).resolve().as_uri()
            self.ask("tileset", url, *tiles.get("shift", [0, 0, 0]), tiles.get("turn", 0), coarse)
        if world.get("test_scene", not world.get("tilesets")):
            self.ask("test_scene")

    def camera(self, camera: dict) -> None:
        lit = int(camera.get("lit", True))
        size = camera.get("width", 1008), camera.get("height", 672)
        self.ask("camera", *size, camera.get("fov", 73.7), lit, camera.get("exposure", 14.5))

    def manual(self, speed: float) -> None:
        """Let the person at the keyboard or gamepad fly. frame() then needs no pose."""
        self.ask("manual", speed)

    def frame(self, pose: Pose | None = None) -> tuple[Pose, np.ndarray, np.ndarray]:
        """Go to `pose`, or stay put, and return where the camera is, the color and the depth."""
        _, columns, rows, *where = self.ask("frame", *(pose or []))
        rows, columns = int(rows), int(columns)
        color = np.frombuffer(self.stream.read(rows * columns * 3), np.uint8).reshape(rows, columns, 3)
        depth = np.frombuffer(self.stream.read(rows * columns * 4), np.float32).reshape(rows, columns)
        return [float(w) for w in where], color, depth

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
    p.add_argument("run", type=Path, help="a run file, such as sim/runs/example.json")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--labels", help="an exported segmentation model")
    p.add_argument("--depth", help="an exported depth model")
    p.add_argument("--frames", type=int, default=0, help="stop after this many")
    p.add_argument("--window", action="store_true", help="show the simulator's window")
    p.add_argument("--port", type=int, default=5757)
    a = p.parse_args(argv)

    run = json.loads(a.run.read_text())
    route = run.get("route", {"poses": [[0, 0, 30, 0, -90]]})
    manual = route.get("manual", False)
    # Google's and Cesium ion's terms allow looking, and bar running models and saving pictures.
    look_only = any("ion_asset" in tiles for tiles in run.get("world", {}).get("tilesets", []))
    if look_only and (a.labels or a.depth):
        raise SystemExit("This run uses Cesium ion tiles, whose terms bar running a model on them.")
    models = {}
    if a.labels or a.depth:
        from perception_kit.model.predict import Model

        models = {k: Model(v) for k, v in (("labels", a.labels), ("guess", a.depth)) if v}
    a.out.mkdir(parents=True, exist_ok=True)

    sim = Sim(a.port, window=a.window or manual, log=a.out / "unreal.log")
    count = 0
    try:
        sim.world(run.get("world", {}), a.run.parent)
        sim.camera(run.get("camera", {}))
        if manual:
            sim.frame(route["poses"][0])
            sim.manual(route.get("speed", 10.0))
        # By hand there is no list of poses: keep asking for the view from wherever the camera is.
        targets = iter(lambda: None, 0) if manual else stops(route)
        with open(a.out / "frames.jsonl", "w") as log:
            for target in targets:
                pose, color, depth = sim.frame(target)
                if look_only:
                    continue
                name = f"{count:04d}"
                Image.fromarray(color).save(a.out / f"{name}_color.jpg", quality=95)
                # Sky comes back as a huge number. Store it as infinity.
                far = np.where(depth > 60000, np.inf, depth)
                np.save(a.out / f"{name}_depth.npy", far.astype(np.float16))
                start = time.time()
                for kind, model in models.items():
                    result = model(color)
                    if kind == "labels":
                        model.picture(result).save(a.out / f"{name}_labels.png")
                    else:
                        np.save(a.out / f"{name}_guess.npy", result.astype(np.float16))
                keys = ("east", "north", "up", "heading", "pitch")
                line = dict(zip(keys, pose, strict=True)) | {"model_ms": round(1000 * (time.time() - start))}
                log.write(json.dumps({"step": count} | line) + "\n")
                log.flush()
                count += 1
                if a.frames and count >= a.frames:
                    break
    except (ConnectionError, TimeoutError):
        if not manual:  # by hand, closing the window is how a run ends
            raise SystemExit(f"The simulator stopped answering. See {a.out / 'unreal.log'}.") from None
    finally:
        sim.close()  # also when a model fails, so that Unreal is not left running
    print("Nothing is saved from Cesium ion tiles." if look_only else f"{count} frames in {a.out}")

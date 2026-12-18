"""The Python end of the simulator in sim/. Needs no PyTorch.

It waits for the Unreal app, takes each frame it hands over (color and true depth),
runs the models on it, saves everything, and answers so the camera moves on.

uv run python -m perception_kit.sim --out runs/sim/try \
    --labels runs/seg-dinov2-s-tune --depth runs/depth-small

Each stop leaves NNNN_color.jpg, NNNN_depth.npy (true meters) and, with models,
NNNN_labels.png and NNNN_guess.npy. frames.jsonl has one line per stop with the pose.
"""

import argparse
import json
import socket
import struct
import time
from pathlib import Path

import numpy as np
from PIL import Image


def receive(connection: socket.socket, count: int) -> bytes:
    parts = []
    while count:
        part = connection.recv(min(count, 1 << 20))
        if not part:
            raise ConnectionError("the simulator went away")
        parts.append(part)
        count -= len(part)
    return b"".join(parts)


def frames(connection: socket.socket):
    """Yield (pose, color, depth) for each frame until the simulator closes."""
    while True:
        try:
            magic = receive(connection, 4)
        except ConnectionError:
            return
        if magic != b"PKF1":
            raise ValueError(f"not a frame: {magic!r}")
        (length,) = struct.unpack("<I", receive(connection, 4))
        pose = json.loads(receive(connection, length))
        rows, columns = pose["height"], pose["width"]
        color = np.frombuffer(receive(connection, rows * columns * 3), np.uint8).reshape(rows, columns, 3)
        depth = np.frombuffer(receive(connection, rows * columns * 4), np.float32).reshape(rows, columns)
        yield pose, color, depth


def answer(connection: socket.socket, message: dict) -> None:
    data = json.dumps(message).encode()
    connection.sendall(struct.pack("<I", len(data)) + data)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True)
    p.add_argument("--port", type=int, default=5757)
    p.add_argument("--labels", help="an exported segmentation model")
    p.add_argument("--depth", help="an exported depth model")
    p.add_argument("--frames", type=int, default=0, help="stop the simulator after this many")
    a = p.parse_args()

    models = {}
    if a.labels or a.depth:
        from perception_kit.predict import Model

        models = {k: Model(v) for k, v in (("labels", a.labels), ("guess", a.depth)) if v}
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    server = socket.create_server(("127.0.0.1", a.port))
    print(f"waiting for the simulator on port {a.port}", flush=True)
    connection, _ = server.accept()
    count = 0
    with open(out / "frames.jsonl", "w") as log:
        for pose, color, depth in frames(connection):
            name = f"{pose['step']:04d}"
            Image.fromarray(color).save(out / f"{name}_color.jpg", quality=95)
            # Sky comes back as a huge number. Store it as infinity.
            far = np.where(depth > 60000, np.inf, depth)
            np.save(out / f"{name}_depth.npy", far.astype(np.float16))
            start = time.time()
            for kind, model in models.items():
                result = model(color)
                if kind == "labels":
                    model.picture(result).save(out / f"{name}_labels.png")
                else:
                    np.save(out / f"{name}_guess.npy", result.astype(np.float16))
            pose["model_ms"] = round(1000 * (time.time() - start))
            log.write(json.dumps(pose) + "\n")
            log.flush()
            count += 1
            # The answer is where a policy would say where to go next. For now it only
            # says whether to carry on.
            answer(connection, {"stop": True} if a.frames and count >= a.frames else {"ok": True})
    print(f"{count} frames in {out}")

"""Run an exported model on photos or camera frames. Needs no PyTorch.

kit predict runs/seg-dinov2-s-tune photo.jpg more.jpg --out out

Each photo leaves a picture to look at, the photo beside what the model gave, and a .npy
file with the numbers.

From code, for a simulator's camera:

    model = Model("runs/seg-dinov2-s-tune")
    labels = model(frame)           # frame: (rows, columns, 3) uint8 RGB of any size
    scores = model.scores(frame)    # (classes, rows, columns): how sure it is of each class

The frame is resized to the size the model was exported at, whatever its shape.
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import onnxruntime
from PIL import Image

from perception_kit import view


class Model:
    def __init__(self, folder: str | Path):
        folder = Path(folder)
        self.info = json.loads((folder / "model.json").read_text())
        self.kind = self.info["kind"]
        # A relative depth model gives inverse depth with no scale: the shape of the scene only.
        self.relative = "inverse" in self.info.get("meaning", "")
        _, _, self.height, self.width = self.info["input"]["shape"]
        # An NVIDIA GPU if onnxruntime-gpu is installed in place of onnxruntime, else the CPU.
        have = onnxruntime.get_available_providers()
        providers = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider") if p in have]
        self.session = onnxruntime.InferenceSession(folder / "model.onnx", providers=providers)

    def __call__(self, frame: np.ndarray) -> np.ndarray:
        """A class per pixel (uint8) or a depth per pixel (float32), at the frame's own size."""
        out = self.run(frame, self.kind)
        again = Image.NEAREST if self.kind == "labels" else Image.BILINEAR
        return np.asarray(Image.fromarray(out).resize(frame.shape[1::-1], again))

    def scores(self, frame: np.ndarray) -> np.ndarray:
        """The probability of each class at each pixel, (classes, rows, columns) float32."""
        size = frame.shape[1::-1]
        return np.stack([Image.fromarray(s).resize(size, Image.BILINEAR) for s in self.run(frame, "scores")])

    def run(self, frame: np.ndarray, output: str) -> np.ndarray:
        resized = Image.fromarray(frame).resize((self.width, self.height), Image.BILINEAR)
        image = np.asarray(resized, np.float32).transpose(2, 0, 1)[None]
        return self.session.run([output], {"image": image})[0][0]

    def picture(self, out: np.ndarray) -> Image.Image:
        """Labels in their class colors with names, or depth with yellow near and purple far."""
        if self.kind == "labels":
            return view.labels(out, self.info["classes"])
        if self.relative:
            # Larger is nearer, and there are no meters to write on it.
            return view.shade(-out, *np.percentile(-out, [2, 98])).resize(view.SIZE)
        return view.shade(out, *np.percentile(out, [2, 98])).resize(view.SIZE)


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("model", help="a folder with model.onnx and model.json")
    p.add_argument("photos", nargs="+")
    p.add_argument("--out", default="out")
    a = p.parse_args(argv)
    model = Model(a.model)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for photo in a.photos:
        frame = np.asarray(Image.open(photo).convert("RGB"))
        start = time.time()
        out = model(frame)
        took = 1000 * (time.time() - start)
        to = Path(a.out) / f"{Path(photo).stem}_{model.kind}"
        np.save(f"{to}.npy", out)
        caption = model.kind
        if model.kind == "depth":
            caption = "depth: yellow near, purple far" + (", shape only, no meters" if model.relative else "")
        view.panel([("photo", Image.fromarray(frame)), (caption, model.picture(out))]).save(f"{to}.jpg")
        print(f"{to}.jpg  {took:.0f} ms")

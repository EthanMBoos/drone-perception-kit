"""Run an exported model on photos or camera frames. Needs no PyTorch.

uv run python -m perception_kit.predict runs/seg-dinov2-s photo.jpg more.jpg --out out

From code, for a simulator's camera:

    model = Model("runs/seg-dinov2-s")
    labels = model(frame)    # frame: (rows, columns, 3) uint8 RGB of any size
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import onnxruntime
from PIL import Image


class Model:
    def __init__(self, folder: str | Path):
        folder = Path(folder)
        self.info = json.loads((folder / "model.json").read_text())
        self.kind = self.info["kind"]
        _, _, self.height, self.width = self.info["input"]["shape"]
        # An NVIDIA GPU if ONNX Runtime was installed with one, else the CPU.
        have = onnxruntime.get_available_providers()
        providers = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider") if p in have]
        self.session = onnxruntime.InferenceSession(folder / "model.onnx", providers=providers)

    def __call__(self, frame: np.ndarray) -> np.ndarray:
        """A class per pixel (uint8) or a depth per pixel (float32), at the frame's own size."""
        rows, columns = frame.shape[:2]
        resized = Image.fromarray(frame).resize((self.width, self.height), Image.BILINEAR)
        image = np.asarray(resized, np.float32).transpose(2, 0, 1)[None]
        out = self.session.run(None, {"image": image})[0][0]
        again = Image.NEAREST if self.kind == "labels" else Image.BILINEAR
        return np.asarray(Image.fromarray(out).resize((columns, rows), again))

    def picture(self, out: np.ndarray) -> Image.Image:
        """Labels in their class colors, or depth in gray with nearer darker."""
        if self.kind == "labels":
            return Image.fromarray(np.array([c["color"] for c in self.info["classes"]], np.uint8)[out])
        low, high = np.percentile(out, [2, 98])
        gray = np.clip((out - low) / (high - low + 1e-6), 0, 1)
        if "inverse" in self.info.get("meaning", ""):
            gray = 1 - gray
        return Image.fromarray((255 * gray).astype(np.uint8))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("model", help="a folder with model.onnx and model.json")
    p.add_argument("photos", nargs="+")
    p.add_argument("--out", default="out")
    a = p.parse_args()
    model = Model(a.model)
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for photo in a.photos:
        frame = np.asarray(Image.open(photo).convert("RGB"))
        start = time.time()
        out = model(frame)
        took = 1000 * (time.time() - start)
        to = Path(a.out) / f"{Path(photo).stem}_{model.kind}"
        model.picture(out).save(f"{to}.png")
        np.save(f"{to}.npy", out)
        print(f"{to}.png  {took:.0f} ms")

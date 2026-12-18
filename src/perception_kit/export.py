"""Turn a model into a folder that runs without this repo or PyTorch.

The folder holds model.onnx and model.json. The ONNX file takes a camera frame as it
comes (RGB, 0 to 255) and returns one number per pixel: a class, or a depth. The
normalization, the resizing of the output and the choice of class are inside the file,
so whatever loads it (ONNX Runtime, TensorRT, Unreal's NNE) needs no other code.
model.json says what goes in and what comes out.

Segmentation models are exported by perception_kit.seg when they finish training.
A depth model from the Hugging Face hub is exported as downloaded:

uv run python -m perception_kit.export --name depth-small --model depth-anything/Depth-Anything-V2-Small-hf
"""

import argparse
import json
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

from perception_kit import RUNS

MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)
# Both sides are multiples of 14 and of 16, the patch sizes of the backbones in use.
WIDTH, HEIGHT = 1008, 672


class Portable(nn.Module):
    """image (1, 3, H, W), RGB, 0 to 255 -> (1, H, W) classes or depths."""

    def __init__(self, net: nn.Module, kind: str):
        super().__init__()
        self.net, self.kind = net, kind
        self.register_buffer("mean", torch.tensor(MEAN).view(1, 3, 1, 1))
        self.register_buffer("std", torch.tensor(STD).view(1, 3, 1, 1))

    def forward(self, image):
        x = (image / 255 - self.mean) / self.std
        if self.kind == "labels":
            scores = F.interpolate(self.net(x), size=image.shape[-2:], mode="bilinear", align_corners=False)
            return scores.argmax(1).to(torch.uint8)
        depth = self.net(pixel_values=x).predicted_depth[:, None]
        return F.interpolate(depth, size=image.shape[-2:], mode="bilinear", align_corners=False)[:, 0]


def export(net: nn.Module, kind: str, folder: Path, about: dict, width: int = WIDTH, height: int = HEIGHT):
    """Write folder/model.onnx and folder/model.json, and check the file against the model."""
    import onnxruntime

    folder.mkdir(parents=True, exist_ok=True)
    # Traced where the model already is: some of its layers cannot be moved once built on a GPU.
    where = next(net.parameters()).device if list(net.parameters()) else "cpu"
    portable = Portable(net, kind).to(where).float().eval()
    image = (torch.rand(1, 3, height, width) * 255).to(where)
    torch.onnx.export(
        portable,
        (image,),
        folder / "model.onnx",
        input_names=["image"],
        output_names=[kind],
        opset_version=17,
        dynamo=False,
    )
    with torch.no_grad():
        expected = portable(image).cpu().numpy()
    session = onnxruntime.InferenceSession(folder / "model.onnx", providers=["CPUExecutionProvider"])
    got = session.run(None, {"image": image.cpu().numpy()})[0]
    if kind == "labels":
        match = float((got == expected).mean())
    else:
        match = float((np.abs(got - expected) <= 0.01 * np.abs(expected) + 1e-4).mean())
    info = {
        "kind": kind,
        "input": {
            "name": "image",
            "shape": [1, 3, height, width],
            "dtype": "float32",
            "layout": "batch, channel, row, column",
            "channels": "RGB",
            "range": [0, 255],
        },
        "output": {"name": kind, "shape": [1, height, width], "dtype": str(got.dtype)},
        # Share of pixels where the ONNX file and the PyTorch model agree on a random image.
        "matches_pytorch": round(match, 4),
    } | about
    (folder / "model.json").write_text(json.dumps(info, indent=2))
    megabytes = (folder / "model.onnx").stat().st_size / 1e6
    print(f"{folder}: {megabytes:.0f} MB, agrees with PyTorch on {match:.1%} of pixels")


if __name__ == "__main__":
    from transformers import AutoModelForDepthEstimation

    p = argparse.ArgumentParser()
    p.add_argument("--name", required=True, help="folder under RUNS")
    p.add_argument("--model", required=True, help="a depth model on the Hugging Face hub")
    p.add_argument("--width", type=int, default=WIDTH)
    p.add_argument("--height", type=int, default=HEIGHT)
    a = p.parse_args()
    net = AutoModelForDepthEstimation.from_pretrained(a.model)
    if getattr(net.config, "depth_estimation_type", "relative") == "metric":
        meaning = f"meters, up to {net.config.max_depth}"
    else:
        # Fit a scale and a shift to known distances to get meters: 1 / (scale * value + shift).
        meaning = "inverse depth without a scale: larger is nearer"
    export(net, "depth", RUNS / a.name, {"source": a.model, "meaning": meaning}, a.width, a.height)

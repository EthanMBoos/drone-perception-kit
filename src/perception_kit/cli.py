"""The kit's one command. `kit` with nothing after it lists what it can do."""

import importlib
import sys

LAPTOP, GPU = "any computer", "a GPU"

# Words after `kit`, the function that takes the rest, what it needs, and what it does.
COMMANDS = {
    "fetch": ("data.fetch:main", LAPTOP, "download a dataset: graz, graz_survey or aerialmetric"),
    "prepare graz": ("data.graz:main", LAPTOP, "shrink the labeled photos into one array"),
    "prepare aerialmetric": ("data.aerialmetric:main", LAPTOP, "the same for the depth scenes"),
    "train seg": ("train.seg:main", GPU, "train and score a segmentation model, then export it"),
    "train depth": ("train.depth:main", GPU, "score a depth model in meters, or fine-tune it first"),
    "export": ("model.export:main", LAPTOP, "save a depth model from the hub as model.onnx"),
    "predict": ("model.predict:main", LAPTOP, "run an exported model on photos"),
    "scene": ("scene.build:main", GPU, "build the Graz park as a 3D scene from its survey photos"),
    "sim": ("sim:main", GPU, "fly a camera along a route through a scene and run models on each frame"),
    "view": ("scene.view:main", LAPTOP, "look around a scene in the browser"),
}

NOTES = """
Add --help to any command for its options.

"a GPU" means the full run needs one. `kit train seg` with small settings is the gut
check that runs anywhere (see the README). `kit scene` and `kit sim` need an NVIDIA GPU
and `uv sync --group scene`. On PACE, put scripts/pace.sh in front:

  scripts/pace.sh gpu uv run kit train seg --name b0
"""


def main() -> None:
    words = sys.argv[1:]
    for count in (2, 1):
        name = " ".join(words[:count])
        if name in COMMANDS:
            module, function = COMMANDS[name][0].split(":")
            sys.argv[0] = f"kit {name}"  # so that --help names the command
            getattr(importlib.import_module(f"perception_kit.{module}"), function)(words[count:])
            return
    print("usage: kit COMMAND [options]\n")
    for name, (_, needs, what) in COMMANDS.items():
        print(f"  {name:21} {needs:13} {what}")
    print(NOTES)
    sys.exit(0 if not words or words[0] in ("-h", "--help") else 2)

"""The kit's one command. `kit` with nothing after it lists what it can do."""

import importlib
import sys

LAPTOP, GPU, UNREAL = "any computer", "a GPU", "a computer with Unreal"

# Words after `kit`, the function that takes the rest, what it needs, and what it does.
COMMANDS = {
    "fetch": ("data.fetch:main", LAPTOP, "download a dataset: graz, graz_survey or aerialmetric"),
    "prepare graz": ("data.graz:main", LAPTOP, "shrink the labeled photos into one array"),
    "prepare aerialmetric": ("data.aerialmetric:main", LAPTOP, "the same for the depth scenes"),
    "train seg": ("train.seg:main", GPU, "train and score a segmentation model, then export it"),
    "train depth": ("train.depth:main", GPU, "score a depth model, or fine-tune it first"),
    "export": ("model.export:main", LAPTOP, "save a depth model from the hub as model.onnx"),
    "predict": ("model.predict:main", LAPTOP, "run an exported model on photos"),
    "sim score": ("sim.score:main", LAPTOP, "score a run's depth guesses against the true depth"),
    "sim": ("sim.run:main", UNREAL, "fly a route in the simulator and run models on each frame"),
    "park build": ("sim.park:build", LAPTOP, "the three steps below, in order"),
    "park photos": ("sim.survey:main", LAPTOP, "lay out the survey photos and markers"),
    "park mesh": ("sim.park:mesh", LAPTOP, "build a 3D model from them; needs Docker or Apptainer"),
    "park tiles": ("sim.tiles:main", LAPTOP, "save the 3D model as a tileset for the simulator"),
}

NOTES = """
Add --help to any command for its options.

"a GPU" means the full run needs one. `kit train seg` with small settings is the gut
check that runs anywhere (see the README). On PACE, put scripts/pace.sh in front:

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
        print(f"  {name:21} {needs:23} {what}")
    print(NOTES)
    sys.exit(0 if not words or words[0] in ("-h", "--help") else 2)

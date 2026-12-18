"""Build the park in Graz as a scene for the simulator, from the survey photos.

kit park build              all three steps below, in order
kit park photos             lay out the aerial photos and the surveyed markers
kit park mesh               build a textured 3D model from them with OpenDroneMap
kit park tiles              save the model as a tileset the simulator loads

The mesh step needs Docker, or Apptainer on a cluster. With 245 photos at half size it
takes about 35 minutes on a laptop. --quality high with every photo at full size wants
many cores and 100 GB of memory, so it is a cluster job.
"""

import argparse
import os
import subprocess

from perception_kit import DATA, REPO
from perception_kit.data import fetch
from perception_kit.sim import survey, tiles


def mesh(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--quality", choices=["medium", "high"], default="medium")
    a = p.parse_args(argv)
    subprocess.run([REPO / "scripts" / "reconstruct.sh"], env=os.environ | {"QUALITY": a.quality}, check=True)


def build(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="fetch if needed, then photos, mesh and tiles").parse_args(argv)
    if not (DATA / "graz_survey" / "survey.zip").exists():
        fetch.graz_survey()
    survey.main([])
    mesh([])
    tiles.main([])

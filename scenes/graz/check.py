"""Grade the Graz scene against the survey's laser scans, which the build never reads.

uv run --with laspy scenes/graz/check.py runs/sim/park

Takes a `kit sim` run, so it needs no GPU. For each frame the laser points are drawn into
the camera's view, and every pixel a point lands on is compared with the distance the
scene gave there. Trees count against the scene: the laser saw the ground under them.

The scans are in the survey download (scripts/fetch.sh graz_survey), in the same surveyed
coordinates as the markers. The scene's meters start at the middle of the markers.
"""

import io
import json
import math
import sys
import zipfile
from pathlib import Path

import laspy
import numpy as np

from perception_kit import DATA
from perception_kit.scene.render import view

here = Path(__file__).parent
run = Path(sys.argv[1])
survey = json.loads((here / "build.json").read_text())
camera = json.loads((here / "park.json").read_text())["camera"]
width, height = camera["width"], camera["height"]
focal = width / 2 / math.tan(math.radians(camera["fov"]) / 2)

archive = zipfile.ZipFile(DATA / survey["folder"] / survey["archive"])
markers = np.loadtxt(io.BytesIO(archive.read(survey["marker_positions"])), delimiter=",")[:, 1:]
scans = [laspy.read(io.BytesIO(archive.read(n))) for n in sorted(archive.namelist()) if n.endswith(".las")]
laser = np.concatenate([np.c_[s.x, s.y, s.z] for s in scans]) - markers.mean(0)

errors, checked, empty = [], 0, 0
for line in open(run / "frames.jsonl"):
    frame = json.loads(line)
    look = view([frame[k] for k in ("east", "north", "up", "heading", "pitch")])
    seen = laser @ look[:3, :3].T + look[:3, 3]  # right, down and forward of the camera
    seen = seen[seen[:, 2] > 0.5]
    column = np.round(seen[:, 0] / seen[:, 2] * focal + width / 2 - 0.5).astype(int)
    row = np.round(seen[:, 1] / seen[:, 2] * focal + height / 2 - 0.5).astype(int)
    inside = (column >= 0) & (column < width) & (row >= 0) & (row < height)
    truth = np.full((height, width), np.inf, np.float32)
    np.minimum.at(truth, (row[inside], column[inside]), seen[inside, 2].astype(np.float32))
    # A point seen through a gap in something nearer is dropped: keep the nearest around each pixel.
    around = np.lib.stride_tricks.sliding_window_view(np.pad(truth, 4, constant_values=np.inf), (9, 9))
    truth[truth > around.min((2, 3)) + 0.15] = np.inf
    scene = np.load(run / f"{frame['step']:04d}_depth.npy").astype(np.float32)
    have = np.isfinite(truth)
    error = np.abs(scene[have] - truth[have])
    checked += len(error)
    empty += np.isinf(error).sum()
    errors.append(error[np.isfinite(error)])

errors = np.concatenate(errors)
print(
    f"{len(scans)} scans, {len(laser) / 1e6:.1f} million points, {checked / 1e6:.1f} million pixels checked"
)
print(f"median error    {100 * np.median(errors):.1f} cm")
print(f"within 10 cm    {100 * (errors < 0.10).mean():.1f}%")
print(f"within 25 cm    {100 * (errors < 0.25).mean():.1f}%")
print(f"off by over 1 m {100 * (errors > 1).mean():.1f}%")
print(f"nothing there   {100 * empty / checked:.1f}%")

"""Build the park in Graz as a scene for the simulator, from the survey photos.

kit park

The survey is 1,338 photos of a show-home park, the one the labeled photos come from,
with eleven surveyed markers. This lays out 245 of the aerial photos at half size, builds
a textured 3D model from them with OpenDroneMap in Docker (about 35 minutes on a laptop),
and saves it as DATA/graz_survey/tiles/tileset.json, which sim/routes/park.json loads.

OpenDroneMap keeps its work in DATA/graz_survey/odm and picks up where it stopped.

The license does not allow passing on the photos or anything made from them, so the
model is built on each computer and never committed.
"""

import argparse
import io
import json
import shutil
import subprocess
import zipfile

import numpy as np
import trimesh
from PIL import Image

from perception_kit import DATA
from perception_kit.data import fetch

ROOT = DATA / "graz_survey"
ODM = ROOT / "odm"
EVERY, FROM_PHOTO = 4, 2080  # every fourth photo, skipping the ones taken from the ground
WIDTH, FULL = 3000, 6000  # the photos are shrunk from 6000 wide
# The photos carry no GPS. The markers are surveyed in a local frame in meters, which
# OpenDroneMap wants as map coordinates, so they are put at the park (UTM zone 33N).
EAST, NORTH, UP = 532262.27, 5208844.67, 392.0
# Cesium for Unreal, which loads the mesh, places everything on a globe. This puts the
# mesh's east, north and up at longitude 0, latitude 0, where the simulator has its origin.
ON_GLOBE = [0, 1, 0, 0, 0, 0, 1, 0, 1, 0, 0, 0, 6378137, 0, 0, 1]


def photos() -> None:
    """Lay out the photos, and where each marker is in each photo, for OpenDroneMap."""
    images = ODM / "images"
    images.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(ROOT / "survey.zip")
    names = sorted(n for n in archive.namelist() if n.endswith(".JPG"))
    names = [n for n in names if int(n[-9:-4]) >= FROM_PHOTO][::EVERY]
    for name in names:
        out = images / name.rsplit("/", 1)[-1]
        if not out.exists():
            photo = Image.open(io.BytesIO(archive.read(name)))
            small = photo.resize((WIDTH, WIDTH * 2 // 3), Image.LANCZOS)
            small.save(out, quality=92, exif=photo.info.get("exif", b""))

    def table(name):
        inside = "drone_dataset_3d_reconstruction/ground_control_points/"
        lines = archive.read(inside + name).decode().splitlines()
        return [line.split(",") for line in lines if line.strip() and not line.startswith("#")]

    markers = {m: (float(x), float(y), float(z)) for m, x, y, z in table("marker_positions_in_GT.txt")}
    middle = [sum(v[i] for v in markers.values()) / len(markers) for i in range(3)]
    have = {n.rsplit("/", 1)[-1] for n in names}
    with open(ODM / "gcp_list.txt", "w") as f:
        f.write("EPSG:32633\n")
        for photo, m, u, v in table("marker_positions_in_images.txt"):
            if photo in have and m in markers:
                x, y, z = (markers[m][i] - middle[i] for i in range(3))
                where = f"{EAST + x:.4f} {NORTH + y:.4f} {UP + z:.4f}"
                f.write(
                    f"{where} {float(u) * WIDTH / FULL:.2f} {float(v) * WIDTH / FULL:.2f} {photo} gcp{m}\n"
                )


def mesh() -> None:
    """A textured 3D model from the photos, with OpenDroneMap."""
    if not shutil.which("docker"):
        raise SystemExit("This step needs Docker.")
    options = "--feature-quality medium --pc-quality medium --mesh-octree-depth 11 --mesh-size 600000"
    options += " --min-num-features 10000 --sfm-algorithm incremental --use-3dmesh --skip-orthophoto"
    command = ["docker", "run", "--rm", "-v", f"{ODM.resolve()}:/datasets/code", "opendronemap/odm"]
    command += ["--project-path", "/datasets", "code", "--gcp", "/datasets/code/gcp_list.txt"]
    subprocess.run(command + options.split(), check=True)


def tileset() -> None:
    """The model as one 3D Tiles tile, with the ground at height 0."""
    out = ROOT / "tiles"
    out.mkdir(parents=True, exist_ok=True)
    scene = trimesh.load(ODM / "odm_texturing" / "odm_textured_model_geo.obj", process=False, force="scene")
    ground = float(np.median(np.concatenate([g.vertices[:, 2] for g in scene.geometry.values()])))
    low, high = np.full(3, np.inf), np.full(3, -np.inf)
    for part in scene.geometry.values():
        # Drop stray pieces far above or below the scene.
        part.update_faces((np.abs(part.vertices[:, 2] - ground) < 40)[part.faces].all(1))
        part.remove_unreferenced_vertices()
        v = part.vertices - [0, 0, ground]
        low, high = np.minimum(low, v.min(0)), np.maximum(high, v.max(0))
        part.vertices = np.c_[v[:, 0], v[:, 2], -v[:, 1]]  # glTF has y up and -z north
        if part.visual.material.image is not None:
            part.visual.material.image = part.visual.material.image.convert("RGB")
    scene.export(out / "model.glb")
    center, half = (low + high) / 2, (high - low) / 2
    root = {
        "transform": ON_GLOBE,
        "boundingVolume": {"box": [*center, half[0], 0, 0, 0, half[1], 0, 0, 0, half[2]]},
        "geometricError": 0,
        "refine": "REPLACE",
        "content": {"uri": "model.glb"},
    }
    tiles = {"asset": {"version": "1.1"}, "geometricError": 200, "root": root}
    (out / "tileset.json").write_text(json.dumps(tiles, indent=1))
    print(out / "tileset.json")


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="download 12.8 GB, then about 35 minutes").parse_args(argv)
    fetch.graz_survey()
    photos()
    mesh()
    tileset()

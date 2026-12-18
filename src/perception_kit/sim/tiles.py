"""Turn the reconstruction into a tileset the simulator loads from disk.

kit park tiles

It reads the textured mesh that scripts/reconstruct.sh left in data/graz_survey/odm and
writes data/graz_survey/tiles/tileset.json and model.glb: one tile, placed on the globe
where the reconstruction says it is. OpenDroneMap's own 3D Tiles output is not used,
because its bounding boxes are wrong and Cesium then draws nothing.
"""

import argparse
import json
import math
from pathlib import Path

import numpy as np
import trimesh

from perception_kit import DATA

A, F = 6378137.0, 1 / 298.257223563  # the WGS84 ellipsoid
E2 = F * (2 - F)


def utm33_to_lonlat(east: float, north: float) -> tuple[float, float]:
    """Degrees from UTM zone 33 north (central meridian 15 east)."""
    k0, e1 = 0.9996, (1 - math.sqrt(1 - E2)) / (1 + math.sqrt(1 - E2))
    m = north / k0
    mu = m / (A * (1 - E2 / 4 - 3 * E2**2 / 64 - 5 * E2**3 / 256))
    phi = (
        mu
        + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu)
        + (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
        + (151 * e1**3 / 96) * math.sin(6 * mu)
    )
    ep2 = E2 / (1 - E2)
    c, t = ep2 * math.cos(phi) ** 2, math.tan(phi) ** 2
    n = A / math.sqrt(1 - E2 * math.sin(phi) ** 2)
    r = A * (1 - E2) / (1 - E2 * math.sin(phi) ** 2) ** 1.5
    d = (east - 500000) / (n * k0)
    lat = phi - (n * math.tan(phi) / r) * (
        d**2 / 2
        - (5 + 3 * t + 10 * c - 4 * c**2 - 9 * ep2) * d**4 / 24
        + (61 + 90 * t + 298 * c + 45 * t**2 - 252 * ep2 - 3 * c**2) * d**6 / 720
    )
    lon = (
        d - (1 + 2 * t + c) * d**3 / 6 + (5 - 2 * c + 28 * t - 3 * c**2 + 8 * ep2 + 24 * t**2) * d**5 / 120
    ) / math.cos(phi)
    return 15 + math.degrees(lon), math.degrees(lat)


def east_north_up(lon: float, lat: float, height: float) -> list[float]:
    """The 4x4 transform, by columns, that puts a local east-north-up frame on the globe."""
    la, lo = math.radians(lat), math.radians(lon)
    n = A / math.sqrt(1 - E2 * math.sin(la) ** 2)
    at = [(n + height) * math.cos(la) * math.cos(lo), (n + height) * math.cos(la) * math.sin(lo)]
    at.append((n * (1 - E2) + height) * math.sin(la))
    east = [-math.sin(lo), math.cos(lo), 0.0]
    north = [-math.sin(la) * math.cos(lo), -math.sin(la) * math.sin(lo), math.cos(la)]
    up = [math.cos(la) * math.cos(lo), math.cos(la) * math.sin(lo), math.sin(la)]
    return [*east, 0.0, *north, 0.0, *up, 0.0, *at, 1.0]


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--odm", type=Path, default=DATA / "graz_survey" / "odm")
    p.add_argument("--out", type=Path, default=DATA / "graz_survey" / "tiles")
    a = p.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)

    # The mesh is in meters east and north of this point, with true heights.
    east, north = map(
        float, (a.odm / "odm_georeferencing" / "coords.txt").read_text().splitlines()[1].split()
    )
    scene = trimesh.load(a.odm / "odm_texturing" / "odm_textured_model_geo.obj", process=False, force="scene")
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
    scene.export(a.out / "model.glb")

    lon, lat = utm33_to_lonlat(east, north)
    center, half = (low + high) / 2, (high - low) / 2
    root = {
        "transform": east_north_up(lon, lat, ground),
        "boundingVolume": {"box": [*center, half[0], 0, 0, 0, half[1], 0, 0, 0, half[2]]},
        "geometricError": 0,
        "refine": "REPLACE",
        "content": {"uri": "model.glb"},
    }
    tileset = {"asset": {"version": "1.1"}, "geometricError": 200, "root": root}
    (a.out / "tileset.json").write_text(json.dumps(tileset, indent=1))
    print(f"{a.out / 'tileset.json'}: origin {lon:.6f} {lat:.6f} at {ground:.1f} m")

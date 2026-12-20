"""Build a 3D scene in meters from a survey's photos.

kit scene scenes/graz/build.json

The file says what is particular to one survey: its folder in DATA, the archive the photos
came in, the first photo to use (the ones before it in Graz were taken from the ground),
how wide the photos are, and where the archive lists the surveyed markers. Each photo is
assumed to come from the same camera.

1. COLMAP works out where each photo was taken, then the distance at every pixel of every
   photo. Its result has no scale.
2. The markers give it one. Each is found in 3D from where it shows in the photos, and the
   scene is moved, turned and scaled so they land on their surveyed positions. From here on
   everything is in meters: east, north and up from the middle of the markers.
3. gsplat trains a gaussian splat on the photos, held to COLMAP's distances.

The result is scene.ply in the survey's folder. COLMAP keeps its work in a colmap folder
beside it and picks up where it stopped. Graz takes about 7 hours on one GPU with 24 CPU
cores.
"""

import argparse
import io
import json
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

from perception_kit import DATA

WIDTH = 3000  # the photos are shrunk to this
TRAIN_WIDTH, DENSE_WIDTH = 1500, 1000  # the splat's photos, and the photos COLMAP measures distance in


def photos(survey: dict, archive: zipfile.ZipFile, out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)
    for name in sorted(n for n in archive.namelist() if n.endswith(".JPG")):
        file = out / name.rsplit("/", 1)[-1]
        if file.name >= survey["first_photo"] and not file.exists():
            photo = Image.open(io.BytesIO(archive.read(name)))
            size = (WIDTH, WIDTH * photo.height // photo.width)
            photo.resize(size, Image.LANCZOS).save(file, quality=92)


def colmap(work: Path) -> None:
    import pycolmap

    database, sparse, dense = work / "database.db", work / "sparse", work / "dense"
    if not (sparse / "0").exists():
        one_lens = pycolmap.ImageReaderOptions(camera_model="OPENCV")
        pycolmap.extract_features(
            database, work / "photos", camera_mode=pycolmap.CameraMode.SINGLE, reader_options=one_lens
        )
        pycolmap.match_exhaustive(database)
        sparse.mkdir(exist_ok=True)
        pycolmap.incremental_mapping(database, work / "photos", sparse)
    # The photos with the lens's bending taken out, at two sizes.
    for folder, width in ((work / "train", TRAIN_WIDTH), (dense, DENSE_WIDTH)):
        if not (folder / "sparse").exists():
            size = pycolmap.UndistortCameraOptions(max_image_size=width)
            pycolmap.undistort_images(folder, sparse / "0", work / "photos", undistort_options=size)
    if not (dense / "fused.ply").exists():
        pycolmap.patch_match_stereo(dense)
        pycolmap.stereo_fusion(output_path=dense / "fused.ply", workspace_path=dense, output_type="ply")


def to_meters(survey: dict, archive: zipfile.ZipFile, work: Path) -> tuple[float, np.ndarray, np.ndarray]:
    """The scale, rotation and shift that take COLMAP's coordinates to meters, from the markers."""
    import pycolmap

    def table(name):
        lines = archive.read(name).decode().splitlines()
        return [line.split(",") for line in lines if line.strip() and not line.startswith("#")]

    model = pycolmap.Reconstruction(work / "sparse" / "0")
    camera = next(iter(model.cameras.values()))
    placed = {image.name: image.cam_from_world() for image in model.images.values()}
    sightings: dict[str, list] = {}
    for photo, marker, u, v in table(survey["marker_sightings"]):
        if photo in placed:
            # The line in space that this sighting of the marker lies on.
            pixel = (np.array([float(u), float(v)]) + 0.5) * WIDTH / survey["photo_width"]
            turn = placed[photo].rotation.matrix()
            toward = turn.T @ np.append(camera.cam_from_img(pixel), 1.0)
            sightings.setdefault(marker, []).append((-turn.T @ placed[photo].translation, toward))
    surveyed = {
        m: np.array([float(x), float(y), float(z)]) for m, x, y, z in table(survey["marker_positions"])
    }
    found, target = [], []
    for marker, lines in sightings.items():
        if marker in surveyed and len(lines) >= 2:
            # The point nearest to all of its lines.
            A, b = np.zeros((3, 3)), np.zeros(3)
            for start, toward in lines:
                across = np.eye(3) - np.outer(toward, toward) / (toward @ toward)
                A, b = A + across, b + across @ start
            found.append(np.linalg.solve(A, b))
            target.append(surveyed[marker])
    found, target = np.array(found), np.array(target)
    target = target - target.mean(0)
    # The best scale, rotation and shift from one set of points onto the other (Umeyama).
    centered = found - found.mean(0)
    U, S, Vt = np.linalg.svd(target.T @ centered / len(found))
    flip = np.diag([1, 1, np.sign(np.linalg.det(U @ Vt))])
    turn = U @ flip @ Vt
    scale = float((S * np.diag(flip)).sum() / centered.var(0).sum())
    shift = -scale * turn @ found.mean(0)
    miss = np.linalg.norm(scale * found @ turn.T + shift - target, axis=1)
    rms, worst = 100 * np.sqrt((miss**2).mean()), 100 * miss.max()
    print(f"{len(found)} markers land within {rms:.1f} cm, worst {worst:.1f} cm")
    return scale, turn, shift


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("survey", type=Path, help="such as scenes/graz/build.json")
    p.add_argument("--out", type=Path, help="default: scene.ply in the survey's folder")
    a = p.parse_args(argv)
    from perception_kit.scene import train

    survey = json.loads(a.survey.read_text())
    root = DATA / survey["folder"]
    if not (root / survey["archive"]).exists():
        raise SystemExit(f"{root / survey['archive']} is missing. See scripts/fetch.sh.")
    archive, work = zipfile.ZipFile(root / survey["archive"]), root / "colmap"
    photos(survey, archive, work / "photos")
    colmap(work)
    train.splat(work / "train", work / "dense", to_meters(survey, archive, work), a.out or root / "scene.ply")

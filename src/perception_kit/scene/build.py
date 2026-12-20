"""Build the park in Graz as a 3D scene, from the survey photos.

kit scene

The survey is 1,338 photos of a show-home park, the one the labeled photos come from,
with eleven surveyed markers. The 978 taken from the air are used, at half size.

1. COLMAP works out where each photo was taken, then the distance at every pixel of every
   photo. Its result has no scale.
2. The markers give it one. Each is found in 3D from where it shows in the photos, and the
   scene is moved, turned and scaled so they land on their surveyed positions. From here on
   everything is in meters: east, north and up from the middle of the markers.
3. gsplat trains a gaussian splat on the photos, held to COLMAP's distances.

The result is DATA/graz_survey/scene.ply. COLMAP keeps its work in DATA/graz_survey/colmap
and picks up where it stopped. About 7 hours on one GPU with 24 CPU cores.

The license does not allow passing on the photos, so they are downloaded from TU Graz.
"""

import argparse
import io
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

from perception_kit import DATA

ROOT = DATA / "graz_survey"
WORK = ROOT / "colmap"
FROM_PHOTO = 2080  # the photos before this one were taken from the ground
WIDTH, FULL = 3000, 6000  # the photos are shrunk from 6000 wide
TRAIN_WIDTH, DENSE_WIDTH = 1500, 1000  # the splat's photos, and the photos COLMAP measures distance in
MARKERS = "drone_dataset_3d_reconstruction/ground_control_points/"


def photos() -> None:
    out = WORK / "photos"
    out.mkdir(parents=True, exist_ok=True)
    archive = zipfile.ZipFile(ROOT / "survey.zip")
    for name in sorted(n for n in archive.namelist() if n.endswith(".JPG")):
        file = out / name.rsplit("/", 1)[-1]
        if int(name[-9:-4]) >= FROM_PHOTO and not file.exists():
            photo = Image.open(io.BytesIO(archive.read(name)))
            photo.resize((WIDTH, WIDTH * 2 // 3), Image.LANCZOS).save(file, quality=92)


def colmap() -> None:
    import pycolmap

    database, sparse, dense = WORK / "database.db", WORK / "sparse", WORK / "dense"
    if not (sparse / "0").exists():
        one_lens = pycolmap.ImageReaderOptions(camera_model="OPENCV")
        pycolmap.extract_features(
            database, WORK / "photos", camera_mode=pycolmap.CameraMode.SINGLE, reader_options=one_lens
        )
        pycolmap.match_exhaustive(database)
        sparse.mkdir(exist_ok=True)
        pycolmap.incremental_mapping(database, WORK / "photos", sparse)
    # The photos with the lens's bending taken out, at two sizes.
    for folder, width in ((WORK / "train", TRAIN_WIDTH), (dense, DENSE_WIDTH)):
        if not (folder / "sparse").exists():
            size = pycolmap.UndistortCameraOptions(max_image_size=width)
            pycolmap.undistort_images(folder, sparse / "0", WORK / "photos", undistort_options=size)
    if not (dense / "fused.ply").exists():
        pycolmap.patch_match_stereo(dense)
        pycolmap.stereo_fusion(output_path=dense / "fused.ply", workspace_path=dense, output_type="ply")


def to_meters() -> tuple[float, np.ndarray, np.ndarray]:
    """The scale, rotation and shift that take COLMAP's coordinates to meters, from the markers."""
    import pycolmap

    archive = zipfile.ZipFile(ROOT / "survey.zip")

    def table(name):
        lines = archive.read(MARKERS + name).decode().splitlines()
        return [line.split(",") for line in lines if line.strip() and not line.startswith("#")]

    model = pycolmap.Reconstruction(WORK / "sparse" / "0")
    camera = next(iter(model.cameras.values()))
    placed = {image.name: image.cam_from_world() for image in model.images.values()}
    sightings: dict[str, list] = {}
    for photo, marker, u, v in table("marker_positions_in_images.txt"):
        if photo in placed:
            # The line in space that this sighting of the marker lies on.
            pixel = (np.array([float(u), float(v)]) + 0.5) * WIDTH / FULL
            turn = placed[photo].rotation.matrix()
            toward = turn.T @ np.append(camera.cam_from_img(pixel), 1.0)
            sightings.setdefault(marker, []).append((-turn.T @ placed[photo].translation, toward))
    surveyed = {
        m: np.array([float(x), float(y), float(z)]) for m, x, y, z in table("marker_positions_in_GT.txt")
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
    p = argparse.ArgumentParser(description="about 7 hours on a GPU")
    p.add_argument("--out", type=Path, default=ROOT / "scene.ply")
    a = p.parse_args(argv)
    from perception_kit.scene import train

    if not (ROOT / "survey.zip").exists():
        raise SystemExit("Run scripts/fetch.sh graz_survey first.")
    photos()
    colmap()
    train.splat(WORK / "train", WORK / "dense", to_meters(), a.out)

"""AerialMetric: real drone photos with metric depth, mostly rendered from reconstructions.

kit prepare aerialmetric     # writes DATA/aerialmetric/518/SCENE.npz
"""

import argparse

import numpy as np
from PIL import Image

from perception_kit import DATA

SIZE = (518, 392)  # width, height: multiples of the 14-pixel patch the depth models use
# The files mark a pixel with no depth as 1e6. Nothing real here is past 2 km.
FARTHEST = 2000.0


def prepare() -> None:
    out = DATA / "aerialmetric" / str(SIZE[0])
    out.mkdir(parents=True, exist_ok=True)
    for scene in sorted((DATA / "aerialmetric" / "NAN").iterdir()):
        if not scene.is_dir() or (out / f"{scene.name}.npz").exists():
            continue
        images, depths = [], []
        for f in sorted((scene / "npy").glob("*.npy")):
            photo = scene / "images" / f"{f.stem}.jpg"
            if not photo.exists():
                continue
            depth = np.squeeze(np.load(f)).astype(np.float32)
            depth[~np.isfinite(depth) | (depth <= 0) | (depth > FARTHEST)] = 0
            images.append(np.array(Image.open(photo).convert("RGB").resize(SIZE, Image.BILINEAR)))
            depths.append(np.array(Image.fromarray(depth).resize(SIZE, Image.NEAREST)))
        if not images:
            continue
        depths = np.stack(depths)
        valid = depths > 0
        low, mid, high = np.percentile(depths[valid], [5, 50, 95])
        print(
            f"{scene.name:20s} {len(images):4d} photos, depth {low:.0f} / {mid:.0f} / {high:.0f} m "
            f"(5%, median, 95%), {valid.mean():.0%} of pixels measured",
            flush=True,
        )
        np.savez(out / f"{scene.name}.npz", images=np.stack(images), depths=depths)


def load():
    """Train and test arrays, split by scene: every fourth scene, by name, is held out."""
    files = sorted((DATA / "aerialmetric" / str(SIZE[0])).glob("*.npz"))
    parts = {"train": ([], [], []), "test": ([], [], [])}
    for k, f in enumerate(files):
        d = np.load(f)
        images, depths, scenes = parts["test" if k % 4 == 3 else "train"]
        images.append(d["images"])
        depths.append(d["depths"])
        scenes.append(f.stem)
    return {k: (np.concatenate(i), np.concatenate(d), s) for k, (i, d, s) in parts.items()}


def main(argv: list[str] | None = None) -> None:
    argparse.ArgumentParser(description="prepare every downloaded scene").parse_args(argv)
    prepare()

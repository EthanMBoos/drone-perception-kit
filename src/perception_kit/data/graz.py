"""The Semantic Drone Dataset from TU Graz: 400 photos from 5 to 30 m, looking down.

The photos are 6000x4000 and the labels are colors. Training reads them through `load`,
which shrinks them and turns the colors into class numbers once per width, and keeps the
result as DATA/graz/WIDTH.npz.
"""

import csv
import io
import zipfile

import numpy as np
from PIL import Image

from perception_kit import DATA

# Not real classes: pixels nobody labeled, and pixels two labelers disagreed on.
SKIP = ("unlabeled", "conflicting")
IGNORE = 255

# The dataset's own color for each class, in the order of the prepared arrays.
COLORS = {
    "paved-area": (128, 64, 128), "dirt": (130, 76, 0), "grass": (0, 102, 0), "gravel": (112, 103, 87),
    "water": (28, 42, 168), "rocks": (48, 41, 30), "pool": (0, 50, 89), "vegetation": (107, 142, 35),
    "roof": (70, 70, 70), "wall": (102, 102, 156), "window": (254, 228, 12), "door": (254, 148, 12),
    "fence": (190, 153, 153), "fence-pole": (153, 153, 153), "person": (255, 22, 96), "dog": (102, 51, 0),
    "car": (9, 143, 150), "bicycle": (119, 11, 32), "tree": (51, 51, 0), "bald-tree": (190, 250, 190),
    "ar-marker": (112, 150, 146), "obstacle": (2, 135, 115),
}  # fmt: skip

# What a landing check needs to tell apart.
GROUPS = {
    "ground": ["paved-area", "dirt", "grass", "gravel"],
    "water": ["water", "pool"],
    "plants": ["vegetation", "tree", "bald-tree"],
    "building": ["roof", "wall", "window", "door"],
    "thing": ["rocks", "fence", "fence-pole", "car", "bicycle", "obstacle", "ar-marker"],
    "living": ["person", "dog"],
}


def prepare(width: int) -> None:
    """Resize the 6000x4000 photos and their labels, and store them as arrays."""
    height = width * 2 // 3
    if not (DATA / "graz" / "semantic_drone_dataset.zip").exists():
        raise SystemExit("Run scripts/fetch.sh graz first.")
    z = zipfile.ZipFile(DATA / "graz" / "semantic_drone_dataset.zip")
    files = [i.filename for i in z.infolist()]
    rows = list(
        csv.reader(io.StringIO(z.read(next(f for f in files if f.endswith("class_dict.csv"))).decode()))
    )[1:]
    names = [r[0].strip() for r in rows]
    lut = np.full(1 << 24, IGNORE, np.uint8)
    kept = [n for n in names if n not in SKIP]
    for name, r, g, b in rows:
        if name.strip() in kept:
            lut[(int(r) << 16) | (int(g) << 8) | int(b)] = kept.index(name.strip())
    photos = sorted(f for f in files if "/training_set/images/" in f and f.endswith(".jpg"))
    labels = {f.split("/")[-1][:-4]: f for f in files if "/label_images/" in f and f.endswith(".png")}
    images, truth = [], []
    for k, f in enumerate(photos):
        photo = Image.open(io.BytesIO(z.read(f))).convert("RGB")
        images.append(np.array(photo.resize((width, height), Image.BILINEAR)))
        label = Image.open(io.BytesIO(z.read(labels[f.split("/")[-1][:-4]]))).convert("RGB")
        c = np.array(label.resize((width, height), Image.NEAREST)).astype(np.uint32)
        truth.append(lut[(c[..., 0] << 16) | (c[..., 1] << 8) | c[..., 2]])
        if k % 50 == 0:
            print(k, len(photos), flush=True)
    out = DATA / "graz" / f"{width}.npz"
    np.savez(out, images=np.stack(images), labels=np.stack(truth), names=np.array(kept))
    print(out)


def load(width: int):
    """images (N, H, W, 3) uint8, labels (N, H, W) uint8 with IGNORE, class names, test mask.

    Neighboring photos overlap, so a random split would leak. The photos are taken in
    order along the flight; every fifth block of 20 is held out.
    """
    if not (DATA / "graz" / f"{width}.npz").exists():
        prepare(width)
    d = np.load(DATA / "graz" / f"{width}.npz")
    test = (np.arange(len(d["images"])) // 20) % 5 == 4
    return d["images"], d["labels"], [str(n) for n in d["names"]], test


def group_of(names: list[str]) -> np.ndarray:
    return np.array([next(g for g, (_, members) in enumerate(GROUPS.items()) if n in members) for n in names])

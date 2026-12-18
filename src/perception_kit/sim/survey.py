"""Get the Graz survey photos ready for a 3D reconstruction with OpenDroneMap.

kit fetch graz_survey
kit park photos --every 4 --width 3000
kit park mesh

The survey is 1,338 photos of a show-home park in Graz, taken from the ground up to
rooftop height, with eleven surveyed markers. The photos carry no GPS, so the markers
place the model: their positions are in a local frame in meters, which is put at the
park's position on the map. Its turn about the vertical is not known and is set when
the model is placed in the simulator.

The license does not allow passing on the photos or anything made from them, so the
model is built on each computer and never committed.
"""

import argparse
import io
import zipfile

from PIL import Image

from perception_kit import DATA

# The park (OpenStreetMap: Musterhauspark, Weblinger Gürtel, Graz) in UTM zone 33N, and
# about how high it is on the ellipsoid.
EAST, NORTH, UP = 532262.27, 5208844.67, 392.0
FULL = 6000  # width of the photos as taken


def main(argv: list[str] | None = None) -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--every", type=int, default=4, help="use every Nth photo")
    p.add_argument("--width", type=int, default=3000, help="shrink photos to this width")
    p.add_argument("--from-photo", type=int, default=2080, help="2080 skips the ones taken from the ground")
    a = p.parse_args(argv)

    root = DATA / "graz_survey"
    images = root / "odm" / "images"
    images.mkdir(parents=True, exist_ok=True)
    # The markers below are written for this width and these photos, so start clean.
    for old in images.glob("*.JPG"):
        old.unlink()
    archive = zipfile.ZipFile(root / "survey.zip")
    inside = "drone_dataset_3d_reconstruction/"
    photos = sorted(n for n in archive.namelist() if n.endswith(".JPG"))
    photos = [n for n in photos if int(n[-9:-4]) >= a.from_photo][:: a.every]
    for name in photos:
        out = images / name.rsplit("/", 1)[-1]
        if a.width == FULL:
            out.write_bytes(archive.read(name))
        else:
            photo = Image.open(io.BytesIO(archive.read(name)))
            small = photo.resize((a.width, a.width * 2 // 3), Image.LANCZOS)
            small.save(out, quality=92, exif=photo.info.get("exif", b""))

    def table(name):
        lines = archive.read(inside + "ground_control_points/" + name).decode().splitlines()
        return [line.split(",") for line in lines if line.strip() and not line.startswith("#")]

    markers = {m: (float(x), float(y), float(z)) for m, x, y, z in table("marker_positions_in_GT.txt")}
    middle = [sum(v[i] for v in markers.values()) / len(markers) for i in range(3)]
    have = {n.rsplit("/", 1)[-1] for n in photos}
    scale = a.width / FULL
    sightings = 0
    with open(root / "odm" / "gcp_list.txt", "w") as f:
        f.write("EPSG:32633\n")
        for photo, m, u, v in table("marker_positions_in_images.txt"):
            if photo in have and m in markers:
                x, y, z = (markers[m][i] - middle[i] for i in range(3))
                where = f"{EAST + x:.4f} {NORTH + y:.4f} {UP + z:.4f}"
                f.write(f"{where} {float(u) * scale:.2f} {float(v) * scale:.2f} {photo} gcp{m}\n")
                sightings += 1
    print(f"{len(photos)} photos and {sightings} marker sightings in {root / 'odm'}")

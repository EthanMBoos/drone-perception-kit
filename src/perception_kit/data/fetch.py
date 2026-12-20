"""Download the datasets into DATA. Nothing is redistributed; each comes from its owner.

kit fetch graz
kit fetch graz_survey                     the survey photos that kit scene builds from
kit fetch aerialmetric [--scenes 19]      the first 19 scenes; all of them without
"""

import argparse
import base64
import http.client
import os
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from perception_kit import DATA

# TU Graz serves the file slowly on one connection, so it is fetched in parts.
GRAZ = "https://cloud.tugraz.at/public.php/webdav/"
GRAZ_URL = GRAZ + "semantic_drone_dataset_semantics_v1.1.zip"
GRAZ_SURVEY_URL = GRAZ + "drone_dataset_3d_reconstruction_v1.0.zip"
GRAZ_SHARE = "csxYfaKmie6LyqA"  # the public share token on the dataset's page
PART = 32 << 20


def graz() -> None:
    chunked(GRAZ_URL, DATA / "graz" / "semantic_drone_dataset.zip")


def graz_survey() -> None:
    """1,338 overlapping photos of the same park, with ground control points, for a 3D model."""
    chunked(GRAZ_SURVEY_URL, DATA / "graz_survey" / "survey.zip")


def chunked(url: str, out) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    auth = base64.b64encode(f"{GRAZ_SHARE}:".encode()).decode()
    headers = {"Authorization": f"Basic {auth}", "User-Agent": "curl/8"}
    head = urllib.request.Request(url, method="HEAD", headers=headers)
    size = int(urllib.request.urlopen(head).headers["Content-Length"])
    if out.exists() and out.stat().st_size == size:
        print(f"{out} is already here")
        return
    # Written under another name until it is whole, so a download that was cut off is not kept.
    whole, out = out, out.with_name(out.name + ".part")
    with open(out, "wb") as f:
        f.truncate(size)

    def part(start: int) -> None:
        end = min(start + PART, size) - 1
        for _ in range(6):
            try:
                request = urllib.request.Request(url, headers=headers | {"Range": f"bytes={start}-{end}"})
                data = urllib.request.urlopen(request, timeout=120).read()
            except (OSError, http.client.IncompleteRead):
                continue
            if len(data) == end - start + 1:
                fd = os.open(out, os.O_WRONLY)
                os.pwrite(fd, data, start)
                os.close(fd)
                return
        raise SystemExit(f"Could not fetch bytes {start}-{end}")

    with ThreadPoolExecutor(16) as pool:
        list(pool.map(part, range(0, size, PART)))
    out.rename(whole)
    print(f"{whole}: {size / 1e9:.1f} GB")


def aerialmetric(scenes: int | None) -> None:
    """The scenes in the repository's NAN folder, which come as loose image and depth files."""
    from huggingface_hub import list_repo_tree, snapshot_download

    repo = "Kuiee/AerialMetric-ECCV2026"
    names = sorted(
        e.path.split("/")[1]
        for e in list_repo_tree(repo, "NAN", repo_type="dataset")
        if "." not in e.path.split("/")[1]
    )
    if scenes:
        names = names[:scenes]
    snapshot_download(
        repo,
        repo_type="dataset",
        local_dir=DATA / "aerialmetric",
        allow_patterns=[f"NAN/{n}/*" for n in names],
        max_workers=16,
    )
    print(f"{len(names)} scenes in {DATA / 'aerialmetric'}")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", choices=["graz", "graz_survey", "aerialmetric"])
    parser.add_argument("--scenes", type=int, default=None, help="first N scenes; default all")
    args = parser.parse_args(argv)
    if args.dataset == "graz":
        graz()
    elif args.dataset == "graz_survey":
        graz_survey()
    else:
        aerialmetric(args.scenes)

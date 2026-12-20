# Datasets

Each row says what was seen in the files, not what the paper claims.

| Dataset | What it is | Good for | Limit |
|---|---|---|---|
| [Semantic Drone Dataset](https://ivc.tugraz.at/research-project/semantic-drone-dataset/) (TU Graz) | 400 photos of houses and yards from 5 to 30 m, looking down, 6000x4000, 22 labeled classes | Segmentation at landing height | One neighborhood, one season, mostly sun. The official test set is private. |
| The same dataset's survey archive | 1,338 overlapping photos of that park from the ground to rooftop height, with surveyed markers | A 3D scene of the place the labeled photos come from, built by `kit scene` | One park of about 200 m. No GPS in the photos. |

Both are licensed for non-commercial use.

## Next scenes

Not downloaded in full and not built yet, in the order to try them.

| Dataset | What it is | Good for | Limit |
|---|---|---|---|
| [Ziegeleipark](https://github.com/zivillian/odm_ziegeleipark) (from the [OpenDroneMap list](https://github.com/OpenDroneMap/ODMdata)) | 7,169 photos, 28 GB, of one park in Germany about 150 by 250 m, flown 15 times, with GPS in each photo | The second scene, and the first built from GPS alone. CC0, so it can be hosted freely | Straight down only, from about 45 to 60 m. No markers and no laser, so nothing to check it against |
| [UAVScenes](https://github.com/sijieaaa/UAVScenes) | 4 places, 280 by 420 m up to 860 by 590 m, 20 flights. Each 2448x2048 frame has a pose, a lidar sweep and labels | A scene with its own laser check, and labels | Flown at about 80 to 120 m. Non-commercial, share-alike |
| The small sets on the OpenDroneMap list (toledo, seneca, bellus, sheffield_cross) | 77 to 172 photos each, under 1 GB, with GPS | Quick tests of the build | Small. Each has its own license, not read yet |

Nothing found so far has survey photos from below about 45 m, other than Graz.

## Looked at and left out

- AerialMetric: other people's surveys repackaged with the photos shrunk. Go to
  the originals, which is where the first two rows above come from.
- UAVid and AeroScapes: video frames with labels and no poses. They cannot
  make a scene.

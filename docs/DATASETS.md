# Datasets

Each row says what was seen in the files, not what the paper claims.

| Dataset | What it is | Good for | Limit |
|---|---|---|---|
| [Semantic Drone Dataset](https://ivc.tugraz.at/research-project/semantic-drone-dataset/) (TU Graz) | 400 photos of houses and yards from 5 to 30 m, looking down, 6000x4000, 22 labeled classes | Segmentation at landing height | One neighborhood, one season, mostly sun. The official test set is private. |
| The same dataset's survey archive | 1,338 overlapping photos of that park from the ground to rooftop height, with surveyed markers | A 3D scene of the place the labeled photos come from, built by `kit scene` | One park of about 200 m. No GPS in the photos. |

Both are licensed for non-commercial use. More get added as scenes are built
from them.

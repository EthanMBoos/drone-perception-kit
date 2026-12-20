# Datasets

Only the first two are used so far. Each row says what was seen in the files,
not what the paper claims.

| Dataset | What it is | Good for | Limit |
|---|---|---|---|
| [Semantic Drone Dataset](https://ivc.tugraz.at/research-project/semantic-drone-dataset/) (TU Graz) | 400 photos of houses and yards from 5 to 30 m, looking down, 6000x4000, 22 labeled classes | Segmentation at landing height | One neighborhood, one season, mostly sun. The official test set is private. |
| The same dataset's survey archive | 1,338 overlapping photos of that park from the ground to rooftop height, with surveyed markers | A 3D scene of the place the labeled photos come from, built by `kit scene` | One park of about 200 m. No GPS in the photos. |
| [AerialMetric](https://huggingface.co/datasets/Kuiee/AerialMetric-ECCV2026) | 52,000 real photos with metric depth, from 35 to 300 m | Depth from mapping height | Most depth is rendered from a reconstruction, so thin things are smoothed away. Holes are stored as 1e6. |
| [UAVScenes](https://github.com/sijieaaa/UAVScenes) | Video from 80 to 100 m with labels and lidar on the same frames | The only real set with both outputs | Lidar covers about 0.4% of pixels per frame. Yards and bare ground are unlabeled. |
| [UAVid](https://huggingface.co/datasets/dronefreak/UAVid-2020) | Slanted views of streets, 8 broad classes | Variety | Coarse outlines, no ground types. |
| [AeroScapes](https://github.com/ishann/aeroscapes) | 3,269 frames at 720p, 11 object classes | Little | Large unlabeled areas. |

All are licensed for non-commercial use. No real dataset found so far has stereo
pairs or measured depth from below 30 m.

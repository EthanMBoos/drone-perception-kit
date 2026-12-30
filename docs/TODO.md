# Spring 2027 — Drone Perception Kit

**How much useful training data can a single drone survey provide?**

Rebuild a neighborhood from overlapping drone photos and a virtual camera can
fly through it thousands of different ways. But a survey that captured every
roof may show very little of the walls under the eaves. How far can the camera
move from the original flight path before the reconstruction starts getting
those views wrong?

Drone Perception Kit owns the reconstruction and data generation. Embodied
Intelligence for Flight owns policy training. This semester the goal is to
measure which views match the real place. Whether those views help a drone
learn a task is a separate experiment.

## Where it stands

The kit already [rebuilds a park in Graz](SCENE.md) as a 3D Gaussian splat.
`kit sim` flies a camera along a route and saves images and depth in meters.
That depth is ground truth in the simulation. The survey's laser scans let
the team check how closely it matches the park.

On the [route used for tuning](../scenes/graz/park.json), median depth error
was 4.7 cm. Of the pixels with both measurements, 2.3% were off by over a
meter. Those numbers describe one route at one site.

## The plan

### January — Reproduce Graz

- Rebuild Graz on [PACE](PACE.md) and run the [existing laser check](../scenes/graz/check.py)
  on the original route. Use the [notebook](../notebooks/look.ipynb) to
  inspect the frames.
- Fly new camera routes over the same houses. Show where the largest errors
  occur. Look for a view that looks convincing but gets the geometry wrong.

### February — Reconstruct a second site

- Pick one [UAVScenes](DATASETS.md#next-scenes) site with overlapping photos,
  camera poses and lidar. Set aside a stretch of real photos before building
  the scene. Reserve the lidar for evaluation.
- Start with the Graz reconstruction settings. Document any changes needed
  to load the survey and place the scene in meters. Compare renders at the
  held-out camera poses with the real photos and check depth against lidar
  before tuning anything to the new site.

### March — Find where the reconstruction breaks down

- At both sites, vary altitude, camera angle and distance from the nearest
  survey viewpoint. Change one at a time where possible.
- Report errors by view and route. Show how much of each view the laser
  covers, where the render has missing depth and where it gives the wrong
  distance. Inspect disagreements around trees and occluded surfaces.
- Plot the results on a 3D map of camera positions and viewing directions.
  Distinguish views that passed the check, failed it or lacked enough
  measurements to tell.

### April — Can the team flag unreliable views without laser scans?

- Try a simple rule using only information available from the survey photos
  and reconstruction. For example, how many original cameras saw the
  surface from a similar angle?
- Develop the rule on Graz, then apply it unchanged at the second site.
  Use the laser checks to count bad views missed and good views rejected.
  Report what fraction of the sampled routes the rule would keep.

## By May

Deliver two reconstructed sites, repeatable instructions for running the
same checks on both, and a map showing where and why the reconstructions
break down. Show a route through each site alongside the errors. A working
predictor that could guide the sampling of new routes is a stretch goal.

## Backlog

- Train a small model to estimate depth in meters from one image, with and
  without camera height. Test on real photos from a new site. Near the
  ground, try two frames with known motion between them.
- Compare newer depth and segmentation models, test segmentation at a new
  site and try a shared model for both tasks. See the [paper catalog](../paper/references/paper_catalog.json).
- Try training a small model to match a larger one and benchmark it on a
  Jetson Orin Nano or NX.
- Reconstruct Ziegeleipark from GPS-tagged photos. It has no laser scans
  for an independent depth check, so UAVScenes comes first this semester.

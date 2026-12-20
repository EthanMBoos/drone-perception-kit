# The scene

`kit scene` rebuilds a real place from drone photos as a 3D scene in meters.
This says why the first scene is the park in Graz, what the build does, and how
it was checked.

## Why Graz

A scene can be built from almost any set of overlapping photos. Very few sets
let the result be checked. The Graz survey has three things together:

- 978 overlapping drone photos of one park, straight down and at an angle, over
  houses, trees and open ground.
- 11 markers on the ground whose positions were surveyed. They put the scene in
  meters.
- 17 laser scans of the same park. The build never reads them, so they can
  grade it.

It is also the park the labeled segmentation photos were taken in.

## The build

Nothing says where any photo was taken. The photos carry no GPS.

1. **Match.** COLMAP finds the same points in many photos.
2. **Place the cameras.** A point seen from several spots pins down where each
   camera was. Moving a camera shifts near things more than far things, and
   zooming does not, so the lens's zoom and bending are solved for at the same
   time. The result has the right shape in made-up units.
3. **Measure every pixel.** With the cameras placed, COLMAP compares each photo
   with its neighbors and gets a distance for most pixels, and a cloud of 9
   million points. This is most of the 7 hours.
4. **Go to meters.** Each marker is found in the photos that show it, and the
   scene is scaled, turned and shifted until the 11 markers sit on their
   surveyed positions. East is x, north is y, up is z.
5. **Train the splat.** gsplat starts from COLMAP's points and adjusts millions
   of small colored blobs until drawing them from each camera gives back that
   camera's photo. Two rules keep the geometry honest. While training, the
   distance drawn at each pixel is held to COLMAP's; without that the photos
   look as good and the distances are several times worse. At the end, the
   blobs that no photo pinned down are dropped: those with no COLMAP point
   within 2 m (they are the color of the sky and hang in the air), those more
   than 20 m along the ground from the nearest photo (the drone never flew
   over them), those over 1 m across, and those too faint to draw. The sky is
   left empty and the scene ends where the flight did, about 100 m across.

The code is `src/perception_kit/scene/build.py` (steps 1 to 4) and `train.py`
(step 5).

## The check

Three measurements, each against something the step before it did not use:

| What | Against | Result |
|---|---|---|
| Where the 11 markers land | Their surveyed positions | 4 cm, worst 5.5 cm |
| COLMAP's points | The laser scans | a median 2.4 cm away |
| Distance drawn from the splat, per pixel | The laser scans, drawn into the same view | a median 4.7 cm off, 92% of pixels within 25 cm, 2.3% off by over 1 m |

For the last one a camera is put in the scene, the laser points are drawn into
its view, and each pixel that a laser point lands on is compared with the
distance the splat gives there. Trees count against the splat, because the
laser saw the ground under them.

`scenes/graz/check.py` does that for a `kit sim` run, and the row above is the
run along `scenes/graz/park.json`. It needs the survey download for the scans
and no GPU:

```bash
uv run --with laspy scenes/graz/check.py runs/sim/park
```

The route looks down from 25 m and up. Drawn from where some of the survey
photos were taken, 83% of pixels were within 25 cm and 10% were off by over
1 m. The script does not do that one.

Only Graz has this check, because its survey came with laser scans.

## What the check does not show

- The strength of the distance hold and the rules for dropping blobs were
  picked by looking at the laser scores and at the scene. A second scene with
  its own scans, built with the same settings, would be the clean test.
- The markers and the scans come from one survey. An error in that survey
  would not show up.

## Another scene

The method does not change. Each scene has a folder in `scenes/` with its
routes and a `build.json`, which says what is particular to its survey: which
photos are used and where the markers are listed. Two things are still Graz's in
`build.py`: the format of the marker files, and the assumption that one camera
took every photo. Photos with GPS can stand in for markers, less
accurately. Logged drone poses do not replace COLMAP, because a splat needs the
cameras placed to about a pixel, but they give the scale and make matching
faster.

## What is not good

Street level. The photos were taken from above, so walls under eaves, the
space between houses and anything that moves in the wind (flags) are smeared
when seen from 2 m. From 25 m and up, over the houses, it is close to a photo.

Shallow angles. The scene is about 100 m across with nothing past it, so a
camera tilted less than about 45 degrees down sees past the edge, and that part
of the picture is black. Level views toward the horizon would need a much wider
survey.

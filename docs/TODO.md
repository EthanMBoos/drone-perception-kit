# TODO

There is very little open drone data with measured depth, and flying a drone to
collect it is not an option. What can be done is rebuild real places as 3D
scenes, true to scale, from overlapping drone survey photos that carry GPS or
surveyed markers. A scene is worth far more than the photos it came from: a
camera can be put anywhere in it, at any height and angle, and every picture
comes with the distance at every pixel. A few hundred photos become
thousands and thousands of new images, each with true distances, to train models
on. The same scenes are where a model gets tested.

The risk is a model that is only good at rendered pictures, so the last test is
on the real photos each scene was built from.

The model that flies has to run on a Jetson Orin Nano (4 or 8 GB, 7 to 25 W) or
an Orin NX (8 or 16 GB, 10 to 40 W), beside everything else on the drone. Larger
models are for the ground: as the number to beat, and as teachers for the small
one. Nothing here has been timed on a Jetson.

## Where it stands

One park in Graz is rebuilt, and a camera can fly through it. Segmentation
works on photos like the ones it was trained on. Nothing gives distances in
meters yet. That is the job.

## The plan

One picture cannot know its own scale: a small yard from close up looks like a
large one from far away. So the model is told the camera's height, which a
drone has from its altimeter, and learns the rest.

1. Take thousands of pictures from random spots in the scene, each with its
   true distances and the camera's height.
2. Train a small model on them to give the distance in meters at every pixel.
3. Train it again without the height, to see how much the height helps.
4. Find where it breaks: low and high, steep angles, a height that is a little
   wrong.
5. Test it on the real survey photos, which is the test that counts.

## More scenes

One park is not enough to train on and test on. None of the results above
mean much until they hold in a place the model never saw. Build these two
next, in this order. `docs/DATASETS.md` has the details.

1. Ziegeleipark, a park in Germany. It is the first scene whose scale has to
   come from the GPS in the photos, with no surveyed markers, which is what
   nearly every other survey looks like. It is CC0, so the scene can be hosted
   for anyone. It has no laser scans, so there is nothing to check it against.
2. One place from UAVScenes. It has a laser sweep with every frame, so the
   scene can be checked the way Graz is. It also has labels. It is flown much
   higher, around 100 m.

Both are flown higher than Graz. Nothing found so far has survey photos from
below about 45 m.

## Newer and bigger models

The two models in use are the small ones of the last generation: DINOv2 small
for labels and Depth Anything V2 small for depth. Both have a newer generation
(DINOv3, Depth Anything 3). This is its own line of work, beside the plan
above.

1. Run the newer models as they come, at their larger sizes, on the same
   pictures. Do not hold them to what fits on a Jetson.
2. Compare them with what is here now, for labels and for depth.
3. If the big ones are much better, find how to get that onto the drone: train
   a small model to copy a big one, or shrink the big one.

## After that

- Time the models on a Jetson.
- Near the ground, where height says less, try two frames with the movement
  between them known.
- Labels: test segmentation in a new place, and try one small model for both
  labels and depth.

The papers behind the models are in `paper/references/`. Read them first.

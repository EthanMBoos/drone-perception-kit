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

Depth is not solved. Nothing here gives distances in meters yet. That is the job.

One picture cannot know its own scale: a small yard from close up looks like a
large one from far away. So the model is told the camera's height, which a
drone has from its altimeter, and learns the rest.

## Depth in meters

- Score a `kit sim` run in meters. The downloaded models are the number to beat.
- Render training frames from random spots in the scene, each with its true
  distances and the camera's height.
- Train the small depth model with the height as an input.
- Train it without the height too. The gap between the two is what the
  altimeter buys. Do not trust that gap until it is measured on another scene.
- Put noise on the height while training. An altimeter drifts.
- Plot the error against height, and against how wrong the height is.
- Test on the real survey photos, against COLMAP's distances. Leave those
  photos out of the scene first.
- Test on a scene it never saw, then on that scene's real photos.
- Near the ground, try two frames with the movement between them known.
- Time the models on a Jetson.

## Scenes

- Rebuild more scenes. One is not enough to train on and test on.
- Put the laser check of a scene in the kit (see `docs/SCENE.md`).
- Host the finished scenes, so nobody has to rebuild them.

## Labels

- Test segmentation on a place it was not trained on.
- Put true labels in a scene, from the labeled photos of the same park.
- One small model for both labels and depth.

The papers behind the models are in `paper/references/`. Read them first.

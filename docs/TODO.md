# TODO

There is very little open drone data with measured depth, and flying a drone to
collect it is not an option. What can be done is rebuild real places as 3D
scenes, true to scale, from overlapping drone survey photos that carry GPS or
surveyed markers. A scene is worth far more than the photos it came from: a
camera can fly through it in Unreal at any height and angle, and every picture
comes with the exact distance at every pixel. A few hundred photos become
thousands and thousands of new images, each with true distances, to train models
on. The same scenes are where a model gets tested.

The risk is a model that is only good at Unreal's pictures, so the last test is
on the real photos each scene was built from.

The model that flies has to run on a Jetson Orin Nano (4 or 8 GB, 7 to 25 W) or
an Orin NX (8 or 16 GB, 10 to 40 W), beside everything else on the drone. Larger
models are for the ground: as the number to beat, and as teachers for the small
one. Nothing here has been timed on a Jetson.

Depth is not solved. Nothing here gives distances in meters yet. That is the job.

- Score a simulator run for depth in meters.
- Find out how good the best downloaded models are at it.
- Rebuild more scenes. One is not enough to train on and test on.
- Render training frames from them and train a small depth model.
- Test it on a scene it never saw, then on that scene's real photos.
- Try one photo against several photos with the drone's movement known.
- Time the models on a Jetson.

After that:

- Test segmentation on a place it was not trained on.
- One small model for both labels and depth.
- True labels in the simulator.

The papers behind the models are in `paper/references/`. Read them first.

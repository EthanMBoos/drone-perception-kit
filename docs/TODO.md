# TODO

There is very little open drone data with measured depth, and flying a drone to collect it is not an option.
So the simulator makes the training pictures and is also where a model is tested: rebuild
real places from photos, fly a camera through them in Unreal, and take the exact distance at
every pixel. The risk is a model that is only good at Unreal's pictures, so the last test is
on the real photos each scene was built from.

Depth in meters, in order:

- Run a lens-aware depth model (UniDepth, MoGe-2, Depth Pro) as downloaded on simulator frames. This is the number to beat.
- Score a simulator run for depth in meters, with nothing fitted to the true depth.
- Rebuild more scenes. OpenDroneMap sample photo sets first, then AerialMetric's scenes.
- Render training frames from those scenes in the simulator at a range of heights and angles, with the lens saved per frame.
- Train depth on those frames. Test on a scene it never saw.
- Test the same model on the real photos of that unseen scene, with true depth taken from the rebuild at each photo's camera position.
- Save and export the trained depth model. `kit train depth` throws it away now.
- If it is still off, give the model the drone's altitude.

Then:

- Check the rebuilt Graz scene against the laser scans that come in its download.
- One DINOv2 with a label layer and a depth layer, in place of two models.
- Test segmentation on a place the model was not trained on.
- True labels in the simulator. Needs scenes built from separate objects, which it cannot load.
- Score the exported model file. Only the PyTorch model has been scored.
- Run the simulator on Linux and on PACE. Only the Mac has been run.

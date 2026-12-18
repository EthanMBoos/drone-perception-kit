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

## What the papers say

Checked against the papers and code in `paper/references/papers/`. The key of
each is in parentheses.

- Meters from one photo can be learned when the training and test photos share a
  camera and a kind of scene. A small Depth Anything V2 trained that way beats
  older large models (yang2024depthanythingv2, section 7.3).
- The Depth Anything V2 meters models were trained only on rendered rooms up to
  20 m and rendered streets up to 80 m, and are not told the lens. That is the
  model tried here so far.
- A small model trained only on rendered images does badly on real photos. Depth
  Anything V2's fix: train a large model on rendered images, have it label real
  photos, and train the small model on those (yang2024depthanythingv2, sections
  3 and 4).
- Depth Anything 3 takes several photos, with or without the camera positions.
  Given positions in meters, its depth comes back in meters
  (lin2025depthanything3, `align_to_input_ext_scale` in its `docs/API.md`).
- Depth Anything 3 Small and Base are Apache 2.0. Large and Giant are
  non-commercial.
- Depth Anything 3 has one single-photo meters model, Large only, 350M. It is
  told the lens: meters = focal length in pixels x output / 300. Its training
  data is driving and indoor scenes, with nothing from the air.
- DINOv3 Small is a little better than DINOv2 Small at the same size: 47.0
  against 45.5 mIoU on ADE20k, and 0.403 against 0.446 depth error on NYU
  (simeoni2025dinov3, Table 14). It also comes as ConvNeXt, which the paper says
  suits small devices.
- DINOv3 has its own license. It bars military use.
- DINOv3's satellite models are trained on satellite images at 0.6 m a pixel,
  and come only in Large and 7B. That is not a drone's view and not a size that
  flies.
- Segment Anything outlines things and does not name them. It is a tool for
  labeling new photos faster, and too large to fly (kirillov2023sam).

Not read yet: other depth models that are told the lens (Metric3D v2, UniDepth,
Depth Pro). Not opened yet: the OpenDroneMap sample photo sets.

## Depth in meters, in order

- Score a simulator run for depth in meters, with nothing fitted to the true
  depth.
- Run two models as downloaded on simulator frames, for the numbers to beat:
  Depth Anything 3 Metric Large on one frame with the lens, and Depth Anything 3
  Small on several frames with the camera positions.
- Rebuild more scenes. OpenDroneMap sample photo sets first, then AerialMetric's
  scenes.
- Render training frames from those scenes in the simulator at a range of
  heights and angles, always with the one camera the drone will carry.
- Train a small depth model on those frames to give meters. Test on a scene it
  never saw.
- Test the same model on the real photos of that unseen scene, with true depth
  taken from the rebuild at each photo's camera position.
- If it is much worse on the real photos, do what Depth Anything V2 did: train a
  large model on the rendered frames, have it label real drone photos, and train
  the small model on those.
- Save and export the trained depth model. `kit train depth` throws it away now.
- Try several frames with the drone's known movement against one frame, at the
  same model size.

## Then

- Time the exported models on an Orin Nano, and set a size and frame rate every
  candidate has to meet.
- Check the rebuilt Graz scene against the laser scans that come in its
  download.
- One small backbone with a label layer and a depth layer, in place of two
  models. Compare DINOv2 Small with DINOv3 Small and ConvNeXt Tiny.
- Test segmentation on a place the model was not trained on.
- Label a new place with Segment Anything's help, to get that test.
- True labels in the simulator. Needs scenes built from separate objects, which
  it cannot load.
- Score the exported model file. Only the PyTorch model has been scored.
- Run the simulator on Linux and on PACE. Only the Mac has been run.

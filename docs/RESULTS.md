# Results

The training runs are on one L40S on PACE ICE. Each row is one run with one seed, so a
difference of a point or less means nothing.

## Segmentation on the Graz photos

320 photos to train and 80 held out from the same neighborhood, at 1536x1024,
with 22 classes. "Ground" is paved area, dirt, grass and gravel taken together.
"Called ground and is" is the share of pixels the model calls ground that are
ground, which is what a landing check relies on.

| Model | Trained | Pixels right | mIoU | Called ground and is | Fence IoU | Train | Per photo |
|---|---|---|---|---|---|---|---|
| SegFormer-B0 | all, 3.7M | 89.6% | 0.50 | 95.2% | 0.21 | 3 min | 12 ms |
| SegFormer-B2 | all | 92.5% | 0.64 | 96.7% | 0.53 | 9 min | 28 ms |
| SegFormer-B5 | all | 93.0% | 0.67 | 96.8% | 0.59 | 14 min | 52 ms |
| UPerNet ConvNeXt-T | all | 92.9% | 0.68 | 96.6% | 0.57 | 13 min | 38 ms |
| DINOv2-S, frozen | head, 1M | 90.0% | 0.62 | 94.8% | 0.47 | 3 min | 12 ms |
| DINOv2-B, frozen | head | 91.5% | 0.67 | 96.0% | 0.53 | 4 min | 26 ms |
| DINOv2-L, frozen | head | 92.2% | 0.70 | 96.7% | 0.53 | 9 min | 74 ms |
| DINOv2-S, tuned | all, 23M | 92.9% | 0.70 | 96.8% | 0.57 | 5 min | 12 ms |
| DINOv2-B, tuned | all | 93.2% | 0.72 | 97.0% | 0.57 | 11 min | 26 ms |
| DINOv2-L, tuned | all | 93.8% | 0.73 | 97.2% | 0.60 | 27 min | 74 ms |

```bash
kit prepare graz
kit train seg --name seg-dinov2-s-tune --model facebook/dinov2-small --tune
```

These scores are of the PyTorch model at 1536x1024. The exported file works at
1008x672 and has not been scored on its own.

DINOv2-S with its backbone tuned is the one to build on. It matches
SegFormer-B5 at a quarter of the time per photo.

Few labels go a long way. DINOv2-B, frozen, with fewer training photos:

| Photos | Pixels right | mIoU |
|---|---|---|
| 32 | 88.8% | 0.60 |
| 80 | 90.7% | 0.63 |
| 160 | 91.2% | 0.66 |
| 320 | 91.5% | 0.67 |

Every model fails on fence poles (IoU 0.31 at best), and windows, doors and dogs
score near zero. These are a few pixels wide at this size, and rare.

Not tried: any photo from another place. The held-out photos are from the same
flights, so these numbers say nothing yet about a new neighborhood.

## Depth on AerialMetric

40 scenes and 4,382 photos, taken from 35 to 300 m. Every fourth scene is held
out, so the test photos are of places the model has not seen. Photos are resized
to 518x392. AbsRel is the mean error as a share of the true depth.

| Model | AbsRel in meters | AbsRel, shape only | Per photo |
|---|---|---|---|
| Flat ground at the right height | | 14.9% | |
| Depth Anything V2 Small, relative, as downloaded | | 5.9% | 2 ms |
| Depth Anything V2 Base, relative, as downloaded | | 7.1% | 4 ms |
| Depth Anything V2 Large, relative, as downloaded | | 5.6% | 10 ms |
| Depth Anything V2 Small, metric outdoor, as downloaded | 90.6% | | 2 ms |
| the same, fine-tuned for 20 epochs | 32.6% | 7.4% | 2 ms |
| Depth Anything V2 Base, metric outdoor, fine-tuned for 20 epochs | 30.9% | 6.6% | 4 ms |
| Depth Anything V2 Large, metric outdoor, fine-tuned for 20 epochs | 26.5% | 4.9% | 10 ms |

```bash
kit fetch aerialmetric      # 40 GB
kit prepare aerialmetric
kit train depth --name depth-rel-s --relative --model depth-anything/Depth-Anything-V2-Small-hf
```

"Shape only" fits a scale and a shift to the true depth of each photo, so it
scores the relief and not the height.

The shape is good as downloaded, and the smallest model is as good as the
largest. The height in meters is not learned: after fine-tuning on 30 scenes the
error on a new scene is still 27% to 33%, and 20 epochs do little better than 10
(32.6% against 33.8% for Small). A photo
looking down does not say how high it was taken from. The scale has to come from
somewhere else, such as stereo or the drone's altitude.

The downloaded metric models are useless here because they stop at 80 m.

Not tried: a model that is given the camera's focal length (MoGe-2, UniDepth),
which may do better in meters. Resizing every photo to one shape throws the
focal length away.

## Depth in the simulator, on the reconstructed park

A first look, not a benchmark. The park is a 3D model built from 245 of the Graz
survey photos. The route in `sim/routes/park.json` flies it at 25 to 40 m, half
looking down and half slanted. `notebooks/look.ipynb` shows every frame and
makes the numbers below, and each rests on a choice it spells out.

Depth Anything V2 Small, relative, as downloaded. Its output is given the scale
and shift that fit each frame's true depth best, so this is the shape of the
scene only. Error as a share of the true depth, median over the frames that are
mostly on the mesh:

| View | Every pixel at the median depth | Model |
|---|---|---|
| Looking down | 4.9% | 2.1% |
| Slanted | 20.8% | 3.3% |

The model is right about the ground and 1 to 3 m off on roofs. The
reconstruction does not come out the same twice, so these move a little between
builds. It is sharp from about 15 m up and smeared below that, and thin things
such as fence poles are smoothed away, which makes it easier than a real photo.

Not looked at with numbers: segmentation. The simulator has no true labels.

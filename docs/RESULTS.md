# Results

The training runs are on one L40S on PACE ICE. Each row is one run with one seed, so a
difference of a point or less means nothing.

## Segmentation on the Graz photos

Not tried: any photo from another place. The 80 test photos are from the same flights as the
320 training photos, so these numbers say nothing about a new neighborhood. They are the
PyTorch model at 1536x1024. The exported file works at 1008x672 and has not been scored.

22 classes.

| Model | Trained | Pixels right | mIoU | Fence IoU | Train | Per photo |
|---|---|---|---|---|---|---|
| SegFormer-B0 | all, 3.7M | 89.6% | 0.50 | 0.21 | 3 min | 12 ms |
| SegFormer-B2 | all | 92.5% | 0.64 | 0.53 | 9 min | 28 ms |
| SegFormer-B5 | all | 93.0% | 0.67 | 0.59 | 14 min | 52 ms |
| UPerNet ConvNeXt-T | all | 92.9% | 0.68 | 0.57 | 13 min | 38 ms |
| DINOv2-S, frozen | head, 1M | 90.0% | 0.62 | 0.47 | 3 min | 12 ms |
| DINOv2-B, frozen | head | 91.5% | 0.67 | 0.53 | 4 min | 26 ms |
| DINOv2-L, frozen | head | 92.2% | 0.70 | 0.53 | 9 min | 74 ms |
| DINOv2-S, tuned | all, 23M | 92.9% | 0.70 | 0.57 | 5 min | 12 ms |
| DINOv2-B, tuned | all | 93.2% | 0.72 | 0.57 | 11 min | 26 ms |
| DINOv2-L, tuned | all | 93.8% | 0.73 | 0.60 | 27 min | 74 ms |

```bash
kit prepare graz
kit train seg --name seg-dinov2-s-tune --model facebook/dinov2-small --tune
```

DINOv2-S, tuned, is the one the simulator runs use. It is the fastest model at 0.70 mIoU
or better.

DINOv2-B, frozen, with fewer training photos:

| Photos | Pixels right | mIoU |
|---|---|---|
| 32 | 88.8% | 0.60 |
| 80 | 90.7% | 0.63 |
| 160 | 91.2% | 0.66 |
| 320 | 91.5% | 0.67 |

Every model fails on fence poles (IoU 0.31 at best), and windows, doors and dogs
score near zero. These are a few pixels wide at this size, and rare.

## Depth on AerialMetric

Depth is not learned yet. No model here gives distances a drone could use.

40 scenes and 4,382 photos, taken from 35 to 300 m. Every fourth scene is held
out, so the test photos are of places the model has not seen. Photos are resized
to 518x392. The error is the mean of |model - truth| / truth, in meters, with nothing
fitted to the truth.

| Model | Error | Per photo |
|---|---|---|
| Depth Anything V2 Small, metric outdoor, as downloaded | 90.6% | 2 ms |
| the same, fine-tuned for 20 epochs | 32.6% | 2 ms |
| Depth Anything V2 Base, metric outdoor, fine-tuned for 20 epochs | 30.9% | 4 ms |
| Depth Anything V2 Large, metric outdoor, fine-tuned for 20 epochs | 26.5% | 10 ms |

```bash
kit fetch aerialmetric      # 40 GB
kit prepare aerialmetric
kit train depth --name small-ft --epochs 20 --model depth-anything/Depth-Anything-V2-Metric-Outdoor-Small-hf
```

The downloaded model is useless here because it stops at 80 m. Fine-tuning on 30 scenes
still leaves it about a third off on a new scene, and 20 epochs do little better than 10
(32.6% against 33.8% for Small).

The other Depth Anything V2 models, which the simulator runs use, give no meters at all:
only what is nearer than what.

## Not done

- Distances from a depth model. This is next.
- Saving a trained depth model. `kit train depth` scores it and throws it away.
- Any score in the simulator, for depth or for labels.
- A depth model that is given the camera's focal length (MoGe-2, UniDepth). Resizing every
  photo to one shape throws the focal length away.
- Scale from somewhere else: the drone's altitude, or a second camera.
- A segmentation test on a place the model was not trained on.

# sim

A small Unreal Engine project that only renders. Python tells it what scene to
load and where to put the camera, and gets back a color image and the true
depth. The route and the choice of the next pose are in Python
(`src/perception_kit/sim/run.py`), so a model can steer the camera with no
change to the C++.

It is not a drone simulator. There is no vehicle, no physics and no flight
controller.

## Set up

1. Install Unreal Engine 5.8 from the Epic Games Launcher.
2. In the launcher, add the free **Cesium for Unreal** plugin from Fab and
   install it to the engine. It is what loads a mesh from disk. No Cesium
   account is needed.
3. Build: `scripts/sim.sh build`. On a Mac this needs Xcode.

## Run it

```bash
uv run kit sim sim/routes/example.json --out runs/sim/yard
```

That starts Unreal with no window and flies the route. `--window` shows the
view. `--labels` and `--depth` each take an exported model's folder and run it
on every frame.

Each frame leaves one picture to look at, `0000.jpg` and so on: the camera
image, the true depth with distances written on it, the model's depth, where
that is wrong and by how many meters, and the model's labels. The numbers
behind it are saved beside it.

The example needs no data. It flies over a yard of colored boxes that the
project builds itself, and is the check that the camera, the depth and the link
to Python work on a computer.

## A real place: the park in Graz

The Graz survey is 1,338 photos of the show-home park that the labeled photos
come from. A 3D model built from them looks like a drone photo from 20 m up.

```bash
uv run kit park      # downloads 12.8 GB, then about 35 minutes; needs Docker
uv run kit sim sim/routes/park.json --out runs/sim/park --depth runs/depth-small
uv run kit sim score runs/sim/park --relative      # the depth guesses against the true depth
```

The model is built on each computer. The dataset's license does not allow
passing on the photos or anything made from them.

## A route file

| Part | What it sets |
|---|---|
| `scene` | A mesh saved as a 3D Tiles tileset, as a path from the route file's folder. Without it, the test yard |
| `camera` | Image size, field of view, exposure. `"lit": false` shows surface color alone, which is right for a mesh made from photos: its light and shadows are already in the texture |
| `route` | Poses as east, north, up in meters, then heading and pitch in degrees. Speed, and frames per second of travel. `"stops": true` takes one frame at each pose |

## The code

The project has no levels and no assets. It starts in the engine's empty level
and does what Python's commands say. A command is one line of text, such as
`frame 10 -5 30 0 -90`. The list is at the top of `SimCamera.cpp`.

| File | What it does |
|---|---|
| `Link` | The socket to Python: reads command lines, sends answers and image bytes |
| `World` | Loads a mesh, adds the sun, builds the test yard |
| `SimCamera` | Carries out the commands: moves the camera, waits for the scene, captures color and depth |
| `SimGameMode` | Makes the camera the thing Unreal spawns |

The C++ follows Google's style, with standard library types wherever Unreal
does not demand its own. Unreal still demands some things: the `A` and `U`
class prefixes, the `UCLASS` macros, and pointers to engine objects, which it
garbage collects. Format with `clang-format -i Source/PerceptionSim/*.{h,cpp}`.

## Limits

- There are no true labels, only true depth. A mesh made from photos does not
  know which part is a roof. True labels need a scene built from separate
  objects, which this project cannot load yet.
- Below about 15 m the park model smears, and it covers only the park.
- Only the Mac has been run.

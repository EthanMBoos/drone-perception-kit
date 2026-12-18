# sim

A small Unreal Engine project that only renders. A Python process tells it what
world to load and where to put the camera, and gets back a color image and the
true depth. The run file, the route and the choice of the next pose are all in
Python (`src/perception_kit/sim/run.py`), so a model can steer the camera with no
change to the C++.

It is not a drone simulator. There is no vehicle, no physics and no flight
controller.

## Set up

1. Install Unreal Engine 5.8 from the Epic Games Launcher.
2. In the launcher, add the free **Cesium for Unreal** plugin from Fab and
   install it to the engine.
3. Build: `scripts/sim.sh build`. On a Mac this needs Xcode.

That is enough for the example and for meshes on disk.

### A Cesium ion token, for Google's tiles

Only needed to look at Google's photorealistic tiles (see Limits).

1. Make a free account at [ion.cesium.com](https://ion.cesium.com).
2. In **Asset Depot**, add **Google Photorealistic 3D Tiles** to your assets.
3. In **Access Tokens**, make a token and copy it.
4. Save it where the run script looks for it. It is a secret, so it stays
   out of the repo:

   ```bash
   mkdir -p ~/.config && pbpaste > ~/.config/cesium-ion-token && chmod 600 ~/.config/cesium-ion-token
   ```

   On Linux, paste it into that file by hand. The `CESIUM_ION_TOKEN`
   environment variable works too.

## Run it

```bash
uv run kit sim sim/runs/example.json --out runs/sim/try
```

That starts Unreal with no window, flies the route, and saves the color image
and the true depth of every frame. `--window` shows the view. `--labels` and
`--depth` each take an exported model's folder and run it on every frame.

The example needs no account and no data. It flies over a yard of colored boxes
that the project builds itself, and is the check that the camera, the depth and
the link to Python work on a computer.

`scripts/sim.sh run` on its own, with no Python, opens the same yard to fly by
hand.

## A real place: the park in Graz

The Graz survey is 1,338 photos of the show-home park that the labeled photos
come from. A 3D model built from them looks like a drone photo from 20 m up, and
the models can be run on it.

```bash
uv run kit park build        # downloads 12.8 GB, then about 35 minutes; needs Docker
uv run kit sim sim/runs/park.json --out runs/sim/park --depth runs/depth-small
uv run kit sim score runs/sim/park --relative      # the depth guesses against the true depth
```

`kit park build` is three steps, which can be run one at a time:

```bash
uv run kit park photos       # lay out 245 aerial photos and the surveyed markers
uv run kit park mesh         # a textured 3D model, with OpenDroneMap in a container
uv run kit park tiles        # the model as a tileset
```

The model is built on each computer. The dataset's license does not allow
passing on the photos or anything made from them.

`sim/runs/park-google-look.json` flies by hand over Google's tiles of the same
park, to compare by eye. The `shift` and `turn` in `park.json` line the model up
with them.

## Where things are set

Everything about a run is in one JSON file, like `runs/example.json`. Python
reads it.

| Part | What it sets |
|---|---|
| `world` | Where on the globe the origin is (longitude, latitude, height), which tilesets to load, and the sun |
| `camera` | Image size, field of view, exposure. `"lit": false` shows surface color alone, which is right for a mesh made from photos: its light and shadows are already in the texture |
| `route` | Poses as east, north, up in meters from the origin, then heading and pitch in degrees. Speed, and frames per second of travel. `"stops": true` takes one frame at each pose. `"manual": true` flies by hand |

A tileset is `{"url": "path/to/tileset.json"}` for a mesh on disk (a path is
taken from the run file's folder), or `{"ion_asset": 123}` for one on Cesium
ion. A tileset can also take `"shift": [east, north, up]` in meters and
`"turn"` in degrees, for a mesh whose place on the map is only roughly known.

By hand: W S A D move, E Q go up and down, the arrow keys turn and tilt. A
gamepad works too.

## The code

The project has no levels and no assets. It starts in the engine's empty level
and does what Python's commands say. A command is one line of text, such as
`frame 10 -5 30 0 -90`. The list is at the top of `SimCamera.cpp`.

| File | What it does |
|---|---|
| `Link` | The socket to Python: reads command lines, sends answers and image bytes |
| `World` | Places the origin on the globe, adds tilesets and the sun, builds the test yard |
| `SimCamera` | Carries out the commands: moves the camera, waits for tiles, captures color and depth. Also flying by hand |
| `SimGameMode` | Makes the camera the thing Unreal spawns |

The C++ follows Google's style, with standard library types wherever Unreal
does not demand its own. Unreal still demands some things: the `A` and `U`
class prefixes, the `UCLASS` macros, and pointers to engine objects, which it
garbage collects. Format with `clang-format -i Source/PerceptionSim/*.{h,cpp}`.

## Limits

- Google's photorealistic tiles and Cesium ion's own terrain and imagery are for
  looking at only. Their terms bar running a model on them, for training or for
  testing, and bar saving the pictures. Run models on meshes loaded from disk.
- Below about 15 m the park model smears, and it covers only the park.
- Only the Mac has been run. Linux and Windows builds are not made yet.
- There are no true labels yet, only true depth.

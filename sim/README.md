# sim

A small Unreal Engine project: a camera with no body moves along a route over a
place, and hands a color image and the true depth at each stop to a Python
process, which runs the models. Unreal waits for the answer before it moves, so
a run is repeatable and a model can later steer the camera.

It is not a drone simulator. There is no vehicle, no physics and no flight
controller.

## Run it

It needs Unreal Engine 5.8 with the Cesium for Unreal plugin, both free.

```bash
scripts/sim.sh build

# in one terminal: the models
uv run python -m perception_kit.sim --out runs/sim/try --labels runs/seg-dinov2-s-tune --depth runs/depth-small

# in another: the camera. -RenderOffscreen runs it with no window.
scripts/sim.sh run sim/runs/example.json -RenderOffscreen
```

The example needs no account and no data. It flies over a yard of colored boxes
that the project builds itself, and is the check that the camera, the depth and
the link to Python work on a computer.

## Where things are set

Everything about a run is in one JSON file, like `runs/example.json`:

| Part | What it sets |
|---|---|
| `world` | Where on the globe the origin is (longitude, latitude, height), which tilesets to load, and the sun |
| `camera` | Image size, field of view, exposure. `"lit": false` shows surface color alone, which is right for a mesh made from photos: its light and shadows are already in the texture |
| `route` | Poses as east, north, up in meters from the origin, then heading and pitch in degrees. Speed, and frames per second of travel. `"stops": true` takes one frame at each pose. `"manual": true` flies by hand |
| `bridge` | Where the Python process listens. With no port, nothing is captured and the route just plays |

A tileset is `{"url": "file:///path/to/tileset.json"}` for a mesh on disk, or
`{"ion_asset": 123}` for one on Cesium ion, with the token in the
`CESIUM_ION_TOKEN` environment variable or in `~/.config/cesium-ion-token`. A
tileset can also take `"shift": [east, north, up]` in meters and `"turn"` in
degrees, for a mesh whose place on the map is only roughly known.

By hand: W S A D move, E Q go up and down, the arrow keys turn and tilt. A
gamepad works too.

## The code

The project has no levels and no assets. It starts in the engine's empty level
and builds the world from the run file.

| File | What it does |
|---|---|
| `SimConfig` | Reads the run file |
| `SimGameMode` | Places the origin on the globe, adds the tilesets and the sun, or builds the test yard |
| `RouteCamera` | Moves the camera, waits for tiles to load, captures color and depth |
| `SimBridge` | Sends a frame to Python over a local socket and waits for the answer |

`src/perception_kit/sim.py` is the Python end.

## Limits

- Models may not be run on Google's photorealistic tiles or on Cesium ion's own
  terrain and imagery. Their terms bar machine use of any kind, including
  testing. Use meshes with an open license, loaded from disk.
- Only the Mac has been run. Linux and Windows builds are not made yet.
- There are no true labels yet, only true depth.

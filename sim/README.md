# sim

A small Unreal Engine project: a camera with no body moves along a route over a
place, and hands a color image and the true depth at each stop to a Python
process, which runs the models. Unreal waits for the answer before it moves, so
a run is repeatable and a model can later steer the camera.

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
# in one terminal: the models
uv run python -m perception_kit.sim --out runs/sim/try --labels runs/seg-dinov2-s-tune --depth runs/depth-small

# in another: the camera. -RenderOffscreen runs it with no window.
scripts/sim.sh run sim/runs/example.json -RenderOffscreen
```

The example needs no account and no data. It flies over a yard of colored boxes
that the project builds itself, and is the check that the camera, the depth and
the link to Python work on a computer.

## A real place: the park in Graz

The Graz survey is 1,338 photos of the show-home park that the labeled photos
come from. A 3D model built from them looks like a drone photo from 20 m up, and
the models can be run on it.

```bash
uv run python -m perception_kit.fetch graz_survey      # 12.8 GB
uv run python -m perception_kit.survey                 # lay out 245 aerial photos
scripts/reconstruct.sh                                 # about 35 minutes on a laptop, needs Docker
uv run python -m perception_kit.tiles                  # the mesh as a tileset
scripts/sim.sh run sim/runs/park.json -RenderOffscreen
```

The model is built on each computer. The dataset's license does not allow
passing on the photos or anything made from them.

`sim/runs/park-google-look.json` flies by hand over Google's tiles of the same
park, to compare by eye. The `shift` and `turn` in `park.json` line the model up
with them.

## Where things are set

Everything about a run is in one JSON file, like `runs/example.json`:

| Part | What it sets |
|---|---|
| `world` | Where on the globe the origin is (longitude, latitude, height), which tilesets to load, and the sun |
| `camera` | Image size, field of view, exposure. `"lit": false` shows surface color alone, which is right for a mesh made from photos: its light and shadows are already in the texture |
| `route` | Poses as east, north, up in meters from the origin, then heading and pitch in degrees. Speed, and frames per second of travel. `"stops": true` takes one frame at each pose. `"manual": true` flies by hand |
| `bridge` | Where the Python process listens. With no port, nothing is captured and the route just plays |

A tileset is `{"url": "path/to/tileset.json"}` for a mesh on disk (a path is taken from the run file's folder), or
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

- Google's photorealistic tiles and Cesium ion's own terrain and imagery are for
  looking at only. Their terms bar running a model on them, for training or for
  testing, and bar saving the pictures. Run models on meshes loaded from disk.
- Below about 15 m the park model smears, and it covers only the park.
- Only the Mac has been run. Linux and Windows builds are not made yet.
- There are no true labels yet, only true depth.

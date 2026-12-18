#pragma once

#include <cstdint>
#include <string>

class UWorld;

namespace sim {

// A 3D Tiles set to load: a URL, or an asset on Cesium ion. A mesh whose place on the map
// is only roughly known can be moved (meters east, north, up) and turned (degrees
// clockwise about the origin).
struct Tileset {
  std::string url;
  std::int64_t ion_asset = 0;
  double east = 0;
  double north = 0;
  double up = 0;
  double turn = 0;
  // How coarse a tile may look, in pixels, before a finer one is loaded.
  double screen_space_error = 8;
};

// Puts this point of the globe at Unreal's origin, with x east, y south and z up.
void SetOrigin(UWorld& world, double longitude, double latitude, double height);

// Places the sun for a local solar time (hours) and a date at the given longitude.
void SetSun(UWorld& world, double solar_time, int month, int day, double longitude);

void AddTileset(UWorld& world, const Tileset& tileset);

// A lawn, a drive, a house, a shed, a pool and two trees, made of boxes and balls. It lets
// the camera, the depth and the link be checked with no tiles and no account.
void AddTestScene(UWorld& world);

// True when every tileset has loaded what the current view needs.
bool TilesLoaded(UWorld& world);

}  // namespace sim

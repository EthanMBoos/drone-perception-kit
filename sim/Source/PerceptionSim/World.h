#pragma once

#include <string>

class UWorld;

namespace sim {

inline constexpr double kCentimetersPerMeter = 100.0;  // Unreal's unit is the centimeter

// Puts Unreal's origin on the globe, with x east, y south and z up, and adds a sun.
// Cesium for Unreal, which loads the meshes, needs a place on the globe; any would do.
void SetUp(UWorld& world);

// Loads a mesh saved as a 3D Tiles tileset.
void AddScene(UWorld& world, const std::string& tileset_url);

// A lawn, a drive, a house, a shed, a pool and two trees, made of boxes and balls. It lets
// the camera, the depth and the link be checked with no data.
void AddTestScene(UWorld& world);

// True when every mesh has loaded what the current view needs.
bool SceneLoaded(UWorld& world);

}  // namespace sim

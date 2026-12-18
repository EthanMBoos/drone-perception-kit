#include "World.h"

#include <array>
#include <cmath>

#include "Cesium3DTileset.h"
#include "CesiumGeoreference.h"
#include "CesiumSunSky.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace sim {
namespace {

constexpr double kCentimeters = 100.0;

struct Shape {
  bool ball;
  FVector center;  // east, north, up in meters
  FVector size;    // east, north, up in meters
  FLinearColor color;
};

const std::array<Shape, 7> kTestScene = {{
    {false, {0, 0, -0.5}, {80, 80, 1}, {0.13f, 0.30f, 0.08f}},     // lawn
    {false, {-14, 0, -0.45}, {6, 80, 1}, {0.25f, 0.25f, 0.25f}},   // drive
    {false, {4, 6, 3}, {12, 9, 6}, {0.55f, 0.20f, 0.12f}},         // house
    {false, {14, -10, 1.25}, {3, 3, 2.5}, {0.35f, 0.25f, 0.15f}},  // shed
    {false, {0, -12, -0.4}, {8, 4, 1}, {0.05f, 0.35f, 0.60f}},     // pool
    {true, {-6, -4, 3}, {5, 5, 6}, {0.05f, 0.20f, 0.04f}},         // tree
    {true, {16, 8, 2.5}, {4, 4, 5}, {0.07f, 0.24f, 0.05f}},        // tree
}};

}  // namespace

void SetOrigin(UWorld& world, double longitude, double latitude, double height) {
  ACesiumGeoreference::GetDefaultGeoreference(&world)->SetOriginLongitudeLatitudeHeight(
      FVector(longitude, latitude, height));
}

void SetSun(UWorld& world, double solar_time, int month, int day, double longitude) {
  TActorIterator<ACesiumSunSky> existing(&world);
  ACesiumSunSky* sky = existing ? *existing : world.SpawnActor<ACesiumSunSky>();
  sky->SolarTime = solar_time;
  sky->Month = month;
  sky->Day = day;
  sky->TimeZone = std::round(longitude / 15.0);
  sky->UpdateSun();
}

void AddTileset(UWorld& world, const Tileset& tileset) {
  ACesium3DTileset* tiles = world.SpawnActor<ACesium3DTileset>();
  tiles->SetCreatePhysicsMeshes(false);
  tiles->SetMaximumScreenSpaceError(tileset.screen_space_error);
  tiles->SetActorLocationAndRotation(
      FVector(tileset.east, -tileset.north, tileset.up) * kCentimeters,
      FRotator(0.0, tileset.turn, 0.0));
  if (tileset.ion_asset != 0) {
    tiles->SetTilesetSource(ETilesetSource::FromCesiumIon);
    tiles->SetIonAssetID(tileset.ion_asset);
    tiles->SetIonAccessToken(FPlatformMisc::GetEnvironmentVariable(TEXT("CESIUM_ION_TOKEN")));
  } else {
    tiles->SetTilesetSource(ETilesetSource::FromUrl);
    tiles->SetUrl(UTF8_TO_TCHAR(tileset.url.c_str()));
  }
}

void AddTestScene(UWorld& world) {
  UStaticMesh* cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
  UStaticMesh* ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
  UMaterialInterface* paint = LoadObject<UMaterialInterface>(
      nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
  for (const Shape& shape : kTestScene) {
    const FVector center(shape.center.X, -shape.center.Y, shape.center.Z);
    AStaticMeshActor* actor =
        world.SpawnActor<AStaticMeshActor>(center * kCentimeters, FRotator::ZeroRotator);
    UStaticMeshComponent* mesh = actor->GetStaticMeshComponent();
    actor->SetMobility(EComponentMobility::Movable);
    mesh->SetStaticMesh(shape.ball ? ball : cube);
    actor->SetActorScale3D(shape.size);  // the engine's shapes are one meter across
    UMaterialInstanceDynamic* color = UMaterialInstanceDynamic::Create(paint, actor);
    color->SetVectorParameterValue(TEXT("Color"), shape.color);
    mesh->SetMaterial(0, color);
  }
}

bool TilesLoaded(UWorld& world) {
  for (TActorIterator<ACesium3DTileset> tiles(&world); tiles; ++tiles) {
    if (tiles->GetLoadProgress() < 100.0f) {
      return false;
    }
  }
  return true;
}

}  // namespace sim

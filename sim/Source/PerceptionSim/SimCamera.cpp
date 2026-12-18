#include "SimCamera.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <numbers>
#include <optional>
#include <span>
#include <sstream>
#include <vector>

#include "Camera/CameraComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/PlayerController.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "World.h"

// Commands, one per line, with numbers separated by spaces:
//
//   origin LONGITUDE LATITUDE HEIGHT
//   sun SOLAR_TIME MONTH DAY
//   tileset URL EAST NORTH UP TURN SCREEN_SPACE_ERROR
//   ion ASSET SCREEN_SPACE_ERROR
//   test_scene
//   camera WIDTH HEIGHT FOV LIT EXPOSURE
//   manual SPEED
//   frame [EAST NORTH UP HEADING PITCH]     without a pose: from where the camera is
//   quit
//
// The answer is "ok", or "error" and the line. The answer to "frame" is
// "frame WIDTH HEIGHT EAST NORTH UP HEADING PITCH", then WIDTH * HEIGHT * 3 bytes of
// RGB and WIDTH * HEIGHT float32 depths in meters, row by row.

namespace {

constexpr double kCentimeters = 100.0;
constexpr int kTicksAfterMove = 3;
constexpr int kTicksAfterNewWorld = 60;        // textures take a while to reach the graphics card
constexpr double kLongestWaitForTiles = 60.0;  // seconds
constexpr double kTurnRate = 60.0;             // degrees per second, by hand
constexpr double kStickDeadZone = 0.15;

}  // namespace

ASimCamera::ASimCamera() {
  PrimaryActorTick.bCanEverTick = true;
  RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
  // The view on screen is the same camera. Cesium loads tiles for what this view sees.
  view_ = CreateDefaultSubobject<UCameraComponent>(TEXT("View"));
  color_ = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Color"));
  depth_ = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Depth"));
  view_->SetupAttachment(RootComponent);
  for (USceneCaptureComponent2D* capture : {color_.Get(), depth_.Get()}) {
    capture->SetupAttachment(RootComponent);
    capture->bCaptureEveryFrame = false;
    capture->bCaptureOnMovement = false;
    capture->bAlwaysPersistRenderingState = true;
  }
  depth_->CaptureSource = SCS_SceneDepth;  // centimeters along the view axis
}

void ASimCamera::BeginPlay() {
  Super::BeginPlay();
  SetCamera(1008, 672, 73.7, true, 14.5);
  MoveTo(pose_);

  int32 port = 5757;
  FParse::Value(FCommandLine::Get(), TEXT("SimPort="), port);
  link_ = sim::Link::Connect("127.0.0.1", port);
  if (link_ == nullptr) {
    UE_LOG(LogTemp, Display, TEXT("PerceptionSim: no Python on port %d. Flying by hand."), port);
    sim::SetSun(*GetWorld(), 13.0, 6, 21, 0.0);
    sim::AddTestScene(*GetWorld());
    manual_ = true;
  }
}

void ASimCamera::SetCamera(int width, int height, double fov, bool lit, double exposure) {
  if (width != width_ || height != height_) {
    width_ = width;
    height_ = height;
    color_target_ = NewObject<UTextureRenderTarget2D>(this);
    color_target_->RenderTargetFormat = RTF_RGBA8_SRGB;
    color_target_->InitAutoFormat(width, height);
    depth_target_ = NewObject<UTextureRenderTarget2D>(this);
    depth_target_->RenderTargetFormat = RTF_R32f;
    depth_target_->InitAutoFormat(width, height);
    color_->TextureTarget = color_target_;
    depth_->TextureTarget = depth_target_;
  }
  view_->SetFieldOfView(fov);
  view_->SetConstraintAspectRatio(true);
  view_->SetAspectRatio(static_cast<double>(width) / height);
  color_->FOVAngle = fov;
  depth_->FOVAngle = fov;

  // Lit: what a camera would save, with this sun and exposure. Unlit: the surface color
  // alone, for meshes made from photos, whose light and shadows are already in the texture.
  color_->CaptureSource = lit ? SCS_FinalColorLDR : SCS_BaseColor;

  // A fixed exposure, so that the same place always gives the same picture.
  FPostProcessSettings& look = color_->PostProcessSettings;
  look.bOverride_AutoExposureMethod = true;
  look.AutoExposureMethod = AEM_Manual;
  look.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
  look.AutoExposureApplyPhysicalCameraExposure = false;
  look.bOverride_AutoExposureBias = true;
  look.AutoExposureBias = -exposure;
  view_->PostProcessSettings = look;
}

void ASimCamera::MoveTo(const sim::Pose& pose) {
  pose_ = pose;
  // Unreal's x is east and y is south. Yaw 0 looks east and turns clockwise seen from above.
  SetActorLocationAndRotation(FVector(pose.east, -pose.north, pose.up) * kCentimeters,
                              FRotator(pose.pitch, pose.heading - 90.0, 0.0));
  ticks_since_move_ = 0;
  seconds_since_move_ = 0;
}

void ASimCamera::Fly(double seconds) {
  const APlayerController* player = Cast<APlayerController>(GetController());
  if (player == nullptr) {
    return;
  }
  const auto keys = [player](const FKey& plus, const FKey& minus) {
    return static_cast<double>(player->IsInputKeyDown(plus)) -
           static_cast<double>(player->IsInputKeyDown(minus));
  };
  const auto stick = [player](const FKey& axis) {
    const double value = player->GetInputAnalogKeyState(axis);
    return std::abs(value) > kStickDeadZone ? value : 0.0;
  };
  const double forward = keys(EKeys::W, EKeys::S) + stick(EKeys::Gamepad_LeftY);
  const double right = keys(EKeys::D, EKeys::A) + stick(EKeys::Gamepad_LeftX);
  const double rise = keys(EKeys::E, EKeys::Q) + stick(EKeys::Gamepad_RightTriggerAxis) -
                      stick(EKeys::Gamepad_LeftTriggerAxis);
  const double turn = keys(EKeys::Right, EKeys::Left) + stick(EKeys::Gamepad_RightX);
  const double tilt = keys(EKeys::Up, EKeys::Down) + stick(EKeys::Gamepad_RightY);
  if (forward == 0 && right == 0 && rise == 0 && turn == 0 && tilt == 0) {
    return;
  }
  const double step = manual_speed_ * seconds;
  const double heading = pose_.heading * std::numbers::pi / 180.0;
  sim::Pose next = pose_;
  next.east += (forward * std::sin(heading) + right * std::cos(heading)) * step;
  next.north += (forward * std::cos(heading) - right * std::sin(heading)) * step;
  next.up += rise * step;
  next.heading += turn * kTurnRate * seconds;
  next.pitch = std::clamp(pose_.pitch + tilt * kTurnRate * seconds, -90.0, 30.0);
  MoveTo(next);
}

bool ASimCamera::Handle(const std::string& line) {
  UWorld& world = *GetWorld();
  std::istringstream words(line);
  std::string command;
  words >> command;

  if (command == "origin") {
    double latitude = 0, height = 0;
    if (!(words >> longitude_ >> latitude >> height)) return false;
    sim::SetOrigin(world, longitude_, latitude, height);
  } else if (command == "sun") {
    double solar_time = 0;
    int month = 0, day = 0;
    if (!(words >> solar_time >> month >> day)) return false;
    sim::SetSun(world, solar_time, month, day, longitude_);
  } else if (command == "tileset") {
    sim::Tileset tiles;
    if (!(words >> tiles.url >> tiles.east >> tiles.north >> tiles.up >> tiles.turn >>
          tiles.screen_space_error)) {
      return false;
    }
    sim::AddTileset(world, tiles);
    ticks_to_settle_ = kTicksAfterNewWorld;
  } else if (command == "ion") {
    sim::Tileset tiles;
    if (!(words >> tiles.ion_asset >> tiles.screen_space_error)) return false;
    sim::AddTileset(world, tiles);
    ticks_to_settle_ = kTicksAfterNewWorld;
  } else if (command == "test_scene") {
    sim::AddTestScene(world);
  } else if (command == "camera") {
    int width = 0, height = 0;
    double fov = 0, exposure = 0;
    bool lit = true;
    if (!(words >> width >> height >> fov >> lit >> exposure)) return false;
    SetCamera(width, height, fov, lit, exposure);
  } else if (command == "manual") {
    if (!(words >> manual_speed_)) return false;
    manual_ = true;
  } else if (command == "frame") {
    sim::Pose pose;
    if (words >> pose.east >> pose.north >> pose.up >> pose.heading >> pose.pitch) {
      MoveTo(pose);
    }
    frame_wanted_ = true;
    return true;  // the answer is the frame, sent once the picture has settled
  } else if (command == "quit") {
    FPlatformMisc::RequestExit(false);
  } else {
    return false;
  }
  link_->Send("ok\n");
  return true;
}

bool ASimCamera::Settled() const {
  if (manual_) {
    return true;
  }
  if (ticks_since_move_ < ticks_to_settle_) {
    return false;
  }
  return sim::TilesLoaded(*GetWorld()) || seconds_since_move_ > kLongestWaitForTiles;
}

bool ASimCamera::SendFrame() {
  // The camera may have jumped here, so render a few times to let the image settle.
  for (int pass = 0; pass < 4; ++pass) {
    color_->CaptureScene();
  }
  depth_->CaptureScene();
  TArray<FColor> pixels;
  TArray<FLinearColor> centimeters;
  if (!color_target_->GameThread_GetRenderTargetResource()->ReadPixels(pixels) ||
      !depth_target_->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(centimeters)) {
    return false;
  }
  std::vector<std::uint8_t> rgb;
  rgb.reserve(pixels.Num() * 3);
  for (const FColor& pixel : pixels) {
    rgb.insert(rgb.end(), {pixel.R, pixel.G, pixel.B});
  }
  std::vector<float> meters;
  meters.reserve(centimeters.Num());
  for (const FLinearColor& depth : centimeters) {
    meters.push_back(depth.R / static_cast<float>(kCentimeters));
  }
  std::ostringstream header;
  header << "frame " << width_ << ' ' << height_ << ' ' << pose_.east << ' ' << pose_.north << ' '
         << pose_.up << ' ' << pose_.heading << ' ' << pose_.pitch << '\n';
  return link_->Send(header.str()) && link_->Send(std::as_bytes(std::span(rgb))) &&
         link_->Send(std::as_bytes(std::span(meters)));
}

void ASimCamera::Tick(float seconds) {
  Super::Tick(seconds);
  ++ticks_since_move_;
  seconds_since_move_ += seconds;
  if (manual_) {
    Fly(seconds);
  }
  if (link_ == nullptr) {
    return;
  }
  // Take commands until one asks for a frame. That one is answered when the picture is ready.
  while (!frame_wanted_) {
    const std::optional<std::string> line = link_->PollLine();
    if (!line) {
      break;
    }
    if (!Handle(*line)) {
      link_->Send("error " + *line + "\n");
    }
  }
  if (frame_wanted_ && Settled()) {
    frame_wanted_ = false;
    ticks_to_settle_ = kTicksAfterMove;
    if (!SendFrame() && !link_->closed()) {
      link_->Send("error the frame could not be read back\n");
    }
  }
  if (link_->closed()) {
    FPlatformMisc::RequestExit(false);
  }
}

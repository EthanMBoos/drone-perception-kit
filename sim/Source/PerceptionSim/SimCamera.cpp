#include "SimCamera.h"

#include <cstdint>
#include <optional>
#include <span>
#include <sstream>
#include <vector>

#include "Camera/CameraComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "World.h"

// Commands, one per line, with numbers separated by spaces:
//
//   scene URL                              a mesh saved as a 3D Tiles tileset
//   test_scene
//   camera WIDTH HEIGHT FOV LIT EXPOSURE
//   frame EAST NORTH UP HEADING PITCH
//   quit
//
// The answer is "ok", or "error" and the line. The answer to "frame" is
// "frame WIDTH HEIGHT", then WIDTH * HEIGHT * 3 bytes of RGB and WIDTH * HEIGHT float32
// depths in meters, row by row.

namespace {

constexpr int kTicksAfterMove = 3;
constexpr int kTicksAfterNewScene = 60;        // textures take a while to reach the graphics card
constexpr double kLongestWaitForScene = 60.0;  // seconds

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
  sim::SetUp(*GetWorld());
  SetCamera(1008, 672, 73.7, true, 14.5);
  MoveTo(sim::Pose{});

  int32 port = 5757;
  FParse::Value(FCommandLine::Get(), TEXT("SimPort="), port);
  link_ = sim::Link::Connect("127.0.0.1", port);
  if (link_ == nullptr) {
    UE_LOG(LogTemp, Error, TEXT("PerceptionSim: no `kit sim` is waiting on port %d."), port);
    FPlatformMisc::RequestExit(false);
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
  // Unreal's x is east and y is south. Yaw 0 looks east and turns clockwise seen from above.
  SetActorLocationAndRotation(FVector(pose.east, -pose.north, pose.up) * sim::kCentimetersPerMeter,
                              FRotator(pose.pitch, pose.heading - 90.0, 0.0));
  ticks_since_move_ = 0;
  seconds_since_move_ = 0;
}

ASimCamera::Reply ASimCamera::Handle(const std::string& line) {
  UWorld& world = *GetWorld();
  std::istringstream words(line);
  std::string command;
  words >> command;

  if (command == "scene") {
    std::string url;
    if (!(words >> url)) {
      return Reply::kNotUnderstood;
    }
    sim::AddScene(world, url);
    ticks_to_settle_ = kTicksAfterNewScene;
  } else if (command == "test_scene") {
    sim::AddTestScene(world);
  } else if (command == "camera") {
    int width = 0;
    int height = 0;
    double fov = 0;
    bool lit = true;
    double exposure = 0;
    if (!(words >> width >> height >> fov >> lit >> exposure)) {
      return Reply::kNotUnderstood;
    }
    SetCamera(width, height, fov, lit, exposure);
  } else if (command == "frame") {
    sim::Pose pose;
    if (!(words >> pose.east >> pose.north >> pose.up >> pose.heading >> pose.pitch)) {
      return Reply::kNotUnderstood;
    }
    MoveTo(pose);
    return Reply::kFrameWhenSettled;
  } else if (command == "quit") {
    FPlatformMisc::RequestExit(false);
  } else {
    return Reply::kNotUnderstood;
  }
  return Reply::kOk;
}

bool ASimCamera::Settled() const {
  if (ticks_since_move_ < ticks_to_settle_) {
    return false;
  }
  return sim::SceneLoaded(*GetWorld()) || seconds_since_move_ > kLongestWaitForScene;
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
    meters.push_back(depth.R / static_cast<float>(sim::kCentimetersPerMeter));
  }
  std::ostringstream header;
  header << "frame " << width_ << ' ' << height_ << '\n';
  return link_->Send(header.str()) && link_->Send(std::as_bytes(std::span(rgb))) &&
         link_->Send(std::as_bytes(std::span(meters)));
}

void ASimCamera::Tick(float seconds) {
  Super::Tick(seconds);
  ++ticks_since_move_;
  seconds_since_move_ += seconds;
  if (link_ == nullptr) {
    return;
  }
  // Take commands until one asks for a frame. That one is answered when the picture is ready.
  while (!frame_wanted_) {
    const std::optional<std::string> line = link_->PollLine();
    if (!line) {
      break;
    }
    switch (Handle(*line)) {
      case Reply::kOk:
        link_->Send("ok\n");
        break;
      case Reply::kFrameWhenSettled:
        frame_wanted_ = true;
        break;
      case Reply::kNotUnderstood:
        link_->Send("error " + *line + "\n");
        break;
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

#pragma once

#include <memory>
#include <string>

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "Link.h"
#include "SimCamera.generated.h"

class UCameraComponent;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;

namespace sim {

// Where the camera is and where it points: meters east, north and up of the origin,
// heading in degrees clockwise from north, pitch in degrees (-90 is straight down).
struct Pose {
  double east = 0;
  double north = 0;
  double up = 30;
  double heading = 0;
  double pitch = -90;
};

}  // namespace sim

// A camera with no body and no physics, driven by Python over a Link.
//
// It does what each command says and nothing else: Python decides where the camera goes.
// With no Python process, it shows the test scene and flies by hand:
// W S A D move, E Q go up and down, the arrow keys turn and tilt. On a gamepad the left
// stick moves, the right stick turns and tilts, and the triggers go up and down.
UCLASS()
class ASimCamera : public APawn {
  GENERATED_BODY()

 public:
  ASimCamera();
  void BeginPlay() override;
  void Tick(float seconds) override;

 private:
  // Carries out one command line. Returns false if the line is not understood.
  bool Handle(const std::string& line);
  void SetCamera(int width, int height, double fov, bool lit, double exposure);
  void MoveTo(const sim::Pose& pose);
  void Fly(double seconds);
  // True when the picture at this pose is ready to be taken.
  bool Settled() const;
  bool SendFrame();

  UPROPERTY()
  TObjectPtr<UCameraComponent> view_;
  UPROPERTY()
  TObjectPtr<USceneCaptureComponent2D> color_;
  UPROPERTY()
  TObjectPtr<USceneCaptureComponent2D> depth_;
  UPROPERTY()
  TObjectPtr<UTextureRenderTarget2D> color_target_;
  UPROPERTY()
  TObjectPtr<UTextureRenderTarget2D> depth_target_;

  std::unique_ptr<sim::Link> link_;
  sim::Pose pose_;
  double longitude_ = 0;
  int width_ = 0;
  int height_ = 0;
  bool manual_ = false;
  double manual_speed_ = 10;   // meters per second
  bool frame_wanted_ = false;  // Python has asked for a frame that is not sent yet
  int ticks_to_settle_ = 60;   // ticks to wait after a move before taking a picture
  int ticks_since_move_ = 0;
  double seconds_since_move_ = 0;
};

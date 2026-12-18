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

// A camera with no body and no physics, driven by Python over a Link. It does what each
// command says and nothing else: Python decides where the camera goes.
UCLASS()
class ASimCamera : public APawn {
  GENERATED_BODY()

 public:
  ASimCamera();
  void BeginPlay() override;
  void Tick(float seconds) override;

 private:
  enum class Reply { kOk, kFrameWhenSettled, kNotUnderstood };

  // Carries out one command line.
  Reply Handle(const std::string& line);
  void SetCamera(int width, int height, double fov, bool lit, double exposure);
  void MoveTo(const sim::Pose& pose);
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
  int width_ = 0;
  int height_ = 0;
  bool frame_wanted_ = false;  // Python has asked for a frame that is not sent yet
  int ticks_to_settle_ = 60;   // ticks to wait after a move before taking a picture
  int ticks_since_move_ = 0;
  double seconds_since_move_ = 0;
};

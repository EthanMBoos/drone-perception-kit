#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "SimBridge.h"
#include "SimConfig.h"
#include "RouteCamera.generated.h"

class UCameraComponent;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;

// A camera with no body and no physics. It follows the route in the run file, or flies
// by hand, and hands a color and a depth image to the bridge at each stop.
//
// By hand: W S A D move, E Q go up and down, the arrow keys turn and tilt.
// On a gamepad: left stick moves, right stick turns and tilts, the triggers go up and down.
UCLASS()
class ARouteCamera : public APawn
{
	GENERATED_BODY()

public:
	ARouteCamera();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	void Place(const FSimPose& Pose);
	FSimPose Along(double Meters) const;
	void Fly(float DeltaSeconds);
	bool TilesLoaded() const;
	bool Capture();

	UPROPERTY() UCameraComponent* View;
	UPROPERTY() USceneCaptureComponent2D* Color;
	UPROPERTY() USceneCaptureComponent2D* Depth;
	UPROPERTY() UTextureRenderTarget2D* ColorTarget;
	UPROPERTY() UTextureRenderTarget2D* DepthTarget;

	FSimBridge Bridge;
	bool bBridge = false;
	FSimPose Pose;
	double Length = 0;  // of the route, in meters
	int32 Step = 0;     // frames handed over so far
	int32 Settled = 0;  // ticks since the camera last moved
	double Waited = 0;  // seconds spent waiting for tiles at this stop
	double SinceFrame = 0;
};

#include "RouteCamera.h"

#include "Camera/CameraComponent.h"
#include "Cesium3DTileset.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"

ARouteCamera::ARouteCamera()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	// The view on screen is the same camera. Cesium loads tiles for what this view sees.
	View = CreateDefaultSubobject<UCameraComponent>(TEXT("View"));
	View->SetupAttachment(RootComponent);
	Color = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Color"));
	Color->SetupAttachment(RootComponent);
	Depth = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Depth"));
	Depth->SetupAttachment(RootComponent);
}

void ARouteCamera::BeginPlay()
{
	Super::BeginPlay();
	const FSimConfig& C = FSimConfig::Get();
	View->SetFieldOfView(C.Fov);
	View->SetConstraintAspectRatio(true);
	View->SetAspectRatio(double(C.Width) / C.Height);

	ColorTarget = NewObject<UTextureRenderTarget2D>(this);
	ColorTarget->RenderTargetFormat = RTF_RGBA8_SRGB;
	ColorTarget->InitAutoFormat(C.Width, C.Height);
	DepthTarget = NewObject<UTextureRenderTarget2D>(this);
	DepthTarget->RenderTargetFormat = RTF_R32f;
	DepthTarget->InitAutoFormat(C.Width, C.Height);
	for (USceneCaptureComponent2D* Capture : {Color, Depth})
	{
		Capture->FOVAngle = C.Fov;
		Capture->bCaptureEveryFrame = false;
		Capture->bCaptureOnMovement = false;
		Capture->bAlwaysPersistRenderingState = true;
	}
	Color->TextureTarget = ColorTarget;
	// Lit: what a camera would save, with this sun and exposure. Unlit: the surface color
	// alone, for meshes made from photos, whose light and shadows are already in the texture.
	Color->CaptureSource = C.bLit ? SCS_FinalColorLDR : SCS_BaseColor;
	// A fixed exposure, so that the same place always gives the same picture.
	Color->PostProcessSettings.bOverride_AutoExposureMethod = true;
	Color->PostProcessSettings.AutoExposureMethod = AEM_Manual;
	Color->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	Color->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
	Color->PostProcessSettings.bOverride_AutoExposureBias = true;
	Color->PostProcessSettings.AutoExposureBias = -C.Exposure;
	View->PostProcessSettings = Color->PostProcessSettings;
	Depth->TextureTarget = DepthTarget;
	Depth->CaptureSource = SCS_SceneDepth; // centimeters along the view axis

	for (int32 I = 1; I < C.Route.Num(); ++I)
	{
		const FSimPose &A = C.Route[I - 1], &B = C.Route[I];
		Length += FVector(B.East - A.East, B.North - A.North, B.Up - A.Up).Size();
	}
	Place(C.Route[0]);
	if (C.BridgePort)
	{
		bBridge = Bridge.Connect(C.BridgeHost, C.BridgePort);
		if (!bBridge) UE_LOG(LogTemp, Fatal, TEXT("PerceptionSim: nothing answered on %s:%d"), *C.BridgeHost, C.BridgePort);
	}
}

void ARouteCamera::Place(const FSimPose& To)
{
	Pose = To;
	// Unreal's x is east and y is south. Yaw 0 looks east and turns clockwise seen from above.
	SetActorLocationAndRotation(FVector(To.East, -To.North, To.Up) * 100.0, FRotator(To.Pitch, To.Heading - 90.0, 0.0));
	Settled = 0;
	Waited = 0;
}

// The pose a given distance along the route, on straight lines between its poses.
FSimPose ARouteCamera::Along(double Meters) const
{
	const TArray<FSimPose>& R = FSimConfig::Get().Route;
	for (int32 I = 1; I < R.Num(); ++I)
	{
		const FSimPose &A = R[I - 1], &B = R[I];
		const double Leg = FVector(B.East - A.East, B.North - A.North, B.Up - A.Up).Size();
		if (Meters <= Leg || I == R.Num() - 1)
		{
			const double T = Leg > 0 ? FMath::Clamp(Meters / Leg, 0.0, 1.0) : 1.0;
			FSimPose P;
			P.East = FMath::Lerp(A.East, B.East, T);
			P.North = FMath::Lerp(A.North, B.North, T);
			P.Up = FMath::Lerp(A.Up, B.Up, T);
			P.Heading = A.Heading + FMath::FindDeltaAngleDegrees(A.Heading, B.Heading) * T;
			P.Pitch = FMath::Lerp(A.Pitch, B.Pitch, T);
			return P;
		}
		Meters -= Leg;
	}
	return R[0];
}

void ARouteCamera::Fly(float Dt)
{
	const APlayerController* PC = Cast<APlayerController>(GetController());
	if (!PC) return;
	auto Key = [&](const FKey& Plus, const FKey& Minus) { return double(PC->IsInputKeyDown(Plus)) - double(PC->IsInputKeyDown(Minus)); };
	auto Stick = [&](const FKey& Axis) { const double V = PC->GetInputAnalogKeyState(Axis); return FMath::Abs(V) > 0.15 ? V : 0.0; };
	const double Forward = Key(EKeys::W, EKeys::S) + Stick(EKeys::Gamepad_LeftY);
	const double Right = Key(EKeys::D, EKeys::A) + Stick(EKeys::Gamepad_LeftX);
	const double Rise = Key(EKeys::E, EKeys::Q) + Stick(EKeys::Gamepad_RightTriggerAxis) - Stick(EKeys::Gamepad_LeftTriggerAxis);
	const double Turn = Key(EKeys::Right, EKeys::Left) + Stick(EKeys::Gamepad_RightX);
	const double Tilt = Key(EKeys::Up, EKeys::Down) + Stick(EKeys::Gamepad_RightY);
	if (Forward == 0 && Right == 0 && Rise == 0 && Turn == 0 && Tilt == 0) return;
	const double Speed = FSimConfig::Get().Speed * Dt, H = FMath::DegreesToRadians(Pose.Heading);
	FSimPose P = Pose;
	P.East += (Forward * FMath::Sin(H) + Right * FMath::Cos(H)) * Speed;
	P.North += (Forward * FMath::Cos(H) - Right * FMath::Sin(H)) * Speed;
	P.Up += Rise * Speed;
	P.Heading += Turn * 60.0 * Dt;
	P.Pitch = FMath::Clamp(P.Pitch + Tilt * 60.0 * Dt, -90.0, 30.0);
	const int32 Was = Settled;
	Place(P);
	Settled = Was; // by hand, frames are handed over while moving
}

bool ARouteCamera::TilesLoaded() const
{
	for (TActorIterator<ACesium3DTileset> It(GetWorld()); It; ++It)
	{
		if (It->GetLoadProgress() < 100.0f) return false;
	}
	return true;
}

bool ARouteCamera::Capture()
{
	const FSimConfig& C = FSimConfig::Get();
	// The camera jumps between stops, so render a few times to let the image settle.
	for (int32 I = 0; I < 4; ++I) Color->CaptureScene();
	Depth->CaptureScene();
	TArray<FColor> Pixels;
	TArray<FLinearColor> Centimeters;
	if (!ColorTarget->GameThread_GetRenderTargetResource()->ReadPixels(Pixels) ||
		!DepthTarget->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(Centimeters))
	{
		return false;
	}
	TArray<uint8> Rgb;
	Rgb.SetNumUninitialized(Pixels.Num() * 3);
	TArray<float> Meters;
	Meters.SetNumUninitialized(Centimeters.Num());
	for (int32 I = 0; I < Pixels.Num(); ++I)
	{
		Rgb[3 * I] = Pixels[I].R;
		Rgb[3 * I + 1] = Pixels[I].G;
		Rgb[3 * I + 2] = Pixels[I].B;
		Meters[I] = Centimeters[I].R / 100.0f;
	}
	const FString Header = FString::Printf(
		TEXT("{\"step\":%d,\"width\":%d,\"height\":%d,\"fov\":%.4f,\"east\":%.3f,\"north\":%.3f,\"up\":%.3f,\"heading\":%.3f,\"pitch\":%.3f}"),
		Step, C.Width, C.Height, C.Fov, Pose.East, Pose.North, Pose.Up, Pose.Heading, Pose.Pitch);
	FString Answer;
	if (!Bridge.Exchange(Header, Rgb, Meters, Answer)) return false;
	++Step;
	return !Answer.Contains(TEXT("\"stop\""));
}

void ARouteCamera::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const FSimConfig& C = FSimConfig::Get();
	++Settled;
	Waited += DeltaSeconds;

	if (C.bManual)
	{
		Fly(DeltaSeconds);
		SinceFrame += DeltaSeconds;
		if (bBridge && SinceFrame >= 1.0 / C.Rate)
		{
			SinceFrame = 0;
			if (!Capture()) FPlatformMisc::RequestExit(false);
		}
		return;
	}
	if (!bBridge)
	{
		// Nothing is listening, so just fly the route over and over to look at it.
		SinceFrame += DeltaSeconds * C.Speed;
		Place(Along(Length > 0 ? FMath::Fmod(SinceFrame, Length) : 0));
		return;
	}
	// Wait at each stop until the tiles for this view are in, but never more than a minute.
	// The first stop waits longer, for textures to reach the graphics card.
	if (Settled < (Step == 0 ? 60 : 3) || (!TilesLoaded() && Waited < 60.0)) return;
	const bool bGoOn = Capture();
	const double Next = Step * C.Speed / C.Rate;
	if (!bGoOn || (C.bStops ? Step >= C.Route.Num() : Next > Length + 1e-6))
	{
		FPlatformMisc::RequestExit(false);
		return;
	}
	Place(C.bStops ? C.Route[Step] : Along(Next));
}

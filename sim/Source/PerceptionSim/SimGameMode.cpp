#include "SimGameMode.h"

#include "Cesium3DTileset.h"
#include "CesiumGeoreference.h"
#include "CesiumSunSky.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "RouteCamera.h"
#include "SimConfig.h"

ASimGameMode::ASimGameMode()
{
	DefaultPawnClass = ARouteCamera::StaticClass();
}

void ASimGameMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);
	const FSimConfig& C = FSimConfig::Get();
	UWorld* World = GetWorld();

	// Put the chosen place on the globe at the Unreal origin: x is east, y is south, z is up.
	ACesiumGeoreference::GetDefaultGeoreference(World)->SetOriginLongitudeLatitudeHeight(C.Origin);

	ACesiumSunSky* Sky = World->SpawnActor<ACesiumSunSky>();
	Sky->SolarTime = C.SolarTime;
	Sky->Month = C.Month;
	Sky->Day = C.Day;
	Sky->TimeZone = FMath::RoundToDouble(C.Origin.X / 15.0);
	Sky->UpdateSun();

	for (const FSimTileset& T : C.Tilesets)
	{
		ACesium3DTileset* Tiles = World->SpawnActor<ACesium3DTileset>();
		Tiles->SetCreatePhysicsMeshes(false);
		Tiles->SetMaximumScreenSpaceError(C.ScreenSpaceError);
		Tiles->SetActorLocationAndRotation(FVector(T.Shift.X, -T.Shift.Y, T.Shift.Z) * 100.0, FRotator(0.0, T.Turn, 0.0));
		if (T.IonAsset)
		{
			Tiles->SetTilesetSource(ETilesetSource::FromCesiumIon);
			Tiles->SetIonAssetID(T.IonAsset);
			Tiles->SetIonAccessToken(FPlatformMisc::GetEnvironmentVariable(TEXT("CESIUM_ION_TOKEN")));
		}
		else
		{
			Tiles->SetTilesetSource(ETilesetSource::FromUrl);
			Tiles->SetUrl(T.Url);
		}
	}
	if (C.bTestScene) BuildTestScene();
}

// A lawn, a drive, a house, a shed, a pool and two trees, so that the camera, the depth
// and the bridge can be checked on any computer with no tiles and no account.
void ASimGameMode::BuildTestScene()
{
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	// Center east, north, up and size east, north, up, in meters.
	auto Add = [&](UStaticMesh* Mesh, FVector At, FVector Size, FLinearColor Color)
	{
		AStaticMeshActor* A = GetWorld()->SpawnActor<AStaticMeshActor>(FVector(At.X, -At.Y, At.Z) * 100.0, FRotator::ZeroRotator);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(Mesh);
		A->SetActorScale3D(Size);
		UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Base, A);
		M->SetVectorParameterValue(TEXT("Color"), Color);
		A->GetStaticMeshComponent()->SetMaterial(0, M);
	};
	Add(Cube, FVector(0, 0, -0.5), FVector(80, 80, 1), FLinearColor(0.13, 0.30, 0.08));   // lawn
	Add(Cube, FVector(-14, 0, -0.45), FVector(6, 80, 1), FLinearColor(0.25, 0.25, 0.25)); // drive
	Add(Cube, FVector(4, 6, 3), FVector(12, 9, 6), FLinearColor(0.55, 0.20, 0.12));       // house
	Add(Cube, FVector(14, -10, 1.25), FVector(3, 3, 2.5), FLinearColor(0.35, 0.25, 0.15)); // shed
	Add(Cube, FVector(0, -12, -0.4), FVector(8, 4, 1), FLinearColor(0.05, 0.35, 0.60));   // pool
	Add(Ball, FVector(-6, -4, 3), FVector(5, 5, 6), FLinearColor(0.05, 0.20, 0.04));      // tree
	Add(Ball, FVector(16, 8, 2.5), FVector(4, 4, 5), FLinearColor(0.07, 0.24, 0.05));     // tree
}

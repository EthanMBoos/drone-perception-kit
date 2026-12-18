#pragma once

#include "CoreMinimal.h"

// One stop on a route, in meters east, north and up of the origin, with where the camera
// points: heading in degrees clockwise from north, pitch in degrees (-90 is straight down).
struct FSimPose
{
	double East = 0, North = 0, Up = 30, Heading = 0, Pitch = -90;
};

struct FSimTileset
{
	FString Url;        // file:///... or https://...
	int64 IonAsset = 0; // or an asset on Cesium ion, with the token in CESIUM_ION_TOKEN
	// For a mesh whose place on the map is only roughly known: meters east, north and up
	// to move it, and degrees to turn it clockwise about the origin.
	FVector Shift = FVector::ZeroVector;
	double Turn = 0;
};

// Everything a run can change. It is read once from the JSON file named by -SimRun=FILE.
// runs/example.json shows every field.
struct FSimConfig
{
	FVector Origin = FVector(15.4395, 47.0707, 400.0); // longitude, latitude, height in meters
	TArray<FSimTileset> Tilesets;
	bool bTestScene = true; // a flat yard of colored boxes, for runs with no tiles
	double SolarTime = 13.0;
	int32 Month = 6, Day = 21;
	double ScreenSpaceError = 8.0;

	int32 Width = 1008, Height = 672;
	double Fov = 73.7; // horizontal, in degrees
	bool bLit = true;  // false shows surface color alone, for meshes made from photos
	double Exposure = 14.5; // higher is darker; 13 to 15 suits full sun

	bool bStops = false;     // take one frame at each pose, with no travel between them
	bool bManual = false;    // fly with the keyboard or a gamepad instead of the route
	double Speed = 5.0;      // meters per second along the route
	double Rate = 2.0;       // frames per second of route time
	TArray<FSimPose> Route;

	FString BridgeHost = TEXT("127.0.0.1");
	int32 BridgePort = 0; // 0: no bridge, so nothing is captured

	static const FSimConfig& Get();
};

#include "SimConfig.h"

#include "Dom/JsonObject.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

static FSimPose ReadPose(const TArray<TSharedPtr<FJsonValue>>& A)
{
	FSimPose P;
	if (A.Num() > 0) P.East = A[0]->AsNumber();
	if (A.Num() > 1) P.North = A[1]->AsNumber();
	if (A.Num() > 2) P.Up = A[2]->AsNumber();
	if (A.Num() > 3) P.Heading = A[3]->AsNumber();
	if (A.Num() > 4) P.Pitch = A[4]->AsNumber();
	return P;
}

static FSimConfig Load()
{
	FSimConfig C;
	FString File, Text;
	if (!FParse::Value(FCommandLine::Get(), TEXT("SimRun="), File) || !FFileHelper::LoadFileToString(Text, *File))
	{
		UE_LOG(LogTemp, Warning, TEXT("PerceptionSim: no run file (-SimRun=FILE). Flying the test scene by hand."));
		C.bManual = true;
		return C;
	}
	TSharedPtr<FJsonObject> J;
	if (!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), J) || !J)
	{
		UE_LOG(LogTemp, Fatal, TEXT("PerceptionSim: %s is not valid JSON"), *File);
	}
	const TSharedPtr<FJsonObject>* O;
	const TArray<TSharedPtr<FJsonValue>>* A;
	if (J->TryGetObjectField(TEXT("world"), O))
	{
		if ((*O)->TryGetArrayField(TEXT("origin"), A) && A->Num() == 3)
		{
			C.Origin = FVector((*A)[0]->AsNumber(), (*A)[1]->AsNumber(), (*A)[2]->AsNumber());
		}
		if ((*O)->TryGetArrayField(TEXT("tilesets"), A))
		{
			for (const TSharedPtr<FJsonValue>& V : *A)
			{
				FSimTileset T;
				V->AsObject()->TryGetStringField(TEXT("url"), T.Url);
				// A plain path is a file, looked for beside the run file.
				if (!T.Url.IsEmpty() && !T.Url.Contains(TEXT("://")))
				{
					T.Url = TEXT("file://") + FPaths::ConvertRelativePathToFull(FPaths::GetPath(File), T.Url);
				}
				V->AsObject()->TryGetNumberField(TEXT("ion_asset"), T.IonAsset);
				V->AsObject()->TryGetNumberField(TEXT("turn"), T.Turn);
				const TArray<TSharedPtr<FJsonValue>>* S;
				if (V->AsObject()->TryGetArrayField(TEXT("shift"), S) && S->Num() == 3)
				{
					T.Shift = FVector((*S)[0]->AsNumber(), (*S)[1]->AsNumber(), (*S)[2]->AsNumber());
				}
				C.Tilesets.Add(T);
			}
		}
		C.bTestScene = C.Tilesets.IsEmpty();
		(*O)->TryGetBoolField(TEXT("test_scene"), C.bTestScene);
		(*O)->TryGetNumberField(TEXT("solar_time"), C.SolarTime);
		(*O)->TryGetNumberField(TEXT("month"), C.Month);
		(*O)->TryGetNumberField(TEXT("day"), C.Day);
		(*O)->TryGetNumberField(TEXT("screen_space_error"), C.ScreenSpaceError);
	}
	if (J->TryGetObjectField(TEXT("camera"), O))
	{
		(*O)->TryGetNumberField(TEXT("width"), C.Width);
		(*O)->TryGetNumberField(TEXT("height"), C.Height);
		(*O)->TryGetNumberField(TEXT("fov"), C.Fov);
		(*O)->TryGetBoolField(TEXT("lit"), C.bLit);
		(*O)->TryGetNumberField(TEXT("exposure"), C.Exposure);
	}
	if (J->TryGetObjectField(TEXT("route"), O))
	{
		(*O)->TryGetBoolField(TEXT("manual"), C.bManual);
		(*O)->TryGetBoolField(TEXT("stops"), C.bStops);
		(*O)->TryGetNumberField(TEXT("speed"), C.Speed);
		(*O)->TryGetNumberField(TEXT("rate"), C.Rate);
		if ((*O)->TryGetArrayField(TEXT("poses"), A))
		{
			for (const TSharedPtr<FJsonValue>& V : *A) C.Route.Add(ReadPose(V->AsArray()));
		}
	}
	if (J->TryGetObjectField(TEXT("bridge"), O))
	{
		(*O)->TryGetStringField(TEXT("host"), C.BridgeHost);
		(*O)->TryGetNumberField(TEXT("port"), C.BridgePort);
	}
	if (C.Route.IsEmpty()) C.Route.Add(FSimPose());
	UE_LOG(LogTemp, Display, TEXT("PerceptionSim: %s, %d poses, %d tilesets"), *File, C.Route.Num(), C.Tilesets.Num());
	return C;
}

const FSimConfig& FSimConfig::Get()
{
	static const FSimConfig Config = Load();
	return Config;
}

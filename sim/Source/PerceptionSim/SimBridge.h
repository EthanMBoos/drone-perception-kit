#pragma once

#include "CoreMinimal.h"

class FSocket;

// Hands each frame to a Python process and waits for its answer, so the two stay in
// step. A message is four bytes "PKF1", a four-byte length, that much JSON, then the
// color image (RGB, one byte each) and the depth image (float32 meters), row by row.
// The answer is a four-byte length and that much JSON. perception_kit.sim is the other end.
class FSimBridge
{
public:
	~FSimBridge();
	bool Connect(const FString& Host, int32 Port);
	bool Exchange(const FString& Header, const TArray<uint8>& Rgb, const TArray<float>& Depth, FString& Answer);

private:
	bool SendAll(const uint8* Data, int32 Count);
	bool ReceiveAll(uint8* Data, int32 Count);
	FSocket* Socket = nullptr;
};

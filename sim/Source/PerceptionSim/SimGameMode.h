#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "SimGameMode.generated.h"

// Builds the world the run file asks for: where on the globe, which tiles, the sun,
// and the camera.
UCLASS()
class ASimGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	ASimGameMode();
	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;

private:
	void BuildTestScene();
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "SimCamera.h"
#include "SimGameMode.generated.h"

// Makes the camera the thing that is spawned when the simulator starts.
UCLASS()
class ASimGameMode : public AGameModeBase {
  GENERATED_BODY()

 public:
  ASimGameMode() { DefaultPawnClass = ASimCamera::StaticClass(); }
};

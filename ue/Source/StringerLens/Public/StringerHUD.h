#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "StringerHUD.generated.h"

class AStringerPlayRunner;

// Play HUD, deliberately minimal: frames left, then shutter / aperture / ISO / focus / focal. No preview of taken
// frames (no chimping) and no film look: the viewfinder is the plain render.
UCLASS()
class STRINGERLENS_API AStringerHUD : public AHUD
{
	GENERATED_BODY()

public:
	virtual void DrawHUD() override;

private:
	TWeakObjectPtr<AStringerPlayRunner> Runner;
};

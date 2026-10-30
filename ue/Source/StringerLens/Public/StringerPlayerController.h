#pragma once
#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "StringerViewfinder.h"
#include "StringerPlayerController.generated.h"

// The one door KBM comes through in -StringerPlay. The viewport routes every key and mouse axis event here
// (UGameViewportClient -> InputKey); the playbot calls Inject(), which builds the same event and enters through the
// same InputKey. With bSyntheticOnly (playbot) real hardware events are ignored so a stray mouse can't steer the run.
UCLASS()
class STRINGERLENS_API AStringerPlayerController : public APlayerController
{
	GENERATED_BODY()

public:
	virtual void BeginPlay() override;
	virtual bool InputKey(const FInputKeyEventArgs& Params) override;
	virtual void FlushPressedKeys() override;

	void Inject(const FKey& Key, EInputEvent Event, float Amount = 1.f);
	// Hands over this tick's events and clears the per-tick parts (presses, mouse delta); held keys stay.
	FStringerKbm TakeTick();

	bool bSyntheticOnly = false;

private:
	FStringerKbm Kbm;
};

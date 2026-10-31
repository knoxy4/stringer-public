#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "StringerGameMode.generated.h"

// Dispatches the command-line modes (-StringerSelfTest, -StringerLookShots, -StringerLookClip, -StringerSimView,
// -StringerPerfAudit, -StringerPlay [-StringerPlayBot]). Play swaps in the Lens controller/HUD and the World photographer pawn.
UCLASS()
class STRINGERCORE_API AStringerGameMode : public AGameModeBase
{
	GENERATED_BODY()

public:
	AStringerGameMode();
	virtual void InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	bool bSelfTest = false;
	int32 SelfTestFrames = 0;
	void SpawnLensRunner(const TCHAR* Mode, const TCHAR* ClassPath = TEXT("/Script/StringerLens.StringerLookRunner"));
};

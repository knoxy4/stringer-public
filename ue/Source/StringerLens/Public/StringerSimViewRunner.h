#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "stringer_abi.h"
#include "StringerSimViewRunner.generated.h"

class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
class UStringerPuppetSync;

// -StringerSimView: the sim DLL drives the day inside UE. One sim tick per engine frame (fixed 1/30 s), idle player
// inputs, a mannequin puppet per AgentPose, raw frames captured from fixed vantage points whenever a stage starts and
// every -StringerSimViewEvery seconds. Proves the boundary end to end: sim truth in, picture out. Spawned by the game mode.
UCLASS()
class STRINGERLENS_API AStringerSimViewRunner : public AActor
{
	GENERATED_BODY()

public:
	AStringerSimViewRunner();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

private:
	struct FVantage
	{
		FString Name;
		FVector Pos;
		FVector Look;
		float FocalMm;
	};

	UPROPERTY()
	TObjectPtr<USceneCaptureComponent2D> Capture;

	UPROPERTY()
	TObjectPtr<UTextureRenderTarget2D> Target;

	UPROPERTY()
	TObjectPtr<UStringerPuppetSync> Puppets;

	TArray<FVantage> Vantages;
	void* Sim = nullptr;
	FString OutDir;
	uint64 Seed = 1;
	uint32 MaxTicks = 0;
	uint32 Tick30 = 0;
	uint8 LastStage = 0;
	uint32 EveryTicks = 0;
	int32 Captures = 0;
	TArray<FString> MetaRows;
	const int32 Width = 1800;
	const int32 Height = 1200;

	void CaptureAll(const TCHAR* Why, uint8 Stage);
	void Finish(bool bOk, const FString& Detail);
};

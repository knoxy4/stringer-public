#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "StringerLookRunner.generated.h"

class UStringerLensCapture;
class AStringerLookWalker;

// G0 look test. Shoots 12 stills (or a 10 s clip) of the "LookSubject" walker through the shipping capture path
// (UStringerLensCapture): linear HDR, shutter blur and handheld shake by sub-frame accumulation at a fixed timestep,
// raw float frames (.pfm) + meta.json to disk. tools/develop.py turns them into prints. Spawned by AStringerGameMode.
UCLASS()
class STRINGERLENS_API AStringerLookRunner : public AActor
{
	GENERATED_BODY()

public:
	AStringerLookRunner();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	struct FShot
	{
		FString Name;
		FVector Offset;     // camera position relative to the subject at trigger time (cm, world axes)
		float FocalMm;
		float FStop;
		int32 ShutterDen;   // 1/ShutterDen s
		int32 Iso;
		bool bPan;          // track the subject during the exposure (background streaks)
		float AimSide;      // lateral aim offset (cm): puts the subject off-centre
		float TriggerSec;
	};

	UPROPERTY()
	TObjectPtr<UStringerLensCapture> Capture;

	UPROPERTY()
	TObjectPtr<AStringerLookWalker> Subject;

	FString Mode;
	FString OutDir;
	int32 Fps = 240;
	int32 Width = 1800;
	int32 Height = 1200;
	int64 TickIndex = 0;
	bool bCheckedDt = false;

	TArray<FShot> Shots;
	int32 NextShot = 0;
	bool bExposing = false;
	int32 SubIndex = 0;
	int32 SubCount = 1;
	FVector CamPos = FVector::ZeroVector;
	FVector LockedAim = FVector::ZeroVector;
	TArray<FLinearColor> Accum;
	TArray<FString> MetaRows;

	int32 ClipFrame = 0;

	void BuildShots();
	void TickShots(double T);
	void TickClip(double T);
	void Done(bool bOk, const FString& Detail);
};

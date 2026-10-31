#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "StringerPerfRunner.generated.h"

class AStringerLookWalker;
class AStringerPlayerPawn;
class ULODSyncComponent;
class UMeshComponent;
class USkeletalMeshComponent;
class UStringerLensCapture;

// perfaudit (tools/perf_sweep.ps1): sets the crowd to one detail setting, stands the player's own camera at fixed vantages and
// writes frame, thread, GPU and video memory numbers to <StringerOut>/<StringerPerfName>.json, then fires the shutter's
// capture path a few times. One setting per process, because the render target pools never shrink. Spawned by AStringerGameMode.
UCLASS()
class STRINGERLENS_API AStringerPerfRunner : public AActor
{
	GENERATED_BODY()

public:
	AStringerPerfRunner();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

private:
	enum class EPhase : uint8 { Warm, Settle, Sample, Capture, FullShot, Tail };

	struct FVantage
	{
		FString Name;
		FVector Pos;
		FVector Aim;
	};

	struct FMover
	{
		AStringerLookWalker* Walker;
		FVector Home;
		FVector Dir;
	};

	struct FGroom
	{
		UMeshComponent* Mesh;
		AActor* Owner;
	};

	UPROPERTY()
	TObjectPtr<UStringerLensCapture> Capture;

	UPROPERTY()
	TObjectPtr<AStringerPlayerPawn> Pawn;

	UPROPERTY()
	TArray<TObjectPtr<USkeletalMeshComponent>> Bodies;

	EPhase Phase = EPhase::Warm;
	FString Name;
	FString OutDir;
	FString LodMode;
	float GroomCullCm = 0.f;
	int32 Figures = 32;
	int32 CaptureWidth = 1800;
	float SettleSec = 8.f;
	float SampleSec = 12.f;

	TArray<FVantage> Vantages;
	TArray<FMover> Movers;
	TArray<FGroom> Grooms;
	TArray<USkeletalMeshComponent*> Skins;
	TArray<ULODSyncComponent*> Syncs;
	int32 VantageIndex = 0;
	int64 TickCount = 0;
	double StartSec = 0.0;
	double PhaseStartSec = 0.0;
	double LastTickSec = 0.0;
	int64 TailStartTick = 0;
	bool bDressed = false;
	bool bCaptureNext = false;
	bool bFullNext = false;
	int32 FullTicks = 0;
	int32 FullLandedTick = 0;
	double FullStartSec = 0.0;
	bool bCsv = false;

	TArray<float> FrameMs, GameMs, RenderMs, RhiMs, GpuMs;
	TArray<float> CaptureMs;
	TArray<FString> VantageRows;
	TArray<FString> CaptureRows;
	TArray<FString> FullShotRows;
	TArray<int32> CaptureVantages;
	TArray<int32> FullVantages;
	TArray<FLinearColor> Accum;
	double VramPeakMb = 0.0;
	double VramBeforeCaptureMb = 0.0;
	double VramBudgetMb = 0.0;

	void ThinCrowd();
	void Dress();
	void Move(double Now);
	void CullGrooms();
	void GoToVantage(int32 Index);
	void SampleVram();
	void CloseVantage();
	void CloseCapture();
	void ForceDetail(bool bFull);
	void TickFullShot(double Now);
	void Write(bool bOk, const FString& Detail);
};

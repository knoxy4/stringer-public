#include "StringerPerfRunner.h"
#include "StringerCore.h"
#include "StringerLensCapture.h"
#include "StringerLookWalker.h"
#include "StringerPlayerPawn.h"
#include "AssetCompilingManager.h"
#include "Components/LODSyncComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "DynamicRHI.h"
#include "Engine/Engine.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "RenderTimer.h"
#include "RHIStats.h"
#include "ShaderCompiler.h"
#include "UnrealClient.h"

namespace
{
	const float WarmTimeoutSec = 900.f;
	const int32 CaptureCount = 12;
	const int32 CaptureSkip = 2;    // the first ones build the capture's pipeline state and targets
	const int32 TailTicks = 30;
	const int32 FullMaxTicks = 60;      // gives up waiting for LOD 0 after this and shoots anyway; the row says so

	double Mb(uint64 Bytes)
	{
		return Bytes / (1024.0 * 1024.0);
	}

	// avg, p50, p95, p99 and max of one series as a JSON object.
	FString Stats(TArray<float> V)
	{
		if (V.IsEmpty())
		{
			return TEXT("null");
		}
		V.Sort();
		double Sum = 0.0;
		for (const float X : V)
		{
			Sum += X;
		}
		const auto At = [&V](int32 Pct) { return V[FMath::Min(V.Num() - 1, V.Num() * Pct / 100)]; };
		return FString::Printf(TEXT("{\"avg\":%.2f,\"p50\":%.2f,\"p95\":%.2f,\"p99\":%.2f,\"max\":%.2f}"), Sum / V.Num(), At(50), At(95), At(99), V.Last());
	}

	FString CVar(const TCHAR* Name)
	{
		const IConsoleVariable* V = IConsoleManager::Get().FindConsoleVariable(Name);
		return FString::Printf(TEXT("\"%s\":\"%s\""), Name, V ? *V->GetString() : TEXT("?"));
	}
}

AStringerPerfRunner::AStringerPerfRunner()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	Capture = CreateDefaultSubobject<UStringerLensCapture>(TEXT("Capture"));
	RootComponent = Capture;
}

void AStringerPerfRunner::BeginPlay()
{
	Super::BeginPlay();
	Name = Stringer::Arg(TEXT("StringerPerfName"), TEXT("perf"));
	LodMode = Stringer::Arg(TEXT("StringerPerfLod"), TEXT("auto"));
	GroomCullCm = FCString::Atof(*Stringer::Arg(TEXT("StringerPerfGroomCullCm"), TEXT("0")));
	Figures = FCString::Atoi(*Stringer::Arg(TEXT("StringerPerfFigures"), TEXT("32")));
	CaptureWidth = FCString::Atoi(*Stringer::Arg(TEXT("StringerPerfCaptureWidth"), TEXT("1800")));
	bCsv = Stringer::Flag(TEXT("StringerPerfCsv"));
	OutDir = FPaths::ConvertRelativePathToFull(Stringer::Arg(TEXT("StringerOut"), FPaths::ProjectSavedDir() / TEXT("Perf")));
	IFileManager::Get().MakeDirectory(*OutDir, true);

	GEngine->bSmoothFrameRate = false;    // it caps the run at the top of its range, and the numbers should show the margin
	StartSec = PhaseStartSec = LastTickSec = FPlatformTime::Seconds();
	Capture->InitTarget(CaptureWidth, CaptureWidth * 2 / 3);    // as play does: the target is there all day

	const FVector Crowd(300, 0, 110);
	Vantages.Add({ TEXT("along_street"), FVector(-2300, -60, 165), Crowd });        // all of them in frame, most in the middle distance
	Vantages.Add({ TEXT("in_crowd"), FVector(-60, 30, 165), FVector(900, 0, 130) });    // faces at a few metres: the worst for pixels
	Vantages.Add({ TEXT("roof_high"), FVector(900, 880, 1560), Crowd });            // the street's whole depth, the figures small

	ThinCrowd();
	CaptureVantages.Add(1);
	for (TActorIterator<AStringerLookWalker> It(GetWorld()); It; ++It)
	{
		if (It->ActorHasTag(TEXT("PerfHero")))
		{
			const FVector Home = It->GetActorLocation();
			Vantages.Add({ TEXT("close_face"), Home + It->GetActorForwardVector() * 130.0 + FVector(0, 0, 160), Home + FVector(0, 0, 155) });
			CaptureVantages.Add(Vantages.Num() - 1);
		}
	}
	if (LodMode == TEXT("auto"))
	{
		FullVantages = CaptureVantages;
	}
	UE_LOG(LogStringer, Display, TEXT("STRINGER perf: %s lod=%s groom_cull=%.0f figures=%d capture=%d out=%s"), *Name, *LodMode, GroomCullCm, Figures, CaptureWidth, *OutDir);
}

void AStringerPerfRunner::ThinCrowd()
{
	for (TActorIterator<AStringerLookWalker> It(GetWorld()); It; ++It)
	{
		AStringerLookWalker* W = *It;
		if (Figures == 0 || (Figures < 32 && W->ActorHasTag(TEXT("PerfExtra"))))
		{
			TArray<AActor*> Kids;
			W->GetAttachedActors(Kids);
			for (AActor* Kid : Kids)
			{
				Kid->Destroy();
			}
			W->Destroy();
		}
	}
}

void AStringerPerfRunner::Dress()
{
	for (TActorIterator<AStringerLookWalker> It(GetWorld()); It; ++It)
	{
		AStringerLookWalker* W = *It;
		if (W->Speed != 0.f || W->ActorHasTag(TEXT("PerfWalk")))
		{
			// Back and forth on the spot, so the walkers stay in frame and still pay the transform update play will pay.
			W->Speed = 0.f;
			Movers.Add({ W, W->GetActorLocation(), W->GetActorForwardVector() });
		}
		TArray<AActor*> Kids;
		W->GetAttachedActors(Kids);
		for (AActor* Kid : Kids)
		{
			TArray<UMeshComponent*> Meshes;
			Kid->GetComponents<UMeshComponent>(Meshes);
			for (UMeshComponent* M : Meshes)
			{
				USkeletalMeshComponent* S = Cast<USkeletalMeshComponent>(M);
				if (S && S->GetFName() == TEXT("Body"))
				{
					Bodies.Add(S);
				}
				if (S)
				{
					Skins.Add(S);
				}
				if (S && LodMode == TEXT("auto"))
				{
					// What the walker forced for the look runs (S12); in play the main view drives this. The anim tick stays
					// on AlwaysTickPoseAndRefreshBones: any other option stops animating hidden bones and what hangs off them.
					S->SetForcedLOD(0);
				}
				if (!S && GroomCullCm > 0.f && M->GetVisibleFlag() && Cast<UStaticMeshComponent>(M) == nullptr)
				{
					Grooms.Add({ M, Kid });
				}
			}
			ULODSyncComponent* Sync = Kid->FindComponentByClass<ULODSyncComponent>();
			if (Sync)
			{
				Syncs.Add(Sync);
			}
			if (Sync && LodMode == TEXT("auto"))
			{
				Sync->ForcedLOD = -1;
			}
		}
	}
	UE_LOG(LogStringer, Display, TEXT("STRINGER perf: dressed %d bodies, %d walkers moving, %d grooms under the cull"), Bodies.Num(), Movers.Num(), Grooms.Num());
}

void AStringerPerfRunner::Move(double Now)
{
	const double Metres = 6.0 * FMath::Abs(FMath::Fmod((Now - StartSec) / 8.0, 2.0) - 1.0);
	for (const FMover& M : Movers)
	{
		M.Walker->SetActorLocation(M.Home + M.Dir * 100.0 * Metres);
	}
}

void AStringerPerfRunner::CullGrooms()
{
	const FVector Eye = Pawn->GetActorLocation();
	for (const FGroom& G : Grooms)
	{
		const bool bNear = FVector::DistSquared(Eye, G.Owner->GetActorLocation()) < GroomCullCm * GroomCullCm;
		if (G.Mesh->GetVisibleFlag() != bNear)
		{
			G.Mesh->SetVisibility(bNear);
		}
	}
}

void AStringerPerfRunner::GoToVantage(int32 Index)
{
	VantageIndex = Index;
	const FVantage& V = Vantages[Index];
	const int32 FocusCm = FMath::RoundToInt32(FVector::Dist(V.Pos, V.Aim));
	Pawn->SetActorLocationAndRotation(V.Pos, FRotationMatrix::MakeFromX(V.Aim - V.Pos).Rotator());
	Pawn->SetLens(35, 56, FocusCm);
	Capture->ConfigureLens(35.f, 5.6f, FocusCm);
	Capture->SetWorldLocationAndRotation(V.Pos, Pawn->GetActorRotation());
	Phase = EPhase::Settle;
	PhaseStartSec = FPlatformTime::Seconds();
}

void AStringerPerfRunner::SampleVram()
{
	FRHIMemoryStats M;
	RHIGetMemoryStats(M);
	VramPeakMb = FMath::Max(VramPeakMb, Mb(M.UsedLocal));
	VramBudgetMb = Mb(M.BudgetLocal);
}

void AStringerPerfRunner::CloseVantage()
{
	int32 OnScreen = 0;
	int32 Lods[8] = {};
	const float Now = GetWorld()->GetTimeSeconds();
	for (const USkeletalMeshComponent* B : Bodies)
	{
		OnScreen += Now - B->GetLastRenderTimeOnScreen() < 0.5f ? 1 : 0;
		++Lods[FMath::Clamp(B->GetPredictedLODLevel(), 0, 7)];
	}
	FString Hist;
	for (int32 i = 0; i < 8; ++i)
	{
		Hist += FString::Printf(TEXT("%s%d"), i ? TEXT(",") : TEXT(""), Lods[i]);
	}
	VantageRows.Add(FString::Printf(TEXT("{\"name\":\"%s\",\"frames\":%d,\"frame_ms\":%s,\"game_ms\":%s,\"render_ms\":%s,\"rhi_ms\":%s,\"gpu_ms\":%s,\"on_screen\":%d,\"body_lods\":[%s]}"),
		*Vantages[VantageIndex].Name, FrameMs.Num(), *Stats(FrameMs), *Stats(GameMs), *Stats(RenderMs), *Stats(RhiMs), *Stats(GpuMs), OnScreen, *Hist));
	FrameMs.Reset();
	GameMs.Reset();
	RenderMs.Reset();
	RhiMs.Reset();
	GpuMs.Reset();
}

void AStringerPerfRunner::CloseCapture()
{
	TArray<float> Steady = CaptureMs;
	const float First = Steady[0];
	Steady.RemoveAt(0, FMath::Min(CaptureSkip, Steady.Num()));
	CaptureRows.Add(FString::Printf(TEXT("{\"vantage\":\"%s\",\"first_ms\":%.1f,\"ms\":%s}"), *Vantages[VantageIndex].Name, First, *Stats(Steady)));
	CaptureMs.Reset();
}

void AStringerPerfRunner::ForceDetail(bool bFull)
{
	for (USkeletalMeshComponent* S : Skins)
	{
		S->SetForcedLOD(bFull ? 1 : 0);
	}
	for (ULODSyncComponent* Sync : Syncs)
	{
		Sync->ForcedLOD = bFull ? 0 : -1;
	}
}

void AStringerPerfRunner::TickFullShot(double Now)
{
	// One picture with everyone at full detail, from a crowd on engine LOD: what the shutter would do in play. The switch takes
	// a tick or two to land, then the capture needs another so the bones have evaluated at LOD 0.
	if (FullTicks == 0)
	{
		FullStartSec = Now;
		ForceDetail(true);
	}
	++FullTicks;
	const bool bAtFull = !Bodies.ContainsByPredicate([](const USkeletalMeshComponent* B) { return B->GetPredictedLODLevel() != 0; });
	if (bAtFull && FullLandedTick == 0)
	{
		FullLandedTick = FullTicks;
		return;
	}
	if (FullLandedTick == 0 && FullTicks < FullMaxTicks)
	{
		return;
	}
	const double T0 = FPlatformTime::Seconds();
	Capture->CaptureInto(Accum, false);
	const double T1 = FPlatformTime::Seconds();
	ForceDetail(false);
	SampleVram();
	FullShotRows.Add(FString::Printf(TEXT("{\"vantage\":\"%s\",\"landed_tick\":%d,\"switch_ms\":%.1f,\"capture_ms\":%.1f,\"total_ms\":%.1f}"),
		*Vantages[VantageIndex].Name, FullLandedTick, (T0 - FullStartSec) * 1000.0, (T1 - T0) * 1000.0, (T1 - FullStartSec) * 1000.0));
	FullTicks = FullLandedTick = 0;
	FullVantages.RemoveAt(0);
	if (FullVantages.IsEmpty())
	{
		Phase = EPhase::Tail;
		TailStartTick = TickCount;
	}
	else
	{
		GoToVantage(FullVantages[0]);
	}
}

void AStringerPerfRunner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = FPlatformTime::Seconds();
	const float DtMs = float((Now - LastTickSec) * 1000.0);
	LastTickSec = Now;
	++TickCount;
	if (Pawn)
	{
		Move(Now);
		if (GroomCullCm > 0.f && TickCount % 15 == 0)
		{
			CullGrooms();
		}
	}
	if (TickCount % 15 == 0)
	{
		SampleVram();
	}

	switch (Phase)
	{
	case EPhase::Warm:
	{
		if (!Pawn)
		{
			APlayerController* Pc = GetWorld()->GetFirstPlayerController();
			if (!Pc)
			{
				return;
			}
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			Pawn = GetWorld()->SpawnActor<AStringerPlayerPawn>(AStringerPlayerPawn::StaticClass(), FTransform::Identity, Params);
			Pc->Possess(Pawn);
			const FVantage& V = Vantages[0];
			Pawn->SetActorLocationAndRotation(V.Pos, FRotationMatrix::MakeFromX(V.Aim - V.Pos).Rotator());
			Pawn->SetLens(35, 56, 800);
		}
		if (!bDressed && TickCount > 5)    // the walkers dress their bodies on their first tick
		{
			bDressed = true;
			Dress();
		}
		// The editor binary compiles what it finds missing, and a compiling frame is not a timing.
		int32 Pending = FAssetCompilingManager::Get().GetNumRemainingAssets();
#if WITH_EDITOR
		Pending += GShaderCompilingManager ? GShaderCompilingManager->GetNumRemainingJobs() : 0;
#endif
		if (TickCount % 300 == 0)
		{
			UE_LOG(LogStringer, Display, TEXT("STRINGER perf: warming, %d compiles left"), Pending);
		}
		if (Now - StartSec > WarmTimeoutSec)
		{
			Write(false, FString::Printf(TEXT("reason=compiles_never_settled left=%d"), Pending));
			return;
		}
		if (bDressed && Pending == 0)
		{
			GoToVantage(0);
		}
		break;
	}
	case EPhase::Settle:
		if (Now - PhaseStartSec >= SettleSec)
		{
			Phase = bFullNext ? EPhase::FullShot : bCaptureNext ? EPhase::Capture : EPhase::Sample;
			PhaseStartSec = Now;
			if (!bCaptureNext || VramBeforeCaptureMb == 0.0)
			{
				SampleVram();
				VramBeforeCaptureMb = VramPeakMb;
			}
			if (bCsv && Phase == EPhase::Sample && VantageIndex == 1)    // where the GPU's time goes, worst vantage only
			{
				GEngine->Exec(GetWorld(), TEXT("csvprofile frames=300"));
			}
		}
		break;
	case EPhase::Sample:
		FrameMs.Add(DtMs);
		GameMs.Add(FPlatformTime::ToMilliseconds(GGameThreadTime));
		RenderMs.Add(FPlatformTime::ToMilliseconds(GRenderThreadTime));
		RhiMs.Add(FPlatformTime::ToMilliseconds(GRHIThreadTime));
		GpuMs.Add(FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0)));
		if (Now - PhaseStartSec >= SampleSec)
		{
			CloseVantage();
			if (VantageIndex + 1 < Vantages.Num())
			{
				GoToVantage(VantageIndex + 1);
			}
			else
			{
				bCaptureNext = true;
				GoToVantage(CaptureVantages[0]);
			}
		}
		break;
	case EPhase::Capture:
	{
		const double T0 = FPlatformTime::Seconds();
		Capture->CaptureInto(Accum, false);
		CaptureMs.Add(float((FPlatformTime::Seconds() - T0) * 1000.0));
		if (CaptureMs.Num() >= CaptureCount)
		{
			CloseCapture();
			CaptureVantages.RemoveAt(0);
			if (!CaptureVantages.IsEmpty())
			{
				GoToVantage(CaptureVantages[0]);
			}
			else if (!FullVantages.IsEmpty())
			{
				bFullNext = true;
				GoToVantage(FullVantages[0]);
			}
			else
			{
				Phase = EPhase::Tail;
				TailStartTick = TickCount;
			}
		}
		break;
	}
	case EPhase::FullShot:
		TickFullShot(Now);
		break;
	case EPhase::Tail:      // the pool's growth shows in the OS's number a few frames later
		if (TickCount - TailStartTick >= TailTicks)
		{
			Write(true, FString::Printf(TEXT("frames=%lld"), TickCount));
		}
		break;
	}
}

void AStringerPerfRunner::Write(bool bOk, const FString& Detail)
{
	SampleVram();
	FTextureMemoryStats Tex;
	RHIGetTextureMemoryStats(Tex);
	FIntPoint Size(0, 0);
	if (GEngine->GameViewport && GEngine->GameViewport->Viewport)
	{
		Size = GEngine->GameViewport->Viewport->GetSizeXY();
	}
	const FString Text = FString::Printf(TEXT("{\"name\":\"%s\",\"ok\":%s,\"lod\":\"%s\",\"groom_cull_cm\":%.0f,\"figures\":%d,\"bodies\":%d,\"viewport\":[%d,%d],")
		TEXT("\"vantages\":[%s],")
		TEXT("\"capture\":{\"render_width\":%d,\"render_height\":%d,\"shots\":[%s],\"full_detail_shots\":[%s]},")
		TEXT("\"vram_mb\":{\"peak\":%.0f,\"before_capture\":%.0f,\"budget\":%.0f,\"streaming_tex\":%.0f,\"other_tex\":%.0f},")
		TEXT("\"cvars\":{%s}}\n"),
		*Name, bOk ? TEXT("true") : TEXT("false"), *LodMode, GroomCullCm, Figures, Bodies.Num(), Size.X, Size.Y,
		*FString::Join(VantageRows, TEXT(",")),
		CaptureWidth * UStringerLensCapture::Supersample, CaptureWidth * 2 / 3 * UStringerLensCapture::Supersample, *FString::Join(CaptureRows, TEXT(",")), *FString::Join(FullShotRows, TEXT(",")),
		VramPeakMb, VramBeforeCaptureMb, VramBudgetMb, Mb(Tex.StreamingMemorySize), Mb(Tex.NonStreamingMemorySize),
		*FString::Join(TArray<FString>{ CVar(TEXT("sg.ViewDistanceQuality")), CVar(TEXT("sg.ShadowQuality")), CVar(TEXT("sg.TextureQuality")), CVar(TEXT("sg.EffectsQuality")),
			CVar(TEXT("sg.PostProcessQuality")), CVar(TEXT("r.ScreenPercentage")), CVar(TEXT("r.VSync")), CVar(TEXT("r.Streaming.PoolSize")), CVar(TEXT("r.TextureStreaming")),
			CVar(TEXT("r.DistanceFieldAO")), CVar(TEXT("r.GenerateMeshDistanceFields")), CVar(TEXT("r.HairStrands.Strands")), CVar(TEXT("r.SkinCache.Mode")) }, TEXT(",")));
	FFileHelper::SaveStringToFile(Text, *(OutDir / (Name + TEXT(".json"))));
	Stringer::Finish(TEXT("perf"), bOk, Detail + TEXT(" name=") + Name);
}

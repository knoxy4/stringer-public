#include "StringerLookRunner.h"
#include "StringerCore.h"
#include "StringerLensCapture.h"
#include "StringerLookWalker.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/FileManager.h"
#include "Misc/App.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

AStringerLookRunner::AStringerLookRunner()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;
	Capture = CreateDefaultSubobject<UStringerLensCapture>(TEXT("Capture"));
	RootComponent = Capture;
}

void AStringerLookRunner::BeginPlay()
{
	Super::BeginPlay();
	Mode = Stringer::Flag(TEXT("StringerLookClip")) ? TEXT("clip") : TEXT("shots");
	Fps = FCString::Atoi(*Stringer::Arg(TEXT("StringerFps"), TEXT("240")));
	FApp::SetUseFixedTimeStep(true);
	FApp::SetFixedDeltaTime(1.0 / Fps);

	OutDir = Stringer::Arg(TEXT("StringerOut"),
		FPaths::ProjectSavedDir() / TEXT("Look") / FDateTime::Now().ToString(TEXT("%Y%m%d-%H%M%S")) + TEXT("-") + Mode);
	OutDir = FPaths::ConvertRelativePathToFull(OutDir);
	IFileManager::Get().MakeDirectory(*OutDir, true);

	for (TActorIterator<AStringerLookWalker> It(GetWorld()); It; ++It)
	{
		if (It->ActorHasTag(TEXT("LookSubject")))
		{
			Subject = *It;
			break;
		}
	}
	if (!Subject)
	{
		Done(false, TEXT("reason=no_LookSubject"));
		return;
	}

	Capture->InitTarget(Width, Height);
	BuildShots();
	UE_LOG(LogStringer, Display, TEXT("STRINGER look: mode=%s fps=%d out=%s"), *Mode, Fps, *OutDir);
}

void AStringerLookRunner::BuildShots()
{
	// Offsets are world-space from the subject, who walks +X at its Speed. Heights: 160 standing, 120 crouched,
	// 60 low, ~1560 on the four-storey roof (its top is at 1390, roof edge at y = 900).
	auto Add = [this](const TCHAR* N, FVector Off, float F, float Stop, int32 Den, int32 Iso, bool bPan, float Side)
	{
		Shots.Add({ N, Off, F, Stop, Den, Iso, bPan, Side, 1.0f + 1.2f * Shots.Num() });
	};
	Add(TEXT("01_rear34"),      FVector(-300, 250, 160),   35, 2.8f, 125, 400,  false,  40);
	Add(TEXT("02_low_front"),   FVector(500, 150, 120),    28, 4.0f, 60,  400,  false, -60);
	Add(TEXT("03_pan_side"),    FVector(0, 600, 160),      50, 2.0f, 30,  400,  true,   0);
	Add(TEXT("04_roof_high"),   FVector(800, 1030, 1560),  35, 8.0f, 250, 200,  false,  0);
	Add(TEXT("05_close_slow"),  FVector(-150, 120, 150),   28, 2.8f, 30,  1600, false,  30);
	Add(TEXT("06_headon_far"),  FVector(1500, 0, 160),     50, 4.0f, 125, 800,  false,  80);
	Add(TEXT("07_ground"),      FVector(200, -400, 60),    28, 5.6f, 500, 400,  false, -40);
	Add(TEXT("08_pan_wide"),    FVector(0, 900, 160),      35, 11.f, 15,  200,  true,  60);
	Add(TEXT("09_rear_shallow"),FVector(-600, -300, 170),  50, 2.0f, 250, 1600, false,  0);
	Add(TEXT("10_ghost"),       FVector(300, 300, 160),    35, 2.8f, 8,   3200, false,  0);
	Add(TEXT("11_roof_wide"),   FVector(-700, 1060, 1580),  28, 8.0f, 125, 400,  false, -100);
	Add(TEXT("12_tight"),       FVector(100, 200, 140),    50, 1.8f, 60,  800,  false,  20);
}

void AStringerLookRunner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Subject)
	{
		return;
	}
	if (!bCheckedDt && TickIndex > 2)
	{
		bCheckedDt = true;
		if (!FMath::IsNearlyEqual(DeltaSeconds, 1.f / Fps, 1e-5f))
		{
			Done(false, FString::Printf(TEXT("reason=not_fixed_dt dt=%f want=%f"), DeltaSeconds, 1.f / Fps));
			return;
		}
	}
	const double T = double(TickIndex) / Fps;
	++TickIndex;
	if (Mode == TEXT("clip"))
	{
		TickClip(T);
	}
	else
	{
		TickShots(T);
	}
}

void AStringerLookRunner::TickShots(double T)
{
	if (!bExposing)
	{
		if (NextShot >= Shots.Num())
		{
			FString Json = TEXT("{\"mode\":\"shots\",\"fps\":") + FString::FromInt(Fps) + TEXT(",\"width\":") + FString::FromInt(Width)
				+ TEXT(",\"height\":") + FString::FromInt(Height) + TEXT(",\"shots\":[\n") + FString::Join(MetaRows, TEXT(",\n")) + TEXT("\n]}\n");
			FFileHelper::SaveStringToFile(Json, *(OutDir / TEXT("meta.json")));
			Done(true, FString::Printf(TEXT("shots=%d out=%s"), Shots.Num(), *OutDir));
			return;
		}
		const FShot& S = Shots[NextShot];
		if (T < S.TriggerSec)
		{
			return;
		}
		const FVector SubjectNow = Subject->GetActorLocation();
		CamPos = SubjectNow + S.Offset;
		LockedAim = SubjectNow + FVector(0, S.AimSide, 130);
		SubCount = FMath::Max(1, FMath::RoundToInt(float(Fps) / S.ShutterDen));
		SubIndex = 0;
		bExposing = true;
		Capture->ConfigureLens(S.FocalMm, S.FStop, FVector::Dist(CamPos, LockedAim));
		Capture->SetWorldLocation(CamPos);

		// The raw companion for G0.c: one unshaken sub-frame, what the world looks like without the lens.
		Capture->SetWorldRotation((LockedAim - CamPos).Rotation());
		TArray<FLinearColor> Raw;
		Capture->CaptureInto(Raw, false);
		Capture->WritePfm(OutDir / (S.Name + TEXT("_raw.pfm")), Raw, 1.f);
	}

	const FShot& S = Shots[NextShot];
	const FVector Aim = S.bPan ? Subject->GetActorLocation() + FVector(0, S.AimSide, 130) : LockedAim;
	const float Amplitude = 0.35f * (35.f / S.FocalMm);    // a braced long lens wanders less angle
	Capture->SetWorldRotation((Aim - CamPos).Rotation() + UStringerLensCapture::Shake(T, NextShot + 1, Amplitude));
	Capture->CaptureInto(Accum, SubIndex > 0);
	if (++SubIndex < SubCount)
	{
		return;
	}

	Capture->WritePfm(OutDir / (S.Name + TEXT(".pfm")), Accum, 1.f / SubCount);
	MetaRows.Add(FString::Printf(
		TEXT("  {\"name\":\"%s\",\"focal_mm\":%.0f,\"fstop\":%.1f,\"shutter_den\":%d,\"iso\":%d,\"pan\":%s,\"subframes\":%d,\"t\":%.3f}"),
		*S.Name, S.FocalMm, S.FStop, S.ShutterDen, S.Iso, S.bPan ? TEXT("true") : TEXT("false"), SubCount, S.TriggerSec));
	UE_LOG(LogStringer, Display, TEXT("STRINGER look: %s (%d sub-frames)"), *S.Name, SubCount);
	bExposing = false;
	++NextShot;
}

void AStringerLookRunner::TickClip(double T)
{
	// 10 s at 24 fps, 180-degree shutter: each output frame spans Fps/24 ticks and integrates the first half.
	constexpr int32 OutFps = 24;
	constexpr int32 Frames = 240;
	const int32 Span = Fps / OutFps;
	const int32 Open = FMath::Max(1, Span / 2);
	const int64 Warm = Fps / 2;
	if (TickIndex <= Warm)
	{
		CamPos = Subject->PredictLocation(Warm / double(Fps) + 5.0) + FVector(-200, 700, 165);
		Capture->ConfigureLens(35.f, 4.f, 700.f);
		Capture->SetWorldLocation(CamPos);
		return;
	}
	const int64 Local = TickIndex - Warm - 1;
	const int32 Phase = int32(Local % Span);
	if (Phase >= Open)
	{
		if (Phase == Span - 1 && ClipFrame >= Frames)
		{
			Done(true, FString::Printf(TEXT("frames=%d out=%s"), ClipFrame, *OutDir));
		}
		return;
	}
	const FVector Aim = Subject->GetActorLocation() + FVector(0, 0, 130);
	Capture->ConfigureLens(35.f, 4.f, FVector::Dist(CamPos, Aim));
	Capture->SetWorldRotation((Aim - CamPos).Rotation() + UStringerLensCapture::Shake(T, 99, 0.35f));
	Capture->CaptureInto(Accum, Phase > 0);
	if (Phase == Open - 1 && ClipFrame < Frames)
	{
		Capture->WritePfm(OutDir / FString::Printf(TEXT("clip_%04d.pfm"), ClipFrame++), Accum, 1.f / Open);
	}
}

void AStringerLookRunner::Done(bool bOk, const FString& Detail)
{
	SetActorTickEnabled(false);
	Stringer::Finish(TEXT("look_") + Mode, bOk, Detail);
}

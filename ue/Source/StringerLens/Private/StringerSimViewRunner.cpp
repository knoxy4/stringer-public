#include "StringerSimViewRunner.h"
#include "StringerCore.h"
#include "StringerSimBridge.h"
#include "StringerPuppetSync.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "Misc/App.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "TextureResource.h"

namespace
{
	FVector Cm(int32 X, int32 Y, int32 Z) { return FVector(X, Y, Z); }
}

AStringerSimViewRunner::AStringerSimViewRunner()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	Capture = CreateDefaultSubobject<USceneCaptureComponent2D>(TEXT("Capture"));
	RootComponent = Capture;
	Puppets = CreateDefaultSubobject<UStringerPuppetSync>(TEXT("Puppets"));
	Capture->bCaptureEveryFrame = false;
	Capture->bCaptureOnMovement = false;
	Capture->bAlwaysPersistRenderingState = true;
	Capture->CaptureSource = ESceneCaptureSource::SCS_FinalColorHDR;
	Capture->ShowFlags.SetMotionBlur(false);
	Capture->ShowFlags.SetBloom(false);
	Capture->ShowFlags.SetEyeAdaptation(false);
	FPostProcessSettings& PP = Capture->PostProcessSettings;
	PP.bOverride_DynamicGlobalIlluminationMethod = true;      // off in scene captures unless asked for (D61)
	PP.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::Lumen;
	PP.bOverride_ReflectionMethod = true;
	PP.ReflectionMethod = EReflectionMethod::Lumen;
	PP.bOverride_AutoExposureMethod = true;
	PP.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
	PP.bOverride_AutoExposureBias = true;
	PP.AutoExposureBias = 0.f;
	PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	PP.AutoExposureApplyPhysicalCameraExposure = 0;
	PP.bOverride_VignetteIntensity = true;
	PP.VignetteIntensity = 0.f;
}

void AStringerSimViewRunner::BeginPlay()
{
	Super::BeginPlay();
	FApp::SetUseFixedTimeStep(true);
	FApp::SetFixedDeltaTime(1.0 / STRINGER_TICK_HZ);
	Seed = FCString::Strtoui64(*Stringer::Arg(TEXT("StringerSimSeed"), TEXT("1")), nullptr, 10);
	MaxTicks = FCString::Atoi(*Stringer::Arg(TEXT("StringerSimTicks"), TEXT("21600")));
	EveryTicks = STRINGER_TICK_HZ * FCString::Atoi(*Stringer::Arg(TEXT("StringerSimViewEvery"), TEXT("60")));
	OutDir = FPaths::ConvertRelativePathToFull(Stringer::Arg(TEXT("StringerOut"),
		FPaths::ProjectSavedDir() / TEXT("SimView") / FDateTime::Now().ToString(TEXT("%Y%m%d-%H%M%S"))));
	IFileManager::Get().MakeDirectory(*OutDir, true);

	FStringerSimBridge& Bridge = FStringerSimBridge::Get();
	if (!Bridge.Load())
	{
		Finish(false, TEXT("reason=sim_") + Bridge.Summary());
		return;
	}
	Sim = Bridge.CreateSim(Seed);
	if (!Sim)
	{
		Finish(false, TEXT("reason=create_failed ") + Bridge.LastErrorText());
		return;
	}
	if (!Puppets->Init())
	{
		Finish(false, TEXT("reason=no_anim_manifest"));
		return;
	}

	Target = NewObject<UTextureRenderTarget2D>(this);
	Target->RenderTargetFormat = RTF_RGBA32f;
	Target->InitAutoFormat(Width, Height);
	Target->UpdateResourceImmediate(true);
	Capture->TextureTarget = Target;

	// Vantages in sim cm (UE world, SW origin): the b1 roof over the checkpoint, the gather corner, the courtyard lane.
	Vantages = {
		// Roof cameras sit on the parapet edge (b1 roof 1200 + parapet 90): inside the ring the wall hides the street (S4).
		{ TEXT("roof_b1"), Cm(11520, 11520, 1460), Cm(10000, 10000, 100), 35.f },
		{ TEXT("street_gather"), Cm(11900, 10500, 160), Cm(10000, 10100, 140), 35.f },
		{ TEXT("high_wide"), Cm(11520, 14480, 1480), Cm(12500, 17500, 0), 28.f },
	};
	// More vantages, for checking dressing: -StringerSimViewAt=name/x/y/z/lookx/looky/lookz/mm:name/... (slashes and
	// colons, because a comma or a space ends an argument's value).
	TArray<FString> More;
	Stringer::Arg(TEXT("StringerSimViewAt")).ParseIntoArray(More, TEXT(":"));
	for (const FString& One : More)
	{
		TArray<FString> F;
		One.ParseIntoArray(F, TEXT("/"));
		if (F.Num() == 8)
		{
			Vantages.Add({ F[0], FVector(FCString::Atod(*F[1]), FCString::Atod(*F[2]), FCString::Atod(*F[3])),
				FVector(FCString::Atod(*F[4]), FCString::Atod(*F[5]), FCString::Atod(*F[6])), FCString::Atof(*F[7]) });
		}
		else
		{
			UE_LOG(LogStringer, Warning, TEXT("STRINGER simview: skipped vantage '%s' (want 8 fields)"), *One);
		}
	}
	UE_LOG(LogStringer, Display, TEXT("STRINGER simview: seed=%llu max_ticks=%u every=%u out=%s"), Seed, MaxTicks, EveryTicks, *OutDir);
}

void AStringerSimViewRunner::CaptureAll(const TCHAR* Why, uint8 Stage)
{
	// Fixed vantages, plus a street-level "photographer" on whoever is being detained (the site varies per seed).
	TArray<FVantage> Shots = Vantages;
	for (const AgentPose& P : Puppets->Poses())
	{
		if ((P.flags & STRINGER_AGENT_ACTIVE) && (P.flags & STRINGER_AGENT_DETAINEE))
		{
			const FVector At(P.x, P.y, P.z + 120);
			Shots.Add({ TEXT("on_detainee"), At + FVector(-650, -480, 50), At, 50.f });
			break;
		}
	}
	// Close on one of each kind, from front-left at head height: how the gear sits, what the clips look like (D53).
	static const TCHAR* const CloseNames[] = { TEXT("close_army"), TEXT("close_militia"), TEXT("close_crowd"), TEXT("close_medic"), TEXT("close_truck") };
	bool bHave[UE_ARRAY_COUNT(CloseNames)] = {};
	for (const AgentPose& P : Puppets->Poses())
	{
		const int32 Kind = FMath::Min<int32>(P.faction, UE_ARRAY_COUNT(CloseNames) - 1);
		if (!(P.flags & STRINGER_AGENT_ACTIVE) || bHave[Kind])
		{
			continue;
		}
		bHave[Kind] = true;
		const bool bTruck = (P.flags & STRINGER_AGENT_VEHICLE) != 0;
		const FVector At(P.x, P.y, P.z + (bTruck ? 150.0 : 148.0));
		const FVector Out = FRotator(0.0, P.yaw_md / 1000.0 + (bTruck ? 140.0 : 40.0), 0.0).Vector();
		Shots.Add({ CloseNames[Kind], At + Out * (bTruck ? 760.0 : 230.0) + FVector(0.0, 0.0, bTruck ? 90.0 : 12.0), At, bTruck ? 35.f : 50.f });
	}
	for (const FVantage& V : Shots)
	{
		Capture->FOVAngle = FMath::RadiansToDegrees(2.f * FMath::Atan(36.f / (2.f * V.FocalMm)));
		Capture->SetWorldLocationAndRotation(V.Pos, (V.Look - V.Pos).Rotation());
		// A renderer that builds its light up over frames (Lumen) needs some before the one that is kept.
		static const int32 Warm = FCString::Atoi(*Stringer::Arg(TEXT("StringerSimViewWarm"), TEXT("12")));
		for (int32 W = 0; W < Warm; ++W)
		{
			Capture->CaptureScene();
		}
		Capture->CaptureScene();
		TArray<FLinearColor> Px;
		Target->GameThread_GetRenderTargetResource()->ReadLinearColorPixels(Px);
		const FString Name = FString::Printf(TEXT("t%05u_%s"), Tick30, *V.Name);
		const FString Header = FString::Printf(TEXT("PF\n%d %d\n-1.0\n"), Width, Height);
		const FTCHARToUTF8 Utf8(*Header);
		TArray<uint8> Bytes;
		Bytes.Append(reinterpret_cast<const uint8*>(Utf8.Get()), Utf8.Length());
		for (int32 Y = Height - 1; Y >= 0; --Y)
		{
			for (int32 X = 0; X < Width; ++X)
			{
				const FLinearColor& C = Px[Y * Width + X];
				const float RGB[3] = { C.R, C.G, C.B };
				Bytes.Append(reinterpret_cast<const uint8*>(RGB), sizeof(RGB));
			}
		}
		FFileHelper::SaveArrayToFile(Bytes, *(OutDir / (Name + TEXT(".pfm"))));
		MetaRows.Add(FString::Printf(TEXT("  {\"name\":\"%s\",\"tick\":%u,\"stage\":%u,\"why\":\"%s\",\"focal_mm\":%.0f,\"fstop\":8.0,\"shutter_den\":250,\"iso\":400,\"pan\":false,\"subframes\":1,\"t\":%.2f}"),
			*Name, Tick30, Stage, Why, V.FocalMm, Tick30 / double(STRINGER_TICK_HZ)));
		++Captures;
	}
}

void AStringerSimViewRunner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Sim)
	{
		return;
	}
	const FStringerSimBridge::FApi& Api = FStringerSimBridge::Get().GetApi();
	const InputFrame In = FStringerSimBridge::IdleFrame(Tick30);
	StepOut Out;
	const int Rc = Api.Step(Sim, &In, &Out);
	if (Rc < 0)
	{
		Finish(false, FString::Printf(TEXT("reason=step_rc_%d tick=%u %s"), Rc, Tick30, *FStringerSimBridge::Get().LastErrorText()));
		return;
	}
	++Tick30;
	AgentPose Poses[STRINGER_MAX_AGENTS];
	const int32 Count = FMath::Min(Api.Poses(Sim, Poses, STRINGER_MAX_AGENTS), STRINGER_MAX_AGENTS);
	// Heads turn to where the close camera on the first soldier stands, so its frame shows whether they turn the right way.
	for (int32 i = 0; i < Count; ++i)
	{
		if (Poses[i].faction == STRINGER_FACTION_ARMY && (Poses[i].flags & STRINGER_AGENT_ACTIVE))
		{
			Puppets->SetAttention(FVector(Poses[i].x, Poses[i].y, Poses[i].z + 160.0) + FRotator(0.0, Poses[i].yaw_md / 1000.0 + 40.0, 0.0).Vector() * 230.0, false, FVector::ZeroVector);
			break;
		}
	}
	Puppets->Sync(Poses, Count);

	// Transforms reach the render thread at end of frame, so a capture shows the previous tick's poses (33 ms): fine here.
	const bool bStageStart = Out.stage != LastStage;
	if (bStageStart || (EveryTicks > 0 && Tick30 % EveryTicks == 0))
	{
		CaptureAll(bStageStart ? TEXT("stage") : TEXT("every"), Out.stage);
		LastStage = Out.stage;
	}
	if (Rc == STRINGER_DAY_OVER || Tick30 >= MaxTicks)
	{
		const uint64 Hash = Api.Hash(Sim);
		Finish(true, FString::Printf(TEXT("ticks=%u stage=%u captures=%d hash=%016llx out=%s"), Tick30, Out.stage, Captures, Hash, *OutDir));
	}
}

void AStringerSimViewRunner::Finish(bool bOk, const FString& Detail)
{
	SetActorTickEnabled(false);
	const FString Json = TEXT("{\"mode\":\"simview\",\"width\":") + FString::FromInt(Width) + TEXT(",\"height\":") + FString::FromInt(Height)
		+ TEXT(",\"shots\":[\n") + FString::Join(MetaRows, TEXT(",\n")) + TEXT("\n]}\n");
	FFileHelper::SaveStringToFile(Json, *(OutDir / TEXT("meta.json")));
	Stringer::Finish(TEXT("simview"), bOk, Detail);
}

void AStringerSimViewRunner::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Sim)
	{
		FStringerSimBridge::Get().GetApi().Destroy(Sim);
		Sim = nullptr;
	}
	Super::EndPlay(Reason);
}

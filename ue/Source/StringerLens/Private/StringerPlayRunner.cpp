#include "StringerPlayRunner.h"
#include "StringerCore.h"
#include "StringerSimBridge.h"
#include "StringerLensCapture.h"
#include "StringerPuppetSync.h"
#include "StringerPlayerController.h"
#include "StringerPlayerPawn.h"
#include "StringerDarkroom.h"
#include "GameFramework/HUD.h"
#include "HAL/PlatformTime.h"
#include "Camera/CameraComponent.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Math/RandomStream.h"
#include "Misc/App.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Sound/SoundBase.h"
#include "Sound/SoundAttenuation.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Particles/ParticleSystem.h"
#include "Particles/ParticleSystemComponent.h"
#include "Sound/SoundWaveProcedural.h"
#include "UnrealClient.h"

namespace
{
	int32 GAgain = 0;    // goes at the day since launch: R on the marks screen reloads the level, statics survive it

	// Field order of stringer_bench's input log (sim/stringer_bench/src/lib.rs frame_fields).
	FString FrameFields(const InputFrame& F)
	{
		return FString::Printf(TEXT("[%d,%d,%d,%d,%d,%d,%d,%d,%d,%u,%u,%u,%u,%d]"), F.move_x, F.move_y, F.yaw_md, F.pitch_md,
			F.focal_mm, F.focus_cm, F.aperture_x10, F.shutter_denom, F.iso, F.posture, F.shutter_press, F.floor_action,
			F.hide_spot, F.roll_md);
	}

	// lib.rs shot_digest: [shot_id, tick, score, subject_pm, timing_pm, flags].
	FString ShotDigest(const ShotResult& S)
	{
		return FString::Printf(TEXT("[%u,%u,%d,%d,%d,%u]"), S.shot_id, S.tick, S.score, S.subject_pm, S.timing_pm, S.flags);
	}

	FString ShotJson(const ShotResult& S)
	{
		return FString::Printf(TEXT("{\"shot_id\":%u,\"tick\":%u,\"cam_x\":%d,\"cam_y\":%d,\"cam_z\":%d,\"yaw_md\":%d,\"pitch_md\":%d,")
			TEXT("\"focal_mm\":%d,\"focus_cm\":%d,\"aperture_x10\":%d,\"shutter_denom\":%d,\"iso\":%d,\"score\":%d,\"subject_pm\":%d,")
			TEXT("\"face_pm\":%d,\"timing_pm\":%d,\"focus_pm\":%d,\"blur_pm\":%d,\"exposure_pm\":%d,\"horizon_pm\":%d,")
			TEXT("\"subjects_visible\":%u,\"primary_agent\":%u,\"stage\":%u,\"level\":%u,\"flags\":%u,\"posture\":%u,")
			TEXT("\"shake_um\":%d,\"yaw_rate_md_s\":%d,\"proximity_pm\":%d}"),
			S.shot_id, S.tick, S.cam_x, S.cam_y, S.cam_z, S.yaw_md, S.pitch_md, S.focal_mm, S.focus_cm, S.aperture_x10,
			S.shutter_denom, S.iso, S.score, S.subject_pm, S.face_pm, S.timing_pm, S.focus_pm, S.blur_pm, S.exposure_pm,
			S.horizon_pm, S.subjects_visible, S.primary_agent, S.stage, S.level, S.flags, S.posture, S.shake_um, S.yaw_rate_md_s, S.proximity_pm);
	}

	bool SaveText(const FString& Text, const FString& Path)
	{
		return FFileHelper::SaveStringToFile(Text, *Path, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}
}

AStringerPlayRunner::AStringerPlayRunner()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	Capture = CreateDefaultSubobject<UStringerLensCapture>(TEXT("Capture"));
	RootComponent = Capture;
	Puppets = CreateDefaultSubobject<UStringerPuppetSync>(TEXT("Puppets"));
	FlashLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FlashLight"));
	FlashLight->SetupAttachment(RootComponent);
	FlashLight->SetUsingAbsoluteLocation(true);
	FlashLight->SetVisibility(false);
	FlashLight->SetCastShadows(false);
	FlashLight->SetIntensityUnits(ELightUnits::Candelas);
	FlashLight->SetLightColor(FLinearColor(1.f, 0.72f, 0.38f));
	FlashMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FlashMesh"));
	FlashMesh->SetupAttachment(RootComponent);
	FlashMesh->SetUsingAbsoluteLocation(true);
	FlashMesh->SetUsingAbsoluteRotation(true);
	FlashMesh->SetUsingAbsoluteScale(true);
	FlashMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	FlashMesh->SetCastShadow(false);
	FlashMesh->SetVisibility(false);
	FMemory::Memzero(LastOut);
}

void AStringerPlayRunner::BeginPlay()
{
	Super::BeginPlay();
	bBot = Stringer::Flag(TEXT("StringerPlayBot"));
	Mode = bBot ? TEXT("playbot") : TEXT("play");
	if (bBot)
	{
		// Headless: as fast as the GPU allows, still exactly one 1/30 s step per frame.
		FApp::SetUseFixedTimeStep(true);
		FApp::SetFixedDeltaTime(1.0 / STRINGER_TICK_HZ);
	}
	else if (GEngine)
	{
		// A person plays in real time: the engine waits out each 1/30 s frame, one sim tick per frame.
		GEngine->bUseFixedFrameRate = true;
		GEngine->FixedFrameRate = STRINGER_TICK_HZ;
	}
	Seed = FCString::Strtoui64(*Stringer::Arg(TEXT("StringerSimSeed"), TEXT("1")), nullptr, 10);
	MaxTicks = FCString::Atoi(*Stringer::Arg(TEXT("StringerSimTicks"), TEXT("0")));    // 0 = until the day ends
	if (bBot && Stringer::Flag(TEXT("StringerG2")) && MaxTicks > 30)
	{
		Bot.StayUntil(MaxTicks - 30);
	}
	if (bBot && Stringer::Flag(TEXT("StringerBotTour")))
	{
		Bot.StartTour();
	}
	Vf.Sens = FCString::Atod(*Stringer::Arg(TEXT("StringerMouseSens"), TEXT("0.07")));
	OutDir = FPaths::ConvertRelativePathToFull(Stringer::Arg(TEXT("StringerOut"),
		FPaths::ProjectSavedDir() / TEXT("Play") / FDateTime::Now().ToString(TEXT("%Y%m%d-%H%M%S"))));
	if (GAgain > 0)
	{
		OutDir += FString::Printf(TEXT("-r%d"), GAgain);    // each go at the day keeps its own log
	}
	IFileManager::Get().MakeDirectory(*OutDir, true);

	FStringerSimBridge& Bridge = FStringerSimBridge::Get();
	if (!Bridge.Load())
	{
		Finish(false, TEXT("reason=sim_") + Bridge.Summary());
		return;
	}
	Sim = Bridge.CreateSim(Seed, Stringer::Flag(TEXT("StringerG2")));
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
	Capture->InitTarget(1800, 1200);
	// Sound and flash furniture. A missing asset only loses that effect.
	auto Falloff = [this](double Inner, double Reach, bool bDull)
	{
		USoundAttenuation* A = NewObject<USoundAttenuation>(this);
		A->Attenuation.bAttenuate = true;
		A->Attenuation.bSpatialize = true;
		A->Attenuation.AttenuationShapeExtents = FVector(Inner);
		A->Attenuation.FalloffDistance = Reach;
		A->Attenuation.bAttenuateWithLPF = bDull;
		A->Attenuation.LPFRadiusMin = 2500.f;
		A->Attenuation.LPFRadiusMax = 16000.f;
		A->Attenuation.LPFFrequencyAtMax = 1800.f;
		return A;
	};
	NearAtt = Falloff(150.0, 2800.0, false);
	FarAtt = Falloff(900.0, 30000.0, true);
	StrikeFx = LoadObject<UParticleSystem>(nullptr, TEXT("/Game/Realistic_Starter_VFX_Pack_Vol2/Particles/Hit/P_Concrete.P_Concrete"));
	FlashMesh->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere")));
	FlashMesh->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/World/Dressed/M_MuzzleFlash.M_MuzzleFlash")));
	FString LinesErr;
	if (!Street.LoadLines(TEXT("day01"), LinesErr))
	{
		UE_LOG(LogStringer, Warning, TEXT("STRINGER %s: %s (cue captions show line ids)"), *Mode, *LinesErr);
	}
	FString FieldErr;
	if (!Street.LoadField(TEXT("day01"), FieldErr))
	{
		UE_LOG(LogStringer, Warning, TEXT("STRINGER %s: %s (no map, clock or prompts)"), *Mode, *FieldErr);
	}
	FString DeskErr;
	bDeskOk = Desk.Load(DeskErr);
	if (!bDeskOk)
	{
		UE_LOG(LogStringer, Error, TEXT("STRINGER %s: %s (brief and wire run without the desk)"), *Mode, *DeskErr);
	}
	UE_LOG(LogStringer, Display, TEXT("STRINGER %s: seed=%llu max_ticks=%u out=%s"), *Mode, Seed, MaxTicks, *OutDir);
}

AStringerPlayerController* AStringerPlayRunner::Controller() const
{
	return GetWorld() ? Cast<AStringerPlayerController>(GetWorld()->GetFirstPlayerController()) : nullptr;
}

AStringerPlayerPawn* AStringerPlayRunner::Photographer()
{
	AStringerPlayerController* Pc = Controller();
	if (!Pc)
	{
		return nullptr;
	}
	AStringerPlayerPawn* P = Cast<AStringerPlayerPawn>(Pc->GetPawn());
	if (!P)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		P = GetWorld()->SpawnActor<AStringerPlayerPawn>(AStringerPlayerPawn::StaticClass(), FTransform::Identity, Params);
		Pc->Possess(P);
	}
	return P;
}

bool AStringerPlayRunner::HudLines(FString& Frames, FString& Settings) const
{
	if (!bHaveOut)
	{
		return false;
	}
	Frames = FString::Printf(TEXT("%u left"), LastOut.frames_left);
	const int32 Focus = Vf.Focus();
	const FString FocusText = Focus >= 100000 ? FString(TEXT("inf")) : Focus < 100 ? FString::Printf(TEXT("%d cm"), Focus)
		: FString::Printf(TEXT("%.1f m"), Focus / 100.0);
	const TCHAR* HideText = LastOut.hide_spot == STRINGER_HIDE_BOOT ? TEXT("boot") : LastOut.hide_spot == STRINGER_HIDE_DECOY ? TEXT("decoy") : TEXT("bag");
	Settings = FString::Printf(TEXT("1/%d   f/%.1f   ISO %d   %s   %d mm   film: %s"), Vf.Shutter(), Vf.Aperture() / 10.0, Vf.Iso(),
		*FocusText, Vf.Focal(), HideText);
	return true;
}

void AStringerPlayRunner::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	AStringerPlayerController* Pc = Controller();
	AStringerPlayerPawn* Pawn = Photographer();
	if (!Sim || !Pc || !Pawn)
	{
		return;
	}
	Pc->bSyntheticOnly = bBot;
	if (Phase == EPhase::Brief)
	{
		TickBrief(*Pc);
		return;
	}
	if (Phase == EPhase::Post)
	{
		TickPost(*Pc);
		return;
	}
	if (bBot)
	{
		Bot.Drive(Tick30, LastOut, bHaveOut, Vf, *Pc);
	}
	FStringerKbm K = Pc->TakeTick();
	// A key still down from closing the brief belongs to the brief: a click there isn't frame 1, Enter there isn't extract.
	for (auto It = BriefHeld.CreateIterator(); It; ++It)
	{
		if (K.Down.Contains(*It))
		{
			K.Down.Remove(*It);
			K.Pressed.Remove(*It);
		}
		else
		{
			It.RemoveCurrent();
		}
	}
	Street.SetMapHeld(K.Held(EKeys::Tab));
	if (K.Pressed.Contains(EKeys::Escape))
	{
		EnterPost(TEXT("why=escape"));
		return;
	}
	const InputFrame In = Vf.Build(Tick30, K);
	const FStringerSimBridge::FApi& Api = FStringerSimBridge::Get().GetApi();
	StepOut Out;
	const int Rc = Api.Step(Sim, &In, &Out);
	if (Rc < 0)
	{
		Finish(false, FString::Printf(TEXT("reason=step_rc_%d tick=%u %s"), Rc, Tick30, *FStringerSimBridge::Get().LastErrorText()));
		return;
	}
	Inputs.Add(In);
	++Tick30;
	LastOut = Out;
	bHaveOut = true;
	Street.Update(Tick30, Out, Sim);

	AgentPose Poses[STRINGER_MAX_AGENTS];
	const int32 Count = FMath::Min(Api.Poses(Sim, Poses, STRINGER_MAX_AGENTS), STRINGER_MAX_AGENTS);
	StreetSound(Out, Poses, Count);
	// The pavement stands above the road (D57): the eye, the shadow and the photograph ride up the kerb with the feet.
	EyeLift += ((Out.player_z < 50 ? Puppets->Lift(Out.player_x, Out.player_y) : 0.0) - EyeLift) * 0.3;
	const FVector Feet(Out.player_x, Out.player_y, Out.player_z + EyeLift);
	const FVector Eye = Feet + FVector(0.0, 0.0, AStringerPlayerPawn::EyeCm(Out.player_posture));
	Puppets->SetAttention(Eye, (Out.flags & STRINGER_OUT_GUNFIRE) != 0 && bGunPlaced, GunAt);
	Puppets->Sync(Poses, Count);
	const FVector2D EyeAt(Out.player_x, Out.player_y);
	const double Speed = Tick30 > 1 ? FVector2D::Distance(EyeAt, LastEyeAt) * STRINGER_TICK_HZ : 0.0;
	LastEyeAt = EyeAt;
	Puppets->SyncPhotographer(Feet, Out.player_yaw_md / 1000.0, Speed, Out.player_posture);
	Pawn->ApplySim(Out, In.roll_md);
	Pawn->AddActorWorldOffset(FVector(0.0, 0.0, EyeLift));
	if (!bBot)
	{
		// The eye rides the body: a breath, and a dip with each step. A centimetre or so, and never in a photograph:
		// the picture is taken from where the sim says the camera was.
		const double Breath = 0.3 * FMath::Sin(2.0 * UE_DOUBLE_PI * 0.24 * Tick30 / STRINGER_TICK_HZ);
		const double Stride = Out.player_posture == STRINGER_POSTURE_STAND ? 125.0 : 70.0;
		const double Dip = Speed > 30.0 ? -1.1 * FMath::Abs(FMath::Sin(UE_DOUBLE_PI * StepRun / Stride)) : 0.0;
		Pawn->AddActorWorldOffset(FVector(0.0, 0.0, Breath + Dip));
	}
	// The focus ring clicks between distances; the image pulls across over a few frames, in stops rather than centimetres.
	FocusNow = FocusNow <= 0.0 ? double(In.focus_cm) : FMath::Exp(FMath::Lerp(FMath::Loge(FocusNow), FMath::Loge(double(In.focus_cm)), 0.38));
	Pawn->SetLens(In.focal_mm, In.aperture_x10, FMath::RoundToInt32(FocusNow));

	if (Out.flags & STRINGER_OUT_SHOT_TAKEN)
	{
		PlayShutter();
		// The mirror is up for the exposure and a moment either side; then the thumb winds on.
		BlackUntil = Tick30 + 2 + uint32(FMath::CeilToInt(double(STRINGER_TICK_HZ) / FMath::Max<int32>(1, In.shutter_denom)));
		AdvanceAt = BlackUntil + 5;
		CaptureShot(Out.last_shot_id, In, Poses, Count);
	}
	if (AdvanceAt != 0 && Tick30 >= AdvanceAt)
	{
		AdvanceAt = 0;
		if (AdvancePcm.Num() == 0)
		{
			// A made-up lever wind: a run of ratchet clicks over a short rising whirr.
			constexpr int32 Rate = 44100;
			const int32 Samples = Rate * 38 / 100;
			AdvancePcm.SetNumZeroed(Samples * 2);
			FRandomStream Noise(1971);
			for (int32 i = 0; i < Samples; ++i)
			{
				const double T = i / double(Rate);
				double V = 0.05 * FMath::Sin(2.0 * UE_DOUBLE_PI * (180.0 + 260.0 * T) * T) * FMath::Min(1.0, (0.38 - T) * 12.0);
				for (int32 Click = 0; Click < 9; ++Click)
				{
					const double At = 0.02 + Click * 0.034;
					if (T >= At)
					{
						V += 0.32 * FMath::Exp(-(T - At) * 520.0) * (Noise.FRand() * 2.0 - 1.0);
					}
				}
				const int16 Pcm = int16(FMath::Clamp(V, -1.0, 1.0) * 32767.0 * 0.6);
				FMemory::Memcpy(&AdvancePcm[i * 2], &Pcm, sizeof(Pcm));
			}
		}
		PlayPcm(AdvancePcm, 0.7f);
	}
	if (bBot && (Bot.TakeSnap() || Bot.CheckTicks().Contains(Tick30)))
	{
		ViewfinderCheck(In);
	}
	if (Rc == STRINGER_DAY_OVER || (MaxTicks > 0 && Tick30 >= MaxTicks))
	{
		EnterPost(Rc != STRINGER_DAY_OVER ? FString(TEXT("why=max_ticks")) : (Out.flags & STRINGER_OUT_HIT) ? FString(TEXT("why=hit"))
			: (Out.flags & STRINGER_OUT_EXTRACTED) ? FString(TEXT("why=extracted")) : FString(TEXT("why=day_over")));
	}
}

void AStringerPlayRunner::PlayShutter()
{
	// A made-up click until there's a recorded one: mirror up, shutter, mirror down. Nothing here reaches the sim.
	constexpr int32 Rate = 44100;
	if (ShutterPcm.Num() == 0)
	{
		const double HitAt[] = { 0.0, 0.032, 0.078 };
		const double HitGain[] = { 0.55, 0.8, 0.45 };
		const int32 Samples = Rate / 6;
		ShutterPcm.SetNumZeroed(Samples * 2);
		FRandomStream Noise(1968);
		for (int32 i = 0; i < Samples; ++i)
		{
			const double T = i / double(Rate);
			double V = 0.0;
			for (int32 Hit = 0; Hit < UE_ARRAY_COUNT(HitAt); ++Hit)
			{
				if (T >= HitAt[Hit])
				{
					V += HitGain[Hit] * FMath::Exp(-(T - HitAt[Hit]) * 260.0) * (Noise.FRand() * 2.0 - 1.0);
				}
			}
			const int16 Pcm = int16(FMath::Clamp(V, -1.0, 1.0) * 32767.0 * 0.7);
			FMemory::Memcpy(&ShutterPcm[i * 2], &Pcm, sizeof(Pcm));
		}
	}
	PlayPcm(ShutterPcm, 1.f);
}

void AStringerPlayRunner::PlayPcm(const TArray<uint8>& Pcm, float Volume)
{
	// 16-bit mono at 44.1 kHz, played once, not placed in the world.
	constexpr int32 Rate = 44100;
	USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>(this);
	Wave->SetSampleRate(Rate);
	Wave->NumChannels = 1;
	Wave->Duration = Pcm.Num() / (2.f * Rate);
	Wave->bLooping = false;
	Wave->QueueAudio(Pcm.GetData(), Pcm.Num());
	UGameplayStatics::PlaySound2D(this, Wave, Volume);
	ShutterWaves.Add(Wave);
}

void AStringerPlayRunner::PlayAt(USoundBase* Sound, const FVector& At, float Volume, float Pitch, bool bFar)
{
	if (Sound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, At, FRotator::ZeroRotator, Volume, Pitch, 0.f, bFar ? FarAtt.Get() : NearAtt.Get());
	}
}

void AStringerPlayRunner::DrawFinder(AHUD& Hud, float W, float H) const
{
	if (Phase != EPhase::Play)
	{
		return;
	}
	// The picture area: 3:2, centred, as the pawn's camera is constrained.
	const float Vw = FMath::Min(W, H * 1.5f), Vh = Vw / 1.5f;
	const float X0 = (W - Vw) * 0.5f, Y0 = (H - Vh) * 0.5f;
	if (Tick30 < BlackUntil)
	{
		Hud.DrawRect(FLinearColor::Black, X0, Y0, Vw, Vh);
		return;
	}
	const FLinearColor Line(0.95f, 0.93f, 0.86f, 0.42f);
	const float In = Vh * 0.045f, Arm = Vh * 0.07f;
	for (const float Sx : { 0.f, 1.f })
	{
		for (const float Sy : { 0.f, 1.f })
		{
			const float Cx = X0 + (Sx > 0.f ? Vw - In : In), Cy = Y0 + (Sy > 0.f ? Vh - In : In);
			Hud.DrawLine(Cx, Cy, Cx + (Sx > 0.f ? -Arm : Arm), Cy, Line, 1.5f);
			Hud.DrawLine(Cx, Cy, Cx, Cy + (Sy > 0.f ? -Arm : Arm), Line, 1.5f);
		}
	}
	// The focusing aid in the middle of the screen: a ring, with the split line across it.
	const float Mx = W * 0.5f, My = H * 0.5f, R = Vh * 0.05f;
	constexpr int32 Segs = 40;
	for (int32 i = 0; i < Segs; ++i)
	{
		const float A0 = 2.f * UE_PI * i / Segs, A1 = 2.f * UE_PI * (i + 1) / Segs;
		Hud.DrawLine(Mx + R * FMath::Cos(A0), My + R * FMath::Sin(A0), Mx + R * FMath::Cos(A1), My + R * FMath::Sin(A1), Line, 1.f);
	}
	Hud.DrawLine(Mx - R * 0.55f, My, Mx + R * 0.55f, My, Line, 1.f);
}

void AStringerPlayRunner::StreetSound(const StepOut& Out, const AgentPose* Poses, int32 Count)
{
	// What the street sounds like, as far as the sim says: bursts, the radio, the truck, feet, and people when the firing
	// starts. Recordings where there are any, made up where there aren't (D47, D50). Since D53 each one comes from where
	// it happens: the burst from the man firing, the truck from the truck, feet from whoever is walking near you.
	// Nothing here reaches the sim.
	enum EStreetSound { Gun, Radio, Truck };
	constexpr int32 Rate = 44100;
	auto Make = [](TArray<uint8>& Pcm, double Seconds, TFunctionRef<double(double, FRandomStream&)> Sample)
	{
		const int32 Samples = int32(Seconds * Rate);
		Pcm.SetNumZeroed(Samples * 2);
		FRandomStream Noise(1991);
		for (int32 i = 0; i < Samples; ++i)
		{
			const int16 V = int16(FMath::Clamp(Sample(i / double(Rate), Noise), -1.0, 1.0) * 32767.0);
			FMemory::Memcpy(&Pcm[i * 2], &V, sizeof(V));
		}
	};
	if (StreetPcm[Gun].Num() == 0)
	{
		// Three rounds: a crack of noise over a low thump, each dying fast.
		Make(StreetPcm[Gun], 0.7, [](double T, FRandomStream& N)
		{
			double V = 0.0;
			for (const double At : { 0.0, 0.11, 0.23 })
			{
				if (T >= At)
				{
					const double D = T - At;
					V += 0.8 * FMath::Exp(-D * 45.0) * (N.FRand() * 2.0 - 1.0) + 0.5 * FMath::Exp(-D * 18.0) * FMath::Sin(2.0 * UE_DOUBLE_PI * 85.0 * D);
				}
			}
			return V * 0.8;
		});
		// A handset keying up: thin hiss with a click at each end.
		double Last = 0.0;
		Make(StreetPcm[Radio], 0.35, [&Last](double T, FRandomStream& N)
		{
			const double X = N.FRand() * 2.0 - 1.0;
			const double Thin = X - Last;    // first difference: takes the low end out
			Last = X;
			const double Edge = FMath::Exp(-T * 120.0) + FMath::Exp(-FMath::Abs(T - 0.33) * 120.0);
			return 0.22 * Thin + 0.5 * Edge * X;
		});
		// A diesel, heard not seen: low partials that wobble, fading in and out.
		Make(StreetPcm[Truck], 3.0, [](double T, FRandomStream& N)
		{
			const double Fade = FMath::Min(1.0, FMath::Min(T / 0.8, (3.0 - T) / 1.0));
			const double Wob = 1.0 + 0.25 * FMath::Sin(2.0 * UE_DOUBLE_PI * 7.0 * T);
			double V = 0.0;
			for (const double Hz : { 48.0, 72.0, 96.0, 144.0 })
			{
				V += FMath::Sin(2.0 * UE_DOUBLE_PI * Hz * T) / (Hz / 48.0);
			}
			return Fade * (0.28 * Wob * V + 0.05 * (N.FRand() * 2.0 - 1.0));
		});
	}
	// Your own feet: a step every stride, shorter and quieter crouched, none crawling.
	const FVector2D Here(Out.player_x, Out.player_y);
	if (StepRun < 0.0)
	{
		// Recorded shots and a wind bed from the packs Knox added on 11-12. Pistols pitched down stand in for rifles.
		for (int32 i = 1; i <= 6; ++i)
		{
			const FString Name = FString::Printf(TEXT("SQ_%02d_Pistol_Type%d_Fire_Cue"), i, i);
			if (USoundBase* Shot = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/MW_Pistol_SK/CUE/Fire/%s.%s"), *Name, *Name)))
			{
				ShotCues.Add(Shot);
			}
		}
		if (USoundBase* Wind = LoadObject<USoundBase>(nullptr, TEXT("/Game/Free_Sounds_Pack/cue/Ambient_Wind_Loop_1_Cue.Ambient_Wind_Loop_1_Cue")))
		{
			UGameplayStatics::SpawnSound2D(this, Wind, 0.3f);
		}
		for (int32 i = 1; i <= 30; ++i)
		{
			const FString Name = FString::Printf(TEXT("Foley_fs_1p_sneaker_concrete_walk_%02d"), i);
			if (USoundBase* Step = LoadObject<USoundBase>(nullptr, *FString::Printf(TEXT("/Game/Audio/Foley/SoundWaves/Sneaker/Concrete/%s.%s"), *Name, *Name)))
			{
				StepWaves.Add(Step);
			}
		}
		StepRun = 0.0;
	}
	else
	{
		StepRun += FVector2D::Distance(Here, LastStepAt);
	}
	LastStepAt = Here;
	const double Stride = Out.player_posture == STRINGER_POSTURE_STAND ? 125.0 : 70.0;
	if (StepRun >= Stride)
	{
		StepRun = 0.0;
		if (StepWaves.Num() > 0 && Out.player_posture != STRINGER_POSTURE_PRONE)
		{
			UGameplayStatics::PlaySound2D(this, StepWaves[FMath::RandHelper(StepWaves.Num())],
				Out.player_posture == STRINGER_POSTURE_STAND ? 0.45f : 0.25f, FMath::FRandRange(0.94f, 1.06f));
		}
	}
	FString Kind, Line;
	if (Out.cue_id != 0 && FStringerSimBridge::Get().CueLine(Sim, Out.cue_id, Out.cue_arg, Kind, Line))
	{
		if (Kind == TEXT("radio"))
		{
			PlayPcm(StreetPcm[Radio], 0.8f);
		}
		else if (Kind == TEXT("vehicle"))
		{
			// From the truck, if it's on the street yet; otherwise from nowhere, as before.
			const AgentPose* Veh = nullptr;
			for (int32 i = 0; i < Count; ++i)
			{
				if ((Poses[i].flags & STRINGER_AGENT_VEHICLE) && (Poses[i].flags & STRINGER_AGENT_ACTIVE))
				{
					Veh = &Poses[i];
				}
			}
			if (Veh)
			{
				USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>(this);
				Wave->SetSampleRate(Rate);
				Wave->NumChannels = 1;
				Wave->Duration = StreetPcm[Truck].Num() / (2.f * Rate);
				Wave->bLooping = false;
				Wave->QueueAudio(StreetPcm[Truck].GetData(), StreetPcm[Truck].Num());
				ShutterWaves.Add(Wave);
				PlayAt(Wave, FVector(Veh->x, Veh->y, Veh->z + 150.0), 1.f, 1.f, true);
			}
			else
			{
				PlayPcm(StreetPcm[Truck], 1.f);
			}
		}
	}
	// Other people's feet, when they pass close: at most three footfalls a tick, so a crowd is a patter and not a wall.
	if (StepAt.Num() < Count)
	{
		StepAt.SetNumZeroed(Count);
		StepGone.SetNumZeroed(Count);
	}
	int32 Falls = 0;
	for (int32 i = 0; i < Count; ++i)
	{
		const AgentPose& P = Poses[i];
		const FVector2D At(P.x, P.y);
		const bool bWalks = (P.flags & STRINGER_AGENT_ACTIVE) && !(P.flags & STRINGER_AGENT_VEHICLE);
		StepGone[i] = bWalks ? StepGone[i] + float(FMath::Min(FVector2D::Distance(At, StepAt[i]), 60.0)) : 0.f;
		StepAt[i] = At;
		if (StepGone[i] >= 78.f)
		{
			StepGone[i] = 0.f;
			if (Falls < 3 && StepWaves.Num() > 0 && FVector2D::Distance(At, Here) < 1600.0)
			{
				++Falls;
				PlayAt(StepWaves[FMath::RandHelper(StepWaves.Num())], FVector(P.x, P.y, P.z + 5.0), 0.55f, FMath::FRandRange(0.86f, 1.02f), false);
			}
		}
	}
	// Who is firing, and which way: the burst, its flash and its strikes all come from there.
	if (Out.flags & STRINGER_OUT_GUNFIRE)
	{
		bGunPlaced = false;
		for (int32 i = 0; i < Count; ++i)
		{
			if ((Poses[i].flags & STRINGER_AGENT_FIRING) && (Poses[i].flags & STRINGER_AGENT_ACTIVE))
			{
				GunWay = FRotator(0.0, Poses[i].yaw_md / 1000.0, 0.0).Vector();
				GunAt = FVector(Poses[i].x, Poses[i].y, Poses[i].z + 138.0) + GunWay * 85.0;
				bGunPlaced = true;
				break;
			}
		}
	}
	if ((Out.flags & STRINGER_OUT_GUNFIRE) && (LastGunTick == 0 || Tick30 >= LastGunTick + 14))
	{
		if (LastGunTick == 0)
		{
			ScreamsLeft = 4;    // the first burst of the day: people cry out
			NextScreamTick = Tick30 + 8;
		}
		LastGunTick = Tick30;
		if (ShotCues.Num() > 0)
		{
			ShotsDue.Append({ Tick30, Tick30 + 3, Tick30 + 7 });    // three rounds, as the synthesized burst had
		}
		else
		{
			PlayPcm(StreetPcm[Gun], 1.f);
		}
	}
	while (ShotsDue.Num() > 0 && ShotsDue[0] <= Tick30)
	{
		ShotsDue.RemoveAt(0);
		USoundBase* Shot = ShotCues[FMath::RandHelper(ShotCues.Num())];
		const float Pitch = FMath::FRandRange(0.78f, 0.86f);
		if (!bGunPlaced)
		{
			UGameplayStatics::PlaySound2D(this, Shot, 0.9f, Pitch);
			continue;
		}
		PlayAt(Shot, GunAt, 1.f, Pitch, true);
		Echoes.Add({ Tick30 + 7, GunAt, Pitch * 0.74f });
		// The flash: a hot core at the muzzle and the light it throws, for two ticks. A frame taken in them has it.
		FlashMesh->SetWorldLocationAndRotation(GunAt + GunWay * 14.0, GunWay.Rotation());
		FlashMesh->SetWorldScale3D(FVector(0.42, 0.13, 0.13) * FMath::FRandRange(0.8f, 1.25f));
		FlashMesh->SetVisibility(true);
		FlashLight->SetWorldLocation(GunAt + GunWay * 30.0);
		FlashLight->SetIntensity(60.f);
		FlashLight->SetAttenuationRadius(900.f);
		FlashLight->SetVisibility(true);
		FlashOff = Tick30 + 2;
		// Where the round goes: dust kicked off the road somewhere down the line of fire.
		if (StrikeFx)
		{
			const FVector Side = FVector::CrossProduct(GunWay, FVector::UpVector);
			const FVector Land = GunAt + GunWay * FMath::FRandRange(500.f, 1500.f) + Side * FMath::FRandRange(-160.f, 160.f);
			UGameplayStatics::SpawnEmitterAtLocation(this, StrikeFx, FVector(Land.X, Land.Y, Out.player_z + 4.0), FRotator(90.0, 0.0, 0.0));
		}
	}
	if (FlashOff != 0 && Tick30 >= FlashOff)
	{
		FlashOff = 0;
		FlashMesh->SetVisibility(false);
		FlashLight->SetVisibility(false);
	}
	while (Echoes.Num() > 0 && Echoes[0].Tick <= Tick30)
	{
		// The same shot back off the buildings: late, lower, a third as loud.
		PlayAt(ShotCues[FMath::RandHelper(ShotCues.Num())], Echoes[0].At + FVector(0.0, 0.0, 600.0), 0.32f, Echoes[0].Pitch, true);
		Echoes.RemoveAt(0);
	}
	if (ScreamsLeft > 0 && Tick30 >= NextScreamTick)
	{
		static const TCHAR* const Cries[] = {
			TEXT("/Game/MaleCharVocLITE/Cues/Emotional_States/Scared/VOXMale_Scared_HA_MaleCharVoc_06_Cue"),
			TEXT("/Game/MaleCharVocLITE/Cues/Emotional_States/Scared/VOXMale_Scared_HA_MaleCharVoc_34_Cue"),
			TEXT("/Game/MaleCharVocLITE/Cues/Emotional_States/Scared/VOXMale_Scared_HA_MaleCharVoc_38_Cue"),
			TEXT("/Game/MaleCharVocLITE/Cues/Emotional_States/Scared/VOXMale_Scared_HA_MaleCharVoc_43_Cue"),
		};
		const FString Path = Cries[(4 - ScreamsLeft) % UE_ARRAY_COUNT(Cries)];
		if (USoundBase* Cry = LoadObject<USoundBase>(nullptr, *(Path + TEXT(".") + FPaths::GetBaseFilename(Path))))
		{
			// From someone in the crowd near the shooting, a different one each time; from nowhere if there's no one.
			const AgentPose* Who = nullptr;
			for (int32 i = 0, Seen = 0; i < Count; ++i)
			{
				const AgentPose& P = Poses[i];
				if (P.faction == STRINGER_FACTION_CROWD && (P.flags & STRINGER_AGENT_ACTIVE) && bGunPlaced
					&& FVector::Dist2D(FVector(P.x, P.y, 0.0), GunAt) < 4500.0 && Seen++ % 4 == (4 - ScreamsLeft) % 4)
				{
					Who = &P;
				}
			}
			if (Who)
			{
				PlayAt(Cry, FVector(Who->x, Who->y, Who->z + 160.0), 1.f, 1.f, true);
			}
			else
			{
				UGameplayStatics::PlaySound2D(this, Cry, 0.7f);
			}
		}
		--ScreamsLeft;
		NextScreamTick = Tick30 + 20;
	}
}

void AStringerPlayRunner::CaptureShot(uint32 ShotId, const InputFrame& In, const AgentPose* Poses, int32 Count)
{
	const FStringerSimBridge::FApi& Api = FStringerSimBridge::Get().GetApi();
	ShotResult S;
	if (Api.Shot(Sim, ShotId, &S) != STRINGER_OK)
	{
		UE_LOG(LogStringer, Error, TEXT("STRINGER %s: shot %u not readable: %s"), *Mode, ShotId, *FStringerSimBridge::Get().LastErrorText());
		return;
	}
	int32 Faction = -1;
	for (int32 i = 0; i < Count; ++i)
	{
		if (Poses[i].id == S.primary_agent)
		{
			Faction = Poses[i].faction;
		}
	}
	ShotFaction.Add(S.shot_id, Faction);
	// The picture is taken where the sim says the camera was; the hand and any pan carry on through the exposure.
	const int32 Den = FMath::Max(1, S.shutter_denom);
	const double Exposure = 1.0 / Den;
	const int32 Subs = FMath::Clamp<int32>(int32(FMath::RoundToDouble(240.0 / Den)), 1, 32);
	const FVector Pos(S.cam_x, S.cam_y, S.cam_z + EyeLift);
	const FRotator Base(S.pitch_md / 1000.0, S.yaw_md / 1000.0, In.roll_md / 1000.0);
	Capture->ConfigureLens(S.focal_mm, S.aperture_x10 / 10.f, S.focus_cm);
	for (int32 k = 0; k < Subs; ++k)
	{
		const double Dt = Exposure * (k + 0.5) / Subs;
		Puppets->Offset(Dt);
		Capture->SetWorldLocationAndRotation(Pos, Base + Vf.ExposureDelta(S, Dt));
		Capture->CaptureInto(Accum, k > 0);
	}
	Puppets->Offset(0.0);
	const FString Name = FString::Printf(TEXT("shot_%02u"), S.shot_id);
	Capture->WritePfm(OutDir / (Name + TEXT(".pfm")), Accum, 1.f / Subs);
	SaveText(FString::Printf(TEXT("{\"shot\":%s,\"capture\":{\"subframes\":%d,\"exposure_s\":%.6f,\"roll_md\":%d,\"width\":%d,\"height\":%d}}\n"),
		*ShotJson(S), Subs, Exposure, In.roll_md, Capture->Width, Capture->Height), OutDir / (Name + TEXT(".json")));
	UE_LOG(LogStringer, Display, TEXT("STRINGER %s: shot %u tick %u score %d (1/%d, %d sub-frames)"), *Mode, S.shot_id, S.tick, S.score, Den, Subs);
}

void AStringerPlayRunner::ViewfinderCheck(const InputFrame& In)
{
	// The plain viewfinder render (no film look) + where the camera is vs where the sim put the eye.
	AStringerPlayerPawn* Pawn = Photographer();
	const FString Png = OutDir / FString::Printf(TEXT("vf_t%05u.png"), Tick30);
	FScreenshotRequest::RequestScreenshot(Png, true, false);
	const FVector C = Pawn->Camera->GetComponentLocation();
	const FRotator R = Pawn->Camera->GetComponentRotation();
	CheckRows.Add(FString::Printf(TEXT("  {\"tick\":%u,\"png\":\"%s\",\"sim_eye\":[%d,%d,%d],\"sim_yaw_md\":%d,\"sim_pitch_md\":%d,\"roll_md\":%d,")
		TEXT("\"posture\":%u,\"level\":%u,\"cam\":[%.1f,%.1f,%.1f],\"cam_rot\":[%.3f,%.3f,%.3f],\"fov\":%.3f}"),
		Tick30, *FPaths::GetCleanFilename(Png), LastOut.player_x, LastOut.player_y, LastOut.player_z + AStringerPlayerPawn::EyeCm(LastOut.player_posture),
		LastOut.player_yaw_md, LastOut.player_pitch_md, In.roll_md, LastOut.player_posture, LastOut.player_level,
		C.X, C.Y, C.Z, R.Yaw, R.Pitch, R.Roll, Pawn->Camera->FieldOfView));
}

void AStringerPlayRunner::WriteOutputs()
{
	if (bWritten || !Sim)
	{
		return;
	}
	bWritten = true;
	const FStringerSimBridge::FApi& Api = FStringerSimBridge::Get().GetApi();
	TArray<ShotResult> Shots;
	for (uint32 Id = 0; Id < 256; ++Id)
	{
		ShotResult S;
		if (Api.Shot(Sim, Id, &S) != STRINGER_OK)
		{
			break;
		}
		Shots.Add(S);
	}
	FinalShots = Shots;
	const uint64 Hash = Api.Hash(Sim);

	// stringer_bench replay format: serde_json with sorted keys, no spaces, run-length frames, footer.
	FString Log = FString::Printf(TEXT("{\"abi\":%u,\"fields\":[\"move_x\",\"move_y\",\"yaw_md\",\"pitch_md\",\"focal_mm\",\"focus_cm\",")
		TEXT("\"aperture_x10\",\"shutter_denom\",\"iso\",\"posture\",\"shutter_press\",\"floor_action\",\"hide_spot\",\"roll_md\"],")
		TEXT("\"seed\":%llu,\"stringer_log\":1}\n"), STRINGER_ABI_VERSION, Seed);
	for (int32 i = 0; i < Inputs.Num();)
	{
		const FString F = FrameFields(Inputs[i]);
		int32 N = 1;
		while (i + N < Inputs.Num() && FrameFields(Inputs[i + N]) == F)
		{
			++N;
		}
		Log += FString::Printf(TEXT("{\"f\":%s,\"n\":%d}\n"), *F, N);
		i += N;
	}
	TArray<FString> Digests, Full;
	for (const ShotResult& S : Shots)
	{
		Digests.Add(ShotDigest(S));
		Full.Add(TEXT("  ") + ShotJson(S));
	}
	Log += FString::Printf(TEXT("{\"end\":{\"final_hash\":\"%016llx\",\"shots\":[%s],\"ticks\":%u}}\n"), Hash, *FString::Join(Digests, TEXT(",")), Tick30);
	SaveText(Log, OutDir / TEXT("input.jsonl"));
	SaveText(TEXT("[\n") + FString::Join(Full, TEXT(",\n")) + TEXT("\n]\n"), OutDir / TEXT("shots.json"));
	SaveText(FString::Printf(TEXT("{\"mode\":\"%s\",\"seed\":%llu,\"ticks\":%u,\"final_hash\":\"%016llx\",\"shots\":%d,\"frames_left\":%u,\"flags\":%u}\n"),
		*Mode, Seed, Tick30, Hash, Shots.Num(), LastOut.frames_left, LastOut.flags), OutDir / TEXT("result.json"));
	if (CheckRows.Num() > 0)
	{
		SaveText(TEXT("[\n") + FString::Join(CheckRows, TEXT(",\n")) + TEXT("\n]\n"), OutDir / TEXT("vf_check.json"));
	}
}

void AStringerPlayRunner::Finish(bool bOk, const FString& Detail)
{
	SetActorTickEnabled(false);
	WriteOutputs();
	const uint64 Hash = Sim ? FStringerSimBridge::Get().GetApi().Hash(Sim) : 0;
	Stringer::Finish(Mode, bOk, FString::Printf(TEXT("%s ticks=%u hash=%016llx frames_left=%u out=%s"), *Detail, Tick30, Hash,
		LastOut.frames_left, *OutDir));
}

void AStringerPlayRunner::TickBrief(AStringerPlayerController& Pc)
{
	// Before tick 0: no sim step, no input logged. Whatever is pressed here is drained, so it never reaches tick 0.
	const FStringerKbm K = Pc.TakeTick();
	const double Now = FPlatformTime::Seconds();
	if (BriefStart < 0.0)
	{
		BriefStart = Now;
		UE_LOG(LogStringer, Display, TEXT("STRINGER %s: brief \"%s\" (%s)"), *Mode, *Desk.Brief, *Desk.LeanId);
		if (GAgain > 0 && !bBot)
		{
			// The marks screen left the cursor out; the street takes the mouse back.
			Pc.SetInputMode(FInputModeGameOnly());
			Pc.bShowMouseCursor = false;
		}
	}
	if (bBot && BriefFrames == 1)
	{
		FScreenshotRequest::RequestScreenshot(OutDir / TEXT("ui_brief.png"), true, false);
	}
	if (bBot && ++BriefFrames == 3)
	{
		Pc.Inject(EKeys::SpaceBar, IE_Pressed);
		Pc.Inject(EKeys::SpaceBar, IE_Released);
	}
	const bool bTimeout = Now - BriefStart >= (bDeskOk ? Desk.BriefSeconds : 30.0);
	if (K.Pressed.Num() > 0 || bTimeout)
	{
		UE_LOG(LogStringer, Display, TEXT("STRINGER %s: brief dismissed (%s) after %.1f s"), *Mode, bTimeout ? TEXT("timeout") : TEXT("key"), Now - BriefStart);
		BriefHeld = K.Down;
		Phase = EPhase::Play;
	}
}

void AStringerPlayRunner::EnterPost(const FString& Why)
{
	// Everything the sim knows lands on disk first; the darkroom is post-sim and can't touch the log or the hash.
	WriteOutputs();
	Phase = EPhase::Post;
	PostWhy = Why;
	const bool bFlag = Stringer::Flag(TEXT("StringerDarkroom"));
	FString GateWhy;
	const bool bGate = UStringerDarkroom::GateUnlocked(GateWhy);
	UnlockWhy = bFlag ? FString(TEXT("flag")) : GateWhy;
	const bool bUnlocked = bFlag || bGate;
	TArray<UStringerDarkroom::FShot> Roll;
	for (const ShotResult& S : FinalShots)
	{
		UStringerDarkroom::FShot R;
		R.S = S;
		const int32* F = ShotFaction.Find(S.shot_id);
		R.Faction = F ? *F : -1;
		Roll.Add(R);
	}
	const bool bRollLost = (LastOut.flags & STRINGER_OUT_FILM_LOST) != 0;
	Darkroom = NewObject<UStringerDarkroom>(this);
	const FString Ending = Why.Contains(TEXT("extracted")) ? TEXT("You got back to the safehouse.") : Why.Contains(TEXT("hit")) ? TEXT("You were hit.")
		: Why.Contains(TEXT("escape")) ? TEXT("You left the street early.") : TEXT("The day is over.");
	Darkroom->SetEnding(Ending + (bRollLost ? FString(TEXT(" The film is gone.")) : FString::Printf(TEXT(" %d frames on the roll."), Roll.Num())));
	const bool bProofs = !bUnlocked && Stringer::Flag(TEXT("StringerProofs"));
	Darkroom->SetBotAgain(bBot && GAgain == 0 && Stringer::Flag(TEXT("StringerBotAgain")));
	Darkroom->Begin(OutDir, bDeskOk ? &Desk : nullptr, Roll, bRollLost, bUnlocked, bBot, bProofs);
	if (bProofs)
	{
		UE_LOG(LogStringer, Display, TEXT("STRINGER %s: day over (%s), darkroom locked (%s), the desk's marks on proofs, %d frames%s"), *Mode, *Why,
			*UnlockWhy, Roll.Num(), bRollLost ? TEXT(", roll lost") : TEXT(""));
	}
	else if (!bUnlocked)
	{
		UE_LOG(LogStringer, Display, TEXT("STRINGER %s: darkroom locked (%s): \"Roll sent to the darkroom. The darkroom opens after G0 is judged.\" %d frames on disk at %s"),
			*Mode, *UnlockWhy, Roll.Num(), *OutDir);
	}
	else
	{
		UE_LOG(LogStringer, Display, TEXT("STRINGER %s: day over (%s), darkroom open (%s), %d frames%s"), *Mode, *Why, *UnlockWhy, Roll.Num(),
			bRollLost ? TEXT(", roll lost") : TEXT(""));
	}
	if ((bUnlocked || bProofs) && !bBot)
	{
		if (AStringerPlayerController* Pc = Controller())
		{
			Pc->SetInputMode(FInputModeGameAndUI().SetHideCursorDuringCapture(false).SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock));
			Pc->bShowMouseCursor = true;
		}
	}
}

void AStringerPlayRunner::Again()
{
	// The day again without leaving the game: reload the level, and BeginPlay starts a fresh sim on the same seed.
	SetActorTickEnabled(false);
	++GAgain;
	UE_LOG(LogStringer, Display, TEXT("STRINGER %s: again (go %d) after %s, out=%s"), *Mode, GAgain + 1, *PostWhy, *OutDir);
	UGameplayStatics::OpenLevel(this, FName(*GetWorld()->GetOutermost()->GetName()));
}

void AStringerPlayRunner::TickPost(AStringerPlayerController& Pc)
{
	const FStringerKbm K = Pc.TakeTick();
	float Mx = -1.f, My = -1.f;
	if (!Pc.GetMousePosition(Mx, My))
	{
		Mx = My = -1.f;
	}
	if (Darkroom && Darkroom->Step(K, FVector2D(Mx, My)))
	{
		if (Darkroom->WantsAgain())
		{
			Again();
			return;
		}
		Finish(true, FString::Printf(TEXT("%s darkroom=%s unlock=%s"), *PostWhy, *Darkroom->Outcome(), *UnlockWhy));
	}
}

bool AStringerPlayRunner::DrawScreens(AHUD& Hud, float W, float H)
{
	if (Phase == EPhase::Post && Darkroom)
	{
		Darkroom->Draw(Hud, W, H);
		return true;
	}
	if (Phase != EPhase::Brief)
	{
		return false;
	}
	const FLinearColor Ink(0.92f, 0.90f, 0.84f, 1.f), Dim(0.52f, 0.50f, 0.47f, 1.f);
	Hud.DrawRect(FLinearColor(0.030f, 0.028f, 0.026f, 1.f), 0, 0, W, H);
	auto Center = [&](const FString& Text, float Y, const FLinearColor& C, UFont* Font, float Scale)
	{
		float Tw = 0.f, Th = 0.f;
		Hud.GetTextSize(Text, Tw, Th, Font, Scale);
		Hud.DrawText(Text, C, (W - Tw) * 0.5f, Y, Font, Scale);
	};
	// The brief comes over the wire: between two rules, typed on a letter at a time (all at once for the bot's screenshot).
	const FLinearColor Rule(0.20f, 0.19f, 0.18f, 1.f);
	Hud.DrawRect(Rule, W * 0.2f, H * 0.30f - 18.f, W * 0.6f, 1.f);
	Hud.DrawRect(Rule, W * 0.2f, H * 0.30f + 152.f, W * 0.6f, 1.f);
	Center(bDeskOk ? Desk.DeskName.ToUpper() : FString(TEXT("THE DESK")), H * 0.30f, Dim, UEngine::GetMediumFont(), 1.f);
	const FString Words = bDeskOk ? Desk.Brief : FString(TEXT("(desk01.json missing)"));
	const int32 Typed = bBot || BriefStart < 0.0 ? Words.Len() : FMath::Min(Words.Len(), int32((FPlatformTime::Seconds() - BriefStart) * 38.0));
	{
		// Laid out from where the whole line will sit, so the words don't slide as they arrive.
		float Tw = 0.f, Th = 0.f;
		Hud.GetTextSize(Words, Tw, Th, UEngine::GetLargeFont(), 1.4f);
		Hud.DrawText(Words.Left(Typed) + (Typed < Words.Len() ? TEXT("_") : TEXT("")), Ink, (W - Tw) * 0.5f, H * 0.30f + 50.f, UEngine::GetLargeFont(), 1.4f);
	}
	if (bDeskOk)
	{
		Center(Desk.LeanText, H * 0.30f + 120.f, Dim, UEngine::GetSmallFont(), 1.3f);
	}
	float KeyY = H * 0.30f + 170.f;
	for (const FString& Line : FStringerStreetHud::KeyLines())
	{
		Center(Line, KeyY, Dim, UEngine::GetSmallFont(), 1.15f);
		KeyY += 22.f;
	}
	const double Left = (bDeskOk ? Desk.BriefSeconds : 30.0) - (BriefStart < 0.0 ? 0.0 : FPlatformTime::Seconds() - BriefStart);
	Center(FString::Printf(TEXT("Any key to go out.   %d"), FMath::Max(0, FMath::CeilToInt(Left))), H - 60.f, Dim, UEngine::GetSmallFont(), 1.2f);
	return true;
}

void AStringerPlayRunner::EndPlay(const EEndPlayReason::Type Reason)
{
	WriteOutputs();    // window closed mid-run: the log still lands
	if (Sim)
	{
		FStringerSimBridge::Get().GetApi().Destroy(Sim);
		Sim = nullptr;
	}
	Super::EndPlay(Reason);
}

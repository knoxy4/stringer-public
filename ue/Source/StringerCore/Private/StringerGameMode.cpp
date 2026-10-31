#include "StringerGameMode.h"
#include "StringerCore.h"
#include "StringerSimBridge.h"
#include "Engine/World.h"
#include "GameFramework/HUD.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "Misc/EngineVersion.h"

AStringerGameMode::AStringerGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
}

void AStringerGameMode::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);
	if (Stringer::Flag(TEXT("StringerPlay")) || Stringer::Flag(TEXT("StringerPlayBot")))
	{
		// Core can't depend on Lens/World (they depend on Core): classes by name.
		if (UClass* Pc = LoadClass<APlayerController>(nullptr, TEXT("/Script/StringerLens.StringerPlayerController")))
		{
			PlayerControllerClass = Pc;
		}
		if (UClass* Pawn = LoadClass<APawn>(nullptr, TEXT("/Script/StringerWorld.StringerPlayerPawn")))
		{
			DefaultPawnClass = Pawn;
		}
		if (UClass* Hud = LoadClass<AHUD>(nullptr, TEXT("/Script/StringerLens.StringerHUD")))
		{
			HUDClass = Hud;
		}
	}
}

void AStringerGameMode::BeginPlay()
{
	Super::BeginPlay();
	if (Stringer::Flag(TEXT("StringerSelfTest")))
	{
		bSelfTest = true;
		UE_LOG(LogStringer, Display, TEXT("STRINGER selftest: engine %s"), *FEngineVersion::Current().ToString());
		FStringerSimBridge::Get().Load();
	}
	else if (Stringer::Flag(TEXT("StringerLookShots")))
	{
		SpawnLensRunner(TEXT("shots"));
	}
	else if (Stringer::Flag(TEXT("StringerLookClip")))
	{
		SpawnLensRunner(TEXT("clip"));
	}
	else if (Stringer::Flag(TEXT("StringerSimView")))
	{
		SpawnLensRunner(TEXT("simview"), TEXT("/Script/StringerLens.StringerSimViewRunner"));
	}
	else if (Stringer::Flag(TEXT("StringerPerfAudit")))
	{
		SpawnLensRunner(TEXT("perf"), TEXT("/Script/StringerLens.StringerPerfRunner"));
	}
	else if (Stringer::Flag(TEXT("StringerPlay")) || Stringer::Flag(TEXT("StringerPlayBot")))
	{
		SpawnLensRunner(TEXT("play"), TEXT("/Script/StringerLens.StringerPlayRunner"));
	}
}

void AStringerGameMode::SpawnLensRunner(const TCHAR* Mode, const TCHAR* ClassPath)
{
	// Core can't depend on Lens (Lens depends on Core), so the runner is found by name.
	UClass* RunnerClass = LoadClass<AActor>(nullptr, ClassPath);
	if (!RunnerClass)
	{
		Stringer::Finish(Mode, false, TEXT("reason=no_runner_class"));
		return;
	}
	FActorSpawnParameters Params;
	GetWorld()->SpawnActor<AActor>(RunnerClass, FTransform::Identity, Params);
}

void AStringerGameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bSelfTest && ++SelfTestFrames == 300)
	{
		// The same seed and idle inputs as `stringer_bench run --seed S --ticks T` must land on the same hash.
		FStringerSimBridge& Sim = FStringerSimBridge::Get();
		const uint64 Seed = FCString::Strtoui64(*Stringer::Arg(TEXT("StringerSimSeed"), TEXT("1")), nullptr, 10);
		const uint32 Ticks = FCString::Atoi(*Stringer::Arg(TEXT("StringerSimTicks"), TEXT("300")));
		const FString Expect = Stringer::Arg(TEXT("StringerExpectHash")).ToLower();
		FString Detail = TEXT("sim=absent");
		bool bOk = !Sim.WasRequired();
		if (Sim.IsLoaded())
		{
			const uint64 Hash = Sim.RunIdle(Seed, Ticks, Detail);
			bOk = Hash != 0 && (Expect.IsEmpty() || Expect == FString::Printf(TEXT("%016llx"), Hash));
			if (!Expect.IsEmpty())
			{
				Detail += FString::Printf(TEXT(" expect=%s match=%d"), *Expect, bOk ? 1 : 0);
			}
		}
		Stringer::Finish(TEXT("selftest"), bOk, FString::Printf(TEXT("frames=%d %s"), SelfTestFrames, *Detail));
	}
}

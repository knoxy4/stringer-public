#pragma once
#include "CoreMinimal.h"
#include "InputCoreTypes.h"
#include "stringer_abi.h"

class AStringerPlayerController;
class FStringerViewfinder;

// -StringerPlayBot: a scripted "player" for the headless test. It only does what a person at the keyboard can do:
// it reads the screen state (sim pose, viewfinder readout) and sends key and mouse events through
// AStringerPlayerController::Inject, i.e. the same InputKey path as real hardware. Not the bench oracle/cuebot.
// Script (seed 1, ~3 sim minutes): walk east down main street to a vantage, look around, then 8 frames of the
// checkpoint with posture, shutter, aperture, ISO, focal, focus and roll changes (one slow pan), then Escape.
class STRINGERLENS_API FStringerPlayBot
{
public:
	FStringerPlayBot();
	void Drive(uint32 Tick, const StepOut& Out, bool bHaveOut, const FStringerViewfinder& Vf, AStringerPlayerController& Pc);
	// G2 agent test: keep the day running until T (past the script's 3 minutes) and press M once when the
	// G2 prompt opens, holding it for two ticks like a key press.
	void StayUntil(uint32 T) { QuitAt = FMath::Max(QuitAt, T); }
	// Ticks at which the runner records a viewfinder check (screenshot + camera vs sim pose).
	const TArray<uint32>& CheckTicks() const { return Checks; }
	// -StringerBotTour instead of the script: burn the roll, walk to the tall building's door, up to the roof and back
	// down, home to the safehouse, Enter. Proves the keys and prompts a player finishes a day with. A wrong level is an error in the log.
	void StartTour();
	// True once per tour stop: the runner takes a viewfinder check there.
	bool TakeSnap() { const bool b = bSnap; bSnap = false; return b; }

private:
	struct FTourStop
	{
		FVector2D To;
		FKey Key;            // tapped on arrival, if any
		int32 WantLevel;     // where that key must land, -1 = don't check
		bool bSnap;
	};
	TArray<FTourStop> Tour;
	bool bTour = false;
	bool bSnap = false;
	bool bStopSnapped = false;
	int32 TourStop = 0;
	int32 ExpectLevel = -1;
	uint32 WaitUntil = 0;
	uint32 StopDeadline = 0;
	void DriveTour(uint32 Tick, const StepOut& Out, const FStringerViewfinder& Vf, AStringerPlayerController& Pc);

	struct FShot
	{
		uint32 Tick;
		uint8 Posture;
		int32 IShutter, IAperture, IIso, IFocal;
		double RollDeg;
		bool bPan;
	};
	TArray<FShot> Shots;
	TArray<uint32> Checks;
	TSet<FKey> Held;
	int32 NextShot = 0;
	uint32 ReleaseLmbAt = 0;
	uint32 NextTapAt = 0;
	bool bArrived = false;
	bool bRolling = false;
	uint32 QuitAt = 180 * STRINGER_TICK_HZ;
	uint32 MarkReleaseAt = 0;
	bool bMarked = false;

	void Hold(AStringerPlayerController& Pc, const FKey& K, bool bDown);
	void Tap(AStringerPlayerController& Pc, const FKey& K);
	void AimAt(AStringerPlayerController& Pc, const FStringerViewfinder& Vf, const StepOut& Out, const FVector& At, double YawBias);
	bool Adjust(AStringerPlayerController& Pc, const FStringerViewfinder& Vf, const FShot& S, const StepOut& Out, uint32 Tick);
};

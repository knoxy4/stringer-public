#include "StringerPlayBot.h"
#include "StringerCore.h"
#include "StringerPlayerController.h"
#include "StringerPlayerPawn.h"
#include "StringerViewfinder.h"

namespace
{
	constexpr uint32 Hz = STRINGER_TICK_HZ;
	const FVector2D Vantage(8600, 10850);           // main street, north side, west of the market crossing
	const FVector Checkpoint(10000, 10000, 140);    // data/map zones.checkpoint, chest height
	constexpr uint32 QuitTick = 180 * Hz;
}

FStringerPlayBot::FStringerPlayBot()
{
	// Tick, posture, shutter/aperture/ISO/focal ladder indices (see FStringerViewfinder), roll degrees, pan.
	Shots = {
		{ 35 * Hz,  STRINGER_POSTURE_STAND,  2, 5, 2, 1, 0.0, false },    // 1/30 f/8 ISO 400 35mm: handheld wander
		{ 50 * Hz,  STRINGER_POSTURE_STAND,  6, 3, 4, 1, 0.0, false },    // 1/500 f/4 ISO 1600
		{ 70 * Hz,  STRINGER_POSTURE_CROUCH, 4, 4, 3, 2, 0.0, false },    // 1/125 f/5.6 ISO 800 50mm
		{ 90 * Hz,  STRINGER_POSTURE_CROUCH, 3, 5, 3, 3, 8.0, false },    // 1/60 f/8 85mm, rolled 8 deg
		{ 115 * Hz, STRINGER_POSTURE_STAND,  5, 5, 2, 1, 0.0, false },    // 1/250 f/8 35mm, level again
		{ 130 * Hz, STRINGER_POSTURE_PRONE,  2, 2, 2, 1, 0.0, false },    // prone 1/30 f/2.8
		{ 150 * Hz, STRINGER_POSTURE_PRONE,  7, 1, 5, 2, 0.0, false },    // prone 1/1000 f/2 ISO 3200 50mm
		{ 170 * Hz, STRINGER_POSTURE_STAND,  1, 6, 1, 0, 0.0, true },     // 1/15 f/11 ISO 200 28mm, panning
	};
	Checks = { 10 * Hz, 40 * Hz, 95 * Hz, 135 * Hz };
}

void FStringerPlayBot::StartTour()
{
	const FKey None;
	const FVector2D Stairs(14100, 14100);    // data/map links
	Tour = {
		{ FVector2D(6000, 10000), None, -1, true },        // out of film, on the way
		{ FVector2D(13000, 11300), EKeys::V, 1, true },    // the door from the street
		{ Stairs, EKeys::V, 2, true },
		{ Stairs, EKeys::V, 3, false },
		{ Stairs, EKeys::V, 4, false },
		{ Stairs, EKeys::V, 5, true },                     // the ladder
		{ Stairs, EKeys::B, 4, true },                     // the roof
		{ Stairs, EKeys::B, 3, false },
		{ Stairs, EKeys::B, 2, false },
		{ Stairs, EKeys::B, 1, false },
		{ FVector2D(13000, 11700), EKeys::B, 0, true },    // the door from inside
		{ FVector2D(3500, 10600), None, -1, true },        // the gantry ahead
		{ FVector2D(1500, 10600), EKeys::Enter, -1, true },    // data/map zones.safehouse
	};
	bTour = true;
}

void FStringerPlayBot::DriveTour(uint32 Tick, const StepOut& Out, const FStringerViewfinder& Vf, AStringerPlayerController& Pc)
{
	if (Tick < WaitUntil)
	{
		return;
	}
	if (ExpectLevel >= 0)
	{
		if (Out.player_level != ExpectLevel)
		{
			UE_LOG(LogStringer, Error, TEXT("STRINGER playbot tour: stop %d wanted level %d, on %d"), TourStop - 1, ExpectLevel, Out.player_level);
		}
		ExpectLevel = -1;
	}
	if (Out.frames_left > 0)
	{
		Hold(Pc, EKeys::LeftMouseButton, !Held.Contains(EKeys::LeftMouseButton));
		StopDeadline = Tick + 60 * Hz;
		return;
	}
	Hold(Pc, EKeys::LeftMouseButton, false);
	if (TourStop >= Tour.Num())
	{
		return;
	}
	const FTourStop& S = Tour[TourStop];
	const FVector2D D = S.To - FVector2D(Out.player_x, Out.player_y);
	if (D.Size() >= 80.0 && Tick < StopDeadline)
	{
		const double E = FMath::UnwindDegrees(FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)) - Vf.AimYaw);
		Pc.Inject(EKeys::MouseX, IE_Axis, float(FMath::RoundToDouble(FMath::Clamp(E * 0.3 / Vf.Sens, -150.0, 150.0))));
		Hold(Pc, EKeys::W, FMath::Abs(E) < 30.0);
		return;
	}
	Hold(Pc, EKeys::W, false);
	if (D.Size() >= 80.0)
	{
		UE_LOG(LogStringer, Error, TEXT("STRINGER playbot tour: stop %d never reached, %.0f cm short"), TourStop, D.Size());
	}
	if (S.bSnap && !bStopSnapped)
	{
		bSnap = true;
		bStopSnapped = true;
		WaitUntil = Tick + 10;
		return;
	}
	if (S.Key.IsValid())
	{
		Tap(Pc, S.Key);
		ExpectLevel = S.WantLevel;
	}
	++TourStop;
	bStopSnapped = false;
	WaitUntil = Tick + 10;
	StopDeadline = Tick + 60 * Hz;
}

void FStringerPlayBot::Hold(AStringerPlayerController& Pc, const FKey& K, bool bDown)
{
	if (bDown != Held.Contains(K))
	{
		Pc.Inject(K, bDown ? IE_Pressed : IE_Released);
		if (bDown) { Held.Add(K); } else { Held.Remove(K); }
	}
}

void FStringerPlayBot::Tap(AStringerPlayerController& Pc, const FKey& K)
{
	Pc.Inject(K, IE_Pressed);
	Pc.Inject(K, IE_Released);
}

void FStringerPlayBot::AimAt(AStringerPlayerController& Pc, const FStringerViewfinder& Vf, const StepOut& Out, const FVector& At, double YawBias)
{
	const FVector Eye(Out.player_x, Out.player_y, Out.player_z + AStringerPlayerPawn::EyeCm(Vf.Posture));
	const FVector D = At - Eye;
	const double WantYaw = FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X)) + YawBias;
	const double WantPitch = FMath::RadiansToDegrees(FMath::Atan2(D.Z, FVector2D(D.X, D.Y).Size()));
	const double EYaw = FMath::UnwindDegrees(WantYaw - Vf.AimYaw);
	const double EPitch = WantPitch - Vf.AimPitch;
	// A hand on a mouse: proportional, capped, a little short of the target each tick (inertia does the rest).
	const double Cx = FMath::Clamp(EYaw * 0.3 / Vf.Sens, -150.0, 150.0);
	const double Cy = FMath::Clamp(EPitch * 0.3 / Vf.Sens, -150.0, 150.0);
	if (FMath::Abs(Cx) >= 0.5) { Pc.Inject(EKeys::MouseX, IE_Axis, float(FMath::RoundToDouble(Cx))); }
	if (FMath::Abs(Cy) >= 0.5) { Pc.Inject(EKeys::MouseY, IE_Axis, float(FMath::RoundToDouble(Cy))); }
}

bool FStringerPlayBot::Adjust(AStringerPlayerController& Pc, const FStringerViewfinder& Vf, const FShot& S, const StepOut& Out, uint32 Tick)
{
	// One control change every 4 ticks, read back off the viewfinder like a person watching the HUD. True = settled.
	const FVector Eye(Out.player_x, Out.player_y, Out.player_z);
	const double Dist = FVector::Dist(Eye, Checkpoint);
	const TArray<int32>& F = FStringerViewfinder::Focuses();
	int32 WantFocus = 0;
	for (int32 i = 1; i < F.Num(); ++i)
	{
		if (FMath::Abs(F[i] - Dist) < FMath::Abs(F[WantFocus] - Dist)) { WantFocus = i; }
	}
	const bool bRollOk = FMath::Abs(Vf.Roll - S.RollDeg) < 0.3;
	bRolling = !bRollOk;
	if (!bRollOk)
	{
		Hold(Pc, EKeys::LeftAlt, true);
		Pc.Inject(EKeys::MouseX, IE_Axis, float(FMath::Clamp(FMath::RoundToDouble((S.RollDeg - Vf.Roll) * 0.5 / Vf.Sens), -40.0, 40.0)));
		return false;
	}
	Hold(Pc, EKeys::LeftAlt, false);
	if (Tick < NextTapAt)
	{
		return false;
	}
	NextTapAt = Tick + 4;
	if (Vf.Posture != S.Posture)
	{
		// C toggles crouch, Z toggles prone; from prone to crouch is Z then C.
		Tap(Pc, S.Posture == STRINGER_POSTURE_CROUCH ? (Vf.Posture == STRINGER_POSTURE_PRONE ? EKeys::Z : EKeys::C)
			: S.Posture == STRINGER_POSTURE_PRONE ? EKeys::Z : (Vf.Posture == STRINGER_POSTURE_CROUCH ? EKeys::C : EKeys::Z));
	}
	else if (Vf.IShutter != S.IShutter) { Tap(Pc, Vf.IShutter < S.IShutter ? EKeys::R : EKeys::F); }
	else if (Vf.IAperture != S.IAperture) { Tap(Pc, Vf.IAperture < S.IAperture ? EKeys::E : EKeys::Q); }
	else if (Vf.IIso != S.IIso) { Tap(Pc, Vf.IIso < S.IIso ? EKeys::T : EKeys::G); }
	else if (Vf.IFocal != S.IFocal) { Tap(Pc, Vf.IFocal < S.IFocal ? EKeys::RightBracket : EKeys::LeftBracket); }
	else if (Vf.IFocus != WantFocus) { Tap(Pc, Vf.IFocus < WantFocus ? EKeys::MouseScrollUp : EKeys::MouseScrollDown); }
	else { NextTapAt = Tick; return true; }
	return false;
}

void FStringerPlayBot::Drive(uint32 Tick, const StepOut& Out, bool bHaveOut, const FStringerViewfinder& Vf, AStringerPlayerController& Pc)
{
	if (!bHaveOut || Tick < Hz)
	{
		return;
	}
	if (bTour)
	{
		DriveTour(Tick, Out, Vf, Pc);
		return;
	}
	// Holds the map across the 40 s check, so its vf_t screenshot shows it. Tab never reaches the InputFrame.
	Hold(Pc, EKeys::Tab, Tick + 5 >= 40 * Hz && Tick <= 40 * Hz + 5);
	if (Tick >= QuitAt)
	{
		Hold(Pc, EKeys::LeftMouseButton, false);
		Tap(Pc, EKeys::Escape);
		return;
	}
	if (MarkReleaseAt && Tick >= MarkReleaseAt)
	{
		Hold(Pc, EKeys::M, false);
		MarkReleaseAt = 0;
	}
	if (!bMarked && (Out.flags & STRINGER_OUT_G2_PROMPT))
	{
		Hold(Pc, EKeys::M, true);
		MarkReleaseAt = Tick + 2;
		bMarked = true;
	}
	if (Tick >= QuitTick)
	{
		return;
	}
	if (ReleaseLmbAt && Tick >= ReleaseLmbAt)
	{
		Hold(Pc, EKeys::LeftMouseButton, false);
		ReleaseLmbAt = 0;
	}

	// 1. Walk to the vantage: steer with the mouse, W while roughly facing it.
	if (!bArrived)
	{
		const FVector2D D = Vantage - FVector2D(Out.player_x, Out.player_y);
		if (D.Size() < 120.0 || Tick > 60 * Hz)
		{
			bArrived = true;
			Hold(Pc, EKeys::W, false);
		}
		else
		{
			const double WantYaw = FMath::RadiansToDegrees(FMath::Atan2(D.Y, D.X));
			const double E = FMath::UnwindDegrees(WantYaw - Vf.AimYaw);
			Pc.Inject(EKeys::MouseX, IE_Axis, float(FMath::RoundToDouble(FMath::Clamp(E * 0.3 / Vf.Sens, -150.0, 150.0))));
			Hold(Pc, EKeys::W, FMath::Abs(E) < 30.0);
			return;
		}
	}

	if (NextShot >= Shots.Num())
	{
		AimAt(Pc, Vf, Out, Checkpoint, 0.0);
		return;
	}
	const FShot& S = Shots[NextShot];
	const uint32 Prep = 8 * Hz;
	if (Tick + Prep < S.Tick)
	{
		// 2. Between frames: look around the street (a slow sweep either side of the checkpoint, a glance up).
		const double Phase = Tick / double(Hz);
		const double Bias = 35.0 * FMath::Sin(2.0 * PI * Phase / 12.0);
		AimAt(Pc, Vf, Out, Checkpoint + FVector(0, 0, 250.0 * FMath::Max(0.0, FMath::Sin(2.0 * PI * Phase / 17.0))), Bias);
		return;
	}
	// 3. Set up the frame, aim, fire on the planned tick (the pan shot swings through the subject instead).
	const bool bSettled = Adjust(Pc, Vf, S, Out, Tick);
	if (S.bPan && Tick + 7 >= S.Tick)
	{
		Pc.Inject(EKeys::MouseX, IE_Axis, 25.f);
	}
	else if (!bRolling)    // while Alt is held the mouse rolls; aim again once level
	{
		AimAt(Pc, Vf, Out, Checkpoint, S.bPan ? -12.0 : 0.0);
	}
	if (Tick >= S.Tick && (bSettled || Tick >= S.Tick + 2 * Hz))
	{
		Hold(Pc, EKeys::LeftMouseButton, true);
		ReleaseLmbAt = Tick + 3;
		++NextShot;
	}
}

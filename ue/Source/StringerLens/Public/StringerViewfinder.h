#pragma once
#include "CoreMinimal.h"
#include "InputCoreTypes.h"
#include "stringer_abi.h"

// KBM events gathered between two sim ticks (filled by AStringerPlayerController::InputKey, real or synthetic).
struct FStringerKbm
{
	TSet<FKey> Down;          // held now
	TArray<FKey> Pressed;     // went down since the last tick (a tap shorter than a tick still counts)
	double MouseX = 0.0;      // raw counts since the last tick, + = right
	double MouseY = 0.0;      // + = up

	bool Held(const FKey& K) const { return Down.Contains(K) || Pressed.Contains(K); }
};

// Viewfinder controls (D14, D16): turns one tick of KBM into an integer InputFrame. Mouse look has inertia; hand sway
// is added on top, scaled by posture and shutter time, so a slow handheld frame wanders and 1/500 holds still.
// Everything is float only up to the moment it is quantized into ABI units; the log records what the sim got.
class STRINGERLENS_API FStringerViewfinder
{
public:
	static const TArray<int32>& Shutters();    // 1/N s
	static const TArray<int32>& Apertures();   // f-number x10
	static const TArray<int32>& Isos();
	static const TArray<int32>& Focals();      // mm
	static const TArray<int32>& Focuses();     // cm (last = ~infinity)

	int32 IShutter = 5;      // 1/250
	int32 IAperture = 5;     // f/8
	int32 IIso = 2;          // 400
	int32 IFocal = 1;        // 35 mm
	int32 IFocus = 8;        // 10 m
	uint8 Posture = STRINGER_POSTURE_STAND;
	uint8 Hide = STRINGER_HIDE_BOOT;

	double Sens = 0.07;      // degrees per mouse count
	double Alpha = 0.5;      // inertia: share of the new mouse rate taken per tick
	double AimYaw = 0.0;     // degrees, before sway
	double AimPitch = 0.0;
	double Roll = 0.0;
	double VelYaw = 0.0;     // degrees per tick
	double VelPitch = 0.0;

	InputFrame Build(uint32 Tick, const FStringerKbm& K);

	int32 Shutter() const { return Shutters()[IShutter]; }
	int32 Aperture() const { return Apertures()[IAperture]; }
	int32 Iso() const { return Isos()[IIso]; }
	int32 Focal() const { return Focals()[IFocal]; }
	int32 Focus() const { return Focuses()[IFocus]; }

	// Sway amplitude in degrees for the current posture and shutter.
	double SwayAmp() const;
	// Sway offset (pitch, yaw, roll degrees) at T seconds of sim time.
	FRotator SwayAt(double T) const;
	// Rotation delta Dt seconds into a shot's exposure, built from the scorer's own numbers (D27):
	// - the pan at ShotResult.yaw_rate_md_s
	// - plus a straight handheld smear whose length on the negative is ShotResult.shake_um, spread evenly across
	//   the exposure; the sway only picks its direction
	// The photograph therefore carries exactly the blur its score assumed. The viewfinder's wander (SwayAt, D16)
	// stays as it is.
	FRotator ExposureDelta(const ShotResult& S, double Dt) const;
};

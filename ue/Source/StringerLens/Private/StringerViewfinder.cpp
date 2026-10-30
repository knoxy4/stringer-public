#include "StringerViewfinder.h"
#include "StringerLensCapture.h"

const TArray<int32>& FStringerViewfinder::Shutters() { static const TArray<int32> V = { 8, 15, 30, 60, 125, 250, 500, 1000, 2000 }; return V; }
const TArray<int32>& FStringerViewfinder::Apertures() { static const TArray<int32> V = { 14, 20, 28, 40, 56, 80, 110, 160, 220 }; return V; }
const TArray<int32>& FStringerViewfinder::Isos() { static const TArray<int32> V = { 100, 200, 400, 800, 1600, 3200, 6400 }; return V; }
const TArray<int32>& FStringerViewfinder::Focals() { static const TArray<int32> V = { 28, 35, 50, 85 }; return V; }
const TArray<int32>& FStringerViewfinder::Focuses()
{
	static const TArray<int32> V = { 50, 70, 100, 150, 200, 300, 500, 700, 1000, 1500, 2000, 3000, 5000, 10000, 100000 };
	return V;
}

namespace
{
	void Step(int32& I, int32 D, int32 Num) { I = FMath::Clamp(I + D, 0, Num - 1); }
	int32 Md(double Deg) { return int32(FMath::RoundToInt64(Deg * 1000.0)); }
}

double FStringerViewfinder::SwayAmp() const
{
	// Standing 1/30 wanders ~0.55 deg; crouch and prone brace it; amplitude falls as (30/N)^0.75 with shutter 1/N.
	static const double ByPosture[3] = { 0.55, 0.32, 0.12 };
	const double Shut = FMath::Clamp(FMath::Pow(30.0 / Shutter(), 0.75), 0.04, 2.5);
	return ByPosture[FMath::Min<uint8>(Posture, STRINGER_POSTURE_PRONE)] * Shut;
}

FRotator FStringerViewfinder::SwayAt(double T) const
{
	return UStringerLensCapture::Shake(T, 7, float(SwayAmp()));
}

FRotator FStringerViewfinder::ExposureDelta(const ShotResult& S, double Dt) const
{
	const double Exposure = 1.0 / FMath::Max(1, S.shutter_denom);
	const double T = S.tick / double(STRINGER_TICK_HZ);
	const FRotator Way = SwayAt(T + Exposure) - SwayAt(T);
	double Dp = Way.Pitch, Dy = Way.Yaw;
	const double Len = FMath::Sqrt(Dp * Dp + Dy * Dy);
	if (Len < 1e-9)
	{
		Dp = 0.6;
		Dy = 0.8;
	}
	else
	{
		Dp /= Len;
		Dy /= Len;
	}
	const double SmearDeg = FMath::RadiansToDegrees(S.shake_um / (FMath::Max(1, S.focal_mm) * 1000.0));
	const double F = FMath::Clamp(Dt / Exposure, 0.0, 1.0);
	return FRotator(Dp * SmearDeg * F, S.yaw_rate_md_s / 1000.0 * Dt + Dy * SmearDeg * F, 0.0);
}

InputFrame FStringerViewfinder::Build(uint32 Tick, const FStringerKbm& K)
{
	for (const FKey& P : K.Pressed)
	{
		if (P == EKeys::C) { Posture = Posture == STRINGER_POSTURE_CROUCH ? STRINGER_POSTURE_STAND : STRINGER_POSTURE_CROUCH; }
		else if (P == EKeys::Z) { Posture = Posture == STRINGER_POSTURE_PRONE ? STRINGER_POSTURE_STAND : STRINGER_POSTURE_PRONE; }
		else if (P == EKeys::Q) { Step(IAperture, -1, Apertures().Num()); }
		else if (P == EKeys::E) { Step(IAperture, +1, Apertures().Num()); }
		else if (P == EKeys::R) { Step(IShutter, +1, Shutters().Num()); }
		else if (P == EKeys::F) { Step(IShutter, -1, Shutters().Num()); }
		else if (P == EKeys::T) { Step(IIso, +1, Isos().Num()); }
		else if (P == EKeys::G) { Step(IIso, -1, Isos().Num()); }
		else if (P == EKeys::MouseScrollUp) { Step(IFocus, +1, Focuses().Num()); }
		else if (P == EKeys::MouseScrollDown) { Step(IFocus, -1, Focuses().Num()); }
		else if (P == EKeys::LeftBracket) { Step(IFocal, -1, Focals().Num()); }
		else if (P == EKeys::RightBracket) { Step(IFocal, +1, Focals().Num()); }
		else if (P == EKeys::H) { Hide = uint8((Hide + 1) % 3); }
	}

	double Mx = K.MouseX * Sens;
	double My = K.MouseY * Sens;
	if (K.Held(EKeys::LeftAlt) || K.Held(EKeys::RightAlt))
	{
		Roll = FMath::Clamp(Roll + Mx, -45.0, 45.0);    // hold Alt: mouse X rolls instead of turning
		Mx = 0.0;
		My = 0.0;
	}
	VelYaw += (Mx - VelYaw) * Alpha;
	VelPitch += (My - VelPitch) * Alpha;
	AimYaw = FMath::UnwindDegrees(AimYaw + VelYaw);
	AimPitch = FMath::Clamp(AimPitch + VelPitch, -85.0, 85.0);
	const FRotator Sway = SwayAt(Tick / double(STRINGER_TICK_HZ));

	InputFrame F;
	FMemory::Memzero(F);
	F.tick = Tick;
	F.move_x = (K.Held(EKeys::D) ? 1000 : 0) - (K.Held(EKeys::A) ? 1000 : 0);
	F.move_y = (K.Held(EKeys::W) ? 1000 : 0) - (K.Held(EKeys::S) ? 1000 : 0);
	F.yaw_md = Md(FMath::UnwindDegrees(AimYaw + Sway.Yaw));
	F.pitch_md = Md(FMath::Clamp(AimPitch + Sway.Pitch, -89.0, 89.0));
	F.roll_md = Md(FMath::Clamp(Roll + Sway.Roll, -90.0, 90.0));
	F.focal_mm = Focal();
	F.focus_cm = Focus();
	F.aperture_x10 = Aperture();
	F.shutter_denom = Shutter();
	F.iso = Iso();
	F.posture = Posture;
	F.shutter_press = K.Held(EKeys::LeftMouseButton) ? 1 : 0;
	F.floor_action = K.Held(EKeys::V) ? STRINGER_FLOOR_UP : K.Held(EKeys::B) ? STRINGER_FLOOR_DOWN
		: K.Held(EKeys::Enter) ? STRINGER_FLOOR_EXTRACT : K.Held(EKeys::M) ? STRINGER_FLOOR_MARK : STRINGER_FLOOR_NONE;
	F.hide_spot = Hide;
	return F;
}

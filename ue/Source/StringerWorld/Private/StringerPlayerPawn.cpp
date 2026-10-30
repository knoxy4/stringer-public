#include "StringerPlayerPawn.h"
#include "Camera/CameraComponent.h"

AStringerPlayerPawn::AStringerPlayerPawn()
{
	PrimaryActorTick.bCanEverTick = false;
	bUseControllerRotationYaw = false;     // the controller's rotation must never override the sim pose
	bUseControllerRotationPitch = false;
	bUseControllerRotationRoll = false;
	SetActorEnableCollision(false);
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	RootComponent = Camera;
	Camera->bUsePawnControlRotation = false;
	Camera->bConstrainAspectRatio = true;
	Camera->AspectRatio = 1.5f;
	FPostProcessSettings& PP = Camera->PostProcessSettings;
	PP.bOverride_DepthOfFieldSensorWidth = true;
	PP.DepthOfFieldSensorWidth = 36.f;
	PP.bOverride_MotionBlurAmount = true;
	PP.MotionBlurAmount = 0.f;
	Camera->PostProcessBlendWeight = 1.f;
}

int32 AStringerPlayerPawn::EyeCm(uint8 Posture)
{
	static const int32 Eye[3] = { 165, 100, 30 };
	return Eye[FMath::Min<uint8>(Posture, STRINGER_POSTURE_PRONE)];
}

void AStringerPlayerPawn::ApplySim(const StepOut& Out, int32 RollMd)
{
	const FVector Eye(Out.player_x, Out.player_y, Out.player_z + EyeCm(Out.player_posture));
	const FRotator Rot(Out.player_pitch_md / 1000.0, Out.player_yaw_md / 1000.0, RollMd / 1000.0);
	SetActorLocationAndRotation(Eye, Rot);
}

void AStringerPlayerPawn::SetLens(int32 FocalMm, int32 ApertureX10, int32 FocusCm)
{
	Camera->SetFieldOfView(FMath::RadiansToDegrees(2.f * FMath::Atan(36.f / (2.f * FocalMm))));
	FPostProcessSettings& PP = Camera->PostProcessSettings;
	PP.bOverride_DepthOfFieldFstop = true;
	PP.DepthOfFieldFstop = ApertureX10 / 10.f;
	PP.bOverride_DepthOfFieldFocalDistance = true;
	PP.DepthOfFieldFocalDistance = FocusCm;
}

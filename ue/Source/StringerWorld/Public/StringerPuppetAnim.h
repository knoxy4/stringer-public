#pragma once
#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "StringerPuppetAnim.generated.h"

class UAnimSequence;

// What the worker thread needs to pose one body: two clips and how far between them, and where the head turns.
USTRUCT()
struct FStringerPuppetAnimProxy : public FAnimInstanceProxy
{
	GENERATED_BODY()

	FStringerPuppetAnimProxy() = default;
	explicit FStringerPuppetAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}

	const UAnimSequence* Now = nullptr;
	const UAnimSequence* Was = nullptr;
	double NowTime = 0.0;
	double WasTime = 0.0;
	bool bNowLoop = true;
	bool bWasLoop = true;
	float WasWeight = 0.f;       // 1 = all the old clip, 0 = all the new one
	float HeadYaw = 0.f;         // degrees, + = to the figure's left
	float HeadPitch = 0.f;       // degrees, + = up
	FTransform GunInHand;        // the rifle relative to hand_r
	FTransform SupportInGun;     // where hand_l holds it, relative to the rifle
	TArray<TPair<FName, FQuat>> SupportFingers;     // the left hand's finger rotations on the handguard
	float SupportAlpha = 0.f;    // 0 = the clip's own left arm, 1 = on the handguard

protected:
	virtual void PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds) override;
	virtual bool Evaluate(FPoseContext& Output) override;
};

// A sim puppet's body (D53): plays one clip like the single-node player did, but crossfades into the next one, keeps a
// walk's stride in step with the speed the sim moves the figure at, and turns the head toward a point in the world.
// Cosmetic only: the sim never hears of it. The G0 street's walkers don't use it and still play single clips.
UCLASS(Transient, NotBlueprintable)
class STRINGERWORLD_API UStringerPuppetAnim : public UAnimInstance
{
	GENERATED_BODY()

public:
	// Same meaning as AStringerLookWalker::SetClip. Blend = seconds to cross from the clip playing now.
	void Play(UAnimSequence* Clip, bool bLooping, float Rate, float StartSec, bool bFrozen, float Blend);
	// cm/s the figure is being moved at; a clip with a stride of its own plays faster or slower to match.
	void SetGroundSpeed(float CmPerSec) { GroundSpeed = CmPerSec; }
	// Turn the head toward this point, as far as a neck goes. bLook false lets it come back.
	void LookAt(bool bLook, const FVector& World) { bLooking = bLook; LookPoint = World; }
	// The rifle in the right hand, and the left hand's grip on it (D73): from the aiming clip, so every clip holds it alike.
	void HoldRifle(const FTransform& InGunInHand, const FTransform& InSupportInGun, TArray<TPair<FName, FQuat>>&& InFingers);
	// Put the left hand on the rifle's handguard, or give the arm back to the clip. Eases either way.
	void SetSupportHand(bool bOn) { bSupportWanted = bOn; }

	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

protected:
	virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FStringerPuppetAnimProxy(this); }

private:
	friend struct FStringerPuppetAnimProxy;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Now;

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> Was;

	double NowTime = 0.0;
	double WasTime = 0.0;
	float NowRate = 1.f;
	float WasRate = 1.f;
	bool bNowLoop = true;
	bool bWasLoop = true;
	float NowStride = 0.f;       // cm/s the clip itself walks at; 0 = it stands
	float BlendLeft = 0.f;
	float BlendTotal = 0.f;
	float GroundSpeed = 0.f;
	bool bLooking = false;
	FVector LookPoint = FVector::ZeroVector;
	float HeadYaw = 0.f;
	float HeadPitch = 0.f;
	bool bHasRifle = false;
	bool bSupportWanted = false;
	float SupportAlpha = 0.f;
	FTransform GunInHand;
	FTransform SupportInGun;
	TArray<TPair<FName, FQuat>> SupportFingers;
};

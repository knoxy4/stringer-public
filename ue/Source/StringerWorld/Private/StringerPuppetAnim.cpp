#include "StringerPuppetAnim.h"
#include "Animation/AnimNodeBase.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimationPoseData.h"
#include "AnimationRuntime.h"
#include "BoneContainer.h"
#include "Components/SkeletalMeshComponent.h"
#include "TwoBoneIK.h"

namespace
{
	double Advance(double T, double Dt, double Len, bool bLoop)
	{
		T += Dt;
		if (Len <= UE_KINDA_SMALL_NUMBER)
		{
			return 0.0;
		}
		return bLoop ? FMath::Fmod(T, Len) : FMath::Min(T, Len);
	}
}

void UStringerPuppetAnim::Play(UAnimSequence* Clip, bool bLooping, float Rate, float StartSec, bool bFrozen, float Blend)
{
	if (!Clip)
	{
		return;
	}
	if (Now && Blend > 0.f)
	{
		Was = Now;
		WasTime = NowTime;
		WasRate = NowRate;
		bWasLoop = bNowLoop;
		BlendLeft = BlendTotal = Blend;
	}
	else
	{
		Was = nullptr;
		BlendLeft = BlendTotal = 0.f;
	}
	Now = Clip;
	bNowLoop = bLooping && !bFrozen;
	NowRate = bFrozen ? 0.f : Rate;
	NowTime = FMath::Clamp<double>(StartSec, 0.0, Clip->GetPlayLength());
	// A clip that travels says how fast: root motion over its length. One that stays put has no stride to match.
	const double Len = Clip->GetPlayLength();
	const FVector Travel = Len > 0.1 ? Clip->ExtractRootMotionFromRange(0.0, Len, FAnimExtractContext()).GetTranslation() : FVector::ZeroVector;
	NowStride = bNowLoop ? float(Travel.Size2D() / FMath::Max(Len, 0.1)) : 0.f;
}

void UStringerPuppetAnim::HoldRifle(const FTransform& InGunInHand, const FTransform& InSupportInGun, TArray<TPair<FName, FQuat>>&& InFingers)
{
	bHasRifle = true;
	GunInHand = InGunInHand;
	SupportInGun = InSupportInGun;
	SupportFingers = MoveTemp(InFingers);
}

void UStringerPuppetAnim::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	SupportAlpha = FMath::Clamp(SupportAlpha + DeltaSeconds * ((bHasRifle && bSupportWanted) ? 4.f : -4.f), 0.f, 1.f);
	if (Now)
	{
		// Feet in step with the ground: within reason, so a shove from the crowd doesn't make anyone moonwalk or sprint.
		const float Match = NowStride > 30.f && GroundSpeed > 20.f ? FMath::Clamp(GroundSpeed / NowStride, 0.6f, 1.5f) : 1.f;
		NowTime = Advance(NowTime, DeltaSeconds * NowRate * Match, Now->GetPlayLength(), bNowLoop);
	}
	if (Was)
	{
		WasTime = Advance(WasTime, DeltaSeconds * WasRate, Was->GetPlayLength(), bWasLoop);
		BlendLeft -= DeltaSeconds;
		if (BlendLeft <= 0.f)
		{
			Was = nullptr;
		}
	}
	// The head: toward the point, in the figure's own frame, no further than a neck turns, and not snapping.
	float WantYaw = 0.f, WantPitch = 0.f;
	if (const USkeletalMeshComponent* Body = GetSkelMeshComponent(); Body && bLooking)
	{
		const AActor* Owner = Body->GetOwner();
		const AActor* Walker = Owner ? Owner->GetAttachParentActor() : nullptr;
		const FTransform Frame = Walker ? Walker->GetActorTransform() : Body->GetComponentTransform();
		const FVector Local = Frame.InverseTransformPosition(LookPoint) - FVector(0.0, 0.0, 160.0);
		const float Yaw = float(FMath::RadiansToDegrees(FMath::Atan2(Local.Y, Local.X)));
		if (FMath::Abs(Yaw) < 115.f)    // behind you: nobody's neck does that, look ahead instead
		{
			WantYaw = FMath::Clamp(Yaw, -65.f, 65.f);
			WantPitch = FMath::Clamp(float(FMath::RadiansToDegrees(FMath::Atan2(Local.Z, FMath::Max(Local.Size2D(), 1.0)))), -25.f, 25.f);
		}
	}
	const float Ease = 1.f - FMath::Exp(-DeltaSeconds * 5.f);
	HeadYaw += (WantYaw - HeadYaw) * Ease;
	HeadPitch += (WantPitch - HeadPitch) * Ease;
}

void FStringerPuppetAnimProxy::PreUpdate(UAnimInstance* InAnimInstance, float DeltaSeconds)
{
	FAnimInstanceProxy::PreUpdate(InAnimInstance, DeltaSeconds);
	const UStringerPuppetAnim* A = CastChecked<UStringerPuppetAnim>(InAnimInstance);
	Now = A->Now;
	Was = A->Was;
	NowTime = A->NowTime;
	WasTime = A->WasTime;
	bNowLoop = A->bNowLoop;
	bWasLoop = A->bWasLoop;
	// Ease in and out across the blend rather than a straight ramp.
	const float Left = A->BlendTotal > 0.f ? FMath::Clamp(A->BlendLeft / A->BlendTotal, 0.f, 1.f) : 0.f;
	WasWeight = A->Was ? Left * Left * (3.f - 2.f * Left) : 0.f;
	HeadYaw = A->HeadYaw;
	HeadPitch = A->HeadPitch;
	SupportAlpha = A->SupportAlpha;
	if (SupportAlpha > 0.f)
	{
		GunInHand = A->GunInHand;
		SupportInGun = A->SupportInGun;
		SupportFingers = A->SupportFingers;
	}
}

bool FStringerPuppetAnimProxy::Evaluate(FPoseContext& Output)
{
	if (!Now)
	{
		Output.ResetToRefPose();
		return true;
	}
	FAnimationPoseData Out(Output);
	Now->GetAnimationPose(Out, FAnimExtractContext(NowTime, Now->HasRootMotion(), {}, bNowLoop));
	if (Was && WasWeight > 0.001f)
	{
		FPoseContext Old(Output);
		FAnimationPoseData OldData(Old);
		Was->GetAnimationPose(OldData, FAnimExtractContext(WasTime, Was->HasRootMotion(), {}, bWasLoop));
		FAnimationRuntime::BlendTwoPosesTogetherInPlace(Out, OldData, 1.f - WasWeight);
	}
	if (FMath::Abs(HeadYaw) > 0.2f || FMath::Abs(HeadPitch) > 0.2f)
	{
		// Shared between the two neck bones and the head. On this skeleton a spine bone's X runs up it and Y points
		// forward, so a turn is about X and a nod about Z.
		static const FName Bones[] = { TEXT("neck_01"), TEXT("neck_02"), TEXT("head") };
		const FBoneContainer& Required = Output.Pose.GetBoneContainer();
		const FQuat Turn = FQuat(FVector::XAxisVector, FMath::DegreesToRadians(HeadYaw / 3.f)) * FQuat(FVector::ZAxisVector, FMath::DegreesToRadians(HeadPitch / 3.f));
		for (const FName& Bone : Bones)
		{
			const int32 MeshIndex = Required.GetPoseBoneIndexForBoneName(Bone);
			if (MeshIndex == INDEX_NONE)
			{
				continue;
			}
			const FCompactPoseBoneIndex Index = Required.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIndex));
			if (Output.Pose.IsValidIndex(Index))
			{
				FTransform& T = Output.Pose[Index];
				T.SetRotation((T.GetRotation() * Turn).GetNormalized());
			}
		}
	}
	if (SupportAlpha > 0.01f)
	{
		// The left hand on the handguard: the fingers closed as in the aiming clip, then the arm reaches with two-bone IK.
		const FBoneContainer& Required = Output.Pose.GetBoneContainer();
		auto Index = [&Required, &Output](const FName Bone)
		{
			const int32 MeshIndex = Required.GetPoseBoneIndexForBoneName(Bone);
			const FCompactPoseBoneIndex I = MeshIndex == INDEX_NONE ? FCompactPoseBoneIndex(INDEX_NONE) : Required.MakeCompactPoseIndex(FMeshPoseBoneIndex(MeshIndex));
			return Output.Pose.IsValidIndex(I) ? I : FCompactPoseBoneIndex(INDEX_NONE);
		};
		// The aiming clip's left fingers lie open, so they take the right hand's grip where the bone has a twin: the
		// skeleton mirrors its sides, so the same local rotation closes the left hand the same way.
		for (const TPair<FName, FQuat>& F : SupportFingers)
		{
			const FCompactPoseBoneIndex I = Index(F.Key);
			if (I.IsValid())
			{
				FString Twin = F.Key.ToString();
				const FCompactPoseBoneIndex J = Twin.EndsWith(TEXT("_l")) ? Index(FName(*(Twin.LeftChop(2) + TEXT("_r")))) : FCompactPoseBoneIndex(INDEX_NONE);
				const FQuat Grip = J.IsValid() ? Output.Pose[J].GetRotation() : F.Value;
				FTransform& T = Output.Pose[I];
				T.SetRotation(FQuat::Slerp(T.GetRotation(), Grip, SupportAlpha).GetNormalized());
			}
		}
		const FCompactPoseBoneIndex HandR = Index(TEXT("hand_r")), Upper = Index(TEXT("upperarm_l")), Lower = Index(TEXT("lowerarm_l")), HandL = Index(TEXT("hand_l"));
		if (HandR.IsValid() && Upper.IsValid() && Lower.IsValid() && HandL.IsValid())
		{
			FCSPose<FCompactPose> CS;
			CS.InitPose(Output.Pose);
			const FTransform Want = SupportInGun * (GunInHand * CS.GetComponentSpaceTransform(HandR));
			FTransform U = CS.GetComponentSpaceTransform(Upper), L = CS.GetComponentSpaceTransform(Lower), H = CS.GetComponentSpaceTransform(HandL);
			// The elbow keeps bending the way it already does, out and down.
			const FVector Pole = L.GetLocation() + (L.GetLocation() - 0.5 * (U.GetLocation() + H.GetLocation())) + FVector(0.0, 0.0, -2.0);
			AnimationCore::SolveTwoBoneIK(U, L, H, Pole, Want.GetLocation(), false, 1.0, 1.0);
			H.SetRotation(Want.GetRotation());
			TArray<FBoneTransform> Arm = { FBoneTransform(Upper, U), FBoneTransform(Lower, L), FBoneTransform(HandL, H) };
			CS.LocalBlendCSBoneTransforms(Arm, SupportAlpha);
			FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(CS), Output.Pose);
		}
	}
	return true;
}

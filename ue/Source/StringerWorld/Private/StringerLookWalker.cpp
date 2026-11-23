#include "StringerLookWalker.h"
#include "Components/LODSyncComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Animation/AnimSequence.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Engine/Texture2D.h"
#include "GroomComponent.h"
#include "GroomAsset.h"
#include "Animation/Skeleton.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "StringerPuppetAnim.h"
#include "AnimationRuntime.h"

AStringerLookWalker::AStringerLookWalker()
{
	PrimaryActorTick.bCanEverTick = true;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	Mesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Mesh"));
	Mesh->SetupAttachment(RootComponent);
	Mesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));    // the mannequin mesh faces +Y; the actor walks +X
	Mesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void AStringerLookWalker::ApplyAssets()
{
	if (MeshAsset)
	{
		Mesh->SetSkeletalMeshAsset(MeshAsset);
	}
	if (FlatMaterial)
	{
		for (int32 i = 0; i < Mesh->GetNumMaterials(); ++i)
		{
			Mesh->SetMaterial(i, FlatMaterial);
		}
	}
}

void AStringerLookWalker::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ApplyAssets();
}

void AStringerLookWalker::BeginPlay()
{
	Super::BeginPlay();
	ApplyAssets();
	StartLocation = GetActorLocation();
	if (Anim && MeshAsset)
	{
		Mesh->PlayAnimation(Anim, bLoop);
		const float Length = Anim->GetPlayLength();
		Mesh->SetPosition(bLoop ? FMath::Fmod(StartTime, FMath::Max(Length, KINDA_SMALL_NUMBER)) : FMath::Min(StartTime, Length), false);
	}
}

UStaticMeshComponent* AStringerLookWalker::AddGear(AActor* Kid, USkeletalMeshComponent* Body, UStaticMesh* GearMesh, const FName Bone, const FTransform& Relative)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(Kid, NAME_None, RF_Transient);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(GearMesh);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetupAttachment(Body, Bone);
	C->SetRelativeTransform(Relative);
	C->RegisterComponent();
	return C;
}

namespace
{
	// Component-space transform of a bone in a clip's first frame, built up the chain from the root.
	FTransform FirstFrameCS(const UAnimSequence* Clip, const FReferenceSkeleton& Ref, int32 Bone)
	{
		FTransform T = FTransform::Identity;
		for (int32 i = Bone; i != INDEX_NONE; i = Ref.GetParentIndex(i))
		{
			FTransform Local;
			Clip->GetBoneTransform(Local, FSkeletonPoseBoneIndex(i), FAnimExtractContext(0.0), false);
			T = T * Local;
		}
		return T;
	}

	// The rifle seated in the grip clip's pose as SeatRifles seats it live, kept relative to hand_r, and the left hand
	// and fingers as that pose has them on the rifle.
	bool GripFromClip(const UAnimSequence* Clip, const FTransform& Offset, FTransform& GunInHand, FTransform& SupportInGun, TArray<TPair<FName, FQuat>>& Fingers)
	{
		const USkeleton* Skeleton = Clip ? Clip->GetSkeleton() : nullptr;
		if (!Skeleton)
		{
			return false;
		}
		const FReferenceSkeleton& Ref = Skeleton->GetReferenceSkeleton();
		const int32 R = Ref.FindBoneIndex(TEXT("hand_r")), L = Ref.FindBoneIndex(TEXT("hand_l"));
		if (R == INDEX_NONE || L == INDEX_NONE)
		{
			return false;
		}
		const FTransform HandR = FirstFrameCS(Clip, Ref, R), HandL = FirstFrameCS(Clip, Ref, L);
		const FTransform Gun = Offset * FTransform(FRotationMatrix::MakeFromXZ(HandL.GetLocation() - HandR.GetLocation(), FVector::UpVector).Rotator(), HandR.GetLocation());
		GunInHand = Gun.GetRelativeTransform(HandR);
		SupportInGun = HandL.GetRelativeTransform(Gun);
		// The aiming clip's left palm sits a few centimetres under the handguard: up onto it.
		SupportInGun.AddToTranslation(FVector(0.0, 0.0, 3.5));
		for (int32 i = 0; i < Ref.GetNum(); ++i)
		{
			int32 Up = Ref.GetParentIndex(i);
			while (Up != INDEX_NONE && Up != L)
			{
				Up = Ref.GetParentIndex(Up);
			}
			if (Up == L)
			{
				FTransform Local;
				Clip->GetBoneTransform(Local, FSkeletonPoseBoneIndex(i), FAnimExtractContext(0.0), false);
				Fingers.Emplace(Ref.GetBoneName(i), Local.GetRotation());
			}
		}
		return true;
	}
}

void AStringerLookWalker::SeatRifles()
{
	// Once the aiming pose has evaluated: from the right hand toward the left, level, then held on the right hand.
	for (int32 i = 0; i < Rifles.Num(); ++i)
	{
		UStaticMeshComponent* Rifle = Rifles[i].Get();
		USkeletalMeshComponent* Body = RifleBodies[i].Get();
		if (Rifle && Body)
		{
			const FVector R = Body->GetSocketLocation(TEXT("hand_r")), L = Body->GetSocketLocation(TEXT("hand_l"));
			Rifle->SetWorldTransform(RifleOffset * FTransform(FRotationMatrix::MakeFromXZ(L - R, FVector::UpVector).Rotator(), R));
		}
	}
	Rifles.Empty();
	RifleBodies.Empty();
}

void AStringerLookWalker::DriveAttachedBodies()
{
	TArray<AActor*> Kids;
	GetAttachedActors(Kids);
	for (AActor* Kid : Kids)
	{
		TArray<USkeletalMeshComponent*> Skels;
		Kid->GetComponents<USkeletalMeshComponent>(Skels);
		USkeletalMeshComponent* Body = nullptr;
		for (USkeletalMeshComponent* S : Skels)
		{
			if (S->GetFName() == TEXT("Body"))
			{
				Body = S;
			}
		}
		if (!Body || !Anim)
		{
			continue;
		}
		DrivenBodies.Add(Body);
		const float Length = Anim->GetPlayLength();
		if (bBlendClips)
		{
			Body->SetAnimationMode(EAnimationMode::AnimationBlueprint);
			Body->SetAnimInstanceClass(UStringerPuppetAnim::StaticClass());
			if (UStringerPuppetAnim* Puppet = Cast<UStringerPuppetAnim>(Body->GetAnimInstance()))
			{
				Puppet->Play(Anim, bLoop, ClipRate, StartTime, ClipRate == 0.f, 0.f);
			}
		}
		else
		{
			Body->SetAnimationMode(EAnimationMode::AnimationSingleNode);
			Body->PlayAnimation(Anim, bLoop);
			Body->SetPlayRate(ClipRate);
			Body->SetPosition(bLoop ? FMath::Fmod(StartTime, FMath::Max(Length, KINDA_SMALL_NUMBER)) : FMath::Min(StartTime, Length), false);
		}
		for (USkeletalMeshComponent* S : Skels)
		{
			if (S != Body && S->GetFName() != TEXT("Face"))
			{
				S->SetLeaderPoseComponent(Body);
			}
			// A scene capture neither counts as "rendered" for anim ticks nor drives skeletal LOD: without these the
			// figure freezes between shots, ghosts across sub-frames and shows its low-poly LOD.
			S->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
			S->SetForcedLOD(1);
			// A built outfit is one mesh per garment with every slot on one material, and only the material names the garment.
			const UMaterialInterface* Built = S->GetNumMaterials() > 0 ? S->GetMaterial(0) : nullptr;
			const FString Garment = Built ? Built->GetName() : FString();
			UMaterialInterface* Cloth = Garment.Contains(TEXT("Shirt")) ? ShirtMaterial.Get() : Garment.Contains(TEXT("jeans")) ? TrousersMaterial.Get() : nullptr;
			for (int32 i = 0; Cloth && i < S->GetNumMaterials(); ++i)
			{
				S->SetMaterial(i, Cloth);
			}
			if (!Cloth && S != Body && S->GetFName() != TEXT("Face") && Built)
			{
				// Garments by their material's name (D70). Each pack names its base colour differently; a name the
				// material lacks is ignored, so every known one is set.
				static const TCHAR* const Bottoms[] = { TEXT("jeans"), TEXT("Jean"), TEXT("pant"), TEXT("Pant"), TEXT("trouser"), TEXT("btm") };
				static const TCHAR* const Shoes[] = { TEXT("boot"), TEXT("Boot"), TEXT("shoe"), TEXT("Shoe"), TEXT("flat"), TEXT("Flat"), TEXT("hightop"), TEXT("Hightop") };
				static const FName Params[] = { TEXT("BaseColor"), TEXT("Diffuse"), TEXT("Base Color"), TEXT("BaseClolor"), TEXT("BaseTexture"),
					TEXT("Albedo Texture"), TEXT("Texture_Basecolor") };
				auto Any = [&Garment](const auto& Words) { for (const TCHAR* W : Words) { if (Garment.Contains(W, ESearchCase::CaseSensitive)) { return true; } } return false; };
				// The henley is coloured by vectors over its own weave: it ignores a base-colour texture.
				static const FName Tints[] = { TEXT("ShirtBase") };
				const bool bByVector = Garment.Contains(TEXT("Henley"));
				// The henley lifts and saturates whatever it is given: half the value, a third of the way to grey, reads as the cloth.
				const FLinearColor Given = Any(Shoes) ? FLinearColor::Transparent : Any(Bottoms) ? BottomTint : TopTint;
				const float Grey = Given.GetLuminance();
				const FLinearColor Tint = FLinearColor(FMath::Lerp(Given.R, Grey, 0.33f) * 0.5f, FMath::Lerp(Given.G, Grey, 0.33f) * 0.5f,
					FMath::Lerp(Given.B, Grey, 0.33f) * 0.5f, Given.A);
				for (int32 i = 0; bByVector && Tint.A > 0.f && i < S->GetNumMaterials(); ++i)
				{
					if (UMaterialInstanceDynamic* Dyn = S->CreateDynamicMaterialInstance(i))
					{
						for (const FName& P : Tints)
						{
							Dyn->SetVectorParameterValue(P, Tint);
						}
						Dyn->SetVectorParameterValue(TEXT("ShirtBorder"), Tint * 0.8f);
					}
				}
				// The MetaHuman boots ship with a bright blue second colour and the flats blue with white: worn leather
				// instead, near-black and dark brown on boots, brown with a dull tan on flats.
				if (Any(Shoes))
				{
					const bool bFlats = Garment.Contains(TEXT("flat"), ESearchCase::IgnoreCase);
					const FLinearColor First = bFlats ? FLinearColor(0.040f, 0.024f, 0.014f) : FLinearColor(0.030f, 0.028f, 0.026f);
					const FLinearColor Second = bFlats ? FLinearColor(0.10f, 0.075f, 0.05f) : FLinearColor(0.052f, 0.030f, 0.017f);
					for (int32 i = 0; i < S->GetNumMaterials(); ++i)
					{
						if (UMaterialInstanceDynamic* Dyn = S->CreateDynamicMaterialInstance(i))
						{
							Dyn->SetVectorParameterValue(TEXT("diffuse_color_1"), First);
							Dyn->SetVectorParameterValue(TEXT("diffuse_color_2"), Second);
						}
					}
				}
				// The crew-neck tee's velvet master boosts any base colour to neon: it keeps its own.
				const bool bOwnColour = Garment.Contains(TEXT("valvet"));
				UTexture2D* Colour = bByVector || bOwnColour || Any(Shoes) ? nullptr : Any(Bottoms) ? BottomColour.Get() : TopColour.Get();
				for (int32 i = 0; Colour && i < S->GetNumMaterials(); ++i)
				{
					if (UMaterialInstanceDynamic* Dyn = S->CreateDynamicMaterialInstance(i))
					{
						for (const FName& P : Params)
						{
							Dyn->SetTextureParameterValue(P, Colour);
						}
					}
				}
			}
		}
		if (ULODSyncComponent* Sync = Kid->FindComponentByClass<ULODSyncComponent>())
		{
			Sync->ForcedLOD = 0;
			if (bBlendClips && FParse::Param(FCommandLine::Get(), TEXT("StringerHairCards")))
			{
				// Test only: the sync holds the grooms on their LOD 0 (strands); this lets them sit on cards. On D73's run
				// the cards drew nothing at all in the captures.
				TArray<UGroomComponent*> Grooms;
				Kid->GetComponents<UGroomComponent>(Grooms);
				for (FComponentSync& C : Sync->ComponentsToSync)
				{
					for (const UGroomComponent* G : Grooms)
					{
						if (C.Name == G->GetFName())
						{
							C.SyncOption = ESyncOption::Disabled;
						}
					}
				}
				Sync->RefreshSyncComponents();
			}
		}
		TArray<UMeshComponent*> Meshes;
		Kid->GetComponents<UMeshComponent>(Meshes);
		for (UMeshComponent* M : Meshes)
		{
			const FName Name = M->GetFName();
			// Hair as cards where a groom has no strands. The grooms' LOD sync holds them on strands, which the captures do draw.
			if (UGroomComponent* Groom = Cast<UGroomComponent>(M))
			{
				Groom->SetUseCards(true);
				Groom->SetEnableSimulation(false);
				// Puppets (D73): a groom's binding carries it onto the face's skin, but these faces sit on bodies shorter
				// than their presets, and the bound hair either vanished or rode the reference-pose head about 40 cm up.
				// Unbound, the groom is rigid in the face's reference-pose space, so it rides the face's head bone with
				// that bone's reference transform taken off. -StringerHairNoBind drops the binding only (test).
				if (bBlendClips)
				{
					Groom->SetBindingAsset(nullptr);
					USkeletalMeshComponent* const* FaceIt = Skels.FindByPredicate([](const USkeletalMeshComponent* S) { return S->GetFName() == TEXT("Face"); });
					const USkeletalMesh* FaceMesh = FaceIt ? (*FaceIt)->GetSkeletalMeshAsset() : nullptr;
					const int32 Head = FaceMesh ? FaceMesh->GetRefSkeleton().FindBoneIndex(TEXT("head")) : INDEX_NONE;
					if (Head != INDEX_NONE && !FParse::Param(FCommandLine::Get(), TEXT("StringerHairNoBind")))
					{
						Groom->AttachToComponent(*FaceIt, FAttachmentTransformRules::KeepRelativeTransform, TEXT("head"));
						Groom->SetRelativeTransform(FAnimationRuntime::GetComponentSpaceTransformRefPose(FaceMesh->GetRefSkeleton(), Head).Inverse());
					}
				}
				const UGroomAsset* GroomAsset = Groom->GroomAsset;
				if (bBlendClips && FParse::Param(FCommandLine::Get(), TEXT("StringerHairCards")) && GroomAsset && GroomAsset->GetHairGroupsLOD().Num() > 0)
				{
					const TArray<FHairLODSettings>& Lods = GroomAsset->GetHairGroupsLOD()[0].LODs;
					for (int32 i = 0; i < Lods.Num(); ++i)
					{
						if (Lods[i].GeometryType == EGroomGeometryType::Cards)
						{
							Groom->SetForcedLOD(i);
							break;
						}
					}
				}
			}
			// The head gear is a plain shell: hair would come straight through it.
			if ((bShaved && (Name == TEXT("Beard") || Name == TEXT("Mustache"))) || (HelmetMesh && Name == TEXT("Hair")))
			{
				M->SetVisibility(false);
				M->SetHiddenInGame(true);
			}
		}
		if (bShadowOnly)
		{
			// Hair and lashes are cards that shadow badly and cost a lot: the shadow is of a body and a head.
			for (UMeshComponent* M : Meshes)
			{
				const bool bSkin = M->IsA<USkeletalMeshComponent>();
				M->SetRenderInMainPass(false);
				M->SetRenderInDepthPass(false);
				M->SetCastShadow(bSkin);
				if (!bSkin)
				{
					M->SetVisibility(false);
					M->SetHiddenInGame(true);
				}
			}
		}
		if (HelmetMesh)
		{
			AddGear(Kid, Body, HelmetMesh, TEXT("head"), HelmetOffset);
		}
		if (RifleMesh)
		{
			UStaticMeshComponent* Gun = AddGear(Kid, Body, RifleMesh, TEXT("hand_r"), FTransform::Identity);
			UStringerPuppetAnim* Puppet = bBlendClips ? Cast<UStringerPuppetAnim>(Body->GetAnimInstance()) : nullptr;
			FTransform GunInHand, SupportInGun;
			TArray<TPair<FName, FQuat>> Fingers;
			if (Puppet && GripFromClip(RifleGripClip, RifleOffset, GunInHand, SupportInGun, Fingers))
			{
				Gun->SetRelativeTransform(GunInHand);
				Puppet->HoldRifle(GunInHand, SupportInGun, MoveTemp(Fingers));
			}
			else
			{
				Rifles.Add(Gun);
				RifleBodies.Add(Body);
			}
		}
	}
}

void AStringerLookWalker::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!bBodiesDriven)
	{
		bBodiesDriven = true;
		DriveAttachedBodies();
	}
	else if (!Rifles.IsEmpty() && Elapsed > 0.05f)
	{
		SeatRifles();
	}
	Elapsed += DeltaSeconds;
	if (Speed != 0.f)
	{
		SetActorLocation(StartLocation + GetActorForwardVector() * Speed * Elapsed);
	}
}

void AStringerLookWalker::SetClip(UAnimSequence* Clip, bool bLooping, float Rate, bool bHoldEnd, float StartSec, float HoldAtSec)
{
	if (!Clip)
	{
		return;
	}
	const bool bFreeze = HoldAtSec >= 0.f;
	Anim = Clip;
	bLoop = bLooping && !bFreeze;
	ClipRate = bFreeze ? 0.f : Rate;
	StartTime = FMath::Min(bHoldEnd ? Clip->GetPlayLength() : bFreeze ? HoldAtSec : StartSec, Clip->GetPlayLength());
	for (const TWeakObjectPtr<USkeletalMeshComponent>& B : DrivenBodies)    // empty before the first tick, which plays Anim itself
	{
		USkeletalMeshComponent* Body = B.Get();
		if (UStringerPuppetAnim* Puppet = Body ? Cast<UStringerPuppetAnim>(Body->GetAnimInstance()) : nullptr)
		{
			// Going down is sudden; everything else eases across a quarter of a second.
			Puppet->Play(Clip, bLoop, ClipRate, StartTime, bFreeze, bLoop || bFreeze ? 0.28f : 0.12f);
		}
		else if (Body)
		{
			Body->PlayAnimation(Clip, bLoop);
			Body->SetPlayRate(ClipRate);
			if (StartTime > 0.f)
			{
				Body->SetPosition(StartTime, false);
			}
		}
	}
}

void AStringerLookWalker::SetGroundSpeed(float CmPerSec)
{
	for (const TWeakObjectPtr<USkeletalMeshComponent>& B : DrivenBodies)
	{
		if (UStringerPuppetAnim* Puppet = B.IsValid() ? Cast<UStringerPuppetAnim>(B->GetAnimInstance()) : nullptr)
		{
			Puppet->SetGroundSpeed(CmPerSec);
		}
	}
}

void AStringerLookWalker::SetSupportHand(bool bOn)
{
	for (const TWeakObjectPtr<USkeletalMeshComponent>& B : DrivenBodies)
	{
		if (UStringerPuppetAnim* Puppet = B.IsValid() ? Cast<UStringerPuppetAnim>(B->GetAnimInstance()) : nullptr)
		{
			Puppet->SetSupportHand(bOn);
		}
	}
}

void AStringerLookWalker::LookAt(bool bLook, const FVector& World)
{
	for (const TWeakObjectPtr<USkeletalMeshComponent>& B : DrivenBodies)
	{
		if (UStringerPuppetAnim* Puppet = B.IsValid() ? Cast<UStringerPuppetAnim>(B->GetAnimInstance()) : nullptr)
		{
			Puppet->LookAt(bLook, World);
		}
	}
}

void AStringerLookWalker::SetShown(bool bShown)
{
	if (bShown == bShownNow)
	{
		return;
	}
	bShownNow = bShown;
	SetActorHiddenInGame(!bShown);
	TArray<AActor*> Kids;
	GetAttachedActors(Kids);
	for (AActor* Kid : Kids)
	{
		Kid->SetActorHiddenInGame(!bShown);
	}
}

FVector AStringerLookWalker::PredictLocation(float Seconds) const
{
	return StartLocation + GetActorForwardVector() * Speed * Seconds;
}

#include "StringerLookWalker.h"
#include "Components/LODSyncComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Animation/AnimSequence.h"
#include "Materials/MaterialInterface.h"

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
		Body->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		Body->PlayAnimation(Anim, bLoop);
		Body->SetPlayRate(ClipRate);
		DrivenBodies.Add(Body);
		const float Length = Anim->GetPlayLength();
		Body->SetPosition(bLoop ? FMath::Fmod(StartTime, FMath::Max(Length, KINDA_SMALL_NUMBER)) : FMath::Min(StartTime, Length), false);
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
		}
		if (ULODSyncComponent* Sync = Kid->FindComponentByClass<ULODSyncComponent>())
		{
			Sync->ForcedLOD = 0;
		}
		TArray<UMeshComponent*> Meshes;
		Kid->GetComponents<UMeshComponent>(Meshes);
		for (UMeshComponent* M : Meshes)
		{
			const FName Name = M->GetFName();
			// The head gear is a plain shell: hair would come straight through it.
			if ((bShaved && (Name == TEXT("Beard") || Name == TEXT("Mustache"))) || (HelmetMesh && Name == TEXT("Hair")))
			{
				M->SetVisibility(false);
				M->SetHiddenInGame(true);
			}
		}
		if (HelmetMesh)
		{
			AddGear(Kid, Body, HelmetMesh, TEXT("head"), HelmetOffset);
		}
		if (RifleMesh)
		{
			Rifles.Add(AddGear(Kid, Body, RifleMesh, TEXT("hand_r"), FTransform::Identity));
			RifleBodies.Add(Body);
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
		if (USkeletalMeshComponent* Body = B.Get())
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

#include "StringerLookWalker.h"
#include "AnimationRuntime.h"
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
	UStaticMesh* Boot = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/World/Dressed/SM_BootDark.SM_BootDark"));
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
			// The FabBoth outfit is two meshes, every slot on one material: SkeletalMesh the jeans, SkeletalMesh1 the shirt.
			UMaterialInterface* Cloth = S->GetFName() == TEXT("SkeletalMesh1") ? ShirtMaterial.Get()
				: S->GetFName() == TEXT("SkeletalMesh") ? TrousersMaterial.Get() : nullptr;
			for (int32 i = 0; Cloth && i < S->GetNumMaterials(); ++i)
			{
				S->SetMaterial(i, Cloth);
			}
		}
		if (ULODSyncComponent* Sync = Kid->FindComponentByClass<ULODSyncComponent>())
		{
			Sync->ForcedLOD = 0;
		}
		if (bShaved)
		{
			TArray<UMeshComponent*> Meshes;
			Kid->GetComponents<UMeshComponent>(Meshes);
			for (UMeshComponent* M : Meshes)
			{
				if (M->GetFName() == TEXT("Beard") || M->GetFName() == TEXT("Mustache"))
				{
					M->SetVisibility(false);
					M->SetHiddenInGame(true);
				}
			}
		}
		const FReferenceSkeleton& Ref = Body->GetSkeletalMeshAsset()->GetRefSkeleton();
		for (const TCHAR* Side : { TEXT("l"), TEXT("r") })
		{
			// CAGED's boot fit, worked out on the reference pose and kept as the foot bone's offset.
			const FName Foot(*FString::Printf(TEXT("foot_%s"), Side)), Ball(*FString::Printf(TEXT("ball_%s"), Side));
			if (!Boot || Ref.FindBoneIndex(Foot) == INDEX_NONE || Ref.FindBoneIndex(Ball) == INDEX_NONE)
			{
				continue;
			}
			const FTransform FootCS = FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref, Ref.FindBoneIndex(Foot));
			const FTransform BallCS = FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref, Ref.FindBoneIndex(Ball));
			const FVector F = FootCS.GetLocation(), B = BallCS.GetLocation();
			const FVector Fw = FVector(B.X - F.X, B.Y - F.Y, 0.f).GetSafeNormal();
			const float Sy = FCString::Strcmp(Side, TEXT("l")) == 0 ? 1.f : -1.f;
			const FTransform BootCS(FRotator(0.f, Fw.Rotation().Yaw, 0.f), F + Fw + FVector(0.f, 0.f, 1.6f), FVector(1.26f, Sy * 1.22f, 1.36f));
			AddGear(Kid, Body, Boot, Foot, BootCS.GetRelativeTransform(FootCS));
			Body->HideBoneByName(Foot, EPhysBodyOp::PBO_None);    // the skin inside the boot pokes through otherwise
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

FVector AStringerLookWalker::PredictLocation(float Seconds) const
{
	return StartLocation + GetActorForwardVector() * Speed * Seconds;
}

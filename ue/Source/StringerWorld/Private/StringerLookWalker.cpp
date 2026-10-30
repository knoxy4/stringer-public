#include "StringerLookWalker.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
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
	if (Anim)
	{
		Mesh->PlayAnimation(Anim, bLoop);
		const float Length = Anim->GetPlayLength();
		Mesh->SetPosition(bLoop ? FMath::Fmod(StartTime, FMath::Max(Length, KINDA_SMALL_NUMBER)) : FMath::Min(StartTime, Length), false);
	}
}

void AStringerLookWalker::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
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

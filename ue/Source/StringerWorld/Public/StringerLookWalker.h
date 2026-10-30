#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "StringerLookWalker.generated.h"

class USkeletalMeshComponent;
class USkeletalMesh;
class UAnimSequence;
class UMaterialInterface;

// G0 puppet: a mannequin playing one animation, optionally walking a straight line. Tag "LookSubject" marks the
// figure the look cameras frame. M1 puppets will be driven by sim poses instead.
UCLASS()
class STRINGERWORLD_API AStringerLookWalker : public AActor
{
	GENERATED_BODY()

public:
	AStringerLookWalker();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Stringer")
	TObjectPtr<USkeletalMeshComponent> Mesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<USkeletalMesh> MeshAsset;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UAnimSequence> Anim;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UMaterialInterface> FlatMaterial;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	bool bLoop = true;

	// Seconds into the animation to start; a value past its length holds the final pose (death poses).
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	float StartTime = 0.f;

	// cm/s along the actor's forward vector; 0 = stands in place.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	float Speed = 0.f;

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	// Where this walker will be after Seconds of play (the look cameras aim ahead with it).
	UFUNCTION(BlueprintCallable, Category = "Stringer")
	FVector PredictLocation(float Seconds) const;

private:
	FVector StartLocation = FVector::ZeroVector;
	float Elapsed = 0.f;
	void ApplyAssets();
};

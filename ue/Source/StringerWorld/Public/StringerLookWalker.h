#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "StringerLookWalker.generated.h"

class USkeletalMeshComponent;
class USkeletalMesh;
class UAnimSequence;
class UMaterialInterface;
class UStaticMesh;
class UStaticMeshComponent;
class UTexture2D;

// G0 puppet: plays one animation, optionally walking a straight line. Tag "LookSubject" marks the figure the look cameras
// frame. It carries either its own mesh or a MetaHuman blueprint attached in the level, which it drives and dresses on the
// first tick (D33). M1 puppets will be driven by sim poses instead.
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

	// Attached MetaHuman only: replaces the outfit's shirt, so a crowd isn't one shirt.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UMaterialInterface> ShirtMaterial;

	// Attached MetaHuman only: replaces the outfit's jeans.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UMaterialInterface> TrousersMaterial;

	// Attached MetaHuman only (D70): one flat colour for the outfit's top, set as the base colour of each top garment's own
	// material, so the cloth keeps its weave and folds. Null leaves the top as built.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UTexture2D> TopColour;

	// Attached MetaHuman only (D70): the same for trousers. Shoes and boots stay as built.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UTexture2D> BottomColour;

	// Attached MetaHuman only (D70): the same colours for garments that take theirs as a vector parameter (the henley). Alpha 0 leaves the garment as built.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	FLinearColor TopTint = FLinearColor::Transparent;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	FLinearColor BottomTint = FLinearColor::Transparent;

	// Attached MetaHuman only: hides the beard and mustache grooms.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	bool bShaved = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UStaticMesh> HelmetMesh;

	// Relative to the head bone.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	FTransform HelmetOffset;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UStaticMesh> RifleMesh;

	// Relative to a frame at the right hand: X toward the left hand, Z up.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	FTransform RifleOffset;

	// bBlendClips only: the clip whose first pose seats the rifle (RifleOffset in that pose's hand-to-hand frame) and
	// says where the left hand holds it, for every clip after (D73). Unset: the rifle is seated on the live pose.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UAnimSequence> RifleGripClip;

	// Sim puppets only: drive the bodies with UStringerPuppetAnim (crossfades, stride matched to speed, head turns)
	// in place of the single-clip player. Off for the G0 street's walkers, which must stay exactly as they were judged.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	bool bBlendClips = false;

	// The body casts its shadow and is otherwise not drawn: the photographer's own shadow on the road (D53).
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	bool bShadowOnly = false;

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	// Sim puppets: change the clip on the attached bodies while it runs. bHoldEnd parks a one-shot on its last pose;
	// StartSec enters a long take partway in; HoldAtSec >= 0 freezes on the pose at that time (a kneel cut out of a death).
	void SetClip(UAnimSequence* Clip, bool bLooping, float Rate = 1.f, bool bHoldEnd = false, float StartSec = 0.f, float HoldAtSec = -1.f);
	// Hide or show the walker together with whatever is attached to it.
	void SetShown(bool bShown);
	// bBlendClips only: the speed the sim is moving the figure at, and a point for the head to turn toward.
	void SetGroundSpeed(float CmPerSec);
	void LookAt(bool bLook, const FVector& World);
	// bBlendClips with a rifle: the left hand on its handguard, or the clip's own arm.
	void SetSupportHand(bool bOn);

	// Where this walker will be after Seconds of play (the look cameras aim ahead with it).
	UFUNCTION(BlueprintCallable, Category = "Stringer")
	FVector PredictLocation(float Seconds) const;

private:
	FVector StartLocation = FVector::ZeroVector;
	float Elapsed = 0.f;
	bool bBodiesDriven = false;
	bool bShownNow = true;
	float ClipRate = 1.f;
	TArray<TWeakObjectPtr<USkeletalMeshComponent>> DrivenBodies;
	void ApplyAssets();
	TArray<TWeakObjectPtr<UStaticMeshComponent>> Rifles;
	TArray<TWeakObjectPtr<USkeletalMeshComponent>> RifleBodies;
	void DriveAttachedBodies();
	void SeatRifles();
	UStaticMeshComponent* AddGear(AActor* Kid, USkeletalMeshComponent* Body, UStaticMesh* GearMesh, FName Bone, const FTransform& Relative);
};

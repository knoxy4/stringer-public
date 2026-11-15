#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "StringerRoad.generated.h"

class UProceduralMeshComponent;
class UMaterialInterface;

// The road surface of a block (D57): crowned across each street, a little uneven all over, dished where a shell landed.
// One actor carries every street. It builds its mesh from the rects when it is placed and again when play begins, and
// HeightAt is the one definition of the surface: the level's build script seats props with it and the game lifts feet,
// the eye and the camera with it. The sim's street stays flat; this is only where things are drawn.
UCLASS()
class STRINGERWORLD_API AStringerRoad : public AActor
{
	GENERATED_BODY()

public:
	AStringerRoad();

	// Each street as (x0, y0, x1, y1) in cm. The longer side is the way it runs.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TArray<FVector4> Rects;

	// Shell craters as (x, y, rim radius) in cm.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TArray<FVector> Craters;

	// Earth banks pushed across a street, each as (x0, y0, x1, y1) in cm: the short side is its thickness.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TArray<FVector4> Banks;

	// How high a bank stands at its middle.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	double BankCm = 95.0;

	// A street's crown stands half its width times this above its gutters.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	double CrownPerCm = 0.016;

	// How uneven the surface is: about two and a half times this, in cm, either way.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	double RoughCm = 0.7;

	// Where the gutters lie.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	double BaseZ = 2.0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UMaterialInterface> Surface;

	// What a crater is down to: the earth under the road.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Stringer")
	TObjectPtr<UMaterialInterface> Earth;

	UFUNCTION(BlueprintCallable, Category = "Stringer")
	void Rebuild();

	// cm the surface at (X, Y) stands above BaseZ; 0 anywhere that is not road.
	UFUNCTION(BlueprintCallable, Category = "Stringer")
	double HeightAt(double X, double Y) const;

	// cm of bank at (X, Y): 0 away from one.
	double BankAt(double X, double Y) const;

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;

private:
	UPROPERTY(VisibleAnywhere, Category = "Stringer")
	TObjectPtr<UProceduralMeshComponent> Mesh;
};

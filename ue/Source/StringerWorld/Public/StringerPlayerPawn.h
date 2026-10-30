#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "stringer_abi.h"
#include "StringerPlayerPawn.generated.h"

class UCameraComponent;

// The photographer. Renders the sim's player pose and nothing else (D4): no movement component, no collision; the
// camera sits at StepOut's eye (player_z + posture eye height) with the sim's yaw/pitch and the input roll.
// The viewfinder is constrained to the 3:2 frame the capture writes.
UCLASS()
class STRINGERWORLD_API AStringerPlayerPawn : public APawn
{
	GENERATED_BODY()

public:
	AStringerPlayerPawn();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Stringer")
	TObjectPtr<UCameraComponent> Camera;

	// Mirrors EYE_CM in sim/stringer_sim/src/sim.rs (stand, crouch, prone).
	static int32 EyeCm(uint8 Posture);

	void ApplySim(const StepOut& Out, int32 RollMd);
	void SetLens(int32 FocalMm, int32 ApertureX10, int32 FocusCm);
};

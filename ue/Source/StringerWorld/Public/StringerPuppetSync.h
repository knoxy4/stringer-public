#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "stringer_abi.h"
#include "StringerPuppetSync.generated.h"

class AStringerLookWalker;
class UAnimSequence;
class UMaterialInterface;

// One mannequin puppet per sim AgentPose. Positions are sim truth; animation is cosmetic (data/anims/manifest.json
// index -> engine template asset). Shared by SimView and Play. Offset() shifts active puppets along their sim
// velocity for shutter sub-frames, then Offset(0) puts them back on the tick pose.
UCLASS(ClassGroup = Stringer)
class STRINGERWORLD_API UStringerPuppetSync : public UActorComponent
{
	GENERATED_BODY()

public:
	// Loads the anim table and faction materials; false if the manifest is missing.
	bool Init();
	void Sync(const AgentPose* Poses, int32 Count);
	void Offset(double Seconds);
	const TArray<AgentPose>& Poses() const { return LastPoses; }

private:
	UPROPERTY()
	TArray<TObjectPtr<AStringerLookWalker>> Puppets;

	UPROPERTY()
	TArray<TObjectPtr<UAnimSequence>> AnimByIndex;

	UPROPERTY()
	TArray<TObjectPtr<UMaterialInterface>> FactionMaterial;

	TArray<uint16> PuppetAnim;
	TArray<AgentPose> LastPoses;
};

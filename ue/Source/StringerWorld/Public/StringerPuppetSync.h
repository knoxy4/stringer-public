#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "stringer_abi.h"
#include "StringerPuppetSync.generated.h"

class AStringerLookWalker;
class UAnimSequence;
class UMaterialInterface;
class AStaticMeshActor;

// One puppet per sim AgentPose: a preset MetaHuman from /Game/Cast/Built dressed by faction (D48), a plain box for a
// vehicle. Positions are sim truth; animation is cosmetic (data/anims/manifest.json index -> a clip on the MetaHuman
// skeleton). Everyone runs at full detail: the game ticks at 30 Hz and perfaudit's forced crowd fits inside that (D43).
// Shared by SimView and Play. Offset() shifts active puppets along their sim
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
	TArray<TObjectPtr<AStaticMeshActor>> Vehicles;    // parallel to Puppets; set where the agent is a vehicle

	struct FClip
	{
		bool bLoop = true;
		float Rate = 1.f;
		bool bHoldEnd = false;
		float StartSec = 0.f;
		float HoldAtSec = -1.f;
	};
	TArray<FClip> ClipByIndex;
	AStringerLookWalker* SpawnPerson(const AgentPose& P);
	AStaticMeshActor* SpawnVehicle();

	TArray<uint16> PuppetAnim;
	TArray<AgentPose> LastPoses;
};

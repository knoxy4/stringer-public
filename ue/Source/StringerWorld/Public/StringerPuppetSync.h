#pragma once
#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "stringer_abi.h"
#include "StringerPuppetSync.generated.h"

class AStringerLookWalker;
class UAnimSequence;
class UMaterialInterface;
class UStaticMesh;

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
	// Where heads turn (D53): toward the photographer when he is close, toward the shooting for a few seconds after it.
	void SetAttention(const FVector& Photographer, bool bGunfire, const FVector& GunAt);
	// Index of a named clip in data/anims/manifest.json, or -1.
	int32 AnimIndex(const FString& Name) const { return AnimNames.IndexOfByKey(Name); }
	// The photographer's own shadow: a body that follows the player and is drawn only as a shadow.
	void SyncPhotographer(const FVector& Feet, double YawDeg, double SpeedCmS, uint8 Posture);
	const TArray<AgentPose>& Poses() const { return LastPoses; }
	// How far the ground at (X, Y) stands above the road, in cm (D57): the level's kerbed pavements, which the sim's
	// flat street knows nothing of. Cosmetic: where feet, the eye and the camera sit, never sim state.
	double Lift(double X, double Y);

private:
	UPROPERTY()
	TArray<TObjectPtr<AStringerLookWalker>> Puppets;

	UPROPERTY()
	TArray<TObjectPtr<UAnimSequence>> AnimByIndex;

	UPROPERTY()
	TArray<TObjectPtr<AActor>> Vehicles;    // parallel to Puppets; set where the agent is a vehicle

	UPROPERTY()
	TObjectPtr<AStringerLookWalker> Shadow;

	struct FClip
	{
		bool bLoop = true;
		float Rate = 1.f;
		bool bHoldEnd = false;
		float StartSec = 0.f;
		float HoldAtSec = -1.f;
	};
	TArray<FClip> ClipByIndex;
	// Each sim anim's clips, the first being AnimByIndex's: a person keeps one of them (D71).
	TArray<TArray<UAnimSequence*>> Variants;
	UPROPERTY()
	TArray<TObjectPtr<UAnimSequence>> VariantRefs;    // keeps Variants loaded
	UAnimSequence* ClipFor(int32 Anim, int32 Id) const;
	float StartFor(int32 Anim, int32 Id) const;
	AStringerLookWalker* SpawnPerson(const AgentPose& P);
	AActor* SpawnVehicle();
	TArray<FString> AnimNames;
	FVector Photographer = FVector::ZeroVector;
	FVector GunAt = FVector::ZeroVector;
	double GunUntil = -1.0;
	int32 ShadowAnim = -1;

	TArray<uint16> PuppetAnim;
	TArray<AgentPose> LastPoses;
	TArray<FBox> Ground;            // the level's actors tagged StringerGround, as boxes
	TWeakObjectPtr<class AStringerRoad> Road;     // the level's road surface, if it has one
	bool bGroundRead = false;
	TArray<float> PuppetLift;       // parallel to Puppets: eased, so a kerb is a step and not a jump
	TArray<float> PuppetYaw;        // parallel to Puppets: the facing shown, turned toward the sim's at a walker's pace (D70)
};

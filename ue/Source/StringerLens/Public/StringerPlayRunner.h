#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "stringer_abi.h"
#include "StringerViewfinder.h"
#include "StringerPlayBot.h"
#include "StringerDesk.h"
#include "StringerStreetHud.h"
#include "StringerPlayRunner.generated.h"

class UStringerLensCapture;
class UStringerPuppetSync;
class AStringerPlayerController;
class AStringerPlayerPawn;
class AHUD;
class UStringerDarkroom;
class USoundWaveProcedural;
class USoundBase;
class USoundAttenuation;
class UParticleSystem;
class UPointLightComponent;
class UStaticMeshComponent;

// -StringerPlay: the photographer on foot. One sim tick per engine frame at 30 Hz: KBM -> FStringerViewfinder ->
// InputFrame -> sim; the pawn camera sits on the sim's player pose, puppets on AgentPose. When the sim reports a shot,
// the Lens path exposes it (sub-frame accumulation across the shutter time) to a raw .pfm + the sim's ShotResult.
// Every InputFrame goes to <out>/input.jsonl in stringer_bench's replay format, with the final hash and shot digests
// in the footer, so tools/replay_check.ps1 can prove the run headless. -StringerPlayBot drives it from FStringerPlayBot.
// The M1 loop around it: BRIEF (data/editor/desk01.json, before tick 0) -> play -> day end (day over, extract, hit,
// Esc): the input log, shots and result are written first, then UStringerDarkroom runs post-sim (develop, contact
// sheet, wire). N4: the darkroom stays locked unless -StringerDarkroom or docs/GATES.md has no G0 judging left to protect (S18).
// -StringerProofs (free play): while it's locked the day ends on the desk's marks instead, and R there starts the day again
// in the same process, into <out>-r<N> (D45).
UCLASS()
class STRINGERLENS_API AStringerPlayRunner : public AActor
{
	GENERATED_BODY()

public:
	AStringerPlayRunner();
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void Tick(float DeltaSeconds) override;

	// The minimal HUD: frames left, then shutter / aperture / ISO / focus / focal.
	bool HudLines(FString& Frames, FString& Settings) const;
	// Subtitles, gunfire, search, detection, G2 prompt over the play view (FStringerStreetHud).
	void DrawStreet(AHUD& Hud, float W, float H) const { if (Phase == EPhase::Play) { Street.Draw(Hud, W, H); } }
	// The finder's own furniture, drawn under the HUD's text: bright-line corners, the focusing circle, and the dark
	// while the mirror is up (D53). None of it is in a photograph.
	void DrawFinder(AHUD& Hud, float W, float H) const;
	// Full-screen phases (brief, darkroom). True = drawn; the play HUD stays off.
	bool DrawScreens(AHUD& Hud, float W, float H);

private:
	UPROPERTY()
	TObjectPtr<UStringerLensCapture> Capture;

	UPROPERTY()
	TObjectPtr<UStringerPuppetSync> Puppets;

	UPROPERTY()
	TObjectPtr<UStringerDarkroom> Darkroom;

	UPROPERTY()
	TArray<TObjectPtr<USoundWaveProcedural>> ShutterWaves;

	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> StepWaves;    // the photographer's own footsteps on concrete (Epic's sample foley, D49)

	UPROPERTY()
	TArray<TObjectPtr<USoundBase>> ShotCues;     // recorded shots (Modern Pistols SFX, D50); empty = the synthesized burst

	// Sound in the street (D53): near things die away inside a block, loud things carry across the map and dull with distance.
	UPROPERTY()
	TObjectPtr<USoundAttenuation> NearAtt;

	UPROPERTY()
	TObjectPtr<USoundAttenuation> FarAtt;

	UPROPERTY()
	TObjectPtr<UParticleSystem> StrikeFx;        // dust where a round lands

	UPROPERTY()
	TObjectPtr<UPointLightComponent> FlashLight;

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> FlashMesh;

	struct FEcho
	{
		uint32 Tick = 0;
		FVector At = FVector::ZeroVector;
		float Pitch = 1.f;
	};
	TArray<FEcho> Echoes;         // each shot again, late and dull, off the far walls
	FVector GunAt = FVector::ZeroVector;      // where the burst in progress is being fired from
	FVector GunWay = FVector::ForwardVector;
	bool bGunPlaced = false;
	uint32 FlashOff = 0;
	TArray<FVector2D> StepAt;     // per agent: where it was last tick, and how far it has gone since its last footfall
	TArray<float> StepGone;
	uint32 BlackUntil = 0;        // the finder is dark until this tick: the mirror is up
	uint32 AdvanceAt = 0;         // when the film advance sounds
	TArray<uint8> AdvancePcm;
	double FocusNow = 0.0;        // where the finder's focus has got to on its way to the ring's setting
	double EyeLift = 0.0;         // cm the ground under the photographer stands above the road, eased (D57)
	FVector2D LastEyeAt = FVector2D::ZeroVector;
	TArray<uint32> ShotsDue;      // ticks at which the rounds of a burst sound
	FVector2D LastStepAt = FVector2D::ZeroVector;
	double StepRun = -1.0;        // cm walked since the last footstep; negative until the first tick
	TArray<uint8> ShutterPcm;
	TArray<uint8> StreetPcm[3];    // synthesized stand-ins: gunfire, radio squelch, truck (indexed by EStreetSound)
	uint32 LastGunTick = 0;
	int32 ScreamsLeft = 0;
	uint32 NextScreamTick = 0;
	TSet<FKey> BriefHeld;    // keys still down when the brief closed, ignored until they come up
	FStringerViewfinder Vf;
	FStringerPlayBot Bot;
	bool bBot = false;
	void* Sim = nullptr;
	FString Mode;
	FString OutDir;
	uint64 Seed = 1;
	uint32 MaxTicks = 0;
	uint32 Tick30 = 0;
	StepOut LastOut;
	bool bHaveOut = false;
	bool bWritten = false;
	TArray<InputFrame> Inputs;
	TArray<FLinearColor> Accum;
	TArray<FString> CheckRows;
	enum class EPhase : uint8 { Brief, Play, Post };
	EPhase Phase = EPhase::Brief;
	FStringerDesk Desk;
	FStringerStreetHud Street;
	bool bDeskOk = false;
	double BriefStart = -1.0;
	int32 BriefFrames = 0;
	FString PostWhy;
	FString UnlockWhy;
	TArray<ShotResult> FinalShots;
	TMap<uint32, int32> ShotFaction;    // shot id -> faction of its primary agent at the shot tick (post-sim use only)

	AStringerPlayerController* Controller() const;
	AStringerPlayerPawn* Photographer();
	void PlayShutter();
	void PlayPcm(const TArray<uint8>& Pcm, float Volume);
	void StreetSound(const StepOut& Out, const AgentPose* Poses, int32 Count);
	void PlayAt(USoundBase* Sound, const FVector& At, float Volume, float Pitch, bool bFar);
	void CaptureShot(uint32 ShotId, const InputFrame& In, const AgentPose* Poses, int32 Count);
	void TickBrief(AStringerPlayerController& Pc);
	void TickPost(AStringerPlayerController& Pc);
	void EnterPost(const FString& Why);
	void Again();
	void ViewfinderCheck(const InputFrame& In);
	void WriteOutputs();
	void Finish(bool bOk, const FString& Detail);
};

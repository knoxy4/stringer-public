#pragma once
#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "HAL/PlatformProcess.h"
#include "stringer_abi.h"
#include "StringerDesk.h"
#include "StringerViewfinder.h"
#include "StringerDarkroom.generated.h"

class AHUD;
class UTexture2D;

// After the day (D8, BUILD_PLAN §3): DEVELOPING -> DARKROOM -> WIRE, all post-sim. Nothing here touches the sim, the
// input log or the hash; the runner has already written them when Begin() is called.
// - Developing: tools/develop.py --play runs out of process (hidden) on the run's .pfm frames; lost film is not
//   developed, so those cells stay black. Progress = developed thumbnails on disk.
// - Darkroom: contact sheet of the 36-frame roll (unexposed = blank), loupe panel on hover, pick exactly 3 (fewer only
//   if fewer survived), then per pick: crop (drag, locked 3:2), burn/dodge (global exposure +-2 EV for M1), caption.
// - Wire: the desk publishes one pick by FStringerDesk's rule, shows it with the player's caption, the ShotResult
//   breakdown and one consequence line; <run>/wire.json records everything.
// Lock (N4): until G0 is judged the screens stay shut (Locked): only a message; the run's files are still on disk.
// - Marks (D45): free play's end of day while the lock holds. Proof prints (the plain game render, no film look), each
//   frame's score and breakdown, the editor's remark, the shot list (best frame per stage) and R to go again.
// Drawn with the HUD canvas (no UMG assets): data-light, C++ only.
UCLASS()
class STRINGERLENS_API UStringerDarkroom : public UObject
{
	GENERATED_BODY()

public:
	struct FShot
	{
		ShotResult S;
		int32 Faction = -1;    // STRINGER_FACTION_* of S.primary_agent at the shot tick, -1 = none
	};

	// Unlocked = -StringerDarkroom or no G0 judging left to protect (see GateUnlocked).
	// bInProofs: when locked, show the desk's marks on proof prints instead of the locked message.
	void Begin(const FString& InRunDir, const FStringerDesk* InDesk, const TArray<FShot>& InShots, bool bInRollLost,
		bool bInUnlocked, bool bInBot, bool bInProofs = false);
	// One frame of input; true once the player (or the bot) is done and the run may end.
	bool Step(const FStringerKbm& K, const FVector2D& Mouse);
	void Draw(AHUD& Hud, float ClipX, float ClipY);
	FString Outcome() const { return OutcomeText; }
	// How the day ended, for the locked screen.
	void SetEnding(const FString& Line) { Ending = Line; }
	// True when the player asked for the day again from the marks screen.
	bool WantsAgain() const { return bAgain; }
	void SetBotAgain(bool bOn) { bBotAgain = bOn; }

	// docs/GATES.md "Results log": G0 has a PASS, or a second FAIL (RETHINK). One FAIL leaves a judging ahead, so it stays shut (S18).
	static bool GateUnlocked(FString& OutWhy);

private:
	enum class EPhase : uint8 { Locked, Developing, Loading, Sheet, Print, Wire, Marks, Done };
	struct FMarkTerm
	{
		FString Label;
		FString Low;
		int32 Weight = 1;
	};
	struct FPick
	{
		int32 Frame = -1;
		FBox2D Crop = FBox2D(FVector2D(0, 0), FVector2D(1, 1));   // normalized UV, 3:2 (equal u and v spans)
		float BurnEv = 0.f;
		FString Caption;
	};

	UPROPERTY()
	TArray<TObjectPtr<UTexture2D>> Thumbs;

	UPROPERTY()
	TArray<TObjectPtr<UTexture2D>> Fulls;

	EPhase Phase = EPhase::Locked;
	FString RunDir;
	FString DevDir;
	const FStringerDesk* Desk = nullptr;
	TArray<FShot> Shots;           // roll order; index = frame - 1
	TArray<bool> Lost;
	TArray<bool> Missing;          // exposed, not lost, but no developed print (develop failed)
	bool bRollLost = false;
	bool bBot = false;
	bool bFinished = false;
	int32 BotFrames = 0;
	FString OutcomeText = TEXT("locked");
	FString Ending;

	bool bProofs = false;
	bool bAgain = false;
	bool bBotAgain = false;
	TArray<FMarkTerm> Terms;        // subject, proximity, face, timing, focus, blur, exposure, horizon
	FString MarksTitle;
	FString EmptyLine;
	FString LostLine;
	FString GoodLine;
	int32 GoodMin = 600;
	TArray<FString> SlotNames;      // the shot list: one slot per stage, "before anything happens" first
	TArray<int32> SlotFrame;        // this run's best frame per slot, -1 = none
	TArray<int32> SlotBest;         // the album's best score per slot before this run
	int32 DayTotal = 0;
	int32 BestDay = 0;

	FProcHandle Proc;
	double DevStart = 0.0;
	double MarksStart = 0.0;      // when the marks screen opened: the prints come up and the total counts from here
	int32 DevExpected = 0;
	int32 DevDone = 0;
	int32 DevCode = 0;
	int32 LoadNext = 0;
	int32 FullNext = 0;

	TArray<FPick> Picks;
	int32 Active = 0;
	int32 Hover = -1;
	FString Note;
	bool bDragging = false;
	bool bSliding = false;
	FVector2D Anchor = FVector2D::ZeroVector;
	FBox2D DragCrop = FBox2D(FVector2D(0, 0), FVector2D(1, 1));
	bool bLmbWas = false;

	int32 Published = -1;           // index into Picks
	FString ConsequenceId;
	FString ConsequenceText;

	// Layout from the last Draw (screen pixels), used for hit tests in Step.
	float W = 1280.f, H = 720.f;
	TArray<FBox2D> CellRects;
	TArray<FBox2D> PickRects;
	FBox2D ImageRect = FBox2D(ForceInit);
	FBox2D SliderRect = FBox2D(ForceInit);

	void StartDevelop();
	void PollDevelop();
	int32 Usable() const;
	int32 NeedPicks() const { return FMath::Min(3, Usable()); }
	bool IsUsable(int32 Frame) const;
	UTexture2D* Full(int32 Frame);
	FString Png(int32 Frame, bool bThumb) const;
	void Layout();
	void StepSheet(const FStringerKbm& K, const FVector2D& Mouse, bool bPress);
	void StepPrint(const FStringerKbm& K, const FVector2D& Mouse, bool bPress, bool bRelease);
	void StepBot();
	void LoadMarks();
	void ToMarks();
	void StepMarks(const FStringerKbm& K, const FVector2D& Mouse);
	void DrawMarks(AHUD& Hud);
	FString Remark(int32 Frame) const;
	void ToPrint();
	void ToWire();
	void WriteWire();
	void TypeInto(FString& Text, const FStringerKbm& K);
	// TODO(G4-F implied faces): burn/dodge over the hidden face-proxy mask goes here; out of this lane.
	void ImpliedFacesPass(const FPick& P) {}

	void DrawPrint(AHUD& Hud, UTexture2D* Tex, const FBox2D& Rect, const FBox2D& Crop, float Ev);
	void DrawCentered(AHUD& Hud, const FString& Text, float Y, const FLinearColor& Color, class UFont* Font, float Scale);
	float DrawWrapped(AHUD& Hud, const FString& Text, float X, float Y, float MaxW, const FLinearColor& Color, class UFont* Font, float Scale);
};

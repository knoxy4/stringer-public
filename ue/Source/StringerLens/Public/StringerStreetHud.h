#pragma once
#include "CoreMinimal.h"
#include "stringer_abi.h"

class AHUD;

// What the street tells the player while shooting (audit M2). It draws over the play view:
// - the radio and vehicle cues the sim fires, as subtitles (no VO in M1)
// - gunfire, as a flash plus a caption
// - the detention search and its outcome
// - how hard someone is watching (detection)
// - the G2 marker prompt (G2 mode only)
// - the shutter, as a mirror blackout on every frame
// - the day clock, what a key does where you stand, and the way home once the film is gone
// - hold Tab: the map and the keys. The map shows geography, you, the safehouse, the checkpoint the brief names and the
//   way into the tall building, never the detention sites: G2 reads those from cues alone (D44).
// Everything comes from StepOut, the DLL's cue table (FStringerSimBridge::CueLine) and data/. Nothing here decides gameplay.
// Line text lives in data/cues/lines_<day>.json (line id -> text; the copy is Knox's). A missing line shows its id.
struct STRINGERLENS_API FStringerStreetHud
{
	// Loads the line text; false (with OutErr) leaves ids-only captions.
	bool LoadLines(const FString& Day, FString& OutErr);
	// Loads the map (data/map/block01.grid.json) and the day's length (data/events/<day>.json); false (with OutErr) leaves no map, clock or prompts.
	bool LoadField(const FString& Day, FString& OutErr);
	void Update(uint32 Tick, const StepOut& Out, void* Sim);
	void SetMapHeld(bool bHeld) { bMapHeld = bHeld; }
	void Draw(AHUD& Hud, float W, float H) const;
	FString CaptionText() const { return Caption; }
	// The keys, for the brief and the map. Placeholder copy, Knox's to replace.
	static const TArray<FString>& KeyLines();

private:
	struct FLink
	{
		int32 A = 0;
		int32 B = 0;
		FIntPoint APos = FIntPoint::ZeroValue;
		FIntPoint BPos = FIntPoint::ZeroValue;
		FString Kind;
	};

	void Prompts(TArray<FString>& Out) const;
	void DrawMap(AHUD& Hud, float W, float H) const;
	double DistTo(const FIntPoint& Q) const;

	TArray<FIntRect> Buildings;
	TArray<FIntRect> Streets;
	TArray<FIntRect> Yards;
	TArray<FLink> Links;
	TMap<int32, FString> LevelNames;
	int32 MapSize = 0;
	FIntPoint Safehouse = FIntPoint::ZeroValue;
	FIntPoint Checkpoint = FIntPoint::ZeroValue;
	uint32 DayTicks = 0;
	int32 PlayerX = 0;
	int32 PlayerY = 0;
	int32 PlayerLevel = 0;
	double PlayerYawDeg = 0.0;
	uint32 FramesLeft = 1;
	bool bLeftSafehouse = false;
	bool bMapHeld = false;
	uint32 BlackoutUntil = 0;
	TMap<FString, FString> Lines;
	uint32 Now = 0;
	FString Caption;
	uint32 CaptionUntil = 0;
	uint32 FlashUntil = 0;
	bool bSearching = false;
	bool bFilmLost = false;
	FString Verdict;
	uint32 VerdictUntil = 0;
	uint32 Detection = 0;
	bool bPrompt = false;
	uint8 Hide = STRINGER_HIDE_BAG;
};

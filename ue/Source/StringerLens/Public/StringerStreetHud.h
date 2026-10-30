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
// Everything comes from StepOut and the DLL's cue table (FStringerSimBridge::CueLine). Nothing here decides gameplay.
// Line text lives in data/cues/lines_<day>.json (line id -> text; the copy is Knox's). A missing line shows its id.
struct STRINGERLENS_API FStringerStreetHud
{
	// Loads the line text; false (with OutErr) leaves ids-only captions.
	bool LoadLines(const FString& Day, FString& OutErr);
	void Update(uint32 Tick, const StepOut& Out, void* Sim);
	void Draw(AHUD& Hud, float W, float H) const;
	FString CaptionText() const { return Caption; }

private:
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

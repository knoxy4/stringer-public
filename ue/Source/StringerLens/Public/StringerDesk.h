#pragma once
#include "CoreMinimal.h"
#include "stringer_abi.h"

// The desk (data/editor/desk01.json, Knox's copy and numbers): the brief, the lean, the publish rule and the consequence
// lines. The shell never scores a frame: the desk only chooses which of the player's three picks runs, by
// ShotResult.score x narrative fit (stage fit x primary-faction fit), and which consequence line follows it.
struct STRINGERLENS_API FStringerDesk
{
	struct FConsequence
	{
		FString Id;
		FString Text;
		FString Stage;            // "" = any; "none" = before the first stage
		int32 MinFacePm = -1;     // -1 = any
		int32 MaxSubjectPm = -1;
		int32 Published = -1;     // -1 = any, 0 = nothing ran, 1 = a frame ran
	};

	FString Path;
	FString DeskName;
	FString Brief;
	FString LeanId;
	FString LeanText;
	double BriefSeconds = 30.0;
	TArray<FString> StageIds;     // data/events/day01.json "stages" ids; ShotResult.stage k = StageIds[k-1]
	TMap<FString, int32> StageFit;
	TMap<FString, int32> FactionFit;
	TArray<FConsequence> Consequences;

	bool Load(FString& OutError);

	FString StageId(uint8 Stage) const;
	static FString FactionId(int32 Faction);    // STRINGER_FACTION_* or -1 = none
	int32 FitPm(const ShotResult& S, int32 Faction) const;
	int32 DeskPm(const ShotResult& S, int32 Faction) const { return int32(int64(S.score) * FitPm(S, Faction) / 1000); }
	// First consequence whose "when" matches; S == nullptr = nothing was published.
	const FConsequence* Consequence(const ShotResult* S) const;
};

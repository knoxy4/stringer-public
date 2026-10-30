#include "StringerDesk.h"
#include "StringerCore.h"
#include "Dom/JsonObject.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	TSharedPtr<FJsonObject> ReadJson(const FString& Path)
	{
		FString Text;
		if (!FFileHelper::LoadFileToString(Text, *Path))
		{
			return nullptr;
		}
		TSharedPtr<FJsonObject> Root;
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
		return FJsonSerializer::Deserialize(Reader, Root) ? Root : nullptr;
	}

	FString CopyText(const TSharedPtr<FJsonObject>& Obj, const TCHAR* Field)
	{
		const TSharedPtr<FJsonObject>* Copy = nullptr;
		return Obj->TryGetObjectField(Field, Copy) && Copy ? (*Copy)->GetStringField(TEXT("text")) : FString();
	}

	// Known keys only: FJsonObject::Values' key type depends on UE_JSONOBJECT_LEGACY_STRING_KEYS.
	void ReadFits(const TSharedPtr<FJsonObject>& Rule, const TCHAR* Field, const TArray<FString>& Keys, TMap<FString, int32>& Out)
	{
		const TSharedPtr<FJsonObject>* Obj = nullptr;
		if (Rule->TryGetObjectField(Field, Obj) && Obj)
		{
			for (const FString& K : Keys)
			{
				int32 V = 0;
				if ((*Obj)->TryGetNumberField(K, V))
				{
					Out.Add(K, V);
				}
			}
		}
	}
}

bool FStringerDesk::Load(FString& OutError)
{
	const FString Data = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../data"));
	Path = Stringer::Arg(TEXT("StringerDesk"), Data / TEXT("editor/desk01.json"));
	const TSharedPtr<FJsonObject> Root = ReadJson(Path);
	if (!Root.IsValid())
	{
		OutError = TEXT("desk_unreadable ") + Path;
		return false;
	}
	DeskName = CopyText(Root, TEXT("desk"));
	Brief = CopyText(Root, TEXT("brief"));
	BriefSeconds = Root->HasField(TEXT("brief_seconds")) ? Root->GetNumberField(TEXT("brief_seconds")) : 30.0;
	const TSharedPtr<FJsonObject>* Lean = nullptr;
	if (Root->TryGetObjectField(TEXT("lean"), Lean) && Lean)
	{
		LeanId = (*Lean)->GetStringField(TEXT("id"));
		LeanText = CopyText(*Lean, TEXT("text"));
	}
	if (const TSharedPtr<FJsonObject> Events = ReadJson(Data / TEXT("events/day01.json")))
	{
		for (const TSharedPtr<FJsonValue>& V : Events->GetArrayField(TEXT("stages")))
		{
			StageIds.Add(V->AsObject()->GetStringField(TEXT("id")));
		}
	}
	const TSharedPtr<FJsonObject>* Rule = nullptr;
	if (Root->TryGetObjectField(TEXT("rule"), Rule) && Rule)
	{
		TArray<FString> Stages = StageIds;
		Stages.Add(TEXT("none"));
		TArray<FString> Factions;
		for (int32 F = -1; F <= STRINGER_FACTION_VEHICLE; ++F)
		{
			Factions.Add(FactionId(F));
		}
		ReadFits(*Rule, TEXT("stage_fit_pm"), Stages, StageFit);
		ReadFits(*Rule, TEXT("faction_fit_pm"), Factions, FactionFit);
	}
	const TArray<TSharedPtr<FJsonValue>>* Cons = nullptr;
	if (Root->TryGetArrayField(TEXT("consequences"), Cons) && Cons)
	{
		for (const TSharedPtr<FJsonValue>& V : *Cons)
		{
			const TSharedPtr<FJsonObject> C = V->AsObject();
			FConsequence Out;
			Out.Id = C->GetStringField(TEXT("id"));
			Out.Text = CopyText(C, TEXT("line"));
			const TSharedPtr<FJsonObject>* When = nullptr;
			if (C->TryGetObjectField(TEXT("when"), When) && When)
			{
				(*When)->TryGetStringField(TEXT("stage"), Out.Stage);
				(*When)->TryGetNumberField(TEXT("min_face_pm"), Out.MinFacePm);
				(*When)->TryGetNumberField(TEXT("max_subject_pm"), Out.MaxSubjectPm);
				bool bPub = false;
				if ((*When)->TryGetBoolField(TEXT("published"), bPub))
				{
					Out.Published = bPub ? 1 : 0;
				}
			}
			Consequences.Add(Out);
		}
	}
	if (Brief.IsEmpty() || Consequences.Num() == 0 || StageIds.Num() == 0)
	{
		OutError = TEXT("desk_incomplete ") + Path;
		return false;
	}
	return true;
}

FString FStringerDesk::StageId(uint8 Stage) const
{
	return Stage == 0 || Stage > StageIds.Num() ? FString(TEXT("none")) : StageIds[Stage - 1];
}

FString FStringerDesk::FactionId(int32 Faction)
{
	switch (Faction)
	{
	case STRINGER_FACTION_ARMY: return TEXT("army");
	case STRINGER_FACTION_MILITIA: return TEXT("militia");
	case STRINGER_FACTION_CROWD: return TEXT("crowd");
	case STRINGER_FACTION_MEDICS: return TEXT("medics");
	case STRINGER_FACTION_VEHICLE: return TEXT("vehicle");
	default: return TEXT("none");
	}
}

int32 FStringerDesk::FitPm(const ShotResult& S, int32 Faction) const
{
	const int32* St = StageFit.Find(StageId(S.stage));
	const int32* Fa = FactionFit.Find(FactionId(Faction));
	return (St ? *St : 500) * (Fa ? *Fa : 500) / 1000;
}

const FStringerDesk::FConsequence* FStringerDesk::Consequence(const ShotResult* S) const
{
	for (const FConsequence& C : Consequences)
	{
		if (C.Published >= 0 && C.Published != (S ? 1 : 0))
		{
			continue;
		}
		if (!S)
		{
			if (C.Stage.IsEmpty() && C.MinFacePm < 0 && C.MaxSubjectPm < 0)
			{
				return &C;
			}
			continue;
		}
		if ((!C.Stage.IsEmpty() && C.Stage != StageId(S->stage)) || (C.MinFacePm >= 0 && S->face_pm < C.MinFacePm)
			|| (C.MaxSubjectPm >= 0 && S->subject_pm > C.MaxSubjectPm))
		{
			continue;
		}
		return &C;
	}
	return nullptr;
}

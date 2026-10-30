#include "StringerStreetHud.h"
#include "StringerCore.h"
#include "StringerSimBridge.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/Font.h"
#include "GameFramework/HUD.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	constexpr uint32 Hz = STRINGER_TICK_HZ;
	const TCHAR* HideName(uint8 H)
	{
		return H == STRINGER_HIDE_BOOT ? TEXT("boot") : H == STRINGER_HIDE_DECOY ? TEXT("decoy roll") : TEXT("bag");
	}
}

bool FStringerStreetHud::LoadLines(const FString& Day, FString& OutErr)
{
	Lines.Reset();
	const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../data/cues") / (TEXT("lines_") + Day + TEXT(".json")));
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *Path))
	{
		OutErr = TEXT("no ") + Path;
		return false;
	}
	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		OutErr = TEXT("unreadable ") + Path;
		return false;
	}
	const TSharedPtr<FJsonObject>* Map = nullptr;
	if (!Root->TryGetObjectField(TEXT("lines"), Map) || !Map)
	{
		OutErr = TEXT("no \"lines\" object in ") + Path;
		return false;
	}
	for (const auto& Kv : (*Map)->Values)
	{
		FString V;
		if (Kv.Value.IsValid() && Kv.Value->TryGetString(V))
		{
			Lines.Add(FString(Kv.Key), V);
		}
	}
	return true;
}

void FStringerStreetHud::Update(uint32 Tick, const StepOut& Out, void* Sim)
{
	Now = Tick;
	FString Kind, Line;
	if (Out.cue_id != 0 && FStringerSimBridge::Get().CueLine(Sim, Out.cue_id, Out.cue_arg, Kind, Line))
	{
		const FString* Said = Lines.Find(Line);
		const FString Body = Said ? *Said : FString::Printf(TEXT("[%s]"), *Line);
		if (Kind == TEXT("radio"))
		{
			Caption = TEXT("RADIO   ") + Body;
			CaptionUntil = Tick + 4 * Hz;
		}
		else if (Kind == TEXT("vehicle"))
		{
			Caption = Body;
			CaptionUntil = Tick + 3 * Hz;
		}
	}
	if (Out.flags & STRINGER_OUT_GUNFIRE)
	{
		FlashUntil = Tick + 3;
		if (Tick >= CaptionUntil || !Caption.StartsWith(TEXT("RADIO")))
		{
			Caption = TEXT("[gunfire]");
			CaptionUntil = Tick + 2 * Hz;
		}
	}
	const bool bSearchNow = (Out.flags & STRINGER_OUT_SEARCHING) != 0;
	const bool bLostNow = (Out.flags & STRINGER_OUT_FILM_LOST) != 0;
	if (bSearching && !bSearchNow && !(Out.flags & STRINGER_OUT_HIT))
	{
		Verdict = bLostNow && !bFilmLost ? TEXT("They found the film.") : TEXT("They let you go. The film is still yours.");
		VerdictUntil = Tick + 4 * Hz;
	}
	bSearching = bSearchNow;
	bFilmLost = bLostNow;
	Detection = Out.detection_pm;
	bPrompt = (Out.flags & STRINGER_OUT_G2_PROMPT) != 0;
	Hide = Out.hide_spot;
}

void FStringerStreetHud::Draw(AHUD& Hud, float W, float H) const
{
	const FLinearColor Ink(0.92f, 0.90f, 0.84f, 0.95f);
	UFont* Small = UEngine::GetSmallFont();
	UFont* Medium = UEngine::GetMediumFont();
	auto Center = [&](const FString& Text, float Y, const FLinearColor& C, UFont* Font, float Scale)
	{
		float Tw = 0.f, Th = 0.f;
		Hud.GetTextSize(Text, Tw, Th, Font, Scale);
		Hud.DrawText(Text, C, (W - Tw) * 0.5f, Y, Font, Scale);
	};
	if (Detection > 0)
	{
		const float A = FMath::Clamp(Detection / 1000.f, 0.f, 1.f) * 0.85f;
		Hud.DrawRect(FLinearColor(0.92f, 0.90f, 0.84f, A), 0.f, 0.f, W, 4.f);
	}
	if (Now < FlashUntil)
	{
		Hud.DrawRect(FLinearColor(1.f, 1.f, 1.f, 0.22f), 0.f, 0.f, W, H);
	}
	if (bSearching)
	{
		Hud.DrawRect(FLinearColor(0.02f, 0.02f, 0.02f, 0.62f), 0.f, 0.f, W, H);
		Center(TEXT("Stopped. They're searching you."), H * 0.42f, Ink, Medium, 1.2f);
		Center(FString::Printf(TEXT("The exposed roll is in your %s."), HideName(Hide)), H * 0.42f + 40.f, Ink, Small, 1.3f);
	}
	else if (Now < VerdictUntil)
	{
		Center(Verdict, H * 0.42f, Ink, Medium, 1.2f);
	}
	if (bPrompt)
	{
		Center(TEXT("G2: press M where the frame will be"), H * 0.18f, Ink, Medium, 1.1f);
	}
	if (Now < CaptionUntil && !Caption.IsEmpty())
	{
		Center(Caption, H - 96.f, Ink, Small, 1.4f);
	}
}

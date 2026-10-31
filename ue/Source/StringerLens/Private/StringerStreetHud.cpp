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
	// The sim's reach for Enter and V/B (sim.rs EXTRACT_RADIUS_CM, LINK_RADIUS_CM), so a prompt only shows where the key works.
	constexpr double ExtractRadiusCm = 300.0;
	constexpr double LinkRadiusCm = 150.0;

	const TCHAR* HideName(uint8 H)
	{
		return H == STRINGER_HIDE_BOOT ? TEXT("boot") : H == STRINGER_HIDE_DECOY ? TEXT("decoy roll") : TEXT("bag");
	}

	bool ReadData(const FString& Rel, TSharedPtr<FJsonObject>& Root, FString& OutErr)
	{
		const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../data") / Rel);
		FString Text;
		if (!FFileHelper::LoadFileToString(Text, *Path))
		{
			OutErr = TEXT("no ") + Path;
			return false;
		}
		const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
		if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
		{
			OutErr = TEXT("unreadable ") + Path;
			return false;
		}
		return true;
	}

	FIntPoint PointOf(const TSharedPtr<FJsonObject>& O, const TCHAR* Field)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		return O->TryGetArrayField(Field, A) && A->Num() >= 2 ? FIntPoint(int32((*A)[0]->AsNumber()), int32((*A)[1]->AsNumber())) : FIntPoint::ZeroValue;
	}

	FIntRect RectOf(const TSharedPtr<FJsonObject>& O)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		return O->TryGetArrayField(TEXT("rect_cm"), A) && A->Num() >= 4
			? FIntRect(int32((*A)[0]->AsNumber()), int32((*A)[1]->AsNumber()), int32((*A)[2]->AsNumber()), int32((*A)[3]->AsNumber()))
			: FIntRect();
	}

	void RectsOf(const TSharedPtr<FJsonObject>& Root, const TCHAR* Field, TArray<FIntRect>& Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
		if (Root->TryGetArrayField(Field, A))
		{
			for (const TSharedPtr<FJsonValue>& V : *A)
			{
				Out.Add(RectOf(V->AsObject()));
			}
		}
	}

	// "street" -> "the street", "b1_f2" -> "floor 2", "b1_roof" -> "the roof".
	FString LevelText(const FString& Name)
	{
		if (Name.Contains(TEXT("roof"))) { return TEXT("the roof"); }
		const int32 F = Name.Find(TEXT("_f"));
		return F == INDEX_NONE ? TEXT("the ") + Name : TEXT("floor ") + Name.Mid(F + 2);
	}

	// Which way a point lies from where the player faces. Yaw grows clockwise from above, so positive is to the right.
	const TCHAR* BearingText(double RelDeg)
	{
		const double A = FMath::Abs(RelDeg);
		return A < 30.0 ? TEXT("ahead") : A > 150.0 ? TEXT("behind you") : RelDeg > 0.0 ? TEXT("to your right") : TEXT("to your left");
	}
}

const TArray<FString>& FStringerStreetHud::KeyLines()
{
	static const TArray<FString> K = {
		TEXT("WASD move     Mouse look     C crouch     Z prone"),
		TEXT("Left click shutter     36 frames, no preview, no reload"),
		TEXT("Wheel focus     Q/E aperture     R/F shutter speed"),
		TEXT("T/G ISO     [ ] lens     Hold Alt + mouse roll the camera"),
		TEXT("V/B up or down at a door or stairs"),
		TEXT("H where the roll is hidden"),
		TEXT("Enter at the safehouse: get out, ends the day"),
		TEXT("Esc: end the day now     Hold Tab: map and these keys"),
	};
	return K;
}

bool FStringerStreetHud::LoadField(const FString& Day, FString& OutErr)
{
	TSharedPtr<FJsonObject> Map;
	TSharedPtr<FJsonObject> Events;
	if (!ReadData(TEXT("map/block01.grid.json"), Map, OutErr) || !ReadData(TEXT("events/") + Day + TEXT(".json"), Events, OutErr))
	{
		return false;
	}
	RectsOf(Map, TEXT("buildings"), Buildings);
	RectsOf(Map, TEXT("streets"), Streets);
	RectsOf(Map, TEXT("courtyards"), Yards);
	const TSharedPtr<FJsonObject>* Cross = nullptr;
	if (Map->TryGetObjectField(TEXT("intersection"), Cross))
	{
		Streets.Add(RectOf(*Cross));
	}
	const TSharedPtr<FJsonObject>* Zones = nullptr;
	if (!Map->TryGetObjectField(TEXT("zones"), Zones))
	{
		OutErr = TEXT("no zones in the map");
		return false;
	}
	Safehouse = PointOf(*Zones, TEXT("safehouse"));
	Checkpoint = PointOf(*Zones, TEXT("checkpoint"));
	const TArray<TSharedPtr<FJsonValue>>* A = nullptr;
	if (Map->TryGetArrayField(TEXT("links"), A))
	{
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject> O = V->AsObject();
			FLink L;
			L.A = O->GetIntegerField(TEXT("a"));
			L.B = O->GetIntegerField(TEXT("b"));
			L.APos = PointOf(O, TEXT("a_pos"));
			L.BPos = PointOf(O, TEXT("b_pos"));
			L.Kind = O->GetStringField(TEXT("kind"));
			Links.Add(L);
		}
	}
	if (Map->TryGetArrayField(TEXT("levels"), A))
	{
		for (const TSharedPtr<FJsonValue>& V : *A)
		{
			const TSharedPtr<FJsonObject> O = V->AsObject();
			LevelNames.Add(O->GetIntegerField(TEXT("id")), LevelText(O->GetStringField(TEXT("name"))));
		}
	}
	const FIntPoint Cells = PointOf(Map, TEXT("size_cells"));
	MapSize = Cells.X * Map->GetIntegerField(TEXT("cell_cm"));
	DayTicks = uint32(Events->GetIntegerField(TEXT("duration_s"))) * Hz;
	return MapSize > 0;
}

double FStringerStreetHud::DistTo(const FIntPoint& Q) const
{
	return FVector2D(double(Q.X) - PlayerX, double(Q.Y) - PlayerY).Size();
}

void FStringerStreetHud::Prompts(TArray<FString>& Out) const
{
	if (MapSize == 0 || bSearching)
	{
		return;
	}
	const double Home = DistTo(Safehouse);
	const bool bHome = PlayerLevel == 0 && Home <= ExtractRadiusCm;
	if (bHome && bLeftSafehouse)
	{
		Out.Add(TEXT("Enter: get out. This ends the day."));
	}
	for (const FLink& L : Links)
	{
		if (L.A == PlayerLevel && DistTo(L.APos) <= LinkRadiusCm)
		{
			Out.Add(L.Kind == TEXT("door") ? TEXT("V: go in") : L.Kind == TEXT("ladder") ? TEXT("V: ladder to the roof") : TEXT("V: upstairs"));
		}
		if (L.B == PlayerLevel && DistTo(L.BPos) <= LinkRadiusCm)
		{
			Out.Add(L.Kind == TEXT("door") ? TEXT("B: go out") : L.Kind == TEXT("ladder") ? TEXT("B: ladder down") : TEXT("B: downstairs"));
		}
	}
	if (FramesLeft == 0 && !bHome)
	{
		const double Yaw = FMath::RadiansToDegrees(FMath::Atan2(double(Safehouse.Y) - PlayerY, double(Safehouse.X) - PlayerX));
		Out.Add(FString::Printf(TEXT("Out of film. Safehouse %d m, %s."), FMath::RoundToInt(Home / 100.0), BearingText(FMath::UnwindDegrees(Yaw - PlayerYawDeg))));
	}
}

bool FStringerStreetHud::LoadLines(const FString& Day, FString& OutErr)
{
	Lines.Reset();
	TSharedPtr<FJsonObject> Root;
	const FString Path = TEXT("cues/lines_") + Day + TEXT(".json");
	if (!ReadData(Path, Root, OutErr))
	{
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
	PlayerX = Out.player_x;
	PlayerY = Out.player_y;
	PlayerLevel = Out.player_level;
	PlayerYawDeg = Out.player_yaw_md / 1000.0;
	FramesLeft = Out.frames_left;
	if (MapSize > 0 && (PlayerLevel != 0 || DistTo(Safehouse) > ExtractRadiusCm))
	{
		bLeftSafehouse = true;
	}
	if (Out.flags & STRINGER_OUT_SHOT_TAKEN)
	{
		BlackoutUntil = Tick + 2;
	}
}

void FStringerStreetHud::DrawMap(AHUD& Hud, float W, float H) const
{
	const FLinearColor Ink(0.92f, 0.90f, 0.84f, 1.f), Dim(0.60f, 0.58f, 0.54f, 1.f), Mark(0.86f, 0.16f, 0.10f, 1.f);
	UFont* Small = UEngine::GetSmallFont();
	Hud.DrawRect(FLinearColor(0.02f, 0.02f, 0.02f, 0.86f), 0.f, 0.f, W, H);
	const float S = FMath::Min(W * 0.55f, H - 80.f);
	const float X0 = 32.f;
	const float Y0 = (H - S) * 0.5f;
	const float K = S / MapSize;
	// +Y runs down the screen: UE is left-handed, so turning right in the game turns clockwise here too.
	auto Sx = [&](int32 X) { return X0 + X * K; };
	auto Sy = [&](int32 Y) { return Y0 + Y * K; };
	auto Fill = [&](const FIntRect& R, const FLinearColor& C) { Hud.DrawRect(C, Sx(R.Min.X), Sy(R.Min.Y), R.Width() * K, R.Height() * K); };
	auto Dot = [&](const FIntPoint& P, float Half, const FLinearColor& C) { Hud.DrawRect(C, Sx(P.X) - Half, Sy(P.Y) - Half, Half * 2.f, Half * 2.f); };
	auto Label = [&](const TCHAR* Text, const FIntPoint& P, const FLinearColor& C, float Dx, float Dy) { Hud.DrawText(Text, C, Sx(P.X) + Dx, Sy(P.Y) + Dy, Small, 1.1f); };

	Fill(FIntRect(0, 0, MapSize, MapSize), FLinearColor(0.09f, 0.09f, 0.08f, 1.f));
	for (const FIntRect& R : Streets) { Fill(R, FLinearColor(0.24f, 0.24f, 0.23f, 1.f)); }
	for (const FIntRect& R : Yards) { Fill(R, FLinearColor(0.16f, 0.16f, 0.15f, 1.f)); }
	for (const FIntRect& R : Buildings) { Fill(R, FLinearColor(0.44f, 0.43f, 0.40f, 1.f)); }

	Dot(Safehouse, FMath::Max(4.f, float(ExtractRadiusCm) * K), Mark);
	Label(TEXT("SAFEHOUSE"), Safehouse, Ink, 10.f, -24.f);
	Label(TEXT("checkpoint"), Checkpoint, Ink, -30.f, -8.f);
	bool bDoor = false, bStairs = false;
	for (const FLink& L : Links)
	{
		if (L.Kind == TEXT("door") && !bDoor)
		{
			bDoor = true;
			Dot(L.APos, 3.f, Mark);
			Label(TEXT("door"), L.APos, Ink, 6.f, -8.f);
		}
		else if (L.Kind == TEXT("stair") && !bStairs)
		{
			bStairs = true;
			Dot(L.APos, 3.f, Mark);
			Label(TEXT("stairs, roof"), L.APos, FLinearColor::Black, -70.f, 6.f);
		}
	}

	const float Px = Sx(PlayerX), Py = Sy(PlayerY);
	const float Yaw = FMath::DegreesToRadians(float(PlayerYawDeg));
	Hud.DrawLine(Px, Py, Px + FMath::Cos(Yaw) * 20.f, Py + FMath::Sin(Yaw) * 20.f, Ink, 2.f);
	Hud.DrawRect(Ink, Px - 4.f, Py - 4.f, 8.f, 8.f);

	const float Tx = X0 + S + 28.f;
	float Ty = Y0;
	const FString* Where = LevelNames.Find(PlayerLevel);
	Hud.DrawText(FString::Printf(TEXT("You are on %s"), Where ? **Where : TEXT("the street")), Ink, Tx, Ty, Small, 1.2f);
	Ty += 34.f;
	for (const FString& Line : KeyLines())
	{
		Hud.DrawText(Line, Dim, Tx, Ty, Small, 1.1f);
		Ty += 22.f;
	}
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
	TArray<FString> PromptLines;
	Prompts(PromptLines);
	float PromptY = H * 0.66f;
	for (const FString& Line : PromptLines)
	{
		float Pw = 0.f, Ph = 0.f;
		Hud.GetTextSize(Line, Pw, Ph, Small, 1.4f);
		Hud.DrawRect(FLinearColor(0.f, 0.f, 0.f, 0.5f), (W - Pw) * 0.5f - 8.f, PromptY - 2.f, Pw + 16.f, Ph + 4.f);
		Center(Line, PromptY, Ink, Small, 1.4f);
		PromptY += Ph + 8.f;
	}
	const FLinearColor Dim(0.92f, 0.90f, 0.84f, 0.55f);
	if (DayTicks > 0)
	{
		const uint32 Left = DayTicks > Now ? (DayTicks - Now) / Hz : 0;
		const FString Clock = FString::Printf(TEXT("day left %u:%02u"), Left / 60, Left % 60);
		float Tw = 0.f, Th = 0.f;
		Hud.GetTextSize(Clock, Tw, Th, Small, 1.25f);
		Hud.DrawText(Clock, Ink, W - Tw - 24.f, 14.f, Small, 1.25f);
	}
	const FString Hint = TEXT("hold Tab: map, keys");
	float Hw = 0.f, Hh = 0.f;
	Hud.GetTextSize(Hint, Hw, Hh, Small, 1.1f);
	Hud.DrawText(Hint, Dim, W - Hw - 24.f, H - 42.f, Small, 1.1f);
	if (bMapHeld && MapSize > 0)
	{
		DrawMap(Hud, W, H);
	}
	if (Now < BlackoutUntil)
	{
		Hud.DrawRect(FLinearColor::Black, 0.f, 0.f, W, H);
	}
}

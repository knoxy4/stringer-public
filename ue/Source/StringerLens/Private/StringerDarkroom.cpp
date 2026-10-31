#include "StringerDarkroom.h"
#include "StringerCore.h"
#include "Dom/JsonObject.h"
#include "Engine/Engine.h"
#include "Engine/Texture2D.h"
#include "GameFramework/HUD.h"
#include "HAL/FileManager.h"
#include "ImageUtils.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#include "UnrealClient.h"

namespace
{
	const FLinearColor Paper(0.030f, 0.028f, 0.026f, 1.f);
	const FLinearColor Ink(0.92f, 0.90f, 0.84f, 1.f);
	const FLinearColor Dim(0.52f, 0.50f, 0.47f, 1.f);
	const FLinearColor Pencil(0.78f, 0.10f, 0.07f, 1.f);    // grease pencil = the one accent
	constexpr float BurnMax = 2.f;
	constexpr float BurnStep = 1.f / 3.f;
	constexpr int32 CaptionMax = 160;
	constexpr int32 RollFrames = STRINGER_ROLL_FRAMES;

	void Frame(AHUD& Hud, const FBox2D& R, const FLinearColor& C, float T)
	{
		const FVector2D S = R.GetSize();
		Hud.DrawRect(C, R.Min.X - T, R.Min.Y - T, S.X + 2 * T, T);
		Hud.DrawRect(C, R.Min.X - T, R.Max.Y, S.X + 2 * T, T);
		Hud.DrawRect(C, R.Min.X - T, R.Min.Y, T, S.Y);
		Hud.DrawRect(C, R.Max.X, R.Min.Y, T, S.Y);
	}

	FBox2D MakeRect(float X, float Y, float W, float H)
	{
		return FBox2D(FVector2D(X, Y), FVector2D(X + W, Y + H));
	}

	FString Settings(const ShotResult& S)
	{
		return FString::Printf(TEXT("1/%d   f/%.1f   ISO %d   %d mm"), S.shutter_denom, S.aperture_x10 / 10.0, S.iso, S.focal_mm);
	}

	TCHAR KeyChar(const FKey& K, bool bShift)
	{
		const FString N = K.GetFName().ToString();
		if (N.Len() == 1 && N[0] >= TEXT('A') && N[0] <= TEXT('Z'))
		{
			return bShift ? N[0] : TChar<TCHAR>::ToLower(N[0]);
		}
		static const FKey Digits[] = { EKeys::Zero, EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six,
			EKeys::Seven, EKeys::Eight, EKeys::Nine };
		for (int32 d = 0; d < 10; ++d)
		{
			if (K == Digits[d])
			{
				return bShift ? (d == 1 ? TEXT('!') : 0) : TCHAR(TEXT('0') + d);
			}
		}
		if (K == EKeys::SpaceBar) { return TEXT(' '); }
		if (K == EKeys::Period) { return TEXT('.'); }
		if (K == EKeys::Comma) { return TEXT(','); }
		if (K == EKeys::Hyphen) { return bShift ? TEXT('_') : TEXT('-'); }
		if (K == EKeys::Apostrophe) { return bShift ? TEXT('"') : TEXT('\''); }
		if (K == EKeys::Semicolon) { return bShift ? TEXT(':') : TEXT(';'); }
		if (K == EKeys::Slash) { return bShift ? TEXT('?') : TEXT('/'); }
		return 0;
	}

	TSharedPtr<FJsonValue> Num(double V) { return MakeShared<FJsonValueNumber>(FMath::RoundToDouble(V * 10000.0) / 10000.0); }
}

bool UStringerDarkroom::GateUnlocked(FString& OutWhy)
{
	const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../docs/GATES.md"));
	TArray<FString> Lines;
	if (!FFileHelper::LoadFileToStringArray(Lines, *Path))
	{
		OutWhy = TEXT("no_gates_file");
		return false;
	}
	bool bInLog = false;
	int32 Fails = 0;
	for (const FString& L : Lines)
	{
		if (L.StartsWith(TEXT("## ")))
		{
			bInLog = L.Contains(TEXT("Results log"));
			continue;
		}
		if (!bInLog || !L.TrimStart().StartsWith(TEXT("|")))
		{
			continue;
		}
		// | Gate | Date | Knox verdict | Grader | Notes |
		TArray<FString> Cells;
		L.ParseIntoArray(Cells, TEXT("|"), false);
		if (Cells.Num() < 4)
		{
			continue;
		}
		const FString Gate = Cells[1].TrimStartAndEnd();
		const FString Verdict = Cells[3].TrimStartAndEnd();
		if (Gate.StartsWith(TEXT("G0")) && Verdict.StartsWith(TEXT("PASS")))
		{
			OutWhy = FString::Printf(TEXT("gates_g0=%s"), *Verdict.Replace(TEXT(" "), TEXT("_")));
			return true;
		}
		if (Gate.StartsWith(TEXT("G0")) && Verdict.StartsWith(TEXT("FAIL")))
		{
			++Fails;
		}
	}
	if (Fails >= 2)
	{
		OutWhy = TEXT("gates_g0=RETHINK");
		return true;
	}
	OutWhy = Fails > 0 ? TEXT("g0_retry_open") : TEXT("g0_not_judged");
	return false;
}

void UStringerDarkroom::Begin(const FString& InRunDir, const FStringerDesk* InDesk, const TArray<FShot>& InShots, bool bInRollLost,
	bool bInUnlocked, bool bInBot)
{
	RunDir = InRunDir;
	DevDir = RunDir / TEXT("dev");
	Desk = InDesk;
	Shots = InShots;
	if (Shots.Num() > RollFrames)
	{
		Shots.SetNum(RollFrames);
	}
	bRollLost = bInRollLost;
	bBot = bInBot;
	Lost.Init(false, Shots.Num());
	Missing.Init(false, Shots.Num());
	for (int32 i = 0; i < Shots.Num(); ++i)
	{
		Lost[i] = bRollLost || (Shots[i].S.flags & STRINGER_SHOT_LOST) != 0;
	}
	Thumbs.Init(nullptr, RollFrames);
	Fulls.Init(nullptr, RollFrames);
	if (!bInUnlocked)
	{
		Phase = EPhase::Locked;
		OutcomeText = TEXT("locked");
		return;
	}
	OutcomeText = TEXT("darkroom");
	StartDevelop();
}

void UStringerDarkroom::StartDevelop()
{
	DevExpected = 0;
	for (int32 i = 0; i < Shots.Num(); ++i)
	{
		DevExpected += Lost[i] ? 0 : 1;
	}
	LoadNext = 0;
	if (DevExpected == 0)
	{
		UE_LOG(LogStringer, Display, TEXT("STRINGER darkroom: nothing to develop (%d exposed, all lost)"), Shots.Num());
		Phase = EPhase::Loading;
		return;
	}
	const FString Py = Stringer::Arg(TEXT("StringerPython"), TEXT("C:/Python313/python.exe"));    // S1: never `py`
	const FString Script = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../tools/develop.py"));
	const FString Params = FString::Printf(TEXT("\"%s\" --play \"%s\""), *Script, *RunDir);
	Proc = FPlatformProcess::CreateProc(*Py, *Params, false, true, true, nullptr, 0, nullptr, nullptr);
	DevStart = FPlatformTime::Seconds();
	if (!Proc.IsValid())
	{
		UE_LOG(LogStringer, Error, TEXT("STRINGER darkroom: could not start %s %s"), *Py, *Params);
		DevCode = -1;
		Phase = EPhase::Loading;
		return;
	}
	UE_LOG(LogStringer, Display, TEXT("STRINGER darkroom: developing %d frames (%d lost): %s %s"), DevExpected,
		Shots.Num() - DevExpected, *Py, *Params);
	Phase = EPhase::Developing;
}

void UStringerDarkroom::PollDevelop()
{
	TArray<FString> Found;
	IFileManager::Get().FindFiles(Found, *(DevDir / TEXT("shot_*_t.png")), true, false);
	DevDone = Found.Num();
	if (FPlatformProcess::IsProcRunning(Proc))
	{
		if (FPlatformTime::Seconds() - DevStart > 900.0)
		{
			FPlatformProcess::TerminateProc(Proc, true);
			UE_LOG(LogStringer, Error, TEXT("STRINGER darkroom: develop timed out after 900 s"));
		}
		return;
	}
	FPlatformProcess::GetProcReturnCode(Proc, &DevCode);
	FPlatformProcess::CloseProc(Proc);
	UE_LOG(LogStringer, Display, TEXT("STRINGER darkroom: develop exit=%d, %d/%d prints, %.1f s"), DevCode, DevDone, DevExpected,
		FPlatformTime::Seconds() - DevStart);
	Phase = EPhase::Loading;
}

FString UStringerDarkroom::Png(int32 Frame, bool bThumb) const
{
	return DevDir / FString::Printf(TEXT("shot_%02u%s.png"), Shots[Frame].S.shot_id, bThumb ? TEXT("_t") : TEXT(""));
}

bool UStringerDarkroom::IsUsable(int32 Frame) const
{
	return Frame >= 0 && Frame < Shots.Num() && !Lost[Frame] && !Missing[Frame];
}

int32 UStringerDarkroom::Usable() const
{
	int32 N = 0;
	for (int32 i = 0; i < Shots.Num(); ++i)
	{
		N += IsUsable(i) ? 1 : 0;
	}
	return N;
}

UTexture2D* UStringerDarkroom::Full(int32 Frame)
{
	if (!IsUsable(Frame))
	{
		return nullptr;
	}
	if (!Fulls[Frame])
	{
		Fulls[Frame] = FImageUtils::ImportFileAsTexture2D(Png(Frame, false));
	}
	return Fulls[Frame] ? Fulls[Frame].Get() : Thumbs[Frame].Get();
}

bool UStringerDarkroom::Step(const FStringerKbm& K, const FVector2D& Mouse)
{
	const bool bDown = K.Down.Contains(EKeys::LeftMouseButton);
	const bool bPress = K.Pressed.Contains(EKeys::LeftMouseButton);
	const bool bRelease = (bLmbWas || bPress) && !bDown;
	bLmbWas = bDown;
	++BotFrames;
	switch (Phase)
	{
	case EPhase::Locked:
		if (bBot && BotFrames == 8)
		{
			FScreenshotRequest::RequestScreenshot(RunDir / TEXT("ui_locked.png"), true, false);
		}
		if ((bBot && BotFrames > 15) || (!bBot && K.Pressed.Num() > 0))
		{
			bFinished = true;
		}
		break;
	case EPhase::Developing:
		PollDevelop();
		break;
	case EPhase::Loading:
		// One print a frame: the sheet fills in while the prints "dry".
		if (LoadNext < Shots.Num())
		{
			if (!Lost[LoadNext])
			{
				const FString P = Png(LoadNext, true);
				Thumbs[LoadNext] = FPaths::FileExists(P) ? FImageUtils::ImportFileAsTexture2D(P) : nullptr;
				Missing[LoadNext] = Thumbs[LoadNext] == nullptr;
			}
			++LoadNext;
		}
		else
		{
			UE_LOG(LogStringer, Display, TEXT("STRINGER darkroom: contact sheet: %d exposed, %d usable, need %d picks"), Shots.Num(),
				Usable(), NeedPicks());
			Phase = EPhase::Sheet;
			BotFrames = 0;
		}
		break;
	case EPhase::Sheet:
		StepSheet(K, Mouse, bPress);
		break;
	case EPhase::Print:
		StepPrint(K, Mouse, bPress, bRelease);
		break;
	case EPhase::Wire:
		if ((bBot && BotFrames > 45) || (!bBot && (K.Pressed.Contains(EKeys::Enter) || K.Pressed.Contains(EKeys::Escape))))
		{
			bFinished = true;
		}
		break;
	case EPhase::Done:
		break;
	}
	if (bBot)
	{
		StepBot();
	}
	return bFinished;
}

void UStringerDarkroom::StepSheet(const FStringerKbm& K, const FVector2D& Mouse, bool bPress)
{
	Hover = -1;
	for (int32 i = 0; i < CellRects.Num(); ++i)
	{
		if (CellRects[i].IsInside(Mouse))
		{
			Hover = i;
		}
	}
	if (bPress && Hover >= 0)
	{
		const int32 Have = Picks.IndexOfByPredicate([this](const FPick& P) { return P.Frame == Hover; });
		if (Have != INDEX_NONE)
		{
			Picks.RemoveAt(Have);
			Note.Reset();
		}
		else if (!IsUsable(Hover))
		{
			Note = Hover >= Shots.Num() ? TEXT("Unexposed.") : TEXT("Nothing on that frame.");
		}
		else if (Picks.Num() >= NeedPicks())
		{
			Note = TEXT("Three frames, no more. Unpick one first.");
		}
		else
		{
			FPick P;
			P.Frame = Hover;
			Picks.Add(P);
			Note.Reset();
		}
	}
	if (K.Pressed.Contains(EKeys::Enter))
	{
		if (Picks.Num() == NeedPicks())
		{
			if (Picks.Num() == 0)
			{
				ToWire();
			}
			else
			{
				ToPrint();
			}
		}
		else
		{
			Note = FString::Printf(TEXT("Pick %d."), NeedPicks());
		}
	}
	else if (K.Pressed.Contains(EKeys::Escape))
	{
		OutcomeText = TEXT("abandoned");
		Picks.Reset();
		Published = -1;
		WriteWire();
		bFinished = true;
	}
}

void UStringerDarkroom::ToPrint()
{
	Picks.Sort([](const FPick& A, const FPick& B) { return A.Frame < B.Frame; });
	Active = 0;
	bDragging = bSliding = false;
	Phase = EPhase::Print;
	BotFrames = 0;
	UE_LOG(LogStringer, Display, TEXT("STRINGER darkroom: enlarger, %d picks"), Picks.Num());
}

void UStringerDarkroom::TypeInto(FString& Text, const FStringerKbm& K)
{
	const bool bShift = K.Held(EKeys::LeftShift) || K.Held(EKeys::RightShift);
	for (const FKey& Key : K.Pressed)
	{
		if (Key == EKeys::BackSpace)
		{
			Text = Text.LeftChop(1);
		}
		else if (const TCHAR C = KeyChar(Key, bShift))
		{
			if (Text.Len() < CaptionMax)
			{
				Text.AppendChar(C);
			}
		}
	}
}

void UStringerDarkroom::StepPrint(const FStringerKbm& K, const FVector2D& Mouse, bool bPress, bool bRelease)
{
	if (Picks.Num() == 0)
	{
		ToWire();
		return;
	}
	FPick& P = Picks[Active];
	if (K.Pressed.Contains(EKeys::Tab) || K.Pressed.Contains(EKeys::Right))
	{
		Active = (Active + 1) % Picks.Num();
		return;
	}
	if (K.Pressed.Contains(EKeys::Left))
	{
		Active = (Active + Picks.Num() - 1) % Picks.Num();
		return;
	}
	if (K.Pressed.Contains(EKeys::Enter))
	{
		ToWire();
		return;
	}
	if (K.Pressed.Contains(EKeys::Escape))
	{
		Phase = EPhase::Sheet;
		return;
	}
	if (K.Pressed.Contains(EKeys::RightMouseButton))
	{
		P.Crop = FBox2D(FVector2D(0, 0), FVector2D(1, 1));
	}
	const int32 Wheel = (K.Pressed.Contains(EKeys::MouseScrollUp) || K.Pressed.Contains(EKeys::Up) ? 1 : 0)
		- (K.Pressed.Contains(EKeys::MouseScrollDown) || K.Pressed.Contains(EKeys::Down) ? 1 : 0);
	if (Wheel != 0)
	{
		P.BurnEv = FMath::Clamp(FMath::RoundToFloat((P.BurnEv + Wheel * BurnStep) * 3.f) / 3.f, -BurnMax, BurnMax);
	}
	if (bPress)
	{
		for (int32 i = 0; i < PickRects.Num() && i < Picks.Num(); ++i)
		{
			if (PickRects[i].IsInside(Mouse))
			{
				Active = i;
				return;
			}
		}
		if (SliderRect.IsInside(Mouse))
		{
			bSliding = true;
		}
		else if (ImageRect.IsInside(Mouse))
		{
			bDragging = true;
			const FVector2D S = ImageRect.GetSize();
			Anchor = FVector2D((Mouse.X - ImageRect.Min.X) / S.X, (Mouse.Y - ImageRect.Min.Y) / S.Y);
			DragCrop = FBox2D(Anchor, Anchor);
		}
	}
	if (bSliding)
	{
		const float T = (Mouse.X - SliderRect.Min.X) / FMath::Max(1.f, float(SliderRect.GetSize().X));
		P.BurnEv = FMath::Clamp(FMath::RoundToFloat(FMath::Lerp(-BurnMax, BurnMax, T) * 6.f) / 6.f, -BurnMax, BurnMax);
	}
	if (bDragging)
	{
		// Aspect locked 3:2: the frame is 3:2, so equal normalized spans keep the print 3:2.
		const FVector2D S = ImageRect.GetSize();
		const FVector2D Uv((Mouse.X - ImageRect.Min.X) / S.X, (Mouse.Y - ImageRect.Min.Y) / S.Y);
		const double Du = Uv.X - Anchor.X, Dv = Uv.Y - Anchor.Y;
		double Side = FMath::Max(FMath::Abs(Du), FMath::Abs(Dv));
		Side = FMath::Min(Side, Du >= 0 ? 1.0 - Anchor.X : Anchor.X);
		Side = FMath::Min(Side, Dv >= 0 ? 1.0 - Anchor.Y : Anchor.Y);
		const FVector2D End(Anchor.X + (Du >= 0 ? Side : -Side), Anchor.Y + (Dv >= 0 ? Side : -Side));
		DragCrop = FBox2D(FVector2D(FMath::Min(Anchor.X, End.X), FMath::Min(Anchor.Y, End.Y)),
			FVector2D(FMath::Max(Anchor.X, End.X), FMath::Max(Anchor.Y, End.Y)));
	}
	if (bRelease)
	{
		if (bDragging && DragCrop.GetSize().X >= 0.1)
		{
			P.Crop = DragCrop;
		}
		bDragging = bSliding = false;
	}
	TypeInto(P.Caption, K);
	ImpliedFacesPass(P);
}

void UStringerDarkroom::ToWire()
{
	bDragging = bSliding = false;
	Published = -1;
	int32 Best = -1;
	for (int32 i = 0; i < Picks.Num(); ++i)
	{
		const FShot& Sh = Shots[Picks[i].Frame];
		const int32 D = Desk ? Desk->DeskPm(Sh.S, Sh.Faction) : Sh.S.score;
		if (D > Best)
		{
			Best = D;
			Published = i;
		}
	}
	const FStringerDesk::FConsequence* C = Desk ? Desk->Consequence(Published >= 0 ? &Shots[Picks[Published].Frame].S : nullptr) : nullptr;
	ConsequenceId = C ? C->Id : TEXT("none");
	ConsequenceText = C ? C->Text : FString();
	OutcomeText = TEXT("wire");
	WriteWire();
	Phase = EPhase::Wire;
	BotFrames = 0;
	UE_LOG(LogStringer, Display, TEXT("STRINGER darkroom: wire published=%s score=%d consequence=%s -> %s"),
		Published >= 0 ? *FString::Printf(TEXT("shot_%02u"), Shots[Picks[Published].Frame].S.shot_id) : TEXT("none"),
		Published >= 0 ? Shots[Picks[Published].Frame].S.score : 0, *ConsequenceId, *(RunDir / TEXT("wire.json")));
}

void UStringerDarkroom::WriteWire()
{
	const TSharedPtr<FJsonObject> Root = MakeShared<FJsonObject>();
	Root->SetNumberField(TEXT("version"), 1);
	Root->SetStringField(TEXT("outcome"), OutcomeText);
	Root->SetStringField(TEXT("desk"), Desk ? FPaths::GetCleanFilename(Desk->Path) : FString());
	Root->SetStringField(TEXT("lean"), Desk ? Desk->LeanId : FString());
	Root->SetStringField(TEXT("rule"), TEXT("desk_pm = ShotResult.score * stage_fit_pm * faction_fit_pm / 1e6; highest desk_pm runs, tie = earlier pick"));
	Root->SetStringField(TEXT("crop_aspect"), TEXT("3:2 locked"));
	TArray<TSharedPtr<FJsonValue>> LostIds, MissingIds;
	for (int32 i = 0; i < Shots.Num(); ++i)
	{
		if (Lost[i]) { LostIds.Add(Num(i + 1)); }
		if (Missing[i]) { MissingIds.Add(Num(i + 1)); }
	}
	const TSharedPtr<FJsonObject> Roll = MakeShared<FJsonObject>();
	Roll->SetNumberField(TEXT("exposed"), Shots.Num());
	Roll->SetBoolField(TEXT("roll_lost"), bRollLost);
	Roll->SetArrayField(TEXT("lost_frames"), LostIds);
	Roll->SetArrayField(TEXT("undeveloped_frames"), MissingIds);
	Roll->SetNumberField(TEXT("develop_exit"), DevCode);
	Root->SetObjectField(TEXT("roll"), Roll);

	TArray<TSharedPtr<FJsonValue>> PickVals;
	for (int32 i = 0; i < Picks.Num(); ++i)
	{
		const FPick& P = Picks[i];
		const FShot& Sh = Shots[P.Frame];
		const TSharedPtr<FJsonObject> O = MakeShared<FJsonObject>();
		O->SetNumberField(TEXT("frame"), P.Frame + 1);
		O->SetNumberField(TEXT("shot_id"), Sh.S.shot_id);
		const TArray<TSharedPtr<FJsonValue>> Crop = { Num(P.Crop.Min.X), Num(P.Crop.Min.Y), Num(P.Crop.Max.X), Num(P.Crop.Max.Y) };
		O->SetArrayField(TEXT("crop"), Crop);
		O->SetNumberField(TEXT("burn_ev"), FMath::RoundToDouble(P.BurnEv * 1000.0) / 1000.0);
		O->SetStringField(TEXT("caption"), P.Caption);
		O->SetNumberField(TEXT("score"), Sh.S.score);
		O->SetStringField(TEXT("stage"), Desk ? Desk->StageId(Sh.S.stage) : FString());
		O->SetStringField(TEXT("faction"), FStringerDesk::FactionId(Sh.Faction));
		O->SetNumberField(TEXT("fit_pm"), Desk ? Desk->FitPm(Sh.S, Sh.Faction) : 1000);
		O->SetNumberField(TEXT("desk_pm"), Desk ? Desk->DeskPm(Sh.S, Sh.Faction) : Sh.S.score);
		PickVals.Add(MakeShared<FJsonValueObject>(O));
	}
	Root->SetArrayField(TEXT("picks"), PickVals);
	if (Published >= 0)
	{
		const ShotResult& S = Shots[Picks[Published].Frame].S;
		Root->SetNumberField(TEXT("published_pick"), Published);
		Root->SetNumberField(TEXT("published_shot_id"), S.shot_id);
		Root->SetNumberField(TEXT("score"), S.score);
		const TSharedPtr<FJsonObject> B = MakeShared<FJsonObject>();
		B->SetNumberField(TEXT("subject_pm"), S.subject_pm);
		B->SetNumberField(TEXT("face_pm"), S.face_pm);
		B->SetNumberField(TEXT("timing_pm"), S.timing_pm);
		B->SetNumberField(TEXT("focus_pm"), S.focus_pm);
		B->SetNumberField(TEXT("blur_pm"), S.blur_pm);
		B->SetNumberField(TEXT("exposure_pm"), S.exposure_pm);
		B->SetNumberField(TEXT("horizon_pm"), S.horizon_pm);
		Root->SetObjectField(TEXT("breakdown"), B);
	}
	else
	{
		Root->SetField(TEXT("published_shot_id"), MakeShared<FJsonValueNull>());
	}
	Root->SetStringField(TEXT("consequence"), ConsequenceId);
	Root->SetStringField(TEXT("consequence_text"), ConsequenceText);
	Root->SetStringField(TEXT("todo"), TEXT("implied faces (G4-F); brush burn/dodge (M1 = global exposure)"));
	FString Text;
	const TSharedRef<TJsonWriter<>> Writer = TJsonWriterFactory<>::Create(&Text);
	FJsonSerializer::Serialize(Root.ToSharedRef(), Writer);
	FFileHelper::SaveStringToFile(Text + TEXT("\n"), *(RunDir / TEXT("wire.json")), FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

void UStringerDarkroom::StepBot()
{
	// The playbot's darkroom hand: picks spread over the roll, a crop, a burn, a caption each, then the wire.
	// Agent-only UI check (this is the playbot with -StringerDarkroom; files stay in the run dir under _scratch).
	auto Shot = [this](const TCHAR* Name) { FScreenshotRequest::RequestScreenshot(RunDir / FString::Printf(TEXT("ui_%s.png"), Name), true, false); };
	if (Phase == EPhase::Sheet && BotFrames >= 2 && BotFrames <= 5)
	{
		for (int32 i = 0; i < Shots.Num(); ++i)
		{
			if (IsUsable(i)) { Hover = i; break; }
		}
	}
	if (Phase == EPhase::Sheet && BotFrames == 3)
	{
		Shot(TEXT("sheet"));
	}
	else if (Phase == EPhase::Print && BotFrames == 9)
	{
		Shot(TEXT("print"));
	}
	else if (Phase == EPhase::Wire && BotFrames == 20)
	{
		Shot(TEXT("wire"));
	}
	else if (Phase == EPhase::Sheet && BotFrames == 6)
	{
		TArray<int32> Use;
		for (int32 i = 0; i < Shots.Num(); ++i)
		{
			if (IsUsable(i)) { Use.Add(i); }
		}
		Picks.Reset();
		if (Use.Num() > 0)
		{
			for (const int32 Idx : { 0, Use.Num() / 2, Use.Num() - 1 })
			{
				if (!Picks.ContainsByPredicate([&](const FPick& P) { return P.Frame == Use[Idx]; }) && Picks.Num() < NeedPicks())
				{
					FPick P;
					P.Frame = Use[Idx];
					Picks.Add(P);
				}
			}
		}
		if (Picks.Num() == 0) { ToWire(); } else { ToPrint(); }
	}
	else if (Phase == EPhase::Print && BotFrames == 6)
	{
		static const float Ev[] = { 1.f / 3.f, -1.f / 3.f, 0.f };
		for (int32 i = 0; i < Picks.Num(); ++i)
		{
			const double Side = i == 2 ? 1.0 : 0.8 - 0.15 * i;
			const FVector2D Min(FMath::Min(0.5 * (1.0 - Side) + 0.04 * i, 1.0 - Side), 0.5 * (1.0 - Side));
			Picks[i].Crop = FBox2D(Min, Min + FVector2D(Side, Side));
			Picks[i].BurnEv = Ev[i];
			Picks[i].Caption = FString::Printf(TEXT("Playbot frame %d: soldiers hold the checkpoint on Market Street."), Picks[i].Frame + 1);
		}
	}
	else if (Phase == EPhase::Print && BotFrames == 12)
	{
		ToWire();
	}
}

// ---------------------------------------------------------------------------------------------------------------- draw

void UStringerDarkroom::Layout()
{
	const float M = 32.f;
	CellRects.Reset();
	PickRects.Reset();
	if (Phase == EPhase::Sheet)
	{
		const float Gap = 6.f, Label = 16.f;
		float CellW = (W * 0.56f - 5 * Gap) / 6.f;
		float CellH = CellW * 2.f / 3.f;
		const float MaxH = (H - 150.f) / 6.f - Label;
		if (CellH > MaxH)
		{
			CellH = MaxH;
			CellW = CellH * 1.5f;
		}
		for (int32 i = 0; i < RollFrames; ++i)
		{
			CellRects.Add(MakeRect(M + (i % 6) * (CellW + Gap), 76.f + (i / 6) * (CellH + Label), CellW, CellH));
		}
		const float X = M + 6 * (CellW + Gap) + M;
		const float Lw = FMath::Max(100.f, W - X - M);
		ImageRect = MakeRect(X, 76.f, Lw, FMath::Min(Lw * 2.f / 3.f, H * 0.6f));
	}
	else if (Phase == EPhase::Print || Phase == EPhase::Wire)
	{
		float Iw = W * (Phase == EPhase::Print ? 0.64f : 0.58f);
		float Ih = Iw * 2.f / 3.f;
		const float Top = Phase == EPhase::Print ? 70.f : 112.f;
		const float MaxH = H - Top - (Phase == EPhase::Print ? 170.f : 150.f);
		if (Ih > MaxH)
		{
			Ih = MaxH;
			Iw = Ih * 1.5f;
		}
		ImageRect = MakeRect(M, Top, Iw, Ih);
		SliderRect = MakeRect(M + 150.f, ImageRect.Max.Y + 26.f, FMath::Min(360.f, Iw * 0.5f), 14.f);
		const float X = ImageRect.Max.X + M;
		const float Pw = FMath::Max(80.f, W - X - M);
		const float Ph = FMath::Min(Pw * 2.f / 3.f, (H - 220.f) / 3.f);
		for (int32 i = 0; i < 3; ++i)
		{
			PickRects.Add(MakeRect(X, Top + 24.f + i * (Ph + 28.f), Ph * 1.5f, Ph));
		}
	}
}

void UStringerDarkroom::DrawCentered(AHUD& Hud, const FString& Text, float Y, const FLinearColor& Color, UFont* Font, float Scale)
{
	float Tw = 0.f, Th = 0.f;
	Hud.GetTextSize(Text, Tw, Th, Font, Scale);
	Hud.DrawText(Text, Color, (W - Tw) * 0.5f, Y, Font, Scale);
}

float UStringerDarkroom::DrawWrapped(AHUD& Hud, const FString& Text, float X, float Y, float MaxW, const FLinearColor& Color, UFont* Font, float Scale)
{
	TArray<FString> Words;
	Text.ParseIntoArray(Words, TEXT(" "), true);
	FString Line;
	float Lh = 0.f;
	for (int32 i = 0; i <= Words.Num(); ++i)
	{
		const FString Try = i < Words.Num() ? (Line.IsEmpty() ? Words[i] : Line + TEXT(" ") + Words[i]) : FString();
		float Tw = 0.f, Th = 0.f;
		if (i < Words.Num())
		{
			Hud.GetTextSize(Try, Tw, Th, Font, Scale);
			Lh = FMath::Max(Lh, Th);
		}
		if (i == Words.Num() || (Tw > MaxW && !Line.IsEmpty()))
		{
			Hud.DrawText(Line, Color, X, Y, Font, Scale);
			Y += Lh * 1.15f;
			Line = i < Words.Num() ? Words[i] : FString();
		}
		else
		{
			Line = Try;
		}
	}
	return Y;
}

void UStringerDarkroom::DrawPrint(AHUD& Hud, UTexture2D* Tex, const FBox2D& R, const FBox2D& Crop, float Ev)
{
	const FVector2D S = R.GetSize();
	if (!Tex)
	{
		Hud.DrawRect(FLinearColor::Black, R.Min.X, R.Min.Y, S.X, S.Y);
		return;
	}
	const FVector2D C = Crop.GetSize();
	Hud.DrawTexture(Tex, R.Min.X, R.Min.Y, S.X, S.Y, Crop.Min.X, Crop.Min.Y, C.X, C.Y, FLinearColor::White, BLEND_Opaque);
	// Global burn/dodge (M1): burn = a black veil; dodge = the print added onto itself in <=1x passes.
	const float K = FMath::Pow(2.f, Ev);
	if (K < 1.f)
	{
		Hud.DrawRect(FLinearColor(0, 0, 0, 1.f - K), R.Min.X, R.Min.Y, S.X, S.Y);
	}
	else if (K > 1.f)
	{
		const int32 Passes = FMath::CeilToInt(K - 1.f);
		const float Each = (K - 1.f) / Passes;
		for (int32 p = 0; p < Passes; ++p)
		{
			Hud.DrawTexture(Tex, R.Min.X, R.Min.Y, S.X, S.Y, Crop.Min.X, Crop.Min.Y, C.X, C.Y, FLinearColor(Each, Each, Each, 1.f), BLEND_Additive);
		}
	}
}

void UStringerDarkroom::Draw(AHUD& Hud, float ClipX, float ClipY)
{
	W = ClipX;
	H = ClipY;
	Layout();
	UFont* Large = UEngine::GetLargeFont();
	UFont* Medium = UEngine::GetMediumFont();
	UFont* Small = UEngine::GetSmallFont();
	Hud.DrawRect(Paper, 0, 0, W, H);

	switch (Phase)
	{
	case EPhase::Locked:
		DrawCentered(Hud, Ending, H * 0.42f - 44.f, Dim, Medium, 1.f);
		DrawCentered(Hud, TEXT("Roll sent to the darkroom."), H * 0.42f, Ink, Large, 1.f);
		DrawCentered(Hud, TEXT("The darkroom opens after G0 is judged."), H * 0.42f + 44.f, Dim, Medium, 1.f);
		DrawCentered(Hud, TEXT("Press any key to close the day."), H - 60.f, Dim, Small, 1.2f);
		return;
	case EPhase::Developing:
	case EPhase::Loading:
	{
		const bool bDry = Phase == EPhase::Loading;
		DrawCentered(Hud, bDry ? TEXT("DRYING PRINTS") : TEXT("DEVELOPING"), H * 0.36f, Ink, Large, 1.f);
		const int32 LostN = Shots.Num() - DevExpected;
		DrawCentered(Hud, FString::Printf(TEXT("Roll 1  -  %d exposed%s"), Shots.Num(),
			LostN > 0 ? *FString::Printf(TEXT(", %d lost"), LostN) : TEXT("")), H * 0.36f + 42.f, Dim, Medium, 1.f);
		const float Bw = FMath::Min(480.f, W * 0.5f), Bx = (W - Bw) * 0.5f, By = H * 0.36f + 90.f;
		const float Frac = bDry ? (Shots.Num() > 0 ? float(LoadNext) / Shots.Num() : 1.f)
			: (DevExpected > 0 ? float(DevDone) / DevExpected : 1.f);
		Hud.DrawRect(FLinearColor(0.12f, 0.11f, 0.10f, 1.f), Bx, By, Bw, 6.f);
		Hud.DrawRect(Pencil, Bx, By, Bw * FMath::Clamp(Frac, 0.f, 1.f), 6.f);
		if (!bDry)
		{
			DrawCentered(Hud, FString::Printf(TEXT("frame %d of %d"), FMath::Min(DevDone + 1, DevExpected), DevExpected), By + 20.f, Dim, Small, 1.2f);
		}
		return;
	}
	case EPhase::Sheet:
	{
		Hud.DrawText(TEXT("CONTACT SHEET  -  ROLL 1"), Ink, 32.f, 28.f, Medium, 1.f);
		for (int32 i = 0; i < CellRects.Num(); ++i)
		{
			const FBox2D& R = CellRects[i];
			const FVector2D S = R.GetSize();
			if (i >= Shots.Num())
			{
				Frame(Hud, R, FLinearColor(0.10f, 0.10f, 0.09f, 1.f), 1.f);    // unexposed: blank
			}
			else if (Lost[i] || !Thumbs[i])
			{
				Hud.DrawRect(FLinearColor::Black, R.Min.X, R.Min.Y, S.X, S.Y);  // lost / undeveloped: black, honestly
			}
			else
			{
				Hud.DrawTexture(Thumbs[i], R.Min.X, R.Min.Y, S.X, S.Y, 0, 0, 1, 1, FLinearColor::White, BLEND_Opaque);
			}
			Hud.DrawText(FString::Printf(TEXT("%d"), i + 1), Dim, R.Min.X, R.Max.Y + 1.f, Small, 1.f);
			const int32 Pi = Picks.IndexOfByPredicate([i](const FPick& P) { return P.Frame == i; });
			if (Pi != INDEX_NONE)
			{
				Frame(Hud, R, Pencil, 3.f);
				Hud.DrawText(FString::Printf(TEXT("%d"), Pi + 1), Pencil, R.Max.X - 14.f, R.Max.Y + 1.f, Small, 1.1f);
			}
			else if (i == Hover)
			{
				Frame(Hud, R, Ink, 1.f);
			}
		}
		// Loupe: the hovered frame, large.
		const FVector2D Ls = ImageRect.GetSize();
		if (Hover >= 0 && IsUsable(Hover))
		{
			DrawPrint(Hud, Full(Hover), ImageRect, FBox2D(FVector2D(0, 0), FVector2D(1, 1)), 0.f);
			Hud.DrawText(FString::Printf(TEXT("Frame %d     %s"), Hover + 1, *Settings(Shots[Hover].S)), Ink, ImageRect.Min.X,
				ImageRect.Max.Y + 10.f, Small, 1.2f);
		}
		else
		{
			Frame(Hud, ImageRect, FLinearColor(0.10f, 0.10f, 0.09f, 1.f), 1.f);
			const FString Msg = Hover < 0 ? FString(TEXT("Loupe")) : Hover >= Shots.Num() ? FString(TEXT("Unexposed."))
				: Lost[Hover] ? FString(TEXT("Film lost.")) : FString(TEXT("Nothing came out."));
			Hud.DrawText(Msg, Dim, ImageRect.Min.X + 14.f, ImageRect.Min.Y + Ls.Y * 0.5f - 10.f, Medium, 1.f);
		}
		Hud.DrawText(FString::Printf(TEXT("Click a frame to pick it (%d of %d).   Enter: to the enlarger.   Esc: leave without filing."),
			Picks.Num(), NeedPicks()), Dim, 32.f, H - 40.f, Small, 1.2f);
		if (!Note.IsEmpty())
		{
			Hud.DrawText(Note, Pencil, ImageRect.Min.X, ImageRect.Max.Y + 34.f, Small, 1.2f);
		}
		if (Usable() == 0)
		{
			Hud.DrawText(TEXT("Nothing came back from the street. Enter: to the desk."), Ink, ImageRect.Min.X, ImageRect.Max.Y + 34.f, Small, 1.2f);
		}
		return;
	}
	case EPhase::Print:
	{
		if (Picks.Num() == 0)
		{
			return;
		}
		const FPick& P = Picks[Active];
		Hud.DrawText(FString::Printf(TEXT("ENLARGER  -  print %d of %d  -  frame %d"), Active + 1, Picks.Num(), P.Frame + 1), Ink, 32.f, 28.f, Medium, 1.f);
		DrawPrint(Hud, Full(P.Frame), ImageRect, FBox2D(FVector2D(0, 0), FVector2D(1, 1)), P.BurnEv);
		// The crop: what's outside the easel blades is veiled.
		const FBox2D C = bDragging ? DragCrop : P.Crop;
		const FVector2D S = ImageRect.GetSize();
		const FBox2D Cr(ImageRect.Min + C.Min * S, ImageRect.Min + C.Max * S);
		const FLinearColor Veil(0, 0, 0, 0.68f);
		Hud.DrawRect(Veil, ImageRect.Min.X, ImageRect.Min.Y, S.X, Cr.Min.Y - ImageRect.Min.Y);
		Hud.DrawRect(Veil, ImageRect.Min.X, Cr.Max.Y, S.X, ImageRect.Max.Y - Cr.Max.Y);
		Hud.DrawRect(Veil, ImageRect.Min.X, Cr.Min.Y, Cr.Min.X - ImageRect.Min.X, Cr.Max.Y - Cr.Min.Y);
		Hud.DrawRect(Veil, Cr.Max.X, Cr.Min.Y, ImageRect.Max.X - Cr.Max.X, Cr.Max.Y - Cr.Min.Y);
		Frame(Hud, Cr, Pencil, 2.f);
		// Burn / dodge slider.
		Hud.DrawText(FString::Printf(TEXT("Burn / dodge  %+.2f EV"), P.BurnEv), Ink, 32.f, SliderRect.Min.Y - 3.f, Small, 1.2f);
		const FVector2D Ss = SliderRect.GetSize();
		Hud.DrawRect(FLinearColor(0.14f, 0.13f, 0.12f, 1.f), SliderRect.Min.X, SliderRect.Min.Y + Ss.Y * 0.4f, Ss.X, Ss.Y * 0.2f);
		for (int32 e = -2; e <= 2; ++e)
		{
			Hud.DrawRect(Dim, SliderRect.Min.X + Ss.X * (e + 2) / 4.f - 0.5f, SliderRect.Min.Y, 1.f, Ss.Y);
		}
		const float Kx = SliderRect.Min.X + Ss.X * (P.BurnEv + BurnMax) / (2 * BurnMax);
		Hud.DrawRect(Pencil, Kx - 3.f, SliderRect.Min.Y - 2.f, 6.f, Ss.Y + 4.f);
		// Caption.
		const float Cy = SliderRect.Max.Y + 18.f;
		Hud.DrawText(TEXT("Caption"), Dim, 32.f, Cy + 6.f, Small, 1.2f);
		const FBox2D Box = MakeRect(32.f + 110.f, Cy, S.X - 110.f, 30.f);
		Frame(Hud, Box, Dim, 1.f);
		const bool bBlink = FMath::Fmod(FPlatformTime::Seconds(), 1.0) < 0.5;
		Hud.DrawText(P.Caption + (bBlink ? TEXT("|") : TEXT("")), Ink, Box.Min.X + 8.f, Box.Min.Y + 6.f, Small, 1.2f);
		// The three picks.
		for (int32 i = 0; i < Picks.Num() && i < PickRects.Num(); ++i)
		{
			const FBox2D& R = PickRects[i];
			DrawPrint(Hud, Thumbs[Picks[i].Frame], R, Picks[i].Crop, Picks[i].BurnEv);
			Frame(Hud, R, i == Active ? Pencil : FLinearColor(0.2f, 0.2f, 0.19f, 1.f), i == Active ? 3.f : 1.f);
			Hud.DrawText(FString::Printf(TEXT("%d   frame %d%s"), i + 1, Picks[i].Frame + 1, Picks[i].Caption.IsEmpty() ? TEXT("   (no caption)") : TEXT("")),
				Dim, R.Min.X, R.Max.Y + 4.f, Small, 1.f);
		}
		Hud.DrawText(TEXT("Drag: crop (3:2).  Right-click: uncrop.  Wheel / Up / Down: burn-dodge.  Type: caption.  Tab: next print.  Enter: send to the desk.  Esc: contact sheet."),
			Dim, 32.f, H - 40.f, Small, 1.1f);
		return;
	}
	case EPhase::Wire:
	case EPhase::Done:
	{
		Hud.DrawText(Desk ? Desk->DeskName.ToUpper() : FString(TEXT("THE DESK")), Ink, 32.f, 26.f, Large, 1.f);
		if (Desk)
		{
			Hud.DrawText(Desk->LeanText, Dim, 32.f, 70.f, Small, 1.2f);
		}
		const float Rx = ImageRect.Max.X + 32.f;
		const float Rw = FMath::Max(120.f, W - Rx - 32.f);
		if (Published < 0)
		{
			Frame(Hud, ImageRect, FLinearColor(0.10f, 0.10f, 0.09f, 1.f), 1.f);
			Hud.DrawText(TEXT("Nothing of yours ran."), Ink, ImageRect.Min.X + 20.f, ImageRect.Min.Y + 20.f, Medium, 1.f);
		}
		else
		{
			const FPick& P = Picks[Published];
			const ShotResult& S = Shots[P.Frame].S;
			DrawPrint(Hud, Full(P.Frame), ImageRect, P.Crop, P.BurnEv);
			DrawWrapped(Hud, P.Caption.IsEmpty() ? FString(TEXT("(no caption filed)")) : P.Caption, ImageRect.Min.X, ImageRect.Max.Y + 10.f,
				ImageRect.GetSize().X, Ink, Small, 1.25f);
			float Y = ImageRect.Min.Y;
			Hud.DrawText(FString::Printf(TEXT("SCORE  %d"), S.score), Ink, Rx, Y, Large, 1.f);
			Y += 48.f;
			const TPair<const TCHAR*, int32> Rows[] = { { TEXT("subject"), S.subject_pm }, { TEXT("face / action"), S.face_pm },
				{ TEXT("timing"), S.timing_pm }, { TEXT("focus"), S.focus_pm }, { TEXT("blur"), S.blur_pm },
				{ TEXT("exposure"), S.exposure_pm }, { TEXT("horizon"), S.horizon_pm } };
			for (const TPair<const TCHAR*, int32>& Row : Rows)
			{
				Hud.DrawText(Row.Key, Dim, Rx, Y, Small, 1.2f);
				Hud.DrawText(FString::Printf(TEXT("%d"), Row.Value), Ink, Rx + 140.f, Y, Small, 1.2f);
				const float Bw = FMath::Max(10.f, Rw - 200.f);
				Hud.DrawRect(FLinearColor(0.14f, 0.13f, 0.12f, 1.f), Rx + 190.f, Y + 6.f, Bw, 4.f);
				Hud.DrawRect(Ink, Rx + 190.f, Y + 6.f, Bw * FMath::Clamp(Row.Value / 1000.f, 0.f, 1.f), 4.f);
				Y += 22.f;
			}
			Y += 14.f;
			Hud.DrawText(TEXT("The desk's three:"), Dim, Rx, Y, Small, 1.2f);
			Y += 22.f;
			for (int32 i = 0; i < Picks.Num(); ++i)
			{
				const FShot& Sh = Shots[Picks[i].Frame];
				Hud.DrawText(FString::Printf(TEXT("%s frame %d   %s   score %d x fit %d"), i == Published ? TEXT(">") : TEXT(" "), Picks[i].Frame + 1,
					Desk ? *Desk->StageId(Sh.S.stage) : TEXT("?"), Sh.S.score, Desk ? Desk->FitPm(Sh.S, Sh.Faction) : 1000),
					i == Published ? Pencil : Dim, Rx, Y, Small, 1.1f);
				Y += 20.f;
			}
		}
		DrawWrapped(Hud, ConsequenceText, 32.f, H - 96.f, W - 64.f, Ink, Medium, 1.f);
		Hud.DrawText(TEXT("Enter: close the day."), Dim, 32.f, H - 34.f, Small, 1.1f);
		return;
	}
	}
}

#include "StringerHUD.h"
#include "StringerPlayRunner.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "EngineUtils.h"

void AStringerHUD::DrawHUD()
{
	Super::DrawHUD();
	if (!Runner.IsValid())
	{
		for (TActorIterator<AStringerPlayRunner> It(GetWorld()); It; ++It)
		{
			Runner = *It;
			break;
		}
	}
	if (Canvas && Runner.IsValid() && Runner->DrawScreens(*this, Canvas->ClipX, Canvas->ClipY))
	{
		return;
	}
	FString Frames, Settings;
	if (!Canvas || !Runner.IsValid() || !Runner->HudLines(Frames, Settings))
	{
		return;
	}
	Runner->DrawFinder(*this, Canvas->ClipX, Canvas->ClipY);
	const FLinearColor Ink(0.92f, 0.90f, 0.84f, 0.9f);
	const float Y = Canvas->ClipY - 46.f;
	DrawText(Frames, Ink, 24.f, Y, UEngine::GetMediumFont(), 1.5f);
	DrawText(Settings, Ink, 112.f, Y + 4.f, UEngine::GetSmallFont(), 1.25f);
	Runner->DrawStreet(*this, Canvas->ClipX, Canvas->ClipY);
}

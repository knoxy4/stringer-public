#include "StringerPlayerController.h"

void AStringerPlayerController::BeginPlay()
{
	Super::BeginPlay();
	SetInputMode(FInputModeGameOnly());
	bShowMouseCursor = false;
}

bool AStringerPlayerController::InputKey(const FInputKeyEventArgs& Params)
{
	if (!bSyntheticOnly || Params.IsSimulatedInput())
	{
		if (Params.Key == EKeys::MouseX)
		{
			Kbm.MouseX += Params.AmountDepressed;
		}
		else if (Params.Key == EKeys::MouseY)
		{
			Kbm.MouseY += Params.AmountDepressed;
		}
		else if (Params.Event == IE_Pressed)
		{
			Kbm.Down.Add(Params.Key);
			Kbm.Pressed.Add(Params.Key);
		}
		else if (Params.Event == IE_Released)
		{
			Kbm.Down.Remove(Params.Key);
		}
	}
	// Synthetic events stop here: the engine's own input stack has no use for them (and they carry no viewport).
	return Params.IsSimulatedInput() ? true : Super::InputKey(Params);
}

void AStringerPlayerController::FlushPressedKeys()
{
	// Focus loss: real keys are up; the playbot's held keys are not hardware and survive it.
	if (!bSyntheticOnly)
	{
		Kbm.Down.Reset();
	}
	Super::FlushPressedKeys();
}

void AStringerPlayerController::Inject(const FKey& Key, EInputEvent Event, float Amount)
{
	InputKey(FInputKeyEventArgs::CreateSimulated(Key, Event, Amount));
}

FStringerKbm AStringerPlayerController::TakeTick()
{
	FStringerKbm Out = Kbm;
	Kbm.Pressed.Reset();
	Kbm.MouseX = 0.0;
	Kbm.MouseY = 0.0;
	return Out;
}

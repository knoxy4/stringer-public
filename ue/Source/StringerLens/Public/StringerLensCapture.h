#pragma once
#include "CoreMinimal.h"
#include "Components/SceneCaptureComponent2D.h"
#include "StringerLensCapture.generated.h"

class UTextureRenderTarget2D;

// The shipping photograph path (D9): SceneCapture2D in linear HDR with manual exposure and no engine motion blur,
// bloom, eye adaptation, vignette or grain. Shutter blur and shake come from sub-frame accumulation by the caller
// (CaptureInto with bAdd), then raw float frames go to disk as .pfm for tools/develop.py.
UCLASS(ClassGroup = Stringer)
class STRINGERLENS_API UStringerLensCapture : public USceneCaptureComponent2D
{
	GENERATED_BODY()

public:
	UStringerLensCapture();

	void InitTarget(int32 InWidth, int32 InHeight);
	void ConfigureLens(float FocalMm, float FStop, float FocusCm);
	void CaptureInto(TArray<FLinearColor>& Out, bool bAdd);
	bool WritePfm(const FString& Path, const TArray<FLinearColor>& Px, float Scale) const;

	// Sum of incommensurate sines: smooth hand tremor, (pitch, yaw, roll) in degrees. Phases from the seed.
	static FRotator Shake(double T, int32 Seed, float Amplitude);

	int32 Width = 1800;
	int32 Height = 1200;
	static constexpr int32 Supersample = 2;
	// Frames rendered and thrown away when the camera has jumped since its last capture, so Lumen has light to show (D61).
	int32 WarmFrames = 6;

private:
	UPROPERTY()
	TObjectPtr<UTextureRenderTarget2D> Target;
	bool bWarmed = false;
	FVector WarmAt = FVector::ZeroVector;
	FRotator WarmFacing = FRotator::ZeroRotator;
};

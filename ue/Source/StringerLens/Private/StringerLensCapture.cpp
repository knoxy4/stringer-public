#include "StringerLensCapture.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Misc/FileHelper.h"
#include "TextureResource.h"

UStringerLensCapture::UStringerLensCapture()
{
	bCaptureEveryFrame = false;
	bCaptureOnMovement = false;
	bAlwaysPersistRenderingState = true;
	CaptureSource = ESceneCaptureSource::SCS_FinalColorHDR;
	ShowFlags.SetMotionBlur(false);
	ShowFlags.SetBloom(false);
	ShowFlags.SetEyeAdaptation(false);

	FPostProcessSettings& PP = PostProcessSettings;
	PP.bOverride_AutoExposureMethod = true;
	PP.AutoExposureMethod = EAutoExposureMethod::AEM_Manual;
	PP.bOverride_AutoExposureBias = true;
	PP.AutoExposureBias = 0.f;
	PP.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
	PP.AutoExposureApplyPhysicalCameraExposure = 0;
	PP.bOverride_VignetteIntensity = true;
	PP.VignetteIntensity = 0.f;
	PP.bOverride_FilmGrainIntensity = true;
	PP.FilmGrainIntensity = 0.f;
	PP.bOverride_DepthOfFieldSensorWidth = true;
	PP.DepthOfFieldSensorWidth = 36.f;
	// The engine turns Lumen off in every scene capture unless the component asks for it (D61). Without this the finder
	// shows bounce light and the photograph doesn't.
	PP.bOverride_DynamicGlobalIlluminationMethod = true;
	PP.DynamicGlobalIlluminationMethod = EDynamicGlobalIlluminationMethod::Lumen;
	PP.bOverride_ReflectionMethod = true;
	PP.ReflectionMethod = EReflectionMethod::Lumen;
	PP.bOverride_AmbientOcclusionIntensity = true;
	PP.AmbientOcclusionIntensity = 0.85f;
	PP.bOverride_AmbientOcclusionRadius = true;
	PP.AmbientOcclusionRadius = 60.f;
	PostProcessBlendWeight = 1.f;
}

void UStringerLensCapture::InitTarget(int32 InWidth, int32 InHeight)
{
	Width = InWidth;
	Height = InHeight;
	Target = NewObject<UTextureRenderTarget2D>(this);
	Target->RenderTargetFormat = RTF_RGBA32f;
	Target->ClearColor = FLinearColor::Black;
	Target->InitAutoFormat(Width * Supersample, Height * Supersample);
	Target->UpdateResourceImmediate(true);
	TextureTarget = Target;
}

void UStringerLensCapture::ConfigureLens(float FocalMm, float FStop, float FocusCm)
{
	FOVAngle = FMath::RadiansToDegrees(2.f * FMath::Atan(36.f / (2.f * FocalMm)));
	FPostProcessSettings& PP = PostProcessSettings;
	PP.bOverride_DepthOfFieldFstop = true;
	PP.DepthOfFieldFstop = FStop;
	PP.bOverride_DepthOfFieldFocalDistance = true;
	PP.DepthOfFieldFocalDistance = FocusCm;
}

FRotator UStringerLensCapture::Shake(double T, int32 Seed, float Amplitude)
{
	auto Wave = [T](double P) { return 0.6 * FMath::Sin(2 * PI * 1.3 * T + P) + 0.3 * FMath::Sin(2 * PI * 3.7 * T + 1.7 * P)
		+ 0.1 * FMath::Sin(2 * PI * 9.1 * T + 2.3 * P); };
	const double S = Seed * 0.7319;
	return FRotator(Amplitude * Wave(S + 1.1), Amplitude * Wave(S + 2.9), 0.3f * Amplitude * Wave(S + 4.3));
}

void UStringerLensCapture::CaptureInto(TArray<FLinearColor>& Out, bool bAdd)
{
	// Lumen builds its light up over frames, and this camera's last frame may be from the other end of the street. When
	// it has jumped, render some frames that are thrown away before the one that is kept.
	const FVector Here = GetComponentLocation();
	const FRotator Facing = GetComponentRotation();
	if (!bAdd && (!bWarmed || FVector::DistSquared(Here, WarmAt) > FMath::Square(60.0) || !Facing.Equals(WarmFacing, 6.0)))
	{
		for (int32 i = 0; i < WarmFrames; ++i)
		{
			CaptureScene();
		}
	}
	bWarmed = true;
	WarmAt = Here;
	WarmFacing = Facing;
	CaptureScene();
	TArray<FLinearColor> Full;
	FTextureRenderTargetResource* Res = Target->GameThread_GetRenderTargetResource();
	Res->ReadLinearColorPixels(Full);
	// A scene capture gets no temporal AA, and single-sample edges read as a game: box-filter the larger target down.
	TArray<FLinearColor> Px;
	Px.SetNumUninitialized(Width * Height);
	const int32 FullWidth = Width * Supersample;
	const float Weight = 1.f / (Supersample * Supersample);
	for (int32 Y = 0; Y < Height; ++Y)
	{
		for (int32 X = 0; X < Width; ++X)
		{
			FLinearColor Sum(0.f, 0.f, 0.f, 0.f);
			for (int32 Sy = 0; Sy < Supersample; ++Sy)
			{
				const FLinearColor* Row = &Full[(Y * Supersample + Sy) * FullWidth + X * Supersample];
				for (int32 Sx = 0; Sx < Supersample; ++Sx)
				{
					Sum += Row[Sx];
				}
			}
			Px[Y * Width + X] = Sum * Weight;
		}
	}
	if (!bAdd || Out.Num() != Px.Num())
	{
		Out = MoveTemp(Px);
		return;
	}
	for (int32 i = 0; i < Px.Num(); ++i)
	{
		Out[i] += Px[i];
	}
}

bool UStringerLensCapture::WritePfm(const FString& Path, const TArray<FLinearColor>& Px, float Scale) const
{
	const FString Header = FString::Printf(TEXT("PF\n%d %d\n-1.0\n"), Width, Height);
	const FTCHARToUTF8 Utf8(*Header);
	TArray<uint8> Bytes;
	Bytes.Reserve(Utf8.Length() + Width * Height * 12);
	Bytes.Append(reinterpret_cast<const uint8*>(Utf8.Get()), Utf8.Length());
	for (int32 Y = Height - 1; Y >= 0; --Y)    // PFM rows run bottom to top
	{
		for (int32 X = 0; X < Width; ++X)
		{
			const FLinearColor& C = Px[Y * Width + X];
			const float RGB[3] = { C.R * Scale, C.G * Scale, C.B * Scale };
			Bytes.Append(reinterpret_cast<const uint8*>(RGB), sizeof(RGB));
		}
	}
	return FFileHelper::SaveArrayToFile(Bytes, *Path);
}

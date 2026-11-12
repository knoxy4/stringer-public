#include "StringerPuppetSync.h"
#include "StringerLookWalker.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	const TCHAR* Chars = TEXT("/Game/Characters/Mannequins");

	// Sim anim names (data/anims/manifest.json) -> engine template assets. Mixamo/CC0 stand-ins pending (D10, D19).
	FString AnimAssetFor(const FString& Name)
	{
		static const TMap<FString, FString> Map = {
			{ TEXT("idle"), TEXT("Anims/Unarmed/MM_Idle") },
			{ TEXT("walk"), TEXT("Anims/Unarmed/Walk/MF_Unarmed_Walk_Fwd") },
			{ TEXT("run_flee"), TEXT("Anims/Unarmed/Jog/MF_Unarmed_Jog_Fwd") },
			{ TEXT("rifle_idle"), TEXT("Anims/Rifle/MF_Rifle_Idle_ADS") },
			{ TEXT("rifle_aim"), TEXT("Anims/Rifle/MF_Rifle_Idle_ADS") },
			{ TEXT("rifle_walk"), TEXT("Anims/Rifle/Jog/MF_Rifle_Jog_Fwd") },
			{ TEXT("rifle_fire"), TEXT("Anims/Rifle/MF_Rifle_Idle_ADS") },    // MM_Rifle_Fire is additive: not playable single-node
			{ TEXT("dead"), TEXT("Anims/Death/MM_Death_Front_01") },
		};
		const FString* Found = Map.Find(Name);
		const FString Rel = Found ? *Found : FString(TEXT("Anims/Unarmed/MM_Idle"));
		const FString Leaf = FPaths::GetCleanFilename(Rel);
		return FString(Chars) / Rel + TEXT(".") + Leaf;
	}
}

bool UStringerPuppetSync::Init()
{
	const FString Path = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("../data/anims/manifest.json"));
	FString Text;
	if (!FFileHelper::LoadFileToString(Text, *Path))
	{
		return false;
	}
	TSharedPtr<FJsonObject> Root;
	const TSharedRef<TJsonReader<>> Reader = TJsonReaderFactory<>::Create(Text);
	if (!FJsonSerializer::Deserialize(Reader, Root) || !Root.IsValid())
	{
		return false;
	}
	for (const TSharedPtr<FJsonValue>& V : Root->GetArrayField(TEXT("anims")))
	{
		const FString Name = V->AsObject()->GetStringField(TEXT("name"));
		AnimByIndex.Add(LoadObject<UAnimSequence>(nullptr, *AnimAssetFor(Name)));
	}
	for (const TCHAR* Tone : { TEXT("uniform"), TEXT("uniform"), TEXT("cloth"), TEXT("dust"), TEXT("concrete_dk") })
	{
		FactionMaterial.Add(LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("/Game/World/Mat/MI_%s.MI_%s"), Tone, Tone)));
	}
	return AnimByIndex.Num() > 0;
}

void UStringerPuppetSync::Sync(const AgentPose* Poses, int32 Count)
{
	// Not static: a level reload collects the meshes, and a pointer kept across it dangles.
	USkeletalMesh* Manny = nullptr;
	USkeletalMesh* Quinn = nullptr;
	for (int32 i = 0; i < Count; ++i)
	{
		const AgentPose& P = Poses[i];
		if (!Puppets.IsValidIndex(i))
		{
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			AStringerLookWalker* W = GetWorld()->SpawnActor<AStringerLookWalker>(AStringerLookWalker::StaticClass(), FTransform::Identity, Params);
			if (!Manny)
			{
				Manny = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple.SKM_Manny_Simple"));
				Quinn = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Characters/Mannequins/Meshes/SKM_Quinn_Simple.SKM_Quinn_Simple"));
			}
			W->Mesh->SetSkeletalMeshAsset((P.faction == STRINGER_FACTION_CROWD && (P.id & 1)) ? Quinn : Manny);
			if (FactionMaterial.IsValidIndex(P.faction) && FactionMaterial[P.faction])
			{
				for (int32 m = 0; m < W->Mesh->GetNumMaterials(); ++m)
				{
					W->Mesh->SetMaterial(m, FactionMaterial[P.faction]);
				}
			}
			Puppets.Add(W);
			PuppetAnim.Add(0xFFFF);
		}
		AStringerLookWalker* W = Puppets[i];
		const bool bActive = (P.flags & STRINGER_AGENT_ACTIVE) != 0;
		W->SetActorHiddenInGame(!bActive);
		if (!bActive)
		{
			continue;
		}
		W->SetActorLocationAndRotation(FVector(P.x, P.y, P.z), FRotator(0.0, P.yaw_md / 1000.0, 0.0));
		if (PuppetAnim[i] != P.anim && AnimByIndex.IsValidIndex(P.anim) && AnimByIndex[P.anim])
		{
			UAnimSequence* A = AnimByIndex[P.anim];
			const bool bDead = A->GetName().Contains(TEXT("Death"));
			W->Mesh->PlayAnimation(A, !bDead);
			PuppetAnim[i] = P.anim;
		}
	}
	LastPoses = TArray<AgentPose>(Poses, Count);
}

void UStringerPuppetSync::Offset(double Seconds)
{
	for (int32 i = 0; i < LastPoses.Num() && i < Puppets.Num(); ++i)
	{
		const AgentPose& P = LastPoses[i];
		if (P.flags & STRINGER_AGENT_ACTIVE)
		{
			Puppets[i]->SetActorLocation(FVector(P.x + P.vx_cm_s * Seconds, P.y + P.vy_cm_s * Seconds, P.z));
		}
	}
}

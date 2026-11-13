#include "StringerPuppetSync.h"
#include "StringerLookWalker.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	const TCHAR* Dressed = TEXT("/Game/World/Dressed");
	const TCHAR* const Men[] = { TEXT("Bruce"), TEXT("Jorge"), TEXT("Kelvin"), TEXT("Mateo"), TEXT("Orlando"), TEXT("Victor") };
	const TCHAR* const Women[] = { TEXT("Ada"), TEXT("Asha"), TEXT("Grace"), TEXT("Jelena") };

	// Sim anim names (data/anims/manifest.json) -> clips on the MetaHuman skeleton. Walk and idle are CAGED's; the rifle
	// clips and the jog are the mannequin's, retargeted (ue/Scripts/retarget_mh_anims.py). Cower, hands up, kneel, the
	// fall and the body are cut from clips CAGED retargeted (/Game/Fab/Retargeted, D49). Carrying has no clip and walks.
	FString AnimAssetFor(const FString& Name)
	{
		static const TMap<FString, FString> Map = {
			{ TEXT("idle"), TEXT("/Game/CAGED/Act/Anims/Act_MM_Idle") },
			{ TEXT("walk"), TEXT("/Game/CAGED/Act/Anims/Act_MF_Unarmed_Walk_Fwd") },
			{ TEXT("run_flee"), TEXT("/Game/Anims/MH/MH_MF_Unarmed_Jog_Fwd") },
			{ TEXT("rifle_idle"), TEXT("/Game/Anims/MH/MH_MF_Rifle_Idle_ADS") },
			{ TEXT("rifle_aim"), TEXT("/Game/Anims/MH/MH_MF_Rifle_Idle_ADS") },
			{ TEXT("rifle_walk"), TEXT("/Game/Anims/MH/MH_MF_Rifle_Walk_Fwd") },
			{ TEXT("rifle_fire"), TEXT("/Game/Anims/MH/MH_MF_Rifle_Idle_ADS") },    // MM_Rifle_Fire is additive: not playable single-node
			{ TEXT("crouch_cower"), TEXT("/Game/Fab/Retargeted/Animcast/FreeLib/RT_anim_Crouch_Idle") },
			{ TEXT("treat"), TEXT("/Game/Fab/Retargeted/Animcast/FreeLib/RT_anim_Crouch_Idle") },
			{ TEXT("hands_up"), TEXT("/Game/Fab/Retargeted/DramaticDeath/RT_SK_DramaticDeath_06") },    // stands with arms out, pleading
			{ TEXT("kneel"), TEXT("/Game/Fab/Retargeted/DramaticDeath/RT_SK_DramaticDeath_08") },       // opens on one knee
			{ TEXT("fall"), TEXT("/Game/Fab/Retargeted/DramaticDeath/RT_SK_DramaticDeath_07") },        // hit at 2 s, down by 4 s
			{ TEXT("dead"), TEXT("/Game/Fab/Retargeted/DramaticDeath/RT_SK_DramaticDeath_07") },
			{ TEXT("drag_carry"), TEXT("/Game/CAGED/Act/Anims/Act_MF_Unarmed_Walk_Fwd") },
		};
		const FString* Found = Map.Find(Name);
		const FString Path = Found ? *Found : FString(TEXT("/Game/CAGED/Act/Anims/Act_MM_Idle"));
		return Path + TEXT(".") + FPaths::GetCleanFilename(Path);
	}

	template <class T>
	T* Asset(const TCHAR* Name)
	{
		return LoadObject<T>(nullptr, *FString::Printf(TEXT("%s/%s.%s"), Dressed, Name, Name));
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
		FClip Clip;
		Clip.bLoop = Name != TEXT("fall") && Name != TEXT("dead");
		Clip.bHoldEnd = Name == TEXT("dead");
		// Seconds into Dramatic Death's takes, from docs/FAB_LIBRARY.md's take table.
		Clip.StartSec = Name == TEXT("fall") ? 1.8f : 0.f;
		Clip.HoldAtSec = Name == TEXT("hands_up") ? 3.f : Name == TEXT("kneel") ? 2.f : -1.f;
		ClipByIndex.Add(Clip);
		if (!AnimByIndex.Last())
		{
			UE_LOG(LogTemp, Warning, TEXT("STRINGER puppets: no clip for %s (%s)"), *Name, *AnimAssetFor(Name));
		}
	}
	return AnimByIndex.Num() > 0 && AnimByIndex[0] != nullptr;
}

AStringerLookWalker* UStringerPuppetSync::SpawnPerson(const AgentPose& P)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AStringerLookWalker* W = GetWorld()->SpawnActor<AStringerLookWalker>(AStringerLookWalker::StaticClass(), FTransform::Identity, Params);
	// Who: soldiers and militia are men; the crowd and the medics are mixed. The same agent is the same person every day.
	const bool bWoman = (P.faction == STRINGER_FACTION_CROWD || P.faction == STRINGER_FACTION_MEDICS) && (P.id % 5) < 2;
	const FString Name = bWoman ? Women[P.id % UE_ARRAY_COUNT(Women)] : Men[(P.id * 7 + P.faction) % UE_ARRAY_COUNT(Men)];
	static const TCHAR* const Shirts[] = { TEXT("MI_Shirt_var2"), TEXT("MI_Shirt_var3"), TEXT("MI_Shirt_var4"), TEXT("MI_Shirt_var1"), TEXT("MI_Shirt_var5") };
	const bool bArmy = P.faction == STRINGER_FACTION_ARMY, bMilitia = P.faction == STRINGER_FACTION_MILITIA;
	const int32 First = AnimByIndex.IsValidIndex(P.anim) && AnimByIndex[P.anim] ? int32(P.anim) : 0;
	W->SetClip(AnimByIndex[First], ClipByIndex[First].bLoop, ClipByIndex[First].Rate, ClipByIndex[First].bHoldEnd, ClipByIndex[First].StartSec,
		ClipByIndex[First].HoldAtSec);
	W->ShirtMaterial = bArmy ? Asset<UMaterialInterface>(TEXT("MI_OliveTop")) : Asset<UMaterialInterface>(Shirts[P.id % UE_ARRAY_COUNT(Shirts)]);
	W->TrousersMaterial = (bArmy || bMilitia || P.faction == STRINGER_FACTION_MEDICS) ? Asset<UMaterialInterface>(TEXT("MI_OliveLegs")) : nullptr;
	W->bShaved = bArmy || (P.id % 3) != 0;
	if (bArmy)
	{
		// On the head bone, X up the skull. SM_Helmet is a whole ball, so it is squashed into a low dome from the brow up.
		W->HelmetMesh = Asset<UStaticMesh>(TEXT("SM_Helmet"));
		W->HelmetOffset = FTransform(FRotator::ZeroRotator, FVector(15.5, -1.5, 0.0), FVector(0.17, 0.29, 0.27));
	}
	if (bArmy || bMilitia)
	{
		// dressed_lib.RIFLE_OFFSET: muzzle along the hand-to-hand line.
		W->RifleMesh = Asset<UStaticMesh>(TEXT("SM_RifleDark"));
		W->RifleOffset = FTransform(FRotator(0.0, -90.0, 0.0), FVector(0.0, 0.0, -2.0));
	}
	UClass* Cls = LoadClass<AActor>(nullptr, *FString::Printf(TEXT("/Game/Cast/Built/%s/BP_%s.BP_%s_C"), *Name, *Name, *Name));
	if (!Cls)
	{
		UE_LOG(LogTemp, Error, TEXT("STRINGER puppets: no cast blueprint for %s (tools\\run_stringer.ps1 -Mode cast)"), *Name);
		return W;
	}
	// The blueprint faces its +Y; the walker walks +X.
	AActor* Body = GetWorld()->SpawnActor<AActor>(Cls, FTransform(FRotator(0.0, -90.0, 0.0)), Params);
	if (Body)
	{
		Body->AttachToActor(W, FAttachmentTransformRules::KeepRelativeTransform);
	}
	return W;
}

AStaticMeshActor* UStringerPuppetSync::SpawnVehicle()
{
	// A truck is a dark box until there's a mesh for it: better than a person sliding down the road.
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AStaticMeshActor* V = GetWorld()->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), FTransform::Identity, Params);
	UStaticMeshComponent* C = V->GetStaticMeshComponent();
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	C->SetMaterial(0, Asset<UMaterialInterface>(TEXT("M_Helmet")));
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	V->SetActorScale3D(FVector(4.4, 2.1, 2.4));    // short: the sim gives a vehicle a 1.2 m radius and people stand right beside it
	return V;
}

void UStringerPuppetSync::Sync(const AgentPose* Poses, int32 Count)
{
	for (int32 i = 0; i < Count; ++i)
	{
		const AgentPose& P = Poses[i];
		if (!Puppets.IsValidIndex(i))
		{
			const bool bVehicle = (P.flags & STRINGER_AGENT_VEHICLE) != 0;
			Puppets.Add(bVehicle ? nullptr : SpawnPerson(P));
			Vehicles.Add(bVehicle ? SpawnVehicle() : nullptr);
			PuppetAnim.Add(bVehicle ? 0xFFFF : P.anim);
		}
		const bool bActive = (P.flags & STRINGER_AGENT_ACTIVE) != 0;
		const FRotator Facing(0.0, P.yaw_md / 1000.0, 0.0);
		if (AStaticMeshActor* V = Vehicles[i])
		{
			V->SetActorHiddenInGame(!bActive);
			V->SetActorLocationAndRotation(FVector(P.x, P.y, P.z + 130.0), Facing);
			continue;
		}
		AStringerLookWalker* W = Puppets[i];
		W->SetShown(bActive);
		if (!bActive)
		{
			continue;
		}
		W->SetActorLocationAndRotation(FVector(P.x, P.y, P.z), Facing);
		if (PuppetAnim[i] != P.anim && AnimByIndex.IsValidIndex(P.anim) && AnimByIndex[P.anim])
		{
			const FClip& Clip = ClipByIndex[P.anim];
			W->SetClip(AnimByIndex[P.anim], Clip.bLoop, Clip.Rate, Clip.bHoldEnd, Clip.StartSec, Clip.HoldAtSec);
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
		if ((P.flags & STRINGER_AGENT_ACTIVE) && Puppets[i])
		{
			Puppets[i]->SetActorLocation(FVector(P.x + P.vx_cm_s * Seconds, P.y + P.vy_cm_s * Seconds, P.z));
		}
	}
}

#include "StringerPuppetSync.h"
#include "StringerLookWalker.h"
#include "StringerRoad.h"
#include "StringerCore.h"
#include "Animation/AnimSequence.h"
#include "Components/SkeletalMeshComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/Texture2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"

namespace
{
	const TCHAR* Dressed = TEXT("/Game/World/Dressed");
	// The cast (D70): who plays each side, built by tools\build_cast.ps1 as /Game/Cast/Built/<preset><role> in that role's
	// outfit, at a period-normal height and build. No face plays two sides. The specs are in docs/CAST.md.
	const TCHAR* const Army[] = { TEXT("MateoArmy"), TEXT("TreyArmy"), TEXT("DominicArmy") };
	const TCHAR* const Militia[] = { TEXT("JorgeMilitia"), TEXT("OrlandoMilitia"), TEXT("MikelMilitia") };
	const TCHAR* const CrowdMen[] = { TEXT("LorenzoCiv"), TEXT("KelvinCivShirt"), TEXT("WalterCivShirt"), TEXT("IsaiahCivTee"), TEXT("BoCiv") };
	const TCHAR* const CrowdWomen[] = { TEXT("EttaCivShirt"), TEXT("LaniCivTee"), TEXT("SunitaCivShirt"), TEXT("TuyaCivTee"), TEXT("AdaCivShirt"), TEXT("SookjaCivShirt") };
	const TCHAR* const MedicMen[] = { TEXT("OmariMedic") };
	const TCHAR* const MedicWomen[] = { TEXT("CelesteMedic") };
	const TCHAR* const Press = TEXT("VictorPress");
	// Flat colours for tops and trousers (dressed_lib.cloth_colours). Civilian clothes of the time: plain, washed out.
	const TCHAR* const CivTops[] = { TEXT("T_Cloth_White"), TEXT("T_Cloth_Cream"), TEXT("T_Cloth_PaleBlue"), TEXT("T_Cloth_FadedRed"), TEXT("T_Cloth_Brown"),
		TEXT("T_Cloth_Grey"), TEXT("T_Cloth_Mustard"), TEXT("T_Cloth_Rust"), TEXT("T_Cloth_Sage") };
	const TCHAR* const MilitiaTops[] = { TEXT("T_Olive"), TEXT("T_Cloth_Drab"), TEXT("T_Cloth_Black"), TEXT("T_Cloth_Khaki"), TEXT("T_Cloth_Grey") };
	const TCHAR* const CivBottoms[] = { nullptr, nullptr, TEXT("T_Cloth_Khaki"), TEXT("T_Cloth_Brown"), TEXT("T_Cloth_Grey"), TEXT("T_Cloth_Black") };    // null: the jeans as built
	const TCHAR* const MilitiaBottoms[] = { TEXT("T_Olive"), nullptr, TEXT("T_Olive"), TEXT("T_Cloth_Drab") };

	// The same colours as linear values (dressed_lib.CLOTH and T_Olive, sRGB), for garments coloured by a vector.
	FLinearColor Tint(const TCHAR* Tex)
	{
		static const TMap<FString, FColor> Map = {
			{ TEXT("T_Olive"), FColor(74, 77, 63) }, { TEXT("T_Cloth_White"), FColor(214, 210, 198) },
			{ TEXT("T_Cloth_Cream"), FColor(200, 188, 158) }, { TEXT("T_Cloth_PaleBlue"), FColor(146, 166, 186) },
			{ TEXT("T_Cloth_FadedRed"), FColor(138, 72, 62) }, { TEXT("T_Cloth_Brown"), FColor(98, 76, 56) },
			{ TEXT("T_Cloth_Grey"), FColor(118, 118, 112) }, { TEXT("T_Cloth_Mustard"), FColor(166, 138, 64) },
			{ TEXT("T_Cloth_Rust"), FColor(146, 92, 60) }, { TEXT("T_Cloth_Sage"), FColor(122, 134, 106) },
			{ TEXT("T_Cloth_Drab"), FColor(94, 90, 70) }, { TEXT("T_Cloth_Black"), FColor(38, 38, 38) },
			{ TEXT("T_Cloth_Khaki"), FColor(148, 134, 100) },
		};
		const FColor* C = Tex ? Map.Find(Tex) : nullptr;
		return C ? FLinearColor(*C) : FLinearColor::Transparent;
	}

	// Sim anim names (data/anims/manifest.json) -> clips on the MetaHuman skeleton. Walk and idle are CAGED's; the rifle
	// clips and the jog are the mannequin's, retargeted (ue/Scripts/retarget_mh_anims.py). Cower, hands up, kneel, the
	// fall and the body are cut from clips CAGED retargeted (/Game/Fab/Retargeted, D49). Carrying has no clip and walks.
	FString AnimAssetFor(const FString& Name)
	{
		static const TMap<FString, FString> Map = {
			{ TEXT("idle"), TEXT("/Game/CAGED/Act/Anims/Act_MM_Idle") },
			{ TEXT("walk"), TEXT("/Game/CAGED/Act/Anims/Act_MF_Unarmed_Walk_Fwd") },
			{ TEXT("run_flee"), TEXT("/Game/Anims/MH/MH_MF_Unarmed_Jog_Fwd") },
			{ TEXT("rifle_idle"), TEXT("/Game/Anims/MH/MH_Idle_Rifle_Hip") },     // the starter pack's hip carry, retargeted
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

	// Mocap from Epic's Game Animation Sample, retargeted (D71, retarget_mh_anims.py). Each person keeps one of a sim anim's
	// clips, so a crowd doesn't idle or walk in step; the first that loads is the anim's own and the old clip is the last.
	TArray<FString> PoolFor(const FString& Name)
	{
		const FString MH = TEXT("/Game/Anims/MH/MH_M_");
		TArray<FString> Out;
		if (Name == TEXT("idle"))
		{
			Out = { MH + TEXT("Relaxed_Stand_Idle_Loop"), MH + TEXT("Neutral_Stand_Idle_Loop") };
			for (int32 i = 1; i <= 12; ++i)
			{
				Out.Add(MH + FString::Printf(TEXT("Relaxed_Stand_Idle_Break_v%02d"), i));
			}
			for (int32 i = 1; i <= 6; ++i)
			{
				Out.Add(MH + FString::Printf(TEXT("Neutral_Stand_Idle_Break_v%02d"), i));
			}
		}
		else if (Name == TEXT("walk") || Name == TEXT("drag_carry"))
		{
			Out = { MH + TEXT("Relaxed_Walk_Loop_F"), MH + TEXT("Neutral_Walk_Loop_F") };
		}
		else if (Name == TEXT("run_flee"))
		{
			Out = { MH + TEXT("Relaxed_Run_Loop_F"), MH + TEXT("Neutral_Run_Loop_F") };
		}
		for (FString& P : Out)
		{
			P += TEXT(".") + FPaths::GetCleanFilename(P);
		}
		Out.Add(AnimAssetFor(Name));
		return Out;
	}

	// "-Name=x/y/z/pitch/yaw/roll/scale": gear offsets found by eye, tried without a rebuild.
	bool ArgTransform(const TCHAR* Name, FTransform& Out)
	{
		TArray<FString> P;
		Stringer::Arg(Name).ParseIntoArray(P, TEXT("/"));    // not commas: FParse stops a value at one
		if (P.Num() != 7)
		{
			return false;
		}
		Out = FTransform(FRotator(FCString::Atod(*P[3]), FCString::Atod(*P[4]), FCString::Atod(*P[5])),
			FVector(FCString::Atod(*P[0]), FCString::Atod(*P[1]), FCString::Atod(*P[2])), FVector(FCString::Atod(*P[6])));
		return true;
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
		AnimNames.Add(Name);
		TArray<UAnimSequence*>& Pool = Variants.AddDefaulted_GetRef();
		for (const FString& P : PoolFor(Name))
		{
			if (UAnimSequence* A = LoadObject<UAnimSequence>(nullptr, *P))
			{
				Pool.Add(A);
				VariantRefs.Add(A);
			}
		}
		AnimByIndex.Add(Pool.IsEmpty() ? nullptr : Pool[0]);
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

UAnimSequence* UStringerPuppetSync::ClipFor(int32 Anim, int32 Id) const
{
	if (!Variants.IsValidIndex(Anim) || Variants[Anim].IsEmpty())
	{
		return AnimByIndex.IsValidIndex(Anim) ? AnimByIndex[Anim].Get() : nullptr;
	}
	const TArray<UAnimSequence*>& Pool = Variants[Anim];
	// The old clip closes a pool of more than one only as a fallback: it isn't picked once the mocap is there.
	const int32 N = Pool.Num() > 1 ? Pool.Num() - 1 : 1;
	return Pool[(uint32(Id) * 2654435761u + uint32(Anim) * 40503u) % uint32(N)];
}

float UStringerPuppetSync::StartFor(int32 Anim, int32 Id) const
{
	// A loop starts somewhere different for each person, so neighbours on the same clip aren't in step.
	return ClipByIndex.IsValidIndex(Anim) && ClipByIndex[Anim].bLoop ? ClipByIndex[Anim].StartSec + float((uint32(Id) * 7919u) % 97u) * 0.13f
		: ClipByIndex.IsValidIndex(Anim) ? ClipByIndex[Anim].StartSec : 0.f;
}

AStringerLookWalker* UStringerPuppetSync::SpawnPerson(const AgentPose& P)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AStringerLookWalker* W = GetWorld()->SpawnActor<AStringerLookWalker>(AStringerLookWalker::StaticClass(), FTransform::Identity, Params);
	// Who: soldiers and militia are men; the crowd and the medics are mixed. The same agent is the same person every day.
	const bool bWoman = (P.faction == STRINGER_FACTION_CROWD || P.faction == STRINGER_FACTION_MEDICS) && (P.id % 5) < 2;
	const bool bArmy = P.faction == STRINGER_FACTION_ARMY, bMilitia = P.faction == STRINGER_FACTION_MILITIA;
	const bool bMedic = P.faction == STRINGER_FACTION_MEDICS;
	auto Pick = [&P](const auto& Pool, uint32 Salt) { return Pool[(uint32(P.id) * 2654435761u + Salt) % UE_ARRAY_COUNT(Pool)]; };
	// The face: the pool's pick, or the next one built after it, so a cast that is part built still has bodies.
	auto Face = [&P](const auto& Pool, uint32 Salt) -> FString
	{
		const uint32 N = UE_ARRAY_COUNT(Pool), Start = (uint32(P.id) * 2654435761u + Salt) % N;
		for (uint32 k = 0; k < N; ++k)
		{
			const TCHAR* B = Pool[(Start + k) % N];
			if (LoadClass<AActor>(nullptr, *FString::Printf(TEXT("/Game/Cast/Built/%s/BP_%s.BP_%s_C"), B, B, B)))
			{
				return B;
			}
		}
		return Pool[Start];
	};
	const FString Name = bArmy ? Face(Army, 1) : bMilitia ? Face(Militia, 2) : bMedic ? (bWoman ? Face(MedicWomen, 3) : Face(MedicMen, 3))
		: bWoman ? Face(CrowdWomen, 4) : Face(CrowdMen, 5);
	auto Colour = [](const TCHAR* Tex) { return Tex ? Asset<UTexture2D>(Tex) : nullptr; };
	const int32 First = AnimByIndex.IsValidIndex(P.anim) && AnimByIndex[P.anim] ? int32(P.anim) : 0;
	W->bBlendClips = !Stringer::Flag(TEXT("StringerPlainClips"));
	W->SetClip(ClipFor(First, P.id), ClipByIndex[First].bLoop, ClipByIndex[First].Rate, ClipByIndex[First].bHoldEnd, StartFor(First, P.id),
		ClipByIndex[First].HoldAtSec);
	// Uniform olive for the army; odds and ends of drab for the militia; white over olive for the medics; the crowd in
	// whatever it owns. A militiaman keeps one colour whatever build plays him, so salts differ from the face's.
	const TCHAR* Top = bArmy ? TEXT("T_Olive") : bMilitia ? Pick(MilitiaTops, 11) : bMedic ? TEXT("T_Cloth_White") : Pick(CivTops, 12);
	const TCHAR* Bottom = bArmy || bMedic ? TEXT("T_Olive") : bMilitia ? Pick(MilitiaBottoms, 13) : Pick(CivBottoms, 14);
	W->TopColour = Colour(Top);
	W->BottomColour = Colour(Bottom);
	W->TopTint = Tint(Top);
	W->BottomTint = Tint(Bottom);
	W->bShaved = bArmy || (P.id % 3) != 0;
	if (bArmy)
	{
		// On the head bone, X up the skull. SM_Helmet is a whole ball, so it is squashed into a low dome from the brow up.
		W->HelmetMesh = Asset<UStaticMesh>(TEXT("SM_Helmet"));
		W->HelmetOffset = FTransform(FRotator::ZeroRotator, FVector(15.5, -1.5, 0.0), FVector(0.17, 0.29, 0.27));
		// A peaked field cap where the pack has one (D53): its Z is up and its X runs back to front, the head bone's X
		// is up and its Y forward, hence the turn. Seated by eye from the sim-view close-ups; -StringerHat=<offset> tries another.
		FTransform Hat(FRotator(0.0, 90.0, -90.0), FVector(9.5, 1.0, 0.0), FVector(1.05));
		ArgTransform(TEXT("StringerHat"), Hat);
		UStaticMesh* HatMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Military_Hat/StaticMeshes/SM_MilitaryHat.SM_MilitaryHat"));
		if (HatMesh)
		{
			W->HelmetMesh = HatMesh;
			W->HelmetOffset = Hat;
		}
	}
	if (bArmy || bMilitia)
	{
		// dressed_lib.RIFLE_OFFSET: muzzle along the hand-to-hand line.
		W->RifleMesh = Asset<UStaticMesh>(TEXT("SM_RifleDark"));
		W->RifleOffset = FTransform(FRotator(0.0, -90.0, 0.0), FVector(0.0, 0.0, -2.0));
		// The weapon bundle's Kalashnikov where it is on disk (D53), in the same hand-to-hand frame: its muzzle is along
		// its +Y too. -StringerAk=<offset> tries another seat.
		FTransform Ak(FRotator(0.0, -90.0, 0.0), FVector(0.0, 0.0, -2.0));
		ArgTransform(TEXT("StringerAk"), Ak);
		UStaticMesh* AkMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/FPS_Weapon_Bundle/Weapons/Meshes/Ka47/SM_KA47.SM_KA47"));
		if (AkMesh)
		{
			W->RifleMesh = AkMesh;
			W->RifleOffset = Ak;
		}
		// Seated in the aiming pose, where both hands are on it, and held that way in every clip (D73).
		W->RifleGripClip = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Anims/MH/MH_MF_Rifle_Idle_ADS.MH_MF_Rifle_Idle_ADS"));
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

AActor* UStringerPuppetSync::SpawnVehicle()
{
	// An army lorry put together from plain shapes until there's a mesh for one (D53): chassis, bonnet, cab, a canvas
	// tilt over the bed, six wheels. The actor stands on the road at the sim's point, nose along +X. 5.6 m long.
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AActor* V = GetWorld()->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, Params);
	USceneComponent* Root = NewObject<USceneComponent>(V, TEXT("Root"));
	Root->SetMobility(EComponentMobility::Movable);
	V->SetRootComponent(Root);
	Root->RegisterComponent();
	// D74: Epic's box truck from the Vehicle Variety Pack, worn by build_block01's MI_Truck_<slot>, when it's in Content.
	if (UStaticMesh* Truck = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/VehicleVarietyPack/Meshes/SM_Truck_Box.SM_Truck_Box")))
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(V);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Truck);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		const TArray<FStaticMaterial>& Slots = Truck->GetStaticMaterials();
		for (int32 i = 0; i < Slots.Num(); ++i)
		{
			const FString Name = FString::Printf(TEXT("MI_Truck_%d"), i);
			if (UMaterialInterface* M = Asset<UMaterialInterface>(*Name))
			{
				C->SetMaterial(i, M);
			}
			else if (Slots[i].MaterialSlotName.ToString().Contains(TEXT("Glass")))
			{
				C->SetMaterial(i, Asset<UMaterialInterface>(TEXT("M_GlassDirty")));
			}
		}
		const FBox B = Truck->GetBoundingBox();
		const bool bAlongY = B.GetSize().Y > B.GetSize().X;
		const FRotator Turn(0.0, bAlongY ? -90.0 : 0.0, 0.0);
		const FVector Centre = Turn.RotateVector(FVector(B.GetCenter().X, B.GetCenter().Y, B.Min.Z));
		C->SetupAttachment(Root);
		C->SetRelativeTransform(FTransform(Turn, -Centre));
		C->RegisterComponent();
		return V;
	}
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* Cyl = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UMaterialInterface* Paint = Asset<UMaterialInterface>(TEXT("M_TruckOlive"));
	UMaterialInterface* Canvas = Asset<UMaterialInterface>(TEXT("M_Canvas"));
	UMaterialInterface* Tyre = Asset<UMaterialInterface>(TEXT("M_Tyre"));
	UMaterialInterface* Glass = Asset<UMaterialInterface>(TEXT("M_GlassDirty"));
	UMaterialInterface* Steel = Asset<UMaterialInterface>(TEXT("M_Helmet"));
	auto Part = [&](UStaticMesh* Mesh, UMaterialInterface* Mat, const FVector& At, const FVector& SizeCm, const FRotator& Rot = FRotator::ZeroRotator)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(V);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Mesh);
		C->SetMaterial(0, Mat ? Mat : Steel);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetupAttachment(Root);
		C->SetRelativeTransform(FTransform(Rot, At, SizeCm / 100.0));
		C->RegisterComponent();
	};
	Part(Cube, Steel, FVector(0, 0, 78), FVector(540, 90, 22));                    // chassis rails
	Part(Cube, Paint, FVector(215, 0, 128), FVector(118, 186, 78));                // bonnet
	Part(Cube, Steel, FVector(278, 0, 118), FVector(6, 150, 52));                  // grille
	Part(Cube, Steel, FVector(284, 0, 72), FVector(14, 214, 22));                  // bumper
	Part(Cube, Paint, FVector(98, 0, 168), FVector(128, 206, 158));                // cab
	Part(Cube, Glass, FVector(163, 0, 205), FVector(4, 176, 58), FRotator(-12, 0, 0));    // windscreen
	Part(Cube, Glass, FVector(100, 104, 205), FVector(70, 3, 50));                 // door glass
	Part(Cube, Glass, FVector(100, -104, 205), FVector(70, 3, 50));
	Part(Cube, Paint, FVector(-120, 0, 112), FVector(320, 222, 16));               // bed
	Part(Cube, Paint, FVector(-120, 109, 142), FVector(320, 5, 48));               // drop sides
	Part(Cube, Paint, FVector(-120, -109, 142), FVector(320, 5, 48));
	Part(Cube, Paint, FVector(-279, 0, 142), FVector(5, 222, 48));                 // tailgate
	Part(Cube, Canvas, FVector(-116, 0, 226), FVector(314, 218, 122));             // the tilt
	Part(Cyl, Canvas, FVector(-116, 0, 287), FVector(218, 150, 314), FRotator(90, 0, 0));    // its rounded top, lying along the bed
	for (const double X : { 215.0, -150.0, -250.0 })
	{
		for (const double Y : { -98.0, 98.0 })
		{
			Part(Cyl, Tyre, FVector(X, Y, 50), FVector(100, 100, 30), FRotator(0, 0, 90));    // a wheel: the cylinder's axis laid across
			Part(Cyl, Steel, FVector(X, Y * 1.16, 50), FVector(44, 44, 4), FRotator(0, 0, 90));
		}
	}
	return V;
}

double UStringerPuppetSync::Lift(double X, double Y)
{
	if (!bGroundRead)
	{
		bGroundRead = true;
		for (TActorIterator<AActor> It(GetWorld()); It; ++It)
		{
			if (It->ActorHasTag(TEXT("StringerGround")))
			{
				Ground.Add(It->GetComponentsBoundingBox());
			}
			if (AStringerRoad* R = Cast<AStringerRoad>(*It))
			{
				Road = R;
			}
		}
	}
	double Top = 3.0;       // where the level's flat ground was before pavements were raised
	for (const FBox& B : Ground)
	{
		if (X >= B.Min.X && X <= B.Max.X && Y >= B.Min.Y && Y <= B.Max.Y)
		{
			Top = FMath::Max(Top, B.Max.Z);
		}
	}
	// On a pavement, its height; anywhere else, the road's crown and dips (0 off the road).
	return Top > 3.0 ? Top - 3.0 : Road.IsValid() ? Road->HeightAt(X, Y) : 0.0;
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
			PuppetLift.Add(P.z < 50 ? float(Lift(P.x, P.y)) : 0.f);
			PuppetYaw.Add(float(P.yaw_md / 1000.0));
		}
		PuppetLift[i] += ((P.z < 50 ? float(Lift(P.x, P.y)) : 0.f) - PuppetLift[i]) * 0.3f;      // upper floors are the sim's own heights
		const bool bActive = (P.flags & STRINGER_AGENT_ACTIVE) != 0;
		const FRotator Facing(0.0, P.yaw_md / 1000.0, 0.0);
		if (AActor* V = Vehicles[i])
		{
			V->SetActorHiddenInGame(!bActive);
			V->SetActorLocationAndRotation(FVector(P.x, P.y, P.z + PuppetLift[i]), Facing);
			continue;
		}
		AStringerLookWalker* W = Puppets[i];
		W->SetShown(bActive);
		if (!bActive)
		{
			continue;
		}
		// The sim turns a person in one tick; a body takes a few steps. Cosmetic: positions stay sim truth (D70).
		const float Turn = FMath::FindDeltaAngleDegrees(PuppetYaw[i], float(Facing.Yaw));
		PuppetYaw[i] = FMath::UnwindDegrees(PuppetYaw[i] + FMath::Clamp(Turn * 0.35f, -12.f, 12.f));
		W->SetActorLocationAndRotation(FVector(P.x, P.y, P.z + PuppetLift[i]), FRotator(0.0, PuppetYaw[i], 0.0));
		if (PuppetAnim[i] != P.anim && AnimByIndex.IsValidIndex(P.anim) && AnimByIndex[P.anim])
		{
			const FClip& Clip = ClipByIndex[P.anim];
			W->SetClip(ClipFor(P.anim, P.id), Clip.bLoop, Clip.Rate, Clip.bHoldEnd, StartFor(P.anim, P.id), Clip.HoldAtSec);
			PuppetAnim[i] = P.anim;
		}
		W->SetGroundSpeed(float(FMath::Sqrt(double(P.vx_cm_s) * P.vx_cm_s + double(P.vy_cm_s) * P.vy_cm_s)));
		// Heads: nobody dead, falling or carrying turns to look. Civilians look to the shooting while it's fresh; anyone
		// looks at a photographer who walks up to them, the men with rifles from further off.
		const FString& Clip = AnimNames.IsValidIndex(P.anim) ? AnimNames[P.anim] : FString();
		const bool bCan = Clip != TEXT("dead") && Clip != TEXT("fall") && Clip != TEXT("drag_carry") && Clip != TEXT("treat") && Clip != TEXT("rifle_fire")
			&& Clip != TEXT("rifle_aim");
		const FVector Here(P.x, P.y, P.z);
		const bool bArmed = (P.flags & STRINGER_AGENT_ARMED) != 0;
		const double Near = bArmed ? 1200.0 : (P.id % 3 == 0 ? 0.0 : 650.0);
		const bool bGun = !bArmed && FPlatformTime::Seconds() < GunUntil && FVector::Dist2D(Here, GunAt) < 6000.0;
		const bool bPerson = FVector::Dist2D(Here, Photographer) < Near;
		W->LookAt(bCan && (bGun || bPerson), bGun ? GunAt : Photographer);
		// A man with a rifle keeps his left hand on it unless he's down, falling or busy with someone.
		W->SetSupportHand(bArmed && Clip != TEXT("dead") && Clip != TEXT("fall") && Clip != TEXT("drag_carry") && Clip != TEXT("treat"));
	}
	LastPoses = TArray<AgentPose>(Poses, Count);
}

void UStringerPuppetSync::SetAttention(const FVector& InPhotographer, bool bGunfire, const FVector& InGunAt)
{
	Photographer = InPhotographer;
	if (bGunfire)
	{
		GunAt = InGunAt;
		GunUntil = FPlatformTime::Seconds() + 3.5;    // wall clock: this is where heads point, never sim state
	}
}

void UStringerPuppetSync::SyncPhotographer(const FVector& Feet, double YawDeg, double SpeedCmS, uint8 Posture)
{
	if (!Shadow)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Shadow = GetWorld()->SpawnActor<AStringerLookWalker>(AStringerLookWalker::StaticClass(), FTransform::Identity, Params);
		Shadow->bBlendClips = true;
		Shadow->bShadowOnly = true;
		Shadow->bShaved = true;
		Shadow->SetClip(AnimByIndex[0], true);
		if (UClass* Cls = LoadClass<AActor>(nullptr, *FString::Printf(TEXT("/Game/Cast/Built/%s/BP_%s.BP_%s_C"), Press, Press, Press)))
		{
			if (AActor* Body = GetWorld()->SpawnActor<AActor>(Cls, FTransform(FRotator(0.0, -90.0, 0.0)), Params))
			{
				Body->AttachToActor(Shadow, FAttachmentTransformRules::KeepRelativeTransform);
			}
		}
	}
	// Standing or walking by speed, the crouch for a crouch; lying down there is no shadow worth having.
	Shadow->SetShown(Posture != STRINGER_POSTURE_PRONE);
	Shadow->SetActorLocationAndRotation(Feet, FRotator(0.0, YawDeg, 0.0));
	const int32 Want = Posture == STRINGER_POSTURE_CROUCH ? AnimIndex(TEXT("crouch_cower")) : SpeedCmS > 40.0 ? AnimIndex(TEXT("walk")) : AnimIndex(TEXT("idle"));
	if (Want != ShadowAnim && AnimByIndex.IsValidIndex(Want) && AnimByIndex[Want])
	{
		Shadow->SetClip(AnimByIndex[Want], true);
		ShadowAnim = Want;
	}
	Shadow->SetGroundSpeed(float(SpeedCmS));
}

void UStringerPuppetSync::Offset(double Seconds)
{
	for (int32 i = 0; i < LastPoses.Num() && i < Puppets.Num(); ++i)
	{
		const AgentPose& P = LastPoses[i];
		if ((P.flags & STRINGER_AGENT_ACTIVE) && Puppets[i])
		{
			Puppets[i]->SetActorLocation(FVector(P.x + P.vx_cm_s * Seconds, P.y + P.vy_cm_s * Seconds, P.z + PuppetLift[i]));
		}
	}
}

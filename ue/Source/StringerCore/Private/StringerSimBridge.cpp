#include "StringerSimBridge.h"
#include "StringerCore.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformProcess.h"
#include "Misc/Paths.h"
#include "Misc/DateTime.h"
#include <type_traits>

FStringerSimBridge& FStringerSimBridge::Get()
{
	static FStringerSimBridge Instance;
	return Instance;
}

bool FStringerSimBridge::WasRequired() const
{
	return Stringer::Flag(TEXT("StringerRequireSim"));
}

InputFrame FStringerSimBridge::IdleFrame(uint32 Tick)
{
	InputFrame F;
	FMemory::Memzero(F);
	F.tick = Tick;
	F.focal_mm = 50;
	F.focus_cm = 1000;
	F.aperture_x10 = 110;
	F.shutter_denom = 250;
	F.iso = 100;
	return F;
}

bool FStringerSimBridge::Load()
{
	if (IsLoaded())
	{
		return true;
	}
	const FString Source = FPaths::ConvertRelativePathToFull(FPaths::ProjectDir() / TEXT("Sim/stringer_sim.dll"));
	if (!IFileManager::Get().FileExists(*Source))
	{
		SummaryText = TEXT("absent");
		UE_LOG(LogStringer, Warning, TEXT("STRINGER sim: %s not found"), *Source);
		return false;
	}
	ShadowPath = FPaths::ConvertRelativePathToFull(FPaths::ProjectIntermediateDir() / TEXT("StringerSim") /
		FString::Printf(TEXT("stringer_sim_%u_%lld.dll"), FPlatformProcess::GetCurrentProcessId(), FDateTime::UtcNow().GetTicks()));
	if (IFileManager::Get().Copy(*ShadowPath, *Source) != COPY_OK)
	{
		SummaryText = TEXT("shadow_copy_failed");
		return false;
	}
	Handle = FPlatformProcess::GetDllHandle(*ShadowPath);
	if (!Handle)
	{
		SummaryText = TEXT("load_failed");
		return false;
	}
	FApi A;
	bool bAll = true;
	auto Bind = [this, &bAll](auto& Fn, const TCHAR* Name)
	{
		Fn = reinterpret_cast<std::remove_reference_t<decltype(Fn)>>(FPlatformProcess::GetDllExport(Handle, Name));
		if (!Fn)
		{
			UE_LOG(LogStringer, Error, TEXT("STRINGER sim: missing export %s"), Name);
			bAll = false;
		}
	};
	Bind(A.Create, TEXT("stringer_create"));
	Bind(A.Step, TEXT("stringer_step"));
	Bind(A.Poses, TEXT("stringer_poses"));
	Bind(A.Shot, TEXT("stringer_shot"));
	Bind(A.CueLine, TEXT("stringer_cue_line"));
	Bind(A.Hash, TEXT("stringer_hash"));
	Bind(A.Destroy, TEXT("stringer_destroy"));
	Bind(A.Version, TEXT("stringer_version"));
	Bind(A.LastError, TEXT("stringer_last_error"));
	if (!bAll)
	{
		SummaryText = TEXT("missing_exports");
		Unload();
		return false;
	}
	if (A.Version() != STRINGER_ABI_VERSION)
	{
		SummaryText = FString::Printf(TEXT("abi_mismatch_dll_v%u_ue_v%u"), A.Version(), STRINGER_ABI_VERSION);
		Unload();
		return false;
	}
	Api = A;
	SummaryText = FString::Printf(TEXT("loaded_v%u"), Api.Version());
	UE_LOG(LogStringer, Display, TEXT("STRINGER sim: %s from %s"), *SummaryText, *ShadowPath);
	return true;
}

FString FStringerSimBridge::LastErrorText() const
{
	const char* E = Api.LastError ? Api.LastError() : nullptr;
	return E ? FString(UTF8_TO_TCHAR(E)) : FString(TEXT("(none)"));
}

bool FStringerSimBridge::CueLine(void* Sim, uint16 CueId, uint16 CueArg, FString& OutKind, FString& OutLine) const
{
	if (!Sim || !Api.CueLine || CueId == 0)
	{
		return false;
	}
	ANSICHAR Buf[256];
	const int N = Api.CueLine(Sim, CueId, CueArg, Buf, UE_ARRAY_COUNT(Buf));
	if (N <= 0)
	{
		return false;
	}
	const FString Text = UTF8_TO_TCHAR(Buf);
	return Text.Split(TEXT("\t"), &OutKind, &OutLine);
}

void* FStringerSimBridge::CreateSim(uint64 Seed, bool bG2)
{
	if (!Load())
	{
		return nullptr;
	}
	const FString Want = Stringer::Arg(TEXT("StringerSimData"));
	FString Dir;
	if (Want != TEXT("embedded"))
	{
		Dir = FPaths::ConvertRelativePathToFull(Want.IsEmpty() ? FPaths::ProjectDir() / TEXT("../data") : Want);
		FPaths::CollapseRelativeDirectories(Dir);
		if (!IFileManager::Get().DirectoryExists(*Dir))
		{
			UE_LOG(LogStringer, Warning, TEXT("STRINGER sim: data dir %s not found, using the data compiled into the DLL"), *Dir);
			Dir.Empty();
		}
	}
	TArray<FString> Keys;
	if (!Dir.IsEmpty())
	{
		Keys.Add(FString::Printf(TEXT("\"data_dir\":\"%s\""), *Dir.Replace(TEXT("\\"), TEXT("/"))));
	}
	if (bG2)
	{
		Keys.Add(TEXT("\"g2\":true"));
	}
	const FString Config = TEXT("{") + FString::Join(Keys, TEXT(",")) + TEXT("}");
	DataText = Dir.IsEmpty() ? FString(TEXT("embedded")) : Dir;
	void* Sim = Api.Create(TCHAR_TO_UTF8(*Config), Seed);
	UE_LOG(LogStringer, Display, TEXT("STRINGER sim: create seed=%llu data=%s g2=%d -> %s"), Seed, *DataText, bG2 ? 1 : 0,
		Sim ? TEXT("ok") : *LastErrorText());
	return Sim;
}

uint64 FStringerSimBridge::RunIdle(uint64 Seed, uint32 Ticks, FString& OutDetail)
{
	if (!Load())
	{
		OutDetail = SummaryText;
		return 0;
	}
	void* Sim = CreateSim(Seed);
	if (!Sim)
	{
		OutDetail = FString::Printf(TEXT("create_failed:%s"), *LastErrorText());
		return 0;
	}
	StepOut Out;
	FMemory::Memzero(Out);
	uint32 Done = 0;
	for (; Done < Ticks; ++Done)
	{
		const InputFrame In = IdleFrame(Done);
		const int Rc = Api.Step(Sim, &In, &Out);
		if (Rc < 0)
		{
			OutDetail = FString::Printf(TEXT("step_rc=%d at tick %u: %s"), Rc, Done, *LastErrorText());
			Api.Destroy(Sim);
			return 0;
		}
		if (Rc == STRINGER_DAY_OVER)
		{
			++Done;
			break;
		}
	}
	AgentPose Poses[STRINGER_MAX_AGENTS];
	const int Agents = Api.Poses(Sim, Poses, STRINGER_MAX_AGENTS);
	const uint64 Hash = Api.Hash(Sim);
	Api.Destroy(Sim);
	OutDetail = FString::Printf(TEXT("seed=%llu ticks=%u agents=%d hash=%016llx"), Seed, Done, Agents, Hash);
	return Hash;
}

void FStringerSimBridge::Unload()
{
	Api = FApi();
	if (Handle)
	{
		FPlatformProcess::FreeDllHandle(Handle);
		Handle = nullptr;
	}
}

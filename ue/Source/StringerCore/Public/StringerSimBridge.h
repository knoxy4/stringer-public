#pragma once
#include "CoreMinimal.h"
#include "stringer_abi.h"

// Loads ue/Sim/stringer_sim.dll from a per-process shadow copy (CAGED's pattern: the real file stays free for rebuilds
// while the game or editor runs) and binds the ABI in sim/include/stringer_abi.h (version checked at load). The sim owns gameplay truth; UE only
// feeds InputFrames and reads poses / shot results.
class STRINGERCORE_API FStringerSimBridge
{
public:
	static FStringerSimBridge& Get();

	bool Load();
	void Unload();
	bool IsLoaded() const { return Api.Create != nullptr; }
	bool WasRequired() const;
	FString Summary() const { return SummaryText; }

	// Creates a sim on the repo's live data (<project>/../data), so a data edit needs no DLL rebuild (audit M6).
	// -StringerSimData=embedded forces the data compiled into the DLL; -StringerSimData=<dir> points elsewhere.
	// bG2 turns on the G2 marker prompt (STRINGER_OUT_G2_PROMPT). Returns nullptr on failure (see LastErrorText).
	void* CreateSim(uint64 Seed, bool bG2 = false);
	// "embedded" or the data directory the last CreateSim used.
	FString DataSource() const { return DataText; }

	// Selftest: seed + N idle ticks through the DLL; returns the final state hash (0 on failure).
	uint64 RunIdle(uint64 Seed, uint32 Ticks, FString& OutDetail);

	struct FApi
	{
		void* (*Create)(const char*, uint64_t) = nullptr;
		int (*Step)(void*, const InputFrame*, StepOut*) = nullptr;
		int (*Poses)(void*, AgentPose*, int) = nullptr;
		int (*Shot)(void*, uint32_t, ShotResult*) = nullptr;
		int (*CueLine)(void*, uint16_t, uint16_t, char*, int) = nullptr;
		uint64_t (*Hash)(void*) = nullptr;
		void (*Destroy)(void*) = nullptr;
		uint32_t (*Version)() = nullptr;
		const char* (*LastError)() = nullptr;
	};
	const FApi& GetApi() const { return Api; }

	// What a StepOut cue says, from the DLL's own table (kind: radio | crowd_flow | vehicle). False when unknown.
	bool CueLine(void* Sim, uint16 CueId, uint16 CueArg, FString& OutKind, FString& OutLine) const;

	// Same idle frame as stringer_bench's InputFrame::idle (sim/stringer_sim/src/abi.rs).
	static InputFrame IdleFrame(uint32 Tick);
	FString LastErrorText() const;

private:
	void* Handle = nullptr;
	FApi Api;
	FString ShadowPath;
	FString SummaryText = TEXT("not_loaded");
	FString DataText = TEXT("none");
};

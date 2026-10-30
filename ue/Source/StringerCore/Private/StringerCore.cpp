#include "StringerCore.h"
#include "Modules/ModuleManager.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "HAL/PlatformMisc.h"

DEFINE_LOG_CATEGORY(LogStringer);

IMPLEMENT_PRIMARY_GAME_MODULE(FDefaultGameModuleImpl, StringerCore, "Stringer");

namespace Stringer
{
	FString Arg(const TCHAR* Name, const FString& Default)
	{
		FString Value;
		const FString Key = FString(Name) + TEXT("=");
		return FParse::Value(FCommandLine::Get(), *Key, Value) ? Value : Default;
	}

	bool Flag(const TCHAR* Name)
	{
		return FParse::Param(FCommandLine::Get(), Name);
	}

	void Finish(const FString& Mode, bool bOk, const FString& Detail)
	{
		UE_LOG(LogStringer, Display, TEXT("STRINGER_RESULT mode=%s ok=%d %s"), *Mode, bOk ? 1 : 0, *Detail);
		GLog->Flush();
		FPlatformMisc::RequestExit(false);
	}
}

#pragma once
#include "CoreMinimal.h"

STRINGERCORE_API DECLARE_LOG_CATEGORY_EXTERN(LogStringer, Log, All);

namespace Stringer
{
	// Command-line value after "-Name=" or Default.
	STRINGERCORE_API FString Arg(const TCHAR* Name, const FString& Default = FString());
	STRINGERCORE_API bool Flag(const TCHAR* Name);
	// Ends the run: logs a STRINGER_RESULT line the launcher greps for, then requests exit.
	STRINGERCORE_API void Finish(const FString& Mode, bool bOk, const FString& Detail);
}

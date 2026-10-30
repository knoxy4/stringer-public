using UnrealBuildTool;
using System.IO;

public class StringerCore : ModuleRules
{
	public StringerCore(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Projects" });
		// stringer_abi.h lives in the Rust workspace; UE includes it directly.
		PublicIncludePaths.Add(Path.GetFullPath(Path.Combine(ModuleDirectory, "..", "..", "..", "sim", "include")));
	}
}

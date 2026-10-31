using UnrealBuildTool;

public class StringerLens : ModuleRules
{
	public StringerLens(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "InputCore", "RenderCore", "RHI", "Json", "StringerCore", "StringerWorld" });
	}
}

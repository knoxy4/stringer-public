using UnrealBuildTool;

public class StringerWorld : ModuleRules
{
	public StringerWorld(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new string[] { "Core", "CoreUObject", "Engine", "Json", "StringerCore", "ProceduralMeshComponent", "HairStrandsCore", "AnimationCore" });
	}
}

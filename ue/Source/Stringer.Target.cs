using UnrealBuildTool;

public class StringerTarget : TargetRules
{
	public StringerTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new string[] { "StringerCore", "StringerWorld", "StringerLens" });
	}
}

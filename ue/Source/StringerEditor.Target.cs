using UnrealBuildTool;

public class StringerEditorTarget : TargetRules
{
	public StringerEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.AddRange(new string[] { "StringerCore", "StringerWorld", "StringerLens" });
	}
}

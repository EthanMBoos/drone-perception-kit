using UnrealBuildTool;

public class PerceptionSimEditorTarget : TargetRules
{
	public PerceptionSimEditorTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Editor;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("PerceptionSim");
	}
}

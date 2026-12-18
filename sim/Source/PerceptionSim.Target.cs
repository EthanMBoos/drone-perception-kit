using UnrealBuildTool;

public class PerceptionSimTarget : TargetRules
{
	public PerceptionSimTarget(TargetInfo Target) : base(Target)
	{
		Type = TargetType.Game;
		DefaultBuildSettings = BuildSettingsVersion.Latest;
		IncludeOrderVersion = EngineIncludeOrderVersion.Latest;
		ExtraModuleNames.Add("PerceptionSim");
	}
}

using UnrealBuildTool;

public class PerceptionSim : ModuleRules
{
	public PerceptionSim(ReadOnlyTargetRules Target) : base(Target)
	{
		PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
		PublicDependencyModuleNames.AddRange(new[] {
			"Core", "CoreUObject", "Engine", "InputCore", "Json", "Sockets", "Networking", "CesiumRuntime"
		});
	}
}

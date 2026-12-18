using UnrealBuildTool;

public class PerceptionSim : ModuleRules {
  public PerceptionSim(ReadOnlyTargetRules Target) : base(Target) {
    PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
    CppStandard = CppStandardVersion.Cpp20;
    PublicDependencyModuleNames.AddRange(new[] {
      "Core", "CoreUObject", "Engine", "InputCore", "Sockets", "Networking", "CesiumRuntime"
    });
  }
}

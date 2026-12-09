using UnrealBuildTool;

public class MuseumStage1DemoEditor : ModuleRules
{
    public MuseumStage1DemoEditor(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;
        PrivateDependencyModuleNames.AddRange(new[] { "Core", "CoreUObject", "Engine", "MuseumStage1Demo", "UnrealEd", "AnimGraph", "BlueprintGraph", "KismetCompiler" });
    }
}

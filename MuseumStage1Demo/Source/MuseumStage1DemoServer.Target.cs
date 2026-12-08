using UnrealBuildTool;

public class MuseumStage1DemoServerTarget : TargetRules
{
    public MuseumStage1DemoServerTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Server;
        DefaultBuildSettings = BuildSettingsVersion.V6;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_7;
        ExtraModuleNames.Add("MuseumStage1Demo");
    }
}

using UnrealBuildTool;

public class MuseumStage1DemoClientTarget : TargetRules
{
    public MuseumStage1DemoClientTarget(TargetInfo Target) : base(Target)
    {
        Type = TargetType.Client;
        DefaultBuildSettings = BuildSettingsVersion.V6;
        IncludeOrderVersion = EngineIncludeOrderVersion.Unreal5_7;
        ExtraModuleNames.Add("MuseumStage1Demo");
    }
}

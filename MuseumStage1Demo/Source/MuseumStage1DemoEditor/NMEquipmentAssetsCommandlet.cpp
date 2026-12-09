#include "NMEquipmentAssetsCommandlet.h"
#include "../MuseumStage1Demo/PatrolEquipmentAnimInstance.h"
#include "Animation/AnimBlueprint.h"
#include "Animation/AnimBlueprintGeneratedClass.h"
#include "Engine/SkeletalMesh.h"
#include "AnimGraphNode_LinkedInputPose.h"
#include "AnimGraphNode_Root.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "UObject/SavePackage.h"
#include "Misc/PackageName.h"
#include "Misc/Paths.h"
#include "HAL/FileManager.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Rendering/SkeletalMeshModel.h"
#include "Rendering/SkeletalMeshLODModel.h"
#include "Modules/ModuleManager.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, MuseumStage1DemoEditor)

int32 UNMEquipmentAssetsCommandlet::Main(const FString& Params)
{
    if (FParse::Param(*Params, TEXT("AuditGrip")))
    {
        auto* Mesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Stage1/FirstPerson/Patrol/SK_PatrolWorld.SK_PatrolWorld"));
        if (!Mesh || !Mesh->GetImportedModel() || Mesh->GetImportedModel()->LODModels.IsEmpty()) return 9;
        FString Report = TEXT("{\n");
        for (FName Bone : { FName(TEXT("hand_r")), FName(TEXT("hand_l")) })
        {
            const int32 Index = Mesh->GetRefSkeleton().FindBoneIndex(Bone);
            if (Index == INDEX_NONE) return 10;
            FVector Sum = FVector::ZeroVector; int32 Count = 0; FBox Box(ForceInit);
            for (const auto& Section : Mesh->GetImportedModel()->LODModels[0].Sections)
                for (const auto& Vertex : Section.SoftVertices)
                    for (int32 Influence = 0; Influence < MAX_TOTAL_INFLUENCES; ++Influence)
                    {
                        if (!Section.BoneMap.IsValidIndex(Vertex.InfluenceBones[Influence])) continue;
                        if (Section.BoneMap[Vertex.InfluenceBones[Influence]] != Index || Vertex.InfluenceWeights[Influence] < 32768) continue;
                        const FVector Local(Mesh->GetRefBasesInvMatrix()[Index].TransformPosition(Vertex.Position));
                        Sum += Local; Box += Local; ++Count; break;
                    }
            if (Count == 0) return 11;
            const FVector Center = Sum / Count;
            Report += FString::Printf(TEXT("  \"%s\": {\"vertices\":%d, \"center_cm\":[%.6f,%.6f,%.6f], \"min_cm\":[%.6f,%.6f,%.6f], \"max_cm\":[%.6f,%.6f,%.6f]}%s\n"),
                *Bone.ToString(), Count, Center.X, Center.Y, Center.Z, Box.Min.X, Box.Min.Y, Box.Min.Z, Box.Max.X, Box.Max.Y, Box.Max.Z,
                Bone == TEXT("hand_r") ? TEXT(",") : TEXT(""));
        }
        Report += TEXT("}\n");
        const FString File = FPaths::ProjectSavedDir() / TEXT("EquipmentNetwork/unreal-hand-grip.json");
        return FFileHelper::SaveStringToFile(Report, *File, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM) ? 0 : 12;
    }
    const FString Path = TEXT("/Game/Server/Equipment/ABP_PatrolEquipmentPose");
    // Rerunning preserves the existing asset, including any deliberate tuning.
    if (FPackageName::DoesPackageExist(Path))
    {
        auto* Existing = LoadObject<UAnimBlueprint>(nullptr, *(Path + TEXT(".ABP_PatrolEquipmentPose")));
        return Existing && Existing->ParentClass == UPatrolEquipmentAnimInstance::StaticClass() ? 0 : 8;
    }
    auto* Mesh = LoadObject<USkeletalMesh>(nullptr, TEXT("/Game/Stage1/FirstPerson/Patrol/SK_PatrolWorld.SK_PatrolWorld"));
    if (!Mesh) return 1;
    UPackage* Package = CreatePackage(*Path);
    auto* BP = Cast<UAnimBlueprint>(FKismetEditorUtilities::CreateBlueprint(UPatrolEquipmentAnimInstance::StaticClass(), Package,
        TEXT("ABP_PatrolEquipmentPose"), BPTYPE_Normal, UAnimBlueprint::StaticClass(), UAnimBlueprintGeneratedClass::StaticClass()));
    if (!BP) return 2;
    BP->TargetSkeleton = Mesh->GetSkeleton();
    UEdGraph* Graph = nullptr;
    TArray<UEdGraph*> Graphs; BP->GetAllGraphs(Graphs);
    for (auto* Candidate : Graphs) if (Candidate->GetFName() == TEXT("AnimGraph")) Graph = Candidate;
    if (!Graph) return 3;
    UAnimGraphNode_Root* Root = nullptr;
    for (UEdGraphNode* Node : Graph->Nodes) if (auto* Found = Cast<UAnimGraphNode_Root>(Node)) Root = Found;
    if (!Root) return 4;
    FGraphNodeCreator<UAnimGraphNode_LinkedInputPose> Creator(*Graph);
    auto* Input = Creator.CreateNode();
    Input->Node.Name = FAnimNode_LinkedInputPose::DefaultInputPoseName;
    Input->Node.Graph = TEXT("AnimGraph");
    Creator.Finalize();
    UEdGraphPin* Out = nullptr; UEdGraphPin* In = nullptr;
    for (auto* Pin : Input->Pins) if (Pin->Direction == EGPD_Output) Out = Pin;
    for (auto* Pin : Root->Pins) if (Pin->Direction == EGPD_Input) In = Pin;
    if (!Out || !In || !Graph->GetSchema()->TryCreateConnection(Out, In)) return 5;
    FKismetEditorUtilities::CompileBlueprint(BP);
    if (BP->Status == BS_Error) return 6;
    Package->MarkPackageDirty();
    const FString Filename = FPackageName::LongPackageNameToFilename(Path, FPackageName::GetAssetPackageExtension());
    IFileManager::Get().MakeDirectory(*FPaths::GetPath(Filename), true);
    FSavePackageArgs Args; Args.TopLevelFlags = RF_Public | RF_Standalone; Args.SaveFlags = SAVE_NoError;
    return UPackage::SavePackage(Package, BP, *Filename, Args) ? 0 : 7;
}

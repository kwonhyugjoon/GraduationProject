#include "PatrolAppearanceComponent.h"
#include "PatrolEquipmentComponent.h"

#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/Pawn.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/ConfigCacheIni.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SButton.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SCompoundWidget.h"
#include "Widgets/Text/STextBlock.h"

namespace
{
constexpr int32 RegionCount = 4;
constexpr int32 ChoiceCount = 7;
const TCHAR* ConfigSection = TEXT("NightMuseum.PatrolUniform");
const TCHAR* RegionNames[RegionCount] = { TEXT("Skin"), TEXT("Jacket"), TEXT("Trousers"), TEXT("Shoes") };
const FName TintParameter(TEXT("PatrolTint"));
const FName RoughnessParameter(TEXT("PatrolRoughness"));
const FName PreviewTag(TEXT("PatrolColorPreview"));
const FLinearColor Paper(.90f, .83f, .69f);
const FLinearColor Muted(.58f, .60f, .58f);

struct FUniformChoice
{
    const TCHAR* Label;
    FLinearColor Color;
};

const FUniformChoice Palettes[RegionCount][ChoiceCount] = {
    {{TEXT("Original"), {.55f, .32f, .19f}}, {TEXT("Porcelain"), {.86f, .65f, .49f}},
     {TEXT("Peach"), {.72f, .42f, .27f}}, {TEXT("Olive"), {.48f, .31f, .15f}},
     {TEXT("Caramel"), {.39f, .19f, .091f}}, {TEXT("Umber"), {.25f, .106f, .047f}},
     {TEXT("Deep brown"), {.128f, .050f, .024f}}},
    {{TEXT("Original"), {.055f, .052f, .060f}}, {TEXT("Navy"), {.028f, .063f, .161f}},
     {TEXT("Teal"), {.024f, .215f, .175f}}, {TEXT("Burgundy"), {.225f, .034f, .064f}},
     {TEXT("Olive"), {.139f, .186f, .053f}}, {TEXT("Ochre"), {.443f, .242f, .065f}},
     {TEXT("Ivory"), {.58f, .53f, .40f}}},
    {{TEXT("Original"), {.038f, .037f, .044f}}, {TEXT("Slate"), {.080f, .108f, .16f}},
     {TEXT("Indigo"), {.049f, .080f, .216f}}, {TEXT("Forest"), {.060f, .17f, .10f}},
     {TEXT("Chestnut"), {.236f, .109f, .059f}}, {TEXT("Sand"), {.41f, .323f, .190f}},
     {TEXT("Ash"), {.27f, .285f, .29f}}},
    {{TEXT("Original"), {.018f, .019f, .021f}}, {TEXT("Charcoal"), {.08f, .089f, .099f}},
     {TEXT("Dark navy"), {.034f, .056f, .124f}}, {TEXT("Oxblood"), {.24f, .039f, .036f}},
     {TEXT("Boot brown"), {.225f, .109f, .036f}}, {TEXT("Tan"), {.45f, .267f, .111f}},
     {TEXT("Parchment"), {.64f, .57f, .43f}}},
};

int32 RegionFromSlot(FName Slot)
{
    const FString Name = Slot.ToString();
    if (Name.StartsWith(TEXT("M_Skin_Color")) || Slot == TEXT("Equipment_Skin")) return 0;
    if (Name.StartsWith(TEXT("M_Upper_Color")) || Slot == TEXT("Equipment_Shirt")) return 1;
    if (Name.StartsWith(TEXT("M_Lower_Color"))) return 2;
    if (Name.StartsWith(TEXT("M_Shoes_Color"))) return 3;
    return INDEX_NONE;
}

APlayerController* LocalController(const UActorComponent* Component)
{
    const APawn* Pawn = Cast<APawn>(Component->GetOwner());
    APlayerController* PC = Pawn ? Cast<APlayerController>(Pawn->GetController()) : nullptr;
    return PC && PC->IsLocalController() ? PC : nullptr;
}

UMaterialInterface* OriginalMaterial(UMeshComponent* Mesh, int32 Index)
{
    if (const USkeletalMeshComponent* Skel = Cast<USkeletalMeshComponent>(Mesh))
    {
        const USkeletalMesh* Asset = Skel->GetSkeletalMeshAsset();
        if (Asset && Asset->GetMaterials().IsValidIndex(Index))
        {
            return Asset->GetMaterials()[Index].MaterialInterface;
        }
    }
    if (const UStaticMeshComponent* Static = Cast<UStaticMeshComponent>(Mesh))
    {
        if (const UStaticMesh* Asset = Static->GetStaticMesh()) return Asset->GetMaterial(Index);
    }
    return nullptr;
}

class SUniformPicker : public SCompoundWidget
{
public:
    SLATE_BEGIN_ARGS(SUniformPicker) {}
        SLATE_ARGUMENT(TWeakObjectPtr<UPatrolAppearanceComponent>, Appearance)
        SLATE_EVENT(FSimpleDelegate, OnClose)
        SLATE_EVENT(FSimpleDelegate, OnReset)
    SLATE_END_ARGS()

    void Construct(const FArguments& Args)
    {
        Appearance = Args._Appearance;
        Close = Args._OnClose;
        Reset = Args._OnReset;
        TSharedRef<SVerticalBox> Rows = SNew(SVerticalBox);
        for (int32 Region = 0; Region < RegionCount; ++Region)
        {
            TSharedRef<SHorizontalBox> Swatches = SNew(SHorizontalBox);
            for (int32 Index = 0; Index < ChoiceCount; ++Index)
            {
                const FUniformChoice& Choice = Palettes[Region][Index];
                Swatches->AddSlot().AutoWidth().Padding(0, 0, 5, 0)
                [
                    SNew(SButton)
                    .ContentPadding(FMargin(2))
                    .ToolTipText(FText::FromString(Choice.Label))
                    .ButtonColorAndOpacity_Lambda([this, Region, Index]
                    {
                        const auto* Component = Appearance.Get();
                        return Component && Component->GetPaletteIndex(Region) == Index
                            ? FLinearColor(.95f, .66f, .25f) : FLinearColor(.28f, .31f, .34f);
                    })
                    .OnClicked_Lambda([this, Region, Index]
                    {
                        if (auto* Component = Appearance.Get()) Component->SetPaletteIndex(Region, Index);
                        return FReply::Handled();
                    })
                    [
                        SNew(SBox).WidthOverride(36).HeightOverride(28)
                        [
                            SNew(SBorder)
                            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
                            .BorderBackgroundColor(Choice.Color)
                        ]
                    ]
                ];
            }
            Rows->AddSlot().AutoHeight().Padding(0, 10, 0, 0)
            [
                SNew(STextBlock).Text_Lambda([this, Region]
                {
                    const auto* Component = Appearance.Get();
                    const int32 Index = Component ? Component->GetPaletteIndex(Region) : 0;
                    return FText::FromString(FString::Printf(TEXT("%s  /  %s"), RegionNames[Region], Palettes[Region][Index].Label));
                })
                .ColorAndOpacity(Paper)
                .Font(FCoreStyle::GetDefaultFontStyle("Regular", 11))
            ];
            Rows->AddSlot().AutoHeight().Padding(0, 5, 0, 0)[Swatches];
        }

        ChildSlot
        .HAlign(HAlign_Left).VAlign(VAlign_Center).Padding(FMargin(32, 0))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor(FLinearColor(.028f, .038f, .048f, .98f))
            .Padding(18.f)
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(STextBlock).Text(FText::FromString(TEXT("Patrol uniform")))
                    .ColorAndOpacity(Paper).Font(FCoreStyle::GetDefaultFontStyle("Bold", 20))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 3, 0, 1)
                [
                    SNew(STextBlock).Text(FText::FromString(TEXT("Live preview at the entrance display")))
                    .ColorAndOpacity(Muted).Font(FCoreStyle::GetDefaultFontStyle("Regular", 10))
                ]
                + SVerticalBox::Slot().AutoHeight()[Rows]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 14, 0, 0)
                [
                    SNew(SHorizontalBox)
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        SNew(SButton).Text(FText::FromString(TEXT("Reset")))
                        .OnClicked_Lambda([this] { Reset.ExecuteIfBound(); return FReply::Handled(); })
                    ]
                    + SHorizontalBox::Slot().FillWidth(1.f)
                    + SHorizontalBox::Slot().AutoWidth()
                    [
                        SNew(SButton).Text(FText::FromString(TEXT("Done   [C / Esc]")))
                        .OnClicked_Lambda([this] { Close.ExecuteIfBound(); return FReply::Handled(); })
                    ]
                ]
            ]
        ];
    }

    virtual bool SupportsKeyboardFocus() const override { return true; }

    virtual FReply OnKeyDown(const FGeometry&, const FKeyEvent& Event) override
    {
        if (!Event.IsRepeat() && (Event.GetKey() == EKeys::Escape || Event.GetKey() == EKeys::C))
        {
            Close.ExecuteIfBound();
            return FReply::Handled();
        }
        return FReply::Unhandled();
    }

private:
    TWeakObjectPtr<UPatrolAppearanceComponent> Appearance;
    FSimpleDelegate Close, Reset;
};
}

UPatrolAppearanceComponent::UPatrolAppearanceComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UPatrolAppearanceComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    ClosePicker();
    Super::EndPlay(EndPlayReason);
}

void UPatrolAppearanceComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    APlayerController* PC = LocalController(this);
    if (!PC) return;
    if (!bInitialized)
    {
        LoadAppearance();
        ApplyAppearance();
        bInitialized = true;
    }
    const bool bOpen = !Picker.IsValid() && PC->WasInputKeyJustPressed(EKeys::C);
    if (!bOpen && !Picker.IsValid()) return;
    const auto* Gear = GetOwner()->FindComponentByClass<UPatrolEquipmentComponent>();
    if (Gear && (Gear->IsIncapacitated() || Gear->IsManualInUse()))
    {
        ClosePicker();
        return;
    }
    if (bOpen) OpenPicker();
}

int32 UPatrolAppearanceComponent::GetPaletteIndex(int32 Region) const
{
    return Region >= 0 && Region < RegionCount ? PaletteChoices[Region] : 0;
}

bool UPatrolAppearanceComponent::IsPickerOpen() const
{
    return Picker.IsValid();
}

void UPatrolAppearanceComponent::SetPaletteIndex(int32 Region, int32 Choice)
{
    if (!LocalController(this) || Region < 0 || Region >= RegionCount || Choice < 0 || Choice >= ChoiceCount) return;
    if (PaletteChoices[Region] == Choice) return;
    PaletteChoices[Region] = Choice;
    ApplyAppearance();
    SaveAppearance();
}

void UPatrolAppearanceComponent::LoadAppearance()
{
    for (int32 Region = 0; Region < RegionCount; ++Region)
    {
        if (GConfig) GConfig->GetInt(ConfigSection, RegionNames[Region], PaletteChoices[Region], GGameUserSettingsIni);
        if (PaletteChoices[Region] < 0 || PaletteChoices[Region] >= ChoiceCount) PaletteChoices[Region] = 0;
    }
}

void UPatrolAppearanceComponent::SaveAppearance() const
{
    if (!GConfig) return;
    for (int32 Region = 0; Region < RegionCount; ++Region)
    {
        GConfig->SetInt(ConfigSection, RegionNames[Region], PaletteChoices[Region], GGameUserSettingsIni);
    }
    GConfig->Flush(false, GGameUserSettingsIni);
}

void UPatrolAppearanceComponent::ResetAppearance()
{
    for (int32& Choice : PaletteChoices) Choice = 0;
    ApplyAppearance();
    SaveAppearance();
}

void UPatrolAppearanceComponent::ApplyAppearance()
{
    if (!TintMaterial) return;
    TArray<UMeshComponent*> Components;
    GetOwner()->GetComponents(Components);
    for (TActorIterator<AActor> It(GetWorld()); It; ++It)
    {
        if (It->ActorHasTag(PreviewTag))
        {
            TArray<UMeshComponent*> PreviewComponents;
            It->GetComponents(PreviewComponents);
            Components.Append(PreviewComponents);
        }
    }

    for (UMeshComponent* Mesh : Components)
    {
        const TArray<FName> Slots = Mesh->GetMaterialSlotNames();
        for (int32 Index = 0; Index < Slots.Num(); ++Index)
        {
            const int32 Region = RegionFromSlot(Slots[Index]);
            if (Region == INDEX_NONE) continue;
            const int32 Choice = PaletteChoices[Region];
            if (Choice == 0)
            {
                if (UMaterialInterface* Default = OriginalMaterial(Mesh, Index)) Mesh->SetMaterial(Index, Default);
                continue;
            }
            UMaterialInstanceDynamic* Instance = Cast<UMaterialInstanceDynamic>(Mesh->GetMaterial(Index));
            if (!Instance || Instance->Parent != TintMaterial) Instance = Mesh->CreateDynamicMaterialInstance(Index, TintMaterial);
            if (Instance)
            {
                Instance->SetVectorParameterValue(TintParameter, Palettes[Region][Choice].Color);
                Instance->SetScalarParameterValue(RoughnessParameter, Region == 3 ? .78f : .82f);
            }
        }
    }
}

void UPatrolAppearanceComponent::OpenPicker()
{
    APlayerController* PC = LocalController(this);
    ULocalPlayer* Player = PC ? PC->GetLocalPlayer() : nullptr;
    UGameViewportClient* Viewport = Player ? Player->ViewportClient : nullptr;
    if (!Viewport || Picker.IsValid()) return;
    Picker = SNew(SUniformPicker)
        .Appearance(this)
        .OnClose(FSimpleDelegate::CreateUObject(this, &UPatrolAppearanceComponent::ClosePicker))
        .OnReset(FSimpleDelegate::CreateUObject(this, &UPatrolAppearanceComponent::ResetAppearance));
    Viewport->AddViewportWidgetForPlayer(Player, Picker.ToSharedRef(), 40);
    PC->bShowMouseCursor = true;
    FInputModeUIOnly Mode;
    Mode.SetWidgetToFocus(Picker);
    Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
    PC->SetInputMode(Mode);
}

void UPatrolAppearanceComponent::ClosePicker()
{
    if (!Picker.IsValid()) return;
    APlayerController* PC = LocalController(this);
    ULocalPlayer* Player = PC ? PC->GetLocalPlayer() : nullptr;
    if (Player && Player->ViewportClient)
    {
        Player->ViewportClient->RemoveViewportWidgetForPlayer(Player, Picker.ToSharedRef());
        PC->bShowMouseCursor = false;
        PC->SetInputMode(FInputModeGameOnly());
    }
    Picker.Reset();
}

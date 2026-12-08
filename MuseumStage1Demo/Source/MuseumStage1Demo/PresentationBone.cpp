#include "PresentationBone.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/SOverlay.h"
#include "Widgets/Text/STextBlock.h"

#define LOCTEXT_NAMESPACE "PresentationBone"

APresentationBone::APresentationBone()
{
    PrimaryActorTick.bCanEverTick = true;
    Bone = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SmallBone"));
    SetRootComponent(Bone);
    Bone->SetCollisionEnabled(ECollisionEnabled::NoCollision);
}

void APresentationBone::BeginPlay()
{
    Super::BeginPlay();
    // This presentation-only objective is intentionally outside phase-one multiplayer.
    if (GetNetMode() != NM_Standalone) { SetActorTickEnabled(false); SetActorHiddenInGame(true); return; }
    if (UGameViewportClient* Viewport = GetGameInstance()->GetGameViewportClient())
    {
        SAssignNew(ObjectiveOverlay, SOverlay)
        .Visibility(EVisibility::HitTestInvisible)
        + SOverlay::Slot()
        .HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(FMargin(26, 22))
        [
            SNew(SBorder)
            .BorderImage(FCoreStyle::Get().GetBrush("WhiteBrush"))
            .BorderBackgroundColor(FLinearColor(.019f, .027f, .032f, .88f))
            .Padding(FMargin(14, 8))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(STextBlock)
                    .Text_UObject(this, &APresentationBone::ObjectiveText)
                    .Font(FCoreStyle::GetDefaultFontStyle("Bold", 15))
                    .ColorAndOpacity(FLinearColor(.98f, .87f, .64f))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 2, 0, 0)
                [
                    SNew(STextBlock)
                    .Text_UObject(this, &APresentationBone::InteractionText)
                    .Font(FCoreStyle::GetDefaultFontStyle("Regular", 12))
                ]
            ]
        ];
        Viewport->AddViewportWidgetContent(ObjectiveOverlay.ToSharedRef(), 2);
    }
}

void APresentationBone::EndPlay(EEndPlayReason::Type Reason)
{
    if (const UGameInstance* Instance = GetGameInstance())
    {
        if (UGameViewportClient* Viewport = Instance->GetGameViewportClient(); Viewport && ObjectiveOverlay.IsValid())
        {
            Viewport->RemoveViewportWidgetContent(ObjectiveOverlay.ToSharedRef());
        }
    }
    ObjectiveOverlay.Reset();
    Super::EndPlay(Reason);
}

void APresentationBone::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    APlayerController* Player = GetWorld()->GetFirstPlayerController();
    if (!Player || !Player->GetPawn() || State == EPresentationBoneState::Returned) return;

    const FVector Item = State == EPresentationBoneState::Hidden ? GetActorLocation() : ReturnPosition;
    FVector Eye;
    FRotator View;
    Player->GetPlayerViewPoint(Eye, View);
    const FVector Target = Item + FVector(0, 0, 4);
    const FVector Direction = Target - Eye;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(PresentationBone), false, Player->GetPawn());
    Query.AddIgnoredActor(this);
    bCanInteract = Direction.SizeSquared() <= FMath::Square(235.f) &&
        FVector::DotProduct(Direction.GetSafeNormal(), View.Vector()) >= .90f &&
        !GetWorld()->LineTraceTestByChannel(Eye, Target, ECC_Visibility, Query);

    if (!bCanInteract || !Player->WasInputKeyJustPressed(EKeys::E)) return;
    bCanInteract = false;
    if (State == EPresentationBoneState::Hidden)
    {
        State = EPresentationBoneState::Carried;
        Bone->SetVisibility(false);
        return;
    }
    State = EPresentationBoneState::Returned;
    SetActorLocation(ReturnPosition);
    Bone->SetVisibility(true);
}

FText APresentationBone::ObjectiveText() const
{
    switch (State)
    {
    case EPresentationBoneState::Carried: return LOCTEXT("Return", "작은 뼈를 티라노 전시대에 돌려놓기");
    case EPresentationBoneState::Returned: return LOCTEXT("Complete", "전시 복구 완료");
    default: return LOCTEXT("Find", "티라노의 작은 뼈 찾기");
    }
}

FText APresentationBone::InteractionText() const
{
    if (State == EPresentationBoneState::Returned) return LOCTEXT("Returned", "작은 뼈를 제자리에 되돌렸다.");
    if (bCanInteract)
    {
        return State == EPresentationBoneState::Hidden ? LOCTEXT("Pick", "E  작은 뼈 줍기") : LOCTEXT("Place", "E  뼈 거치대에 놓기");
    }
    return State == EPresentationBoneState::Hidden ? LOCTEXT("Hint", "사바나 전시실의 표본 정리 상자를 확인한다.") :
        LOCTEXT("ReturnHint", "중앙 화석 홀의 받침대 앞쪽을 살핀다.");
}

#undef LOCTEXT_NAMESPACE

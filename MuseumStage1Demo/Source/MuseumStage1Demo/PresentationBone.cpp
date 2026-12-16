#include "PresentationBone.h"

#include "TyrannoPursuer.h"
#include "PatrolEquipmentComponent.h"
#include "PatrolAppearanceComponent.h"
#include "Brushes/SlateRoundedBoxBrush.h"
#include "Camera/PlayerCameraManager.h"
#include "Kismet/GameplayStatics.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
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
    Tyranno = Cast<ATyrannoPursuer>(UGameplayStatics::GetActorOfClass(this, ATyrannoPursuer::StaticClass()));
    if (Tyranno.IsValid()) AddTickPrerequisiteActor(Tyranno.Get());
    if (UGameViewportClient* Viewport = GetGameInstance()->GetGameViewportClient())
    {
        static const FSlateRoundedBoxBrush TaskPanel(
            FLinearColor::FromSRGBColor(FColor(13, 34, 35, 230)), 9.f,
            FLinearColor::FromSRGBColor(FColor(136, 168, 148, 195)), 1.5f);
        SAssignNew(ObjectiveOverlay, SOverlay)
        .Visibility(EVisibility::HitTestInvisible)
        + SOverlay::Slot()
        .HAlign(HAlign_Left).VAlign(VAlign_Top).Padding(FMargin(32, 30))
        [
            SNew(SBorder)
            .BorderImage(&TaskPanel)
            .Padding(FMargin(18, 12))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [
                    SNew(STextBlock)
                    .Text_UObject(this, &APresentationBone::ObjectiveText)
                    .Font(FCoreStyle::GetDefaultFontStyle("Bold", 20))
                    .ColorAndOpacity(FLinearColor(.98f, .87f, .64f))
                ]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 5, 0, 0)
                [
                    SNew(STextBlock)
                    .Text_UObject(this, &APresentationBone::InteractionText)
                    .Font(FCoreStyle::GetDefaultFontStyle("Regular", 16))
                ]
            ]
        ];
        Viewport->AddViewportWidgetContent(ObjectiveOverlay.ToSharedRef(), 2);
    }
}

void APresentationBone::EndPlay(EEndPlayReason::Type Reason)
{
    if (State == EPresentationBoneState::Restoring && GetWorld()->GetFirstPlayerController())
        GetWorld()->GetFirstPlayerController()->SetIgnoreMoveInput(false);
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

bool APresentationBone::DropBone(APlayerController* Player)
{
    const ACharacter* Character = Player->GetCharacter();
    if (!Character || !Character->GetCharacterMovement()->IsMovingOnGround()) return false;
    const FVector Feet = Character->GetCharacterMovement()->GetActorFeetLocation();
    const FVector Ahead = FRotator(0, Player->GetControlRotation().Yaw, 0).Vector();
    FCollisionQueryParams Query(SCENE_QUERY_STAT(DropBone), false, Character);
    Query.AddIgnoredActor(this);
    // Require a clear path and support under both ends of the 40 cm specimen.
    const FVector Lift(0,0,12);
    for (float Distance : {95.f, 60.f})
    {
        const FVector Spot = Feet + Ahead * Distance;
        if (GetWorld()->SweepTestByChannel(Feet + Lift, Spot + Lift, FQuat::Identity, ECC_Visibility,
            FCollisionShape::MakeBox(FVector(22,9,8)), Query)) continue;
        FHitResult Floor;
        bool bSupported = true;
        for (float X : {-20.f, 20.f, 0.f})
        {
            const FVector Point = Spot + FVector(X,0,0);
            if (!GetWorld()->LineTraceSingleByChannel(Floor, Point + Lift, Point - Lift, ECC_Visibility, Query)
                || Floor.ImpactNormal.Z < .98f || FMath::Abs(Floor.ImpactPoint.Z - Feet.Z) > 3.f)
            {
                bSupported = false;
                break;
            }
        }
        // A low shelf can leave room for the mesh but hide the pickup point.
        if (!bSupported || GetWorld()->LineTraceTestByChannel(Character->GetPawnViewLocation(),
            Floor.ImpactPoint + FVector(0,0,4), ECC_Visibility, Query)) continue;
        SetActorLocation(Floor.ImpactPoint + FVector(0,0,.3));
        Bone->SetVisibility(true);
        State = EPresentationBoneState::Dropped;
        return true;
    }
    return false;
}

void APresentationBone::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    APlayerController* Player = GetWorld()->GetFirstPlayerController();
    if (!Player || !Player->GetPawn()) return;
    auto* Gear = Player->GetPawn()->FindComponentByClass<UPatrolEquipmentComponent>();
    const auto* Appearance = Player->GetPawn()->FindComponentByClass<UPatrolAppearanceComponent>();
    const bool bMenuOpen = (Gear && Gear->IsManualInUse()) || (Appearance && Appearance->IsPickerOpen());
    if (ObjectiveOverlay.IsValid())
        ObjectiveOverlay->SetVisibility(bMenuOpen ? EVisibility::Collapsed : EVisibility::HitTestInvisible);
    if (State == EPresentationBoneState::Returned) return;

    if (State == EPresentationBoneState::Restoring)
    {
        RestoreDelay -= DeltaSeconds;
        if (RestoreDelay > 0.f) return;
        if (Tyranno.IsValid()) Tyranno->RestoreExhibit();
        SetActorLocation(ReturnPosition);
        Bone->SetVisibility(true);
        State = EPresentationBoneState::Returned;
        Player->SetIgnoreMoveInput(false);
        if (Player->PlayerCameraManager)
            Player->PlayerCameraManager->StartCameraFade(1.f, 0.f, .45f, FLinearColor::Black, false, false);
        return;
    }

    bCanInteract = false;
    bClearCradle = true;
    DropNoticeTime = FMath::Max(0.f, DropNoticeTime - DeltaSeconds);
    if (bMenuOpen || (Tyranno.IsValid() && Tyranno->bPlayerStunned)) return;
    if (Player->WasInputKeyJustPressed(EKeys::C) ||
        (Gear && Gear->GetHandSlot() == 2 && Player->WasInputKeyJustPressed(EKeys::LeftMouseButton))) return;
    if (State == EPresentationBoneState::Carried && Player->WasInputKeyJustPressed(EKeys::Q))
    {
        if (DropBone(Player))
        {
            DropNoticeTime = 0.f;
            if (Gear) Gear->SetCarryingBone(false);
        }
        else DropNoticeTime = 1.8f;
        return;
    }
    const FVector Item = State == EPresentationBoneState::Carried ? ReturnPosition : GetActorLocation();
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

    if (bCanInteract && State == EPresentationBoneState::Carried && Tyranno.IsValid())
    {
        bClearCradle = Tyranno->CanRestoreNear(Player->GetPawn());
        bCanInteract = bClearCradle;
    }
    if (!bCanInteract || !Player->WasInputKeyJustPressed(EKeys::E)) return;
    bCanInteract = false;
    if (State == EPresentationBoneState::Hidden || State == EPresentationBoneState::Dropped)
    {
        State = EPresentationBoneState::Carried;
        Bone->SetVisibility(false);
        if (Gear) Gear->SetCarryingBone(true);
        return;
    }
    State = EPresentationBoneState::Restoring;
    if (Gear) Gear->SetCarryingBone(false);
    RestoreDelay = .32f;
    Player->SetIgnoreMoveInput(true);
    Player->GetPawn()->ConsumeMovementInputVector();
    if (ACharacter* Character = Player->GetCharacter())
        Character->GetCharacterMovement()->StopMovementImmediately();
    if (Tyranno.IsValid()) Tyranno->SetActorTickEnabled(false);
    if (Player->PlayerCameraManager)
        Player->PlayerCameraManager->StartCameraFade(0.f, 1.f, .26f, FLinearColor::Black, false, true);
}

FText APresentationBone::ObjectiveText() const
{
    if (Tyranno.IsValid() && Tyranno->bPlayerStunned)
        return LOCTEXT("Stunned", "기절 상태");
    switch (State)
    {
    case EPresentationBoneState::Dropped: return LOCTEXT("Dropped", "내려놓은 작은 뼈 다시 줍기");
    case EPresentationBoneState::Carried: return LOCTEXT("Return", "작은 뼈를 티라노 전시대에 돌려놓기");
    case EPresentationBoneState::Restoring: return LOCTEXT("Restoring", "티라노 전시 복구 중");
    case EPresentationBoneState::Returned: return LOCTEXT("Complete", "전시 복구 완료");
    default: return LOCTEXT("Find", "티라노의 작은 뼈 찾기");
    }
}

FText APresentationBone::InteractionText() const
{
    if (Tyranno.IsValid() && Tyranno->bPlayerStunned)
        return LOCTEXT("StunHint", "티라노가 추격을 멈췄습니다. 잠시 후 일어납니다.");
    if (!bClearCradle) return LOCTEXT("StepBack", "전시대 가장자리로 한 걸음 물러나세요.");
    if (State == EPresentationBoneState::Restoring) return FText::GetEmpty();
    if (State == EPresentationBoneState::Returned) return LOCTEXT("Returned", "작은 뼈를 제자리에 되돌렸다.");
    if (bCanInteract)
    {
        return State == EPresentationBoneState::Carried ? LOCTEXT("Place", "E  뼈 거치대에 놓기") : LOCTEXT("Pick", "E  작은 뼈 줍기");
    }
    if (State == EPresentationBoneState::Hidden)
        return LOCTEXT("Hint", "2층 북서쪽 회랑의 열린 나무 상자를 확인한다.");
    if (State == EPresentationBoneState::Dropped)
    {
        const APlayerController* PC = GetWorld()->GetFirstPlayerController();
        if (!PC || !PC->GetPawn()) return FText::GetEmpty();
        const FVector Offset = GetActorLocation() - PC->GetPawn()->GetActorLocation();
        if (Offset.Size() < 185.f)
            return LOCTEXT("AtFeet", "발밑의 뼈를 바라보고 E로 줍기");
        const FVector Local = FRotator(0, PC->GetControlRotation().Yaw, 0).UnrotateVector(Offset);
        const FText Direction = FMath::Abs(Local.X) >= FMath::Abs(Local.Y)
            ? (Local.X > 0 ? LOCTEXT("Ahead", "앞쪽") : LOCTEXT("Behind", "뒤쪽"))
            : (Local.Y > 0 ? LOCTEXT("Right", "오른쪽") : LOCTEXT("Left", "왼쪽"));
        return FText::Format(LOCTEXT("DropHint", "{0}  ·  {1}  ·  약 {2} m"),
            GetActorLocation().Z >= 490 ? LOCTEXT("Upper", "2층") : LOCTEXT("Ground", "1층"),
            Direction, FText::AsNumber(FMath::RoundToInt(Offset.Size() / 100.)));
    }
    if (DropNoticeTime > 0.f) return LOCTEXT("Blocked", "여기에는 놓을 수 없습니다. 평지에서 다시 시도하세요.");
    return LOCTEXT("ReturnHint", "1층 중앙 전시대 앞쪽  ·  E  반납   Q  내려놓기");
}

#undef LOCTEXT_NAMESPACE

#include "PatrolEquipmentComponent.h"
#include "PatrolPlayerInput.h"
#include "PatrolSessionSubsystem.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "InputCoreTypes.h"

namespace
{
constexpr float UnequipDuration = .15f;
constexpr float EquipDuration = .20f;
const FVector LoweredViewOffset(-16.f, 0.f, -35.f);
constexpr float LoweredPitch = -15.f;
constexpr double MaxWallRetraction = 36.0;
constexpr double MinHeldItemDepth = 14.0;
constexpr double WallInterpSpeed = 18.0;
constexpr double BookChestClearance = 35.0;
const FVector BookCenter(46.2, 0.0, -13.0);
const FVector BookExtent(1.8, 11.4, 12.0);
constexpr float ManualReadEnterDuration = .25f;
constexpr float ManualReadExitDuration = .22f;
const FVector ManualReadLocationOffset(-6.0, 0.0, 10.0);
const FRotator ManualReadRotationOffset(6.0, 0.0, 0.0);
constexpr double ManualReadSwayScale = .20;
constexpr float FlashlightCandela = 2850.f;
constexpr float TeammateLux = 3.f;

struct FEquipmentClearance
{
    FVector TowardCamera = FVector::ZeroVector;
    double Budget = 0.0;
    double Required = 0.0;
    bool bHasRoom = false;
};
}

UPatrolEquipmentComponent::UPatrolEquipmentComponent()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UPatrolEquipmentComponent::BeginPlay()
{
    Super::BeginPlay();
    Character = Cast<ACharacter>(GetOwner());
    if (!Character) return;
    Camera = Character->FindComponentByClass<UCameraComponent>();
    TArray<USkeletalMeshComponent*> Meshes;
    Character->GetComponents(Meshes);
    for (USkeletalMeshComponent* Mesh : Meshes)
    {
        if (Mesh->GetName().StartsWith(TEXT("FirstPersonBody"))) Body = Mesh;
    }
    if (!Camera) return;
    ViewRoot = NewObject<USceneComponent>(Character, TEXT("PatrolViewRoot"));
    ViewRoot->SetupAttachment(Camera);
    ViewRoot->RegisterComponent();
    auto MakeView = [this](const FName Name, UStaticMesh* Mesh)
    {
        UStaticMeshComponent* View = NewObject<UStaticMeshComponent>(Character, Name);
        View->SetupAttachment(ViewRoot);
        View->SetStaticMesh(Mesh);
        View->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        View->SetOnlyOwnerSee(true);
        View->SetCastShadow(false);
        View->SetLightingChannels(true, true, false);
        View->SetVisibility(false);
        View->RegisterComponent();
        for (int32 Index = 0; Index < View->GetNumMaterials(); ++Index) View->CreateDynamicMaterialInstance(Index);
        return View;
    };
    FlashlightView = MakeView(TEXT("HeldFlashlight"), FlashlightViewMesh);
    NotebookView = MakeView(TEXT("HeldNotebook"), NotebookViewMesh);
    BoneView = MakeView(TEXT("HeldBone"), LoadObject<UStaticMesh>(nullptr,
        TEXT("/Game/Stage1/Equipment/SM_PatrolBoneView.SM_PatrolBoneView")));
    HandFill = NewObject<UPointLightComponent>(Character, TEXT("PatrolHandFill"));
    HandFill->SetupAttachment(Camera);
    HandFill->SetIntensityUnits(ELightUnits::Candelas);
    // The test level has no night museum exposure volume (-3.78 EV).
    HandFill->SetIntensity(1.4f);
    HandFill->SetAttenuationRadius(100.f);
    HandFill->SetLightingChannels(false, true, false);
    HandFill->SetCastShadows(false);
    HandFill->RegisterComponent();
    FlashlightBeam = NewObject<USpotLightComponent>(Character, TEXT("PatrolFlashlightBeam"));
    FlashlightBeam->SetupAttachment(Camera);
    FlashlightBeam->SetIntensityUnits(ELightUnits::Candelas);
    FlashlightBeam->SetIntensity(FlashlightCandela);
    FlashlightBeam->SetSpecularScale(.40f);
    FlashlightBeam->SetSoftSourceRadius(12.f);
    FlashlightBeam->SetAttenuationRadius(2200.f);
    FlashlightBeam->SetInnerConeAngle(13.f);
    FlashlightBeam->SetOuterConeAngle(28.f);
    FlashlightBeam->SetLightColor(FLinearColor(1.f, .94f, .80f));
    FlashlightBeam->SetCastShadows(true);
    FlashlightBeam->SetRelativeLocation(FVector(55.14f, 14.f, -12.48f));
    FlashlightBeam->SetRelativeRotation(FRotator(10.f, 0.f, 0.f));
    FlashlightBeam->SetVisibility(false);
    FlashlightBeam->RegisterComponent();
    DisplayedHandSlot = HandSlot;
    RefreshEquipment();
}

void UPatrolEquipmentComponent::SetCarryingBone(bool bCarrying)
{
    bCarryingBone = bCarrying;
    if (DisplayedHandSlot == 3) SwitchDisplayedEquipment();
}

UPatrolSessionSubsystem* UPatrolEquipmentComponent::GetSession() const
{
    const auto* PC = Character ? Cast<APlayerController>(Character->GetController()) : nullptr;
    const auto* Input = PC ? Cast<UPatrolPlayerInput>(PC->PlayerInput) : nullptr;
    return Input ? Input->GetPatrolSession() : nullptr;
}

int32 UPatrolEquipmentComponent::GetInteractionPlayerId() const
{
    const auto* Session = GetSession();
    if (Session && Session->State != EPatrolSessionState::Standalone) return Session->PlayerId;
    const APlayerState* Player = Character->GetPlayerState();
    return Player ? Player->GetPlayerId() : INDEX_NONE;
}

void UPatrolEquipmentComponent::CancelPendingInput(bool bClearHeldItem)
{
    bSprinting = false;
    bManualReading = false;
    PendingRequests.Reset();
    // A leave request can be rejected. Keep in-flight ownership changes until
    // the server resolves them or the connection actually closes.
    if (bClearHeldItem || bIncapacitated || PendingInteraction.Action == EPatrolInteractionAction::Use)
        PendingTarget.Reset();
    PendingSelectionId = 0;
    if (bClearHeldItem)
    {
        if (IsValid(HeldItem)) SetItemHeld(*HeldItem, false);
        HeldItem = nullptr;
    }
}

void UPatrolEquipmentComponent::SelectHandSlot(int32 Slot)
{
    if (bIncapacitated || Slot < 1 || Slot > 3) return;
    // A newer selection supersedes the old one, even when returning to the current slot.
    if (PendingSelectionId)
    {
        PendingRequests.Remove(PendingSelectionId);
        PendingSelectionId = 0;
    }
    if (Slot != HandSlot) RequestEquipment(Slot, EPatrolEquipmentAction::SelectSlot);
}

void UPatrolEquipmentComponent::ToggleFlashlight()
{
    if (HandSlot == 1) RequestEquipment(1, EPatrolEquipmentAction::ToggleFlashlight);
}

bool UPatrolEquipmentComponent::IsEquipmentReady() const
{
    return HandSlot == DisplayedHandSlot && TransitionState == EEquipmentTransition::Idle;
}

void UPatrolEquipmentComponent::RequestEquipment(int32 TargetId, EPatrolEquipmentAction Action)
{
    const auto* Session = GetSession();
    if (bIncapacitated || (Session && !Session->AllowsGameplay())) return;
    const bool bSelecting = Action == EPatrolEquipmentAction::SelectSlot;
    if (!bSelecting && (PendingSelectionId || !IsEquipmentReady())) return;

    const FPatrolEquipmentRequest Request{NextRequestId++, TargetId, Action, Session ? Session->ConnectionId : 0};
    PendingRequests.Add(Request.RequestId, Request);
    if (bSelecting) PendingSelectionId = Request.RequestId;
    if (OnEquipmentRequest.IsBound()) OnEquipmentRequest.Broadcast(Request);
    else ResolveEquipmentRequest(Request, true);
}

bool UPatrolEquipmentComponent::ResolveEquipmentRequest(FPatrolEquipmentRequest Request, bool bApproved)
{
    const FPatrolEquipmentRequest* Pending = PendingRequests.Find(Request.RequestId);
    if (!Pending || Pending->ConnectionId != Request.ConnectionId ||
        Pending->TargetId != Request.TargetId || Pending->Action != Request.Action) return false;
    PendingRequests.Remove(Request.RequestId);
    if (PendingSelectionId == Request.RequestId) PendingSelectionId = 0;
    if (!bApproved) return true;

    switch (Request.Action)
    {
    case EPatrolEquipmentAction::SelectSlot:
        // Outstanding clicks belong to the previous item, even if it is re-equipped later.
        PendingRequests.Reset();
        if (PendingInteraction.Action == EPatrolInteractionAction::Use) PendingTarget.Reset();
        HandSlot = Request.TargetId;
        if (HandSlot != 2) bManualReading = false;
        RefreshFlashlight();
        break;
    case EPatrolEquipmentAction::ToggleFlashlight:
        bFlashlightOn = !bFlashlightOn;
        RefreshFlashlight();
        break;
    case EPatrolEquipmentAction::ToggleManualReading:
        bManualReading = !bManualReading;
        break;
    }
    return true;
}

void UPatrolEquipmentComponent::RequestInteraction(EPatrolInteractionAction Action)
{
    if (PendingTarget.IsValid() || IsManualInUse()) return;
    const int32 PlayerId = GetInteractionPlayerId();
    if (PlayerId == INDEX_NONE) return;

    AActor* Target = HeldItem;
    if (Action == EPatrolInteractionAction::Grab)
    {
        if (IsValid(Target)) return;
        const auto* PC = Cast<APlayerController>(Character->GetController());
        const auto* Input = PC ? Cast<UPatrolPlayerInput>(PC->PlayerInput) : nullptr;
        Target = Input ? Input->FindGrabTarget() : nullptr;
    }
    if (!IsValid(Target)) return;
    if (Action == EPatrolInteractionAction::Use && (PendingSelectionId || !IsEquipmentReady())) return;

    // The temporary map assigns each item a stable tag instead of a PIE-generated name.
    const FName* Id = Target->Tags.FindByPredicate([](FName Tag)
    {
        return Tag.ToString().StartsWith(TEXT("Patrol.Id."));
    });
    if (!Id) return;

    PendingTarget = Target;
    auto* Session = GetSession();
    PendingInteraction = {0, PlayerId, *Id, Action, Session ? Session->ConnectionId : 0};
    // Explicit item responders own the request. Otherwise use the room connection.
    if (OnInteractionRequest.IsBound())
    {
        PendingInteraction.RequestId = NextRequestId++;
        OnInteractionRequest.Broadcast(PendingInteraction);
    }
    else if (!Session || !Session->SendInteractionRequest(PendingInteraction))
        PendingTarget.Reset();
}

bool UPatrolEquipmentComponent::MatchesPendingInteraction(const FPatrolInteractionRequest& Request) const
{
    return PendingTarget.IsValid() && Request.ConnectionId == PendingInteraction.ConnectionId &&
        Request.RequestId == PendingInteraction.RequestId && Request.PlayerId == PendingInteraction.PlayerId &&
        Request.TargetId == PendingInteraction.TargetId && Request.Action == PendingInteraction.Action;
}

void UPatrolEquipmentComponent::SetItemHeld(AActor& Item, bool bHeld)
{
    Item.SetActorEnableCollision(!bHeld);
    Item.SetActorHiddenInGame(bHeld);
}

bool UPatrolEquipmentComponent::ResolveInteractionRequest(FPatrolInteractionRequest Request, bool bApproved,
    FVector DropLocation)
{
    if (!MatchesPendingInteraction(Request)) return false;
    AActor* Target = PendingTarget.Get();
    PendingTarget.Reset();
    if (GetInteractionPlayerId() != Request.PlayerId) return false;
    if (!bApproved) return true;

    switch (Request.Action)
    {
    case EPatrolInteractionAction::Grab:
        if (Target->IsHidden()) return false;
        HeldItem = Target;
        SetItemHeld(*Target, true);
        break;
    case EPatrolInteractionAction::Use:
        OnItemUsed.Broadcast(Target);
        break;
    case EPatrolInteractionAction::Drop:
        if (DropLocation.ContainsNaN() || !Target->SetActorLocation(DropLocation)) return false;
        SetItemHeld(*Target, false);
        HeldItem = nullptr;
        break;
    }
    return true;
}

void UPatrolEquipmentComponent::SetIncapacitated(bool bValue)
{
    bIncapacitated = bValue;
    if (bValue) CancelPendingInput(false);
}

bool UPatrolEquipmentComponent::IsManualReadingReady() const
{
    // Wall clearance can hide the physical prop without closing the reading panel.
    return HandSlot == 2 && IsEquipmentReady() && bManualReading && ManualReadProgress >= 1.f;
}

float UPatrolEquipmentComponent::UpdateManualReading(float DeltaTime)
{
    if (bManualReading)
    {
        ManualReadProgress = FMath::Min(1.f, ManualReadProgress + DeltaTime / ManualReadEnterDuration);
        return 0.f;
    }

    const float TimeToClose = ManualReadProgress * ManualReadExitDuration;
    if (DeltaTime < TimeToClose)
    {
        ManualReadProgress -= DeltaTime / ManualReadExitDuration;
        return 0.f;
    }

    ManualReadProgress = 0.f;
    // The normal unequip starts once the book has returned to its carry pose.
    return DeltaTime - TimeToClose;
}

void UPatrolEquipmentComponent::UpdateEquipmentTransition(float DeltaTime)
{
    if (DisplayedHandSlot != HandSlot)
    {
        if (DisplayedHandSlot == 3 && !bCarryingBone) SwitchDisplayedEquipment();
        else TransitionState = EEquipmentTransition::Unequipping;
    }
    else if (TransitionState == EEquipmentTransition::Unequipping)
    {
        // Reselecting the outgoing item reverses from its current pose.
        TransitionState = EEquipmentTransition::Equipping;
    }

    if (TransitionState == EEquipmentTransition::Unequipping)
    {
        const float TimeToLower = (1.f - LowerProgress) * UnequipDuration;
        if (DeltaTime < TimeToLower)
        {
            LowerProgress += DeltaTime / UnequipDuration;
            return;
        }

        DeltaTime -= TimeToLower;
        SwitchDisplayedEquipment();
    }

    if (TransitionState == EEquipmentTransition::Equipping)
    {
        LowerProgress = FMath::Max(0.f, LowerProgress - DeltaTime / EquipDuration);
        if (LowerProgress == 0.f)
        {
            TransitionState = EEquipmentTransition::Idle;
            if (HandSlot == 1) RefreshFlashlight();
        }
    }
}

void UPatrolEquipmentComponent::SwitchDisplayedEquipment()
{
    DisplayedHandSlot = HandSlot;
    const bool bHasHeldItem = DisplayedHandSlot != 3 || bCarryingBone;
    LowerProgress = bHasHeldItem ? 1.f : 0.f;
    TransitionState = bHasHeldItem ? EEquipmentTransition::Equipping : EEquipmentTransition::Idle;
    RefreshEquipment();
}

void UPatrolEquipmentComponent::RefreshEquipment()
{
    if (!FlashlightView || !NotebookView) return;
    // The active mesh is shown after its new pose has passed clearance.
    FlashlightView->SetVisibility(false);
    NotebookView->SetVisibility(false);
    BoneView->SetVisibility(false);
    RefreshFlashlight();
    if (Body)
    {
        if (DisplayedHandSlot != 3 || bCarryingBone) Body->HideBoneByName(TEXT("upperarm_r"), EPhysBodyOp::PBO_None);
        else Body->UnHideBoneByName(TEXT("upperarm_r"));
        if (DisplayedHandSlot == 2) Body->HideBoneByName(TEXT("upperarm_l"), EPhysBodyOp::PBO_None);
        else Body->UnHideBoneByName(TEXT("upperarm_l"));
    }
}

void UPatrolEquipmentComponent::RefreshFlashlight()
{
    if (!FlashlightView || !FlashlightBeam) return;
    const bool bWantsLight = WantsFlashlightBeam();
    // Only the view update enables the beam, after setting its swept origin.
    if (!bWantsLight) FlashlightBeam->SetVisibility(false);
    FlashlightView->SetScalarParameterValueOnMaterials(TEXT("LampGlow"), bWantsLight ? 1.f : 0.f);
}

bool UPatrolEquipmentComponent::WantsFlashlightBeam() const
{
    return HandSlot == 1 && IsEquipmentReady() && bFlashlightOn;
}

void UPatrolEquipmentComponent::UpdateFlashlightIntensity(float DeltaTime)
{
    const auto* Session = GetSession();
    if (!Session) return;
    float Target = FlashlightCandela;
    const FVector Origin = FlashlightBeam->GetComponentLocation();
    const FVector Forward = FlashlightBeam->GetForwardVector();
    const double Range = FlashlightBeam->AttenuationRadius;
    static const FName Samples[] = {TEXT("head"), TEXT("spine_03"), TEXT("pelvis")};
    for (const auto& Entry : Session->GetRemoteCharacters())
    {
        const ACharacter* Peer = Entry.Value.Get();
        if (!Peer || Peer->GetWorld() != GetWorld() || Peer->IsHidden()) continue;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(PatrolTeammateLight), false, Character);
        Query.AddIgnoredActor(Peer);
        for (const FName Bone : Samples)
        {
            const FVector Point = Peer->GetMesh()->GetSocketLocation(Bone);
            const FVector Offset = Point - Origin;
            const double Depth = FVector::DotProduct(Offset, Forward);
            if (Depth <= 0. || Offset.SizeSquared() >= Range * Range) continue;

            // Estimate the illuminated edge of the face or jacket, not just its centre.
            const double Radius = 18.;
            const double Side = FMath::Max(0., (Offset - Forward * Depth).Size() - Radius);
            const double Angle = FMath::RadiansToDegrees(FMath::Atan2(Side, Depth));
            if (Angle >= FlashlightBeam->OuterConeAngle) continue;
            const double Cone = 1. - FMath::SmoothStep(double(FlashlightBeam->InnerConeAngle),
                double(FlashlightBeam->OuterConeAngle), Angle);
            const double Distance = FMath::Max(10., Offset.Size() - Radius);
            const double Falloff = Cone * (1. - FMath::Pow(Distance / Range, 4.));
            const float Limit = TeammateLux * FMath::Square(Distance * .01 / FMath::Max(.001, Falloff));
            if (Limit < Target && !GetWorld()->LineTraceTestByChannel(Origin, Point, ECC_Visibility, Query))
                Target = Limit;
        }
    }
    // Clamp on entry to avoid a white frame. Recover in exposure stops as the beam moves away.
    const float Recovered = FlashlightBeam->Intensity * FMath::Exp2(DeltaTime * 18.f);
    FlashlightBeam->SetIntensity(FMath::Min(Target, Recovered));
}

void UPatrolEquipmentComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (!Character || !Character->IsLocallyControlled() || !Camera || !ViewRoot) return;
    APlayerController* PC = Cast<APlayerController>(Character->GetController());
    if (!PC) return;
    const auto* Session = GetSession();
    if (bIncapacitated || (Session && !Session->AllowsGameplay()))
    {
        UpdateManualReading(DeltaTime);
        UpdateEquipmentView(DeltaTime);
        return;
    }
    if (PC->WasInputKeyJustPressed(EKeys::One)) SelectHandSlot(1);
    if (PC->WasInputKeyJustPressed(EKeys::Two)) SelectHandSlot(2);
    if (PC->WasInputKeyJustPressed(EKeys::Three)) SelectHandSlot(3);
    if (PC->WasInputKeyJustPressed(EKeys::E)) RequestInteraction(EPatrolInteractionAction::Grab);
    else if (PC->WasInputKeyJustPressed(EKeys::Q)) RequestInteraction(EPatrolInteractionAction::Drop);
    if (PC->WasInputKeyJustPressed(EKeys::LeftMouseButton))
    {
        if (HandSlot == 1) ToggleFlashlight();
        else if (HandSlot == 2 && NotebookView && NotebookView->GetStaticMesh())
            RequestEquipment(2, EPatrolEquipmentAction::ToggleManualReading);
        else if (HandSlot == 3) RequestInteraction(EPatrolInteractionAction::Use);
    }
    const float EquipmentDeltaTime = UpdateManualReading(DeltaTime);
    if (ManualReadProgress == 0.f) UpdateEquipmentTransition(EquipmentDeltaTime);
    UpdateEquipmentView(DeltaTime);
}

void UPatrolEquipmentComponent::UpdateEquipmentView(float DeltaTime)
{
    BobPhase += DeltaTime * (bSprinting ? 12.f : 8.f);
    if (DisplayedHandSlot == 3 && !bCarryingBone)
    {
        WallRetraction = 0.0;
        WallProximity = 0.0;
        return;
    }

    const bool bShowingNotebook = DisplayedHandSlot == 2;
    UStaticMeshComponent* HeldView = bShowingNotebook ? NotebookView.Get() :
        DisplayedHandSlot == 3 ? BoneView.Get() : FlashlightView.Get();
    UStaticMesh* HeldMesh = HeldView->GetStaticMesh();
    if (!HeldMesh)
    {
        HeldView->SetVisibility(false);
        FlashlightBeam->SetVisibility(false);
        return;
    }

    UWorld* World = GetWorld();
    const FTransform CameraTransform = Camera->GetComponentTransform();
    const FVector CameraLocation = CameraTransform.GetLocation();
    const FVector CameraForward = CameraTransform.GetUnitAxis(EAxis::X);
    const FRotator CameraRotation = CameraTransform.Rotator();
    FRotator HeldRotation = CameraRotation;
    // Keep the book in front of the chest while the camera can still look at the feet.
    if (bShowingNotebook) HeldRotation.Pitch = FMath::Max(FRotator::NormalizeAxis(HeldRotation.Pitch), -25.f);
    const double LookDown = bShowingNotebook ? FMath::Clamp((-FRotator::NormalizeAxis(CameraRotation.Pitch) - 25.0) / 60.0, 0.0, 1.0) : 0.0;
    const double NotebookBlend = FMath::SmoothStep(0.0, 1.0, LookDown);
    const double ReadAmount = bShowingNotebook ? FMath::SmoothStep(0.0, 1.0, static_cast<double>(ManualReadProgress)) : 0.0;
    const double Amount = FMath::Clamp(Character->GetVelocity().Size2D() / SprintSpeed, 0.0, 1.0)
        * FMath::Lerp(1.0, ManualReadSwayScale, ReadAmount);
    const FVector BobOffset(0.0, FMath::Sin(BobPhase) * .45 * Amount, FMath::Cos(BobPhase * 2.f) * .5 * Amount);
    const FVector HeldLocation = CameraTransform.TransformPosition(BobOffset)
        + HeldRotation.RotateVector(FVector(-14.0, 0.0, -20.0) * NotebookBlend);
    FTransform HeldPose(HeldRotation, HeldLocation);
    if (ReadAmount > 0.0)
    {
        // Preserve the carry pose's chest clearance at steep viewing angles.
        const double PoseWeight = ReadAmount * (1.0 - NotebookBlend)
            * (1.0 - FMath::SmoothStep(55.0, 75.0, CameraRotation.Pitch));
        const FVector ReadCenter = HeldPose.TransformPosition(BookCenter + ManualReadLocationOffset * PoseWeight);
        HeldPose.ConcatenateRotation((ManualReadRotationOffset * PoseWeight).Quaternion());
        HeldPose.SetLocation(ReadCenter - HeldPose.TransformVectorNoScale(BookCenter));
    }

    const FBoxSphereBounds Bounds = HeldMesh->GetBounds();
    const FCollisionShape Shape = FCollisionShape::MakeBox(Bounds.BoxExtent + FVector(.5));
    const FVector ItemAnchor = bShowingNotebook ? BookCenter : FVector(42.0, 14.0, -14.0);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(PatrolEquipmentClearance), false, Character);
    Query.bFindInitialOverlaps = true;

    auto SweepPose = [&](const FTransform& Pose)
    {
        FEquipmentClearance Clearance;
        const FVector Anchor = Pose.TransformPosition(ItemAnchor);
        const FVector EyeToItem = Anchor - CameraLocation;
        // Retract along the viewing ray to keep the item in roughly the same screen position.
        Clearance.TowardCamera = -EyeToItem.GetSafeNormal();
        const double Depth = FVector::DotProduct(EyeToItem, CameraForward);
        const double DepthPerCm = FVector::DotProduct(-Clearance.TowardCamera, CameraForward);
        if (DepthPerCm > UE_SMALL_NUMBER)
        {
            Clearance.Budget = FMath::Clamp((Depth - MinHeldItemDepth) / DepthPerCm, 0.0, MaxWallRetraction);
        }

        const FQuat Rotation = Pose.GetRotation();
        if (bShowingNotebook)
        {
            const FVector BodyForward = Character->GetActorForwardVector();
            const double BookDepth = FVector::DotProduct(Anchor - Character->GetActorLocation(), BodyForward)
                - FMath::Abs(FVector::DotProduct(Rotation.GetAxisX(), BodyForward)) * BookExtent.X
                - FMath::Abs(FVector::DotProduct(Rotation.GetAxisY(), BodyForward)) * BookExtent.Y
                - FMath::Abs(FVector::DotProduct(Rotation.GetAxisZ(), BodyForward)) * BookExtent.Z;
            // At steep camera pitch even the lowering motion can take the book through the chest.
            if (BookDepth < BookChestClearance) return FEquipmentClearance{};

            const double TowardChest = -FVector::DotProduct(Clearance.TowardCamera, BodyForward);
            if (TowardChest > UE_SMALL_NUMBER)
            {
                Clearance.Budget = FMath::Min(Clearance.Budget, (BookDepth - BookChestClearance) / TowardChest);
            }
        }

        const FVector DesiredCenter = Pose.TransformPosition(Bounds.Origin);
        if (Clearance.Budget <= UE_KINDA_SMALL_NUMBER)
        {
            Clearance.bHasRoom = !World->OverlapBlockingTestByChannel(DesiredCenter, Rotation, ECC_Camera, Shape, Query);
            return Clearance;
        }

        const FVector TuckedCenter = DesiredCenter + Clearance.TowardCamera * Clearance.Budget;
        FHitResult Hit;
        const bool bBlocked = World->SweepSingleByChannel(Hit, TuckedCenter, DesiredCenter, Rotation, ECC_Camera, Shape, Query);
        Clearance.bHasRoom = !bBlocked || !Hit.bStartPenetrating;
        Clearance.Required = bBlocked ? Clearance.Budget * (1.0 - Hit.Time) : 0.0;
        return Clearance;
    };

    FEquipmentClearance Clearance = SweepPose(HeldPose);
    const double ProximityTarget = !Clearance.bHasRoom ? 1.0
        : Clearance.Budget > UE_KINDA_SMALL_NUMBER ? Clearance.Required / Clearance.Budget : 0.0;
    WallProximity = FMath::FInterpTo(WallProximity, ProximityTarget, DeltaTime, WallInterpSpeed);

    const float LowerAmount = FMath::Square(LowerProgress);
    if (LowerAmount > 0.f)
    {
        FVector TransitionOffset = LoweredViewOffset * LowerAmount;
        TransitionOffset.X *= 1.0 - FMath::SmoothStep(0.0, 1.0, WallProximity);
        HeldPose.AddToTranslation(CameraTransform.TransformVectorNoScale(TransitionOffset));
        HeldPose.ConcatenateRotation(FRotator(LoweredPitch * LowerAmount, 0.f, 0.f).Quaternion());
        Clearance = SweepPose(HeldPose);
    }

    // Obstructions clamp immediately. Releasing the retraction can be smoothed inside the safe path.
    WallRetraction = FMath::Clamp(FMath::FInterpTo(WallRetraction, Clearance.Required, DeltaTime, WallInterpSpeed),
        Clearance.Required, Clearance.Budget);
    ViewRoot->SetWorldLocationAndRotation(HeldPose.GetLocation() + Clearance.TowardCamera * WallRetraction, HeldPose.GetRotation());
    HeldView->SetVisibility(Clearance.bHasRoom);

    if (!WantsFlashlightBeam())
    {
        FlashlightBeam->SetVisibility(false);
        return;
    }

    const FVector IntendedLight = ViewRoot->GetComponentTransform().TransformPosition(FVector(55.14f, 14.f, -12.48f));
    FHitResult BeamHit;
    const bool bBeamBlocked = World->SweepSingleByChannel(BeamHit, CameraLocation, IntendedLight, FQuat::Identity, ECC_Camera,
        FCollisionShape::MakeSphere(3.f), Query);
    if (bBeamBlocked && BeamHit.bStartPenetrating)
    {
        FlashlightBeam->SetWorldLocation(CameraLocation);
        FlashlightBeam->SetVisibility(false);
        return;
    }

    FlashlightBeam->SetWorldLocationAndRotation(bBeamBlocked ? FVector(BeamHit.Location) : IntendedLight,
        CameraTransform.GetRotation() * FRotator(10.f, 0.f, 0.f).Quaternion());
    if (HeldView->IsVisible()) UpdateFlashlightIntensity(DeltaTime);
    // Keep the origin on this side of the wall even when the hand has no room.
    FlashlightBeam->SetVisibility(HeldView->IsVisible());
}

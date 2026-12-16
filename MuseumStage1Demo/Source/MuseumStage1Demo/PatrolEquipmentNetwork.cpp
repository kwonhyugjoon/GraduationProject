#include "PatrolEquipmentComponent.h"
#include "PatrolEquipmentAnimInstance.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"

void UPatrolEquipmentComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(UPatrolEquipmentComponent, ReplicatedEquipment);
}

void UPatrolEquipmentComponent::RequestEquipment(int32 Slot, bool bLightOn, EPatrolItemAction Action)
{
    if (!Character || !IsValidSlot(Slot) || !IsValidAction(Slot, Action)) return;
    if (Action == EPatrolItemAction::Reading && !Character->GetCharacterMovement()->IsMovingOnGround()) return;
    if (Character->HasAuthority())
    {
        ReplicatedEquipment.Slot = Slot;
        ReplicatedEquipment.bLightOn = bLightOn;
        ReplicatedEquipment.Action = Action;
        ApplyEquipmentState(ReplicatedEquipment);
        Character->ForceNetUpdate();
        return;
    }
    if (!Character->IsLocallyControlled()) return;
    // Preserve immediate first-person transitions/UI; authoritative state includes an
    // acknowledgement so an older update cannot undo a newer local key press.
    ++LocalRequestId;
    bPendingEquipmentRequest = true;
    FPatrolEquipmentState Predicted;
    Predicted.Slot = Slot; Predicted.bLightOn = bLightOn; Predicted.Action = Action;
    ApplyEquipmentState(Predicted);
    ServerRequestEquipment(Slot, bLightOn, LocalRequestId, Action);
}

void UPatrolEquipmentComponent::ServerRequestEquipment_Implementation(int32 Slot, bool bLightOn, uint32 RequestId, EPatrolItemAction Action)
{
    Character = Cast<ACharacter>(GetOwner());
    if (!Character || !Character->HasAuthority()) return;
    const double Now = GetWorld()->GetTimeSeconds();
    EquipmentTokens = FMath::Min(8.0, EquipmentTokens + FMath::Max(0.0, Now - LastEquipmentRequestTime) * 8.0);
    LastEquipmentRequestTime = Now;
    const bool bAllowed = EquipmentTokens >= 1.0 && IsValidSlot(Slot) && IsValidAction(Slot, Action)
        && (Action != EPatrolItemAction::Reading || Character->GetCharacterMovement()->IsMovingOnGround());
    EquipmentTokens = FMath::Max(0.0, EquipmentTokens - 1.0);
    // The stored ON preference can survive holstering, but only a configured light
    // item can emit light. Clients never submit a mesh, socket, transform or intensity.
    if (!bAllowed)
    {
        ClientCorrectEquipment(ReplicatedEquipment, RequestId);
        return;
    }
    ReplicatedEquipment.Slot = Slot;
    ReplicatedEquipment.bLightOn = bLightOn;
    ReplicatedEquipment.Action = Action;
    ReplicatedEquipment.RequestId = RequestId;
    ApplyEquipmentState(ReplicatedEquipment);
    Character->ForceNetUpdate();
}

void UPatrolEquipmentComponent::OnRep_Equipment()
{
    if (!Character) Character = Cast<ACharacter>(GetOwner());
    if (Character && Character->IsLocallyControlled() && bPendingEquipmentRequest)
    {
        if (ReplicatedEquipment.RequestId != LocalRequestId) return;
        bPendingEquipmentRequest = false;
    }
    ApplyEquipmentState(ReplicatedEquipment);
}

void UPatrolEquipmentComponent::ClientCorrectEquipment_Implementation(FPatrolEquipmentState State, uint32 RejectedRequest)
{
    if (bPendingEquipmentRequest && RejectedRequest != LocalRequestId) return;
    bPendingEquipmentRequest = false;
    ApplyEquipmentState(State);
}

void UPatrolEquipmentComponent::ApplyEquipmentState(const FPatrolEquipmentState& State)
{
    HandSlot = IsValidSlot(State.Slot) ? State.Slot : 3;
    bFlashlightOn = State.bLightOn;
    const bool bWasReading = bManualReading;
    bManualReading = SupportsReading(HandSlot) && State.Action == EPatrolItemAction::Reading;
    if (bManualReading && !bWasReading)
    {
        Character->StopJumping();
        Character->ConsumeMovementInputVector();
        Character->GetCharacterMovement()->StopMovementImmediately();
    }
    RefreshFlashlight();
    // Always refresh the world light immediately; transitions remain local cosmetics.
    if (WorldLight && (HandSlot != 1 || !bFlashlightOn)) WorldLight->SetVisibility(false);
}

void UPatrolEquipmentComponent::CreateWorldEquipment()
{
    if (!Character || GetNetMode() == NM_DedicatedServer || !Character->GetMesh()) return;
    WorldRoot = NewObject<USceneComponent>(Character, TEXT("PatrolWorldGrip"));
    WorldRoot->SetupAttachment(Character->GetMesh(), TEXT("hand_r"));
    WorldRoot->RegisterComponent();
    WorldItemMesh = NewObject<UStaticMeshComponent>(Character, TEXT("PatrolWorldItem"));
    WorldItemMesh->SetupAttachment(WorldRoot);
    WorldItemMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    WorldItemMesh->SetOwnerNoSee(true);
    WorldItemMesh->SetCastShadow(true);
    // Hidden TP prop is the owner's single world-shadow proxy. FP props never
    // cast; empty slots clear the mesh so holstered props cannot leave shadows.
    WorldItemMesh->SetCastHiddenShadow(true);
    WorldItemMesh->SetVisibility(false);
    WorldItemMesh->RegisterComponent();
    WorldBookLeftLeaf = NewObject<UStaticMeshComponent>(Character, TEXT("PatrolBookLeftLeaf"));
    WorldBookLeftLeaf->SetupAttachment(WorldRoot);
    WorldBookLeftLeaf->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    WorldBookLeftLeaf->SetOwnerNoSee(true);
    WorldBookLeftLeaf->SetCastShadow(true);
    WorldBookLeftLeaf->SetCastHiddenShadow(true);
    WorldBookLeftLeaf->SetVisibility(false);
    WorldBookLeftLeaf->RegisterComponent();
    WorldLight = NewObject<USpotLightComponent>(Character, TEXT("PatrolWorldBeam"));
    WorldLight->SetupAttachment(WorldRoot);
    // Emit beyond the +17.4 cm lens, outside the opaque casing.
    WorldLight->SetRelativeLocation(FVector(18.9, 0, 0));
    WorldLight->SetIntensityUnits(ELightUnits::Candelas);
    WorldLight->SetIntensity(2850.f);
    WorldLight->SetAttenuationRadius(2200.f);
    WorldLight->SetInnerConeAngle(13.f);
    WorldLight->SetOuterConeAngle(28.f);
    WorldLight->SetSpecularScale(.40f);
    WorldLight->SetSoftSourceRadius(3.f);
    WorldLight->SetSourceRadius(1.5f);
    WorldLight->SetShadowBias(.35f);
    WorldLight->SetShadowSlopeBias(.5f);
    WorldLight->SetLightColor(FLinearColor(1.f, .94f, .80f));
    WorldLight->SetCastShadows(true);
    WorldLight->SetVisibility(false);
    WorldLight->RegisterComponent();
}

void UPatrolEquipmentComponent::UpdateWorldEquipment(float DeltaTime)
{
    if (!WorldRoot || !WorldItemMesh || !WorldLight || !Character) return;
    const FPatrolWorldItem* Definition = IsValidSlot(HandSlot) ? &WorldItems[HandSlot - 1] : nullptr;
    if (WorldDisplayedSlot != HandSlot)
    {
        WorldDisplayedSlot = HandSlot;
        const bool bBook = Definition && Definition->bSupportsReading;
        UStaticMesh* Mesh = Definition ? (bBook ? Definition->ReadingRightLeaf.LoadSynchronous() : Definition->Mesh.LoadSynchronous()) : nullptr;
        WorldBookLeftLeaf->EmptyOverrideMaterials();
        WorldBookLeftLeaf->SetStaticMesh(bBook ? Definition->ReadingLeftLeaf.LoadSynchronous() : nullptr);
        // SetStaticMesh does not discard per-component material overrides. Do not
        // carry flashlight MIDs into the book (or book materials back into the torch).
        WorldItemMesh->EmptyOverrideMaterials();
        WorldItemMesh->SetStaticMesh(Mesh);
        if (Definition)
        {
            const FName Socket = Character->GetMesh()->DoesSocketExist(Definition->GripSocket) ? Definition->GripSocket : FName(TEXT("hand_r"));
            WorldRoot->AttachToComponent(Character->GetMesh(), FAttachmentTransformRules::KeepRelativeTransform, Socket);
            WorldRoot->SetAbsolute(false, false, false);
            WorldRoot->SetRelativeTransform(Definition->GripOffset);
        }
        for (int32 Index = 0; Index < WorldItemMesh->GetNumMaterials(); ++Index) WorldItemMesh->CreateDynamicMaterialInstance(Index);
    }
    WorldReadProgress = FMath::FInterpTo(WorldReadProgress, bManualReading ? 1.f : 0.f, DeltaTime, 10.f);
    const auto* Pose = Cast<UPatrolEquipmentAnimInstance>(Character->GetMesh()->GetPostProcessInstance());
    WorldBookLeftLeaf->SetRelativeTransform(PatrolGrip::BookLeftLeaf(Pose ? Pose->ReadingWeight : WorldReadProgress));
    const bool bRemote = !Character->IsLocallyControlled();
    WorldBookLeftLeaf->SetVisibility(bRemote && WorldBookLeftLeaf->GetStaticMesh());
    const bool bHasMesh = Definition && WorldItemMesh->GetStaticMesh();
    WorldItemMesh->SetVisibility(bRemote && bHasMesh);
    const bool bLight = bRemote && bHasMesh && Definition->bHasLight && bFlashlightOn;
    WorldItemMesh->SetScalarParameterValueOnMaterials(TEXT("LampGlow"), bLight ? 1.f : 0.f);
    if (Definition && Definition->bHasLight)
    {
        // Post-process animation smooths replicated aim and solves the arm.
        // The prop and beam follow the hand; neither rotates independently.
        const FRotator BeamRotation = WorldRoot->GetComponentRotation();
        FVector Eye; FRotator EyeRotation;
        Character->GetActorEyesViewPoint(Eye, EyeRotation);
        const FVector Lens = WorldRoot->GetComponentTransform().TransformPosition(FVector(18.9, 0, 0));
        FCollisionQueryParams Query(SCENE_QUERY_STAT(PatrolWorldBeam), false, Character);
        FHitResult Hit;
        const bool bBlocked = GetWorld()->SweepSingleByChannel(Hit, Eye, Lens, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(3.f), Query);
        WorldLight->SetWorldLocationAndRotation(bBlocked ? FVector(Hit.Location) : Lens, BeamRotation);
        WorldLight->SetVisibility(bLight && !(bBlocked && Hit.bStartPenetrating));
    }
    else WorldLight->SetVisibility(false);
}

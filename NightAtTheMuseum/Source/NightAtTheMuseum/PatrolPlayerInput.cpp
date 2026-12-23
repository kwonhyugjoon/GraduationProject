#include "PatrolPlayerInput.h"
#include "PatrolEquipmentComponent.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

namespace
{
void ApplyMovement(ACharacter& Character, UPatrolEquipmentComponent& Gear, const FPatrolMoveInput& Input)
{
    const bool bCanMove = !Gear.IsIncapacitated() && !Character.IsMoveInputIgnored();
    Gear.bSprinting = bCanMove && Input.bSprint;
    Character.GetCharacterMovement()->MaxWalkSpeed = Gear.bSprinting ? Gear.SprintSpeed : Gear.WalkSpeed;
    if (bCanMove) Character.AddMovementInput(Input.WorldInput);
}
}

void UPatrolPlayerInput::ProcessInputStack(const TArray<UInputComponent*>& InputComponentStack,
    float DeltaTime, bool bGamePaused)
{
    Super::ProcessInputStack(InputComponentStack, DeltaTime, bGamePaused);

    APlayerController* PC = GetOuterAPlayerController();
    ACharacter* Character = PC ? PC->GetCharacter() : nullptr;
    if (ResponsePawn.IsValid() && ResponsePawn.Get() != Character) ClearMovementResponse();
    MovementRequest = {};
    if (bGamePaused || !Character || !Character->IsLocallyControlled()) return;
    auto* Gear = Character->FindComponentByClass<UPatrolEquipmentComponent>();
    if (!Gear) return;

    // IA_Move has already accumulated the camera-relative axes. Replace that input
    // before CharacterMovement ticks so a response never stacks with held keys.
    MovementRequest.WorldInput = Character->ConsumeMovementInputVector();
    MovementRequest.bSprint = IsPressed(EKeys::LeftShift);
    ApplyMovement(*Character, *Gear, ResponsePawn.IsValid() ? MovementResponse : MovementRequest);
}

void UPatrolPlayerInput::SetMovementResponse(FPatrolMoveInput Response)
{
    APlayerController* PC = GetOuterAPlayerController();
    ResponsePawn = PC ? PC->GetCharacter() : nullptr;
    MovementResponse = Response;
}

void UPatrolPlayerInput::ClearMovementResponse()
{
    ResponsePawn.Reset();
}

AActor* UPatrolPlayerInput::FindGrabTarget() const
{
    const APlayerController* PC = GetOuterAPlayerController();
    const ACharacter* Character = PC ? PC->GetCharacter() : nullptr;
    if (!Character) return nullptr;

    constexpr double Reach = 235.0; // cm, measured between actor origins
    const FVector Center = Character->GetActorLocation();
    FVector Eye;
    FRotator View;
    PC->GetPlayerViewPoint(Eye, View);

    // Include the camera offset in the trace, but never in the reach limit.
    const FVector End = Eye + View.Vector() * (Reach + FVector::Distance(Eye, Center));
    FCollisionQueryParams Query(SCENE_QUERY_STAT(PatrolGrab), false, Character);
    FHitResult Hit;
    if (!Character->GetWorld()->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Query)) return nullptr;
    AActor* Target = Hit.GetActor();
    if (!Target || !Target->ActorHasTag(TEXT("Patrol.Grabbable"))) return nullptr;
    return FVector::DistSquared(Center, Target->GetActorLocation()) <= FMath::Square(Reach) ? Target : nullptr;
}

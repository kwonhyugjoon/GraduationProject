#include "PatrolPlayerInput.h"
#include "PatrolEquipmentComponent.h"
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

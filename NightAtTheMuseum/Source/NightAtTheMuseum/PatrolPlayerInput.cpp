#include "PatrolPlayerInput.h"
#include "PatrolEquipmentComponent.h"
#include "PatrolSessionSubsystem.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "InputKeyEventArgs.h"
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

UPatrolSessionSubsystem* UPatrolPlayerInput::GetPatrolSession() const
{
    const auto* PC = GetOuterAPlayerController();
    return PC ? ULocalPlayer::GetSubsystem<UPatrolSessionSubsystem>(PC->GetLocalPlayer()) : nullptr;
}

bool UPatrolPlayerInput::AllowsGameplay() const
{
    const auto* Session = GetPatrolSession();
    return !Session || Session->AllowsGameplay();
}

bool UPatrolPlayerInput::InputKey(const FInputKeyEventArgs& Params)
{
    // Drop gameplay presses before Enhanced Input can queue a jump or a held movement key.
    // Lobby widgets and the appearance picker still receive their own input.
    const FKey& Key = Params.Key;
    if (Key == EKeys::W || Key == EKeys::A || Key == EKeys::S || Key == EKeys::D ||
        Key == EKeys::LeftShift || Key == EKeys::SpaceBar || Key == EKeys::E || Key == EKeys::Q ||
        Key == EKeys::One || Key == EKeys::Two || Key == EKeys::Three || Key == EKeys::LeftMouseButton ||
        Key == EKeys::MouseX || Key == EKeys::MouseY || Key == EKeys::Mouse2D || Key.IsGamepadKey())
    {
        if (Params.Event != IE_Released && !AllowsGameplay()) return true;
        if (Params.Event == IE_Repeat && !IsPressed(Key)) return true;
        if (Params.Event == IE_Released && !Key.IsAnalog())
        {
            // An unmatched release cancels a fresh press in the same frame.
            // Keep releases for accepted presses, including quick taps still queued this frame.
            const FKeyState* State = GetKeyState(Key);
            if (!State || (!State->bDown && State->EventAccumulator[IE_Pressed].IsEmpty())) return true;
        }
    }
    return Super::InputKey(Params);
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
    if (!AllowsGameplay())
    {
        Character->ConsumeMovementInputVector();
        ApplyMovement(*Character, *Gear, {});
        return;
    }

    // IA_Move has already accumulated the camera-relative axes. Replace that input
    // before CharacterMovement ticks so a response never stacks with held keys.
    MovementRequest.WorldInput = Character->ConsumeMovementInputVector();
    MovementRequest.bSprint = IsPressed(EKeys::LeftShift);
    ApplyMovement(*Character, *Gear, ResponsePawn.IsValid() ? MovementResponse : MovementRequest);
}

void UPatrolPlayerInput::SetMovementResponse(FPatrolMoveInput Response, int64 ConnectionId)
{
    const auto* Session = GetPatrolSession();
    if (Session && (!Session->AllowsGameplay() || Session->ConnectionId != ConnectionId)) return;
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
    if (!AllowsGameplay()) return nullptr;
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

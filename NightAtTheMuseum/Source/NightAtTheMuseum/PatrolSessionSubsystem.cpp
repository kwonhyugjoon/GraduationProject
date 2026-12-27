#include "PatrolSessionSubsystem.h"
#include "PatrolEquipmentComponent.h"
#include "PatrolPlayerInput.h"
#include "Engine/LocalPlayer.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"

namespace
{
// Provisional 12/27 IDs. Each request is followed by its reply (+1) and room event (+2).
constexpr int32 JoinRoom = 0x0101;
constexpr int32 LeaveRoom = 0x0111;
constexpr int32 ChangeReady = 0x0121;
constexpr int32 StartRoom = 0x0131;
constexpr int32 FinishLoading = 0x0141;
}

bool UPatrolSessionSubsystem::AllowsGameplay() const
{
    return State == EPatrolSessionState::Standalone ||
        (State == EPatrolSessionState::Playing && Pending.MessageId != LeaveRoom);
}

void UPatrolSessionSubsystem::SuspendGameplay(bool bClearHeldItem)
{
    APlayerController* PC = GetLocalPlayer()->GetPlayerController(GetWorld());
    if (!PC) return;
    if (auto* Input = Cast<UPatrolPlayerInput>(PC->PlayerInput))
    {
        Input->ClearMovementResponse();
        Input->MovementRequest = {};
        Input->FlushPressedKeys();
        Input->DiscardPlayerInput();
    }
    if (auto* Character = PC->GetCharacter())
    {
        Character->ConsumeMovementInputVector();
        Character->StopJumping();
        Character->GetCharacterMovement()->StopMovementImmediately();
        if (auto* Gear = Character->FindComponentByClass<UPatrolEquipmentComponent>())
            Gear->CancelPendingInput(bClearHeldItem);
    }
}

bool UPatrolSessionSubsystem::RequestSession(EPatrolSessionAction Action, bool bReady)
{
    if (!OnSessionRequest.IsBound()) return false;
    if (Pending.MessageId && (Action != EPatrolSessionAction::Leave || Pending.MessageId == LeaveRoom)) return false;

    int32 Id;
    switch (Action)
    {
    case EPatrolSessionAction::Join:
        if (State != EPatrolSessionState::Standalone && State != EPatrolSessionState::Disconnected) return false;
        ++ConnectionId;
        LastSequence = 0;
        State = EPatrolSessionState::Disconnected;
        Id = JoinRoom;
        break;
    case EPatrolSessionAction::Leave:
        if (PlayerId == INDEX_NONE) return false;
        Id = LeaveRoom;
        break;
    case EPatrolSessionAction::SetReady:
        if (State != (bReady ? EPatrolSessionState::Lobby : EPatrolSessionState::Ready)) return false;
        Id = ChangeReady;
        break;
    case EPatrolSessionAction::Start:
        if (State != EPatrolSessionState::Ready) return false;
        Id = StartRoom;
        break;
    case EPatrolSessionAction::LoadComplete:
        if (State != EPatrolSessionState::Loading) return false;
        Id = FinishLoading;
        break;
    default:
        return false;
    }

    Pending = {ConnectionId, 0, Id, NextRequestId++, PlayerId, Action == EPatrolSessionAction::SetReady && bReady};
    if (Id == JoinRoom || Id == LeaveRoom) SuspendGameplay(Id == JoinRoom);
    OnSessionRequest.Broadcast(Pending);
    return true;
}

bool UPatrolSessionSubsystem::ReceiveSessionSignal(FPatrolSessionSignal Signal)
{
    if (!ConnectionId || Signal.ConnectionId != ConnectionId || Signal.Sequence <= LastSequence) return false;
    LastSequence = Signal.Sequence;

    // A forced departure and another player's start can arrive without a local request.
    if (Signal.MessageId == LeaveRoom + 2 && !Signal.RequestId &&
        PlayerId != INDEX_NONE && Signal.PlayerId == PlayerId)
        return Disconnect(ConnectionId);
    if (Signal.MessageId == StartRoom + 2 && State == EPatrolSessionState::Ready &&
        !Pending.MessageId && !Signal.RequestId)
    {
        State = EPatrolSessionState::Loading;
        return true;
    }

    const int32 Id = Pending.MessageId;
    if (!Id) return false;
    if (Signal.MessageId == Id + 1)
    {
        if (Pending.bApproved || Signal.RequestId != Pending.RequestId) return false;
        if (Id != JoinRoom && Signal.PlayerId != PlayerId) return false;
        if (!Signal.bApproved)
        {
            Pending = {};
            return true;
        }
        if (Id == JoinRoom)
        {
            if (Signal.PlayerId < 0) return false;
            Pending.PlayerId = Signal.PlayerId;
        }
        Pending.bApproved = true;
        return true;
    }

    // Only the confirmed room event changes state. Broadcasts may omit the request ID.
    if (!Pending.bApproved || Signal.MessageId != Id + 2 ||
        (Signal.RequestId && Signal.RequestId != Pending.RequestId)) return false;
    if (Id == JoinRoom)
    {
        if (Signal.PlayerId != Pending.PlayerId) return false;
        PlayerId = Signal.PlayerId;
        State = EPatrolSessionState::Lobby;
    }
    else if (Id == ChangeReady)
    {
        if (Signal.PlayerId != PlayerId || Signal.bReady != Pending.bReady) return false;
        State = Signal.bReady ? EPatrolSessionState::Ready : EPatrolSessionState::Lobby;
    }
    else if (Id == LeaveRoom && Signal.PlayerId == PlayerId) return Disconnect(ConnectionId);
    else if (Id == StartRoom) State = EPatrolSessionState::Loading;
    else if (Id == FinishLoading) State = EPatrolSessionState::Playing;
    else return false;
    Pending = {};
    return true;
}

bool UPatrolSessionSubsystem::Disconnect(int64 ClosedConnectionId)
{
    if (!ConnectionId || ClosedConnectionId != ConnectionId ||
        (State == EPatrolSessionState::Disconnected && !Pending.MessageId)) return false;
    Pending = {};
    PlayerId = INDEX_NONE;
    State = EPatrolSessionState::Disconnected;
    SuspendGameplay(true);
    return true;
}

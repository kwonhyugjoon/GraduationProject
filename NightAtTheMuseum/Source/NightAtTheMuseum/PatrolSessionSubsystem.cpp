#include "PatrolSessionSubsystem.h"
#include "PatrolEquipmentComponent.h"
#include "PatrolPlayerInput.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"

namespace
{
// Provisional 12/27 IDs. Each request is followed by its reply (+1) and room event (+2).
constexpr int32 JoinRoom = 0x0101;
constexpr int32 LeaveRoom = 0x0111;
constexpr int32 ChangeReady = 0x0121;
constexpr int32 StartRoom = 0x0131;
constexpr int32 FinishLoading = 0x0141;
constexpr int32 InteractionRequest = 0x0221;
constexpr int32 InteractionReply = 0x0222;
constexpr int32 InteractionEvent = 0x0223;
constexpr int32 MaxPlayers = 3;

ACharacter* SpawnRoomCharacter(ACharacter& Local, const FPatrolRoomMember& Member)
{
    // Only the world body belongs to a peer. Never duplicate the first-person camera,
    // equipment lights, local input or saved uniform on an unpossessed character.
    const FTransform Pose(FRotator(0.f, Member.SpawnYaw, 0.f), Member.SpawnLocation);
    ACharacter* Peer = Local.GetWorld()->SpawnActorDeferred<ACharacter>(ACharacter::StaticClass(),
        Pose, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::DontSpawnIfColliding);
    if (!Peer) return nullptr;
    const UCapsuleComponent* Capsule = Local.GetCapsuleComponent();
    Peer->GetCapsuleComponent()->SetCapsuleSize(Capsule->GetUnscaledCapsuleRadius(), Capsule->GetUnscaledCapsuleHalfHeight());
    USkeletalMeshComponent* Body = Peer->GetMesh();
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->SetRelativeTransform(Local.GetMesh()->GetRelativeTransform());
    Body->SetSkeletalMeshAsset(Local.GetMesh()->GetSkeletalMeshAsset());
    Body->SetAnimInstanceClass(Local.GetMesh()->GetAnimClass());
    UCharacterMovementComponent* Movement = Peer->GetCharacterMovement();
    Movement->bRunPhysicsWithNoController = true;
    // The bare ACharacter defaults accelerate and brake differently from the patrol pawn.
    const UCharacterMovementComponent* LocalMovement = Local.GetCharacterMovement();
    Movement->MaxAcceleration = LocalMovement->MaxAcceleration;
    Movement->GroundFriction = LocalMovement->GroundFriction;
    Movement->BrakingDecelerationWalking = LocalMovement->BrakingDecelerationWalking;
    Movement->bUseSeparateBrakingFriction = LocalMovement->bUseSeparateBrakingFriction;
    Movement->BrakingFriction = LocalMovement->BrakingFriction;
    Movement->BrakingFrictionFactor = LocalMovement->BrakingFrictionFactor;
    if (const auto* Gear = Local.FindComponentByClass<UPatrolEquipmentComponent>())
        Movement->MaxWalkSpeed = Gear->WalkSpeed;
    Peer->FinishSpawning(Pose);
    if (!IsValid(Peer)) return nullptr;
    Peer->SetReplicates(false);
    return Peer;
}
}

ACharacter* UPatrolSessionSubsystem::FindRoomCharacter(int32 Id) const
{
    if (Id < 0 || PlayerId == INDEX_NONE) return nullptr;
    if (Id == PlayerId)
    {
        APlayerController* PC = GetLocalPlayer()->GetPlayerController(GetWorld());
        return PC ? PC->GetCharacter() : nullptr;
    }
    ACharacter* Peer = RemoteCharacters.FindRef(Id).Get();
    return Peer && Peer->GetWorld() == GetWorld() ? Peer : nullptr;
}

AActor* UPatrolSessionSubsystem::FindHeldItem(int32 Id) const
{
    ACharacter* Character = FindRoomCharacter(Id);
    if (!Character) return nullptr;
    if (Id != PlayerId) return RemoteInteractions.FindRef(Id).Item.Get();
    const auto* Gear = Character->FindComponentByClass<UPatrolEquipmentComponent>();
    return Gear ? Gear->HeldItem.Get() : nullptr;
}

bool UPatrolSessionSubsystem::SendInteractionRequest(FPatrolInteractionRequest& Request)
{
    if (State != EPatrolSessionState::Playing || !AllowsGameplay() || !OnSessionRequest.IsBound()) return false;
    // Record the ID before broadcasting, including for synchronous test responders.
    Request.RequestId = NextRequestId++;
    FPatrolSessionSignal Signal{ConnectionId, 0, InteractionRequest, Request.RequestId, PlayerId};
    Signal.TargetId = Request.TargetId;
    Signal.Action = Request.Action;
    OnSessionRequest.Broadcast(Signal);
    return true;
}

bool UPatrolSessionSubsystem::ApplyInteraction(const FPatrolSessionSignal& Signal)
{
    if (State != EPatrolSessionState::Playing || Signal.RequestId <= 0 || Signal.TargetId.IsNone()) return false;
    ACharacter* Character = FindRoomCharacter(Signal.PlayerId);
    if (!Character) return false;
    if (Signal.PlayerId == PlayerId)
    {
        auto* Gear = Character->FindComponentByClass<UPatrolEquipmentComponent>();
        if (!Gear) return false;
        const FPatrolInteractionRequest Request{Signal.RequestId, PlayerId, Signal.TargetId, Signal.Action, ConnectionId};
        // Approval alone never changes ownership or fires the use effect.
        if (Signal.MessageId == InteractionReply && Signal.bApproved)
            return Gear->MatchesPendingInteraction(Request);
        return Gear->ResolveInteractionRequest(Request, Signal.MessageId == InteractionEvent, Signal.DropLocation);
    }

    if (Signal.MessageId != InteractionEvent) return false;
    FRemoteInteraction& Peer = RemoteInteractions.FindOrAdd(Signal.PlayerId);
    if (Signal.RequestId <= Peer.LastRequestId) return false;
    AActor* Item = Peer.Item.Get();
    if (Signal.Action == EPatrolInteractionAction::Grab)
    {
        if (Item || !Signal.TargetId.ToString().StartsWith(TEXT("Patrol.Id."))) return false;
        TArray<AActor*> Matches;
        UGameplayStatics::GetAllActorsWithTag(GetWorld(), Signal.TargetId, Matches);
        if (Matches.Num() != 1 || Matches[0]->IsHidden() ||
            !Matches[0]->ActorHasTag(TEXT("Patrol.Grabbable"))) return false;
        Peer.Item = Matches[0];
        Peer.TargetId = Signal.TargetId;
        UPatrolEquipmentComponent::SetItemHeld(*Matches[0], true);
    }
    else
    {
        if (!Item || Peer.TargetId != Signal.TargetId) return false;
        if (Signal.Action == EPatrolInteractionAction::Drop)
        {
            if (Signal.DropLocation.ContainsNaN() || !Item->SetActorLocation(Signal.DropLocation)) return false;
            UPatrolEquipmentComponent::SetItemHeld(*Item, false);
            Peer.Item.Reset();
            Peer.TargetId = NAME_None;
        }
        else if (Signal.Action != EPatrolInteractionAction::Use) return false;
    }
    Peer.LastRequestId = Signal.RequestId;
    return true;
}

void UPatrolSessionSubsystem::ReleaseRemoteItem(int32 Id)
{
    FRemoteInteraction Peer;
    if (RemoteInteractions.RemoveAndCopyValue(Id, Peer) && Peer.Item.IsValid())
        UPatrolEquipmentComponent::SetItemHeld(*Peer.Item.Get(), false);
}

bool UPatrolSessionSubsystem::RemoveRemoteCharacter(int32 Id)
{
    TWeakObjectPtr<ACharacter> Peer;
    if (!RemoteCharacters.RemoveAndCopyValue(Id, Peer)) return false;
    ReleaseRemoteItem(Id);
    if (Peer.IsValid()) Peer->Destroy();
    return true;
}

void UPatrolSessionSubsystem::ClearRemoteCharacters()
{
    for (const auto& Entry : RemoteCharacters)
    {
        ReleaseRemoteItem(Entry.Key);
        if (Entry.Value.IsValid()) Entry.Value->Destroy();
    }
    RemoteCharacters.Reset();
}

void UPatrolSessionSubsystem::Deinitialize()
{
    ClearRemoteCharacters();
    Super::Deinitialize();
}

bool UPatrolSessionSubsystem::ApplyRoomMembers(int32 LocalId, const TArray<FPatrolRoomMember>& Members)
{
    TSet<int32> Ids;
    const FPatrolRoomMember* LocalStart = nullptr;
    for (const FPatrolRoomMember& Member : Members)
    {
        if (Member.PlayerId < 0 || Member.SpawnLocation.ContainsNaN() || !FMath::IsFinite(Member.SpawnYaw)) return false;
        if (Member.PlayerId == LocalId && !LocalStart) LocalStart = &Member;
        Ids.Add(Member.PlayerId);
        if (Ids.Num() > MaxPlayers) return false;
    }
    if (!LocalStart) return false;
    APlayerController* PC = GetLocalPlayer()->GetPlayerController(GetWorld());
    ACharacter* Local = PC ? PC->GetCharacter() : nullptr;
    if (!Local) return false;

    // A confirmed join reuses the camera pawn. Vacate its old spot before spawning
    // peers, but never reposition a player on a subsequent roster broadcast.
    const bool bJoining = PlayerId == INDEX_NONE;
    const FTransform PreviousPose = Local->GetActorTransform();
    const FRotator Facing(0.f, LocalStart->SpawnYaw, 0.f);
    if (bJoining && (GetWorld()->EncroachingBlockingGeometry(Local, LocalStart->SpawnLocation, Facing) ||
        !Local->TeleportTo(LocalStart->SpawnLocation, Facing, false, true))) return false;

    // A replacement may use a departing character's spot. Keep the previous roster
    // intact until every newcomer fits, including when the second spawn fails.
    TArray<ACharacter*> Departing;
    TMap<int32, TWeakObjectPtr<ACharacter>> Next;
    for (const auto& Entry : RemoteCharacters)
    {
        ACharacter* Peer = Entry.Value.Get();
        if (!Peer || Peer->GetWorld() != GetWorld()) continue;
        if (Ids.Contains(Entry.Key)) Next.Add(Entry.Key, Peer);
        else
        {
            Peer->SetActorEnableCollision(false);
            Departing.Add(Peer);
        }
    }
    TArray<ACharacter*> Spawned;
    for (const FPatrolRoomMember& Member : Members)
    {
        if (Member.PlayerId == LocalId || Next.Contains(Member.PlayerId)) continue;
        ACharacter* Peer = SpawnRoomCharacter(*Local, Member);
        if (!Peer)
        {
            for (ACharacter* Newcomer : Spawned) Newcomer->Destroy();
            for (ACharacter* Previous : Departing) Previous->SetActorEnableCollision(true);
            if (bJoining) Local->TeleportTo(PreviousPose.GetLocation(), PreviousPose.Rotator(), false, true);
            return false;
        }
        Spawned.Add(Peer);
        Next.Add(Member.PlayerId, Peer);
    }
    for (ACharacter* Previous : Departing) Previous->Destroy();
    for (const auto& Entry : RemoteCharacters)
        if (!Next.Contains(Entry.Key)) ReleaseRemoteItem(Entry.Key);
    RemoteCharacters = MoveTemp(Next);
    if (bJoining) PC->SetControlRotation(Facing);
    return true;
}

bool UPatrolSessionSubsystem::AllowsGameplay() const
{
    return State == EPatrolSessionState::Standalone ||
        (State == EPatrolSessionState::Playing && Pending.MessageId != LeaveRoom);
}

void UPatrolSessionSubsystem::SuspendGameplay(bool bResetPlayer)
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
        if (bResetPlayer) Character->GetCharacterMovement()->ClearAccumulatedForces();
        if (auto* Gear = Character->FindComponentByClass<UPatrolEquipmentComponent>())
            Gear->CancelPendingInput(bResetPlayer);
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
    if (Signal.MessageId == InteractionReply || Signal.MessageId == InteractionEvent)
        return ApplyInteraction(Signal);

    // Room broadcasts must not consume a pending local request.
    if (Signal.MessageId == JoinRoom + 2 && !Signal.RequestId && PlayerId != INDEX_NONE)
        return ApplyRoomMembers(PlayerId, Signal.Members);
    if (Signal.MessageId == LeaveRoom + 2 && !Signal.RequestId &&
        PlayerId != INDEX_NONE)
        return Signal.PlayerId == PlayerId ? Disconnect(ConnectionId) : RemoveRemoteCharacter(Signal.PlayerId);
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
        // The single-player loopback fixture has no roster.
        if (!Signal.Members.IsEmpty() && !ApplyRoomMembers(Signal.PlayerId, Signal.Members)) return false;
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
    ClearRemoteCharacters();
    return true;
}

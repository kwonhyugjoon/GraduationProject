#pragma once

#include "Subsystems/LocalPlayerSubsystem.h"
#include "PatrolEquipmentComponent.h"
#include "PatrolSessionSubsystem.generated.h"

class ACharacter;

UENUM(BlueprintType)
enum class EPatrolSessionState : uint8
{
    Lobby = 0, Ready, Loading, Playing,
    // Local states are never sent as room status.
    Disconnected, Standalone
};

UENUM(BlueprintType)
enum class EPatrolSessionAction : uint8
{
    Join, Leave, SetReady, Start, LoadComplete
};

USTRUCT(BlueprintType)
struct NIGHTATTHEMUSEUM_API FPatrolRoomMember
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadWrite, Category="Patrol") int32 PlayerId = INDEX_NONE;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") FVector SpawnLocation = FVector::ZeroVector;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") float SpawnYaw = 0.f;
};

// Game-thread handoff. ConnectionId is a local token captured when opening a connection.
USTRUCT(BlueprintType)
struct NIGHTATTHEMUSEUM_API FPatrolSessionSignal
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadWrite, Category="Patrol") int64 ConnectionId = 0;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") int64 Sequence = 0;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") int32 MessageId = 0;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") int64 RequestId = 0;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") int32 PlayerId = INDEX_NONE;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") bool bReady = false;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") bool bApproved = false;
    // 0x0103 only. Full membership including self. Spawn poses never correct live movement.
    UPROPERTY(BlueprintReadWrite, Category="Patrol") TArray<FPatrolRoomMember> Members;
    // 0x0222 reply / 0x0223 room event. The latter supplies the approved drop point.
    UPROPERTY(BlueprintReadWrite, Category="Patrol") FName TargetId;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") EPatrolInteractionAction Action = EPatrolInteractionAction::Grab;
    UPROPERTY(BlueprintReadWrite, Category="Patrol") FVector DropLocation = FVector::ZeroVector;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FPatrolSessionRequested, FPatrolSessionSignal, Request);

UCLASS(BlueprintType)
class NIGHTATTHEMUSEUM_API UPatrolSessionSubsystem : public ULocalPlayerSubsystem
{
    GENERATED_BODY()

public:
    UPROPERTY(BlueprintReadOnly, Category="Patrol") EPatrolSessionState State = EPatrolSessionState::Standalone;
    UPROPERTY(BlueprintReadOnly, Category="Patrol") int32 PlayerId = INDEX_NONE;
    UPROPERTY(BlueprintReadOnly, Category="Patrol") int64 ConnectionId = 0;
    UPROPERTY(BlueprintAssignable, Category="Patrol") FPatrolSessionRequested OnSessionRequest;

    UFUNCTION(BlueprintPure, Category="Patrol")
    bool AllowsGameplay() const;

    UFUNCTION(BlueprintPure, Category="Patrol")
    ACharacter* FindRoomCharacter(int32 Id) const;

    UFUNCTION(BlueprintPure, Category="Patrol")
    AActor* FindHeldItem(int32 Id) const;

    const TMap<int32, TWeakObjectPtr<ACharacter>>& GetRemoteCharacters() const { return RemoteCharacters; }

    virtual void Deinitialize() override;

    UFUNCTION(BlueprintCallable, Category="Patrol")
    bool RequestSession(EPatrolSessionAction Action, bool bReady = false);

    bool SendInteractionRequest(FPatrolInteractionRequest& Request);

    UFUNCTION(BlueprintCallable, Category="Patrol")
    bool ReceiveSessionSignal(FPatrolSessionSignal Signal);

    UFUNCTION(BlueprintCallable, Category="Patrol")
    bool Disconnect(int64 ClosedConnectionId);

private:
    void SuspendGameplay(bool bResetPlayer);
    bool ApplyRoomMembers(int32 LocalId, const TArray<FPatrolRoomMember>& Members);
    bool RemoveRemoteCharacter(int32 Id);
    void ClearRemoteCharacters();
    bool ApplyInteraction(const FPatrolSessionSignal& Signal);
    void ReleaseRemoteItem(int32 Id);

    struct FRemoteInteraction
    {
        TWeakObjectPtr<AActor> Item;
        FName TargetId;
        int64 LastRequestId = 0;
    };
    TMap<int32, FRemoteInteraction> RemoteInteractions;
    TMap<int32, TWeakObjectPtr<ACharacter>> RemoteCharacters;
    FPatrolSessionSignal Pending;
    int64 NextRequestId = 1;
    int64 LastSequence = 0;
};

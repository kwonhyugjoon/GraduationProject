#pragma once

#include "Subsystems/LocalPlayerSubsystem.h"
#include "PatrolSessionSubsystem.generated.h"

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

    UFUNCTION(BlueprintCallable, Category="Patrol")
    bool RequestSession(EPatrolSessionAction Action, bool bReady = false);

    UFUNCTION(BlueprintCallable, Category="Patrol")
    bool ReceiveSessionSignal(FPatrolSessionSignal Signal);

    UFUNCTION(BlueprintCallable, Category="Patrol")
    bool Disconnect(int64 ClosedConnectionId);

private:
    void SuspendGameplay(bool bClearHeldItem);

    FPatrolSessionSignal Pending;
    int64 NextRequestId = 1;
    int64 LastSequence = 0;
};

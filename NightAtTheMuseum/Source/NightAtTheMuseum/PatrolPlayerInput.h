#pragma once

#include "CoreMinimal.h"
#include "EnhancedPlayerInput.h"
#include "PatrolPlayerInput.generated.h"

USTRUCT(BlueprintType)
struct NIGHTATTHEMUSEUM_API FPatrolMoveInput
{
    GENERATED_BODY()

    // World-space input from the pawn, before acceleration and speed limits.
    UPROPERTY(BlueprintReadWrite, Category="Patrol")
    FVector WorldInput = FVector::ZeroVector;

    UPROPERTY(BlueprintReadWrite, Category="Patrol")
    bool bSprint = false;
};

UCLASS(BlueprintType)
class NIGHTATTHEMUSEUM_API UPatrolPlayerInput : public UEnhancedPlayerInput
{
    GENERATED_BODY()

public:
    virtual void ProcessInputStack(const TArray<UInputComponent*>& InputComponentStack,
        float DeltaTime, bool bGamePaused) override;

    UPROPERTY(BlueprintReadOnly, Transient, Category="Patrol")
    FPatrolMoveInput MovementRequest;

    // Keep applying this response to the current pawn, including a zero input to stop.
    UFUNCTION(BlueprintCallable, Category="Patrol")
    void SetMovementResponse(FPatrolMoveInput Response);

    UFUNCTION(BlueprintCallable, Category="Patrol")
    void ClearMovementResponse();

    // A local candidate only. The server decides whether ownership can change.
    UFUNCTION(BlueprintPure, Category="Patrol")
    AActor* FindGrabTarget() const;

private:
    TWeakObjectPtr<APawn> ResponsePawn;
    FPatrolMoveInput MovementResponse;
};

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "NMMovementComponent.generated.h"

// Sprint is input, never a client supplied speed. Saved moves preserve it during replay.
UCLASS()
class MUSEUMSTAGE1DEMO_API UNMMovementComponent : public UCharacterMovementComponent
{
    GENERATED_BODY()
public:
    bool bWantsSprint = false;
    virtual float GetMaxSpeed() const override;
    virtual float GetMaxAcceleration() const override;
    virtual bool CanAttemptJump() const override;
    virtual void UpdateFromCompressedFlags(uint8 Flags) override;
    virtual FNetworkPredictionData_Client* GetPredictionData_Client() const override;
    virtual bool ClientUpdatePositionAfterServerUpdate() override;
};

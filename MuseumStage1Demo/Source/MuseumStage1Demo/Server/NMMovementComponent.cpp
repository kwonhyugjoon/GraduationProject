#include "NMMovementComponent.h"
#include "GameFramework/Character.h"

namespace
{
class FNMSavedMove : public FSavedMove_Character
{
public:
    using Super = FSavedMove_Character;
    bool bSprint = false;
    virtual void Clear() override { Super::Clear(); bSprint = false; }
    virtual uint8 GetCompressedFlags() const override
    {
        return Super::GetCompressedFlags() | (bSprint ? FLAG_Custom_0 : 0);
    }
    virtual bool CanCombineWith(const FSavedMovePtr& NewMove, ACharacter* Character, float MaxDelta) const override
    {
        return bSprint == static_cast<const FNMSavedMove*>(NewMove.Get())->bSprint
            && Super::CanCombineWith(NewMove, Character, MaxDelta);
    }
    virtual void SetMoveFor(ACharacter* Character, float Dt, const FVector& Accel, FNetworkPredictionData_Client_Character& Data) override
    {
        Super::SetMoveFor(Character, Dt, Accel, Data);
        bSprint = CastChecked<UNMMovementComponent>(Character->GetCharacterMovement())->bWantsSprint;
    }
    virtual void PrepMoveFor(ACharacter* Character) override
    {
        Super::PrepMoveFor(Character);
        CastChecked<UNMMovementComponent>(Character->GetCharacterMovement())->bWantsSprint = bSprint;
    }
};
class FNMClientPrediction : public FNetworkPredictionData_Client_Character
{
public:
    using Super = FNetworkPredictionData_Client_Character;
    explicit FNMClientPrediction(const UCharacterMovementComponent& Component) : Super(Component) {}
    virtual FSavedMovePtr AllocateNewMove() override { return FSavedMovePtr(new FNMSavedMove()); }
};
}

float UNMMovementComponent::GetMaxSpeed() const
{
    if (MovementMode == MOVE_Walking || MovementMode == MOVE_NavWalking || MovementMode == MOVE_Falling)
        return IsCrouching() ? 150.f : (bWantsSprint ? 520.f : 300.f);
    return Super::GetMaxSpeed();
}

void UNMMovementComponent::UpdateFromCompressedFlags(uint8 Flags)
{
    Super::UpdateFromCompressedFlags(Flags);
    bWantsSprint = (Flags & FSavedMove_Character::FLAG_Custom_0) != 0;
}

FNetworkPredictionData_Client* UNMMovementComponent::GetPredictionData_Client() const
{
    if (!ClientPredictionData) const_cast<UNMMovementComponent*>(this)->ClientPredictionData = new FNMClientPrediction(*this);
    return ClientPredictionData;
}

bool UNMMovementComponent::ClientUpdatePositionAfterServerUpdate()
{
    // Replay needs each historical sprint flag, then normal simulation must resume
    // with the current key state (which may have changed since the last saved move).
    const bool bCurrentInput = bWantsSprint;
    const bool bReplayed = Super::ClientUpdatePositionAfterServerUpdate();
    bWantsSprint = bCurrentInput;
    return bReplayed;
}

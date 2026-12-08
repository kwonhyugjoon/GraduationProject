#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "NMCharacter.generated.h"

class ANMInteractable;
class UCameraComponent;
class UPatrolEquipmentComponent;

UCLASS()
class MUSEUMSTAGE1DEMO_API ANMCharacter : public ACharacter
{
    GENERATED_BODY()
public:
    explicit ANMCharacter(const FObjectInitializer& Initializer = FObjectInitializer::Get());
    virtual void SetupPlayerInputComponent(UInputComponent* Input) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Network") TObjectPtr<UCameraComponent> Camera;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Network") TObjectPtr<UPatrolEquipmentComponent> Equipment;
    UPROPERTY(Replicated, BlueprintReadOnly, Category="Network") TObjectPtr<ANMInteractable> HeldItem;
    // Animation graphs can also read Velocity, IsFalling and the standard replicated aim pitch.
    UPROPERTY(Replicated, BlueprintReadOnly, Category="Network") bool bSprinting = false;
    void SetSprint(bool bEnabled);
private:
    void Forward(float Value);
    void Right(float Value);
    void Turn(float Value);
    void Look(float Value);
    void SprintOn();
    void SprintOff();
    void Interact();
    void Drop();
    void Chat();
};

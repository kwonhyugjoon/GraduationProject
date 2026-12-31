#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "PatrolEquipmentComponent.generated.h"

class ACharacter;
class UPatrolSessionSubsystem;
class UCameraComponent;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class USpotLightComponent;
class UPointLightComponent;

UENUM(BlueprintType)
enum class EPatrolEquipmentAction : uint8
{
    SelectSlot,
    ToggleFlashlight,
    ToggleManualReading
};

USTRUCT(BlueprintType)
struct NIGHTATTHEMUSEUM_API FPatrolEquipmentRequest
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    int64 RequestId = 0;

    // Local equipment IDs match the hand slots until the server assigns item IDs.
    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    int32 TargetId = 0;

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    EPatrolEquipmentAction Action = EPatrolEquipmentAction::SelectSlot;

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    int64 ConnectionId = 0;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FPatrolEquipmentRequested, FPatrolEquipmentRequest, Request);

UENUM(BlueprintType)
enum class EPatrolInteractionAction : uint8
{
    Grab,
    Use,
    Drop
};

USTRUCT(BlueprintType)
struct NIGHTATTHEMUSEUM_API FPatrolInteractionRequest
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    int64 RequestId = 0;

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    int32 PlayerId = INDEX_NONE;

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    FName TargetId;

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    EPatrolInteractionAction Action = EPatrolInteractionAction::Grab;

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    int64 ConnectionId = 0;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FPatrolInteractionRequested, FPatrolInteractionRequest, Request);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FPatrolItemUsed, AActor*, Item);

UCLASS(ClassGroup=(Patrol), meta=(BlueprintSpawnableComponent))
class NIGHTATTHEMUSEUM_API UPatrolEquipmentComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UPatrolEquipmentComponent();
    virtual void BeginPlay() override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

    int32 GetHandSlot() const { return HandSlot; }
    bool IsFlashlightOn() const { return bFlashlightOn; }
    bool IsManualReadingReady() const;
    bool IsManualInUse() const { return bManualReading || ManualReadProgress > 0.f; }
    bool IsIncapacitated() const { return bIncapacitated; }
    bool HasSmallBone() const { return bCarryingBone; }
    void SetCarryingBone(bool bCarrying);
    void SetIncapacitated(bool bValue);
    void CancelPendingInput(bool bClearHeldItem);

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Patrol")
    TObjectPtr<UStaticMesh> FlashlightViewMesh;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Patrol")
    TObjectPtr<UStaticMesh> NotebookViewMesh;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Patrol", meta=(ClampMin="1"))
    float WalkSpeed = 300.f;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category="Patrol", meta=(ClampMin="1"))
    float SprintSpeed = 520.f;

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    int32 HandSlot = 1;

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    bool bFlashlightOn = true;

    UPROPERTY(BlueprintReadOnly, Category="Patrol")
    bool bSprinting = false;

    UFUNCTION(BlueprintCallable, Category="Patrol")
    void SelectHandSlot(int32 Slot);

    UFUNCTION(BlueprintCallable, Category="Patrol")
    void ToggleFlashlight();

    UFUNCTION(BlueprintPure, Category="Patrol")
    bool IsEquipmentReady() const;

    // A bound responder must resolve each request. Solo play approves immediately.
    UPROPERTY(BlueprintAssignable, Category="Patrol")
    FPatrolEquipmentRequested OnEquipmentRequest;

    UFUNCTION(BlueprintCallable, Category="Patrol")
    bool ResolveEquipmentRequest(FPatrolEquipmentRequest Request, bool bApproved);

    // Local view of the confirmed holder. Only a response can change this.
    UPROPERTY(BlueprintReadOnly, Transient, Category="Patrol")
    TObjectPtr<AActor> HeldItem;

    UPROPERTY(BlueprintAssignable, Category="Patrol")
    FPatrolInteractionRequested OnInteractionRequest;

    UPROPERTY(BlueprintAssignable, Category="Patrol")
    FPatrolItemUsed OnItemUsed;

    // DropLocation is the responder's world-space position for an approved drop.
    UFUNCTION(BlueprintCallable, Category="Patrol")
    bool ResolveInteractionRequest(FPatrolInteractionRequest Request, bool bApproved, FVector DropLocation);

    bool MatchesPendingInteraction(const FPatrolInteractionRequest& Request) const;
    static void SetItemHeld(AActor& Item, bool bHeld);

private:
    enum class EEquipmentTransition : uint8
    {
        Idle,
        Unequipping,
        Equipping
    };

    UPatrolSessionSubsystem* GetSession() const;
    int32 GetInteractionPlayerId() const;
    void RequestEquipment(int32 TargetId, EPatrolEquipmentAction Action);
    int64 NextRequestId = 1;
    int64 PendingSelectionId = 0;
    TMap<int64, FPatrolEquipmentRequest> PendingRequests;
    void RequestInteraction(EPatrolInteractionAction Action);
    FPatrolInteractionRequest PendingInteraction;
    TWeakObjectPtr<AActor> PendingTarget;
    void UpdateEquipmentTransition(float DeltaTime);
    float UpdateManualReading(float DeltaTime);
    void UpdateEquipmentView(float DeltaTime);
    void SwitchDisplayedEquipment();
    void RefreshEquipment();
    void RefreshFlashlight();
    void UpdateFlashlightIntensity(float DeltaTime);
    bool WantsFlashlightBeam() const;
    UPROPERTY(Transient) TObjectPtr<ACharacter> Character;
    UPROPERTY(Transient) TObjectPtr<UCameraComponent> Camera;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Body;
    UPROPERTY(Transient) TObjectPtr<USceneComponent> ViewRoot;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> FlashlightView;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> NotebookView;
    UPROPERTY(Transient) TObjectPtr<USpotLightComponent> FlashlightBeam;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> HandFill;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> BoneView;
    bool bCarryingBone = false;
    int32 DisplayedHandSlot = 1;
    EEquipmentTransition TransitionState = EEquipmentTransition::Idle;
    float LowerProgress = 0.f;
    bool bManualReading = false;
    bool bIncapacitated = false;
    float ManualReadProgress = 0.f;
    float BobPhase = 0.f;
    double WallRetraction = 0.0;
    double WallProximity = 0.0;
};

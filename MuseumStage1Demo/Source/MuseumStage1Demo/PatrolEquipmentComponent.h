#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "PatrolEquipmentComponent.generated.h"

class ACharacter;
class UCameraComponent;
class USceneComponent;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class USpotLightComponent;
class UPointLightComponent;

namespace PatrolGrip
{
// Measured from imported UE skin vertices through the inverse bind matrices.
// FBX import reverses Blender's local Y; using Blender coordinates floats the prop.
inline const FVector RightPalm(.311129, -9.588279, -1.501423);
inline const FVector LeftPalm(-.197142, -9.156408, -1.816034);
// Mesh-space spine pivot. Animation and geometry share the same hinge.
inline FTransform BookLeftLeaf(float Open)
{
    const FVector Spine(0, -11, 0);
    const FQuat Rotation(FVector::UpVector, FMath::DegreesToRadians(-150.f * Open));
    return FTransform(Rotation, Spine - Rotation.RotateVector(Spine));
}
inline FVector BookSupport(float Open) { return FVector(0, FMath::Lerp(-10.f, 10.f, Open), 0); }
}

UENUM(BlueprintType)
enum class EPatrolItemAction : uint8 { None, Reading };

USTRUCT(BlueprintType)
struct FPatrolEquipmentState
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadOnly) int32 Slot = 1;
    UPROPERTY(BlueprintReadOnly) bool bLightOn = true;
    UPROPERTY(BlueprintReadOnly) EPatrolItemAction Action = EPatrolItemAction::None;
    UPROPERTY() uint32 RequestId = 0;
};

UENUM(BlueprintType)
enum class EPatrolCarryPose : uint8 { None, Flashlight, Notebook };

USTRUCT(BlueprintType)
struct FPatrolWorldItem
{
    GENERATED_BODY()
    UPROPERTY(EditAnywhere) TSoftObjectPtr<UStaticMesh> Mesh;
    UPROPERTY(EditAnywhere) FName GripSocket = TEXT("hand_r");
    UPROPERTY(EditAnywhere) FTransform GripOffset = FTransform::Identity;
    UPROPERTY(EditAnywhere) bool bHasLight = false;
    UPROPERTY(EditAnywhere) TSoftObjectPtr<UStaticMesh> ReadingRightLeaf;
    UPROPERTY(EditAnywhere) TSoftObjectPtr<UStaticMesh> ReadingLeftLeaf;
    UPROPERTY(EditAnywhere) bool bSupportsReading = false;
    UPROPERTY(EditAnywhere) EPatrolCarryPose CarryPose = EPatrolCarryPose::None;
};

UCLASS(ClassGroup=(Patrol), meta=(BlueprintSpawnableComponent))
class MUSEUMSTAGE1DEMO_API UPatrolEquipmentComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UPatrolEquipmentComponent();
    virtual void BeginPlay() override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

    int32 GetHandSlot() const { return HandSlot; }
    bool IsFlashlightOn() const { return bFlashlightOn; }
    bool IsManualReadingReady() const;
    UFUNCTION(BlueprintPure, Category="Patrol") bool IsManualReading() const { return bManualReading; }
    UFUNCTION(BlueprintCallable, Category="Patrol") void SetManualReading(bool bReading);
    float GetWorldReadingProgress() const { return WorldReadProgress; }
    UStaticMeshComponent* GetBookLeftLeaf() const { return WorldBookLeftLeaf; }
    bool SupportsReading(int32 Slot) const { return IsValidSlot(Slot) && WorldItems[Slot - 1].bSupportsReading; }
    bool IsValidAction(int32 Slot, EPatrolItemAction Action) const
    { return Action == EPatrolItemAction::None || (Action == EPatrolItemAction::Reading && SupportsReading(Slot)); }
    bool IsValidSlot(int32 Slot) const { return Slot > 0 && Slot <= WorldItems.Num(); }
    const FPatrolEquipmentState& GetServerState() const { return ReplicatedEquipment; }
    UStaticMeshComponent* GetWorldItemMesh() const { return WorldItemMesh; }
    USpotLightComponent* GetWorldLight() const { return WorldLight; }
    bool HasRenderingObjects() const { return ViewRoot || WorldRoot || FlashlightBeam; }

    // Server-owned definitions: add a new prop/socket here, never accept asset paths from clients.
    UPROPERTY(EditDefaultsOnly, Category="Patrol|World") TArray<FPatrolWorldItem> WorldItems;
    UPROPERTY(EditDefaultsOnly, Category="Patrol|World", meta=(ClampMin="1")) float AimInterpolationSpeed = 16.f;
    UFUNCTION(Server, Reliable) void ServerRequestEquipment(int32 Slot, bool bLightOn, uint32 RequestId, EPatrolItemAction Action = EPatrolItemAction::None);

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

private:
    enum class EEquipmentTransition : uint8
    {
        Idle,
        Unequipping,
        Equipping
    };

    void UpdateEquipmentTransition(float DeltaTime);
    void ToggleManualReading();
    float UpdateManualReading(float DeltaTime);
    void UpdateEquipmentView(float DeltaTime);
    void SwitchDisplayedEquipment();
    void RefreshEquipment();
    void RefreshFlashlight();
    bool WantsFlashlightBeam() const;
    void RequestEquipment(int32 Slot, bool bLightOn, EPatrolItemAction Action = EPatrolItemAction::None);
    void ApplyEquipmentState(const FPatrolEquipmentState& State);
    UFUNCTION() void OnRep_Equipment();
    UFUNCTION(Client, Reliable) void ClientCorrectEquipment(FPatrolEquipmentState State, uint32 RejectedRequest);
    void CreateWorldEquipment();
    void UpdateWorldEquipment(float DeltaTime);
    UPROPERTY(ReplicatedUsing=OnRep_Equipment) FPatrolEquipmentState ReplicatedEquipment;
    UPROPERTY(Transient) TObjectPtr<USceneComponent> WorldRoot;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> WorldItemMesh;
    UPROPERTY(Transient) TObjectPtr<USpotLightComponent> WorldLight;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> WorldBookLeftLeaf;
    float WorldReadProgress = 0.f;
    int32 WorldDisplayedSlot = INDEX_NONE;
    uint32 LocalRequestId = 0;
    bool bPendingEquipmentRequest = false;
    double LastEquipmentRequestTime = 0;
    double EquipmentTokens = 8;
    UPROPERTY(Transient) TObjectPtr<ACharacter> Character;
    UPROPERTY(Transient) TObjectPtr<UCameraComponent> Camera;
    UPROPERTY(Transient) TObjectPtr<USkeletalMeshComponent> Body;
    UPROPERTY(Transient) TObjectPtr<USceneComponent> ViewRoot;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> FlashlightView;
    UPROPERTY(Transient) TObjectPtr<UStaticMeshComponent> NotebookView;
    UPROPERTY(Transient) TObjectPtr<USpotLightComponent> FlashlightBeam;
    UPROPERTY(Transient) TObjectPtr<UPointLightComponent> HandFill;
    int32 DisplayedHandSlot = 1;
    EEquipmentTransition TransitionState = EEquipmentTransition::Idle;
    float LowerProgress = 0.f;
    bool bManualReading = false;
    float ManualReadProgress = 0.f;
    float BobPhase = 0.f;
    double WallRetraction = 0.0;
    double WallProximity = 0.0;
};

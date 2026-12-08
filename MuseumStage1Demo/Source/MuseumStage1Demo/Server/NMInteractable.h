#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NMInteractable.generated.h"

class ANMCharacter;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class ENMInteractionKind : uint8 { Door, Shutter, Item };

USTRUCT(BlueprintType)
struct FNMObjectState
{
    GENERATED_BODY()
    UPROPERTY(BlueprintReadOnly) bool bOpen = false;
    UPROPERTY(BlueprintReadOnly) TObjectPtr<ANMCharacter> Holder = nullptr;
    UPROPERTY(BlueprintReadOnly) int32 Revision = 0;
};

// Derive a Blueprint to supply artwork; all state transitions remain on the server.
UCLASS(Blueprintable)
class MUSEUMSTAGE1DEMO_API ANMInteractable : public AActor
{
    GENERATED_BODY()
public:
    ANMInteractable();
    virtual void BeginPlay() override;
    virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& Out) const override;
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly) TObjectPtr<UStaticMeshComponent> Mesh;
    UPROPERTY(EditAnywhere, Replicated, BlueprintReadOnly, Category="Interaction") ENMInteractionKind Kind = ENMInteractionKind::Door;
    UPROPERTY(ReplicatedUsing=OnRep_State, BlueprintReadOnly, Category="Interaction") FNMObjectState State;
    UPROPERTY(EditAnywhere, Category="Interaction", meta=(ClampMin="50", ClampMax="300")) float UseDistance = 235.f;
    bool CanInteract(const ANMCharacter* Character) const;
    bool TryInteract(ANMCharacter* Character);
    bool Drop(ANMCharacter* Character, bool bDisconnect = false);
    UFUNCTION(BlueprintImplementableEvent, Category="Interaction") void StateChanged();
private:
    UFUNCTION() void OnRep_State();
    void ApplyState();
    void CommitState();
    double LastToggle = -100.0;
};

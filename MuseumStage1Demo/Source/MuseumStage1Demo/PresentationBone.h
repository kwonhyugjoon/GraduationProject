#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PresentationBone.generated.h"

class SWidget;
class UStaticMeshComponent;

UENUM()
enum class EPresentationBoneState : uint8
{
    Hidden,
    Carried,
    Returned
};

UCLASS()
class MUSEUMSTAGE1DEMO_API APresentationBone : public AActor
{
    GENERATED_BODY()

public:
    APresentationBone();
    void BeginPlay() override;
    void EndPlay(EEndPlayReason::Type Reason) override;
    void Tick(float DeltaSeconds) override;

    UPROPERTY(VisibleAnywhere, Category="Presentation")
    TObjectPtr<UStaticMeshComponent> Bone;

    UPROPERTY(EditAnywhere, Category="Presentation")
    FVector ReturnPosition = FVector::ZeroVector;

    UPROPERTY(VisibleInstanceOnly, Category="Presentation")
    EPresentationBoneState State = EPresentationBoneState::Hidden;

private:
    FText ObjectiveText() const;
    FText InteractionText() const;

    TSharedPtr<SWidget> ObjectiveOverlay;
    bool bCanInteract = false;
};

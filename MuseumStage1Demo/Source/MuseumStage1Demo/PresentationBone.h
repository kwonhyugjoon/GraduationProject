#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PresentationBone.generated.h"

class ATyrannoPursuer;
class SWidget;
class UStaticMeshComponent;

UENUM()
enum class EPresentationBoneState : uint8
{
    Hidden,
    Carried,
    Dropped,
    Restoring,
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
    bool DropBone(APlayerController* Player);
    FText ObjectiveText() const;
    FText InteractionText() const;

    TSharedPtr<SWidget> ObjectiveOverlay;
    TWeakObjectPtr<ATyrannoPursuer> Tyranno;
    float RestoreDelay = 0.f;
    float DropNoticeTime = 0.f;
    bool bClearCradle = true;
    bool bCanInteract = false;
};

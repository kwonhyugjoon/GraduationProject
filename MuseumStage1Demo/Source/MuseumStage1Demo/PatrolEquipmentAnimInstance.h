#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "PatrolEquipmentAnimInstance.generated.h"

// Post process only: the team's locomotion AnimBP still supplies the input pose.
UCLASS(Transient, Blueprintable)
class MUSEUMSTAGE1DEMO_API UPatrolEquipmentAnimInstance : public UAnimInstance
{
    GENERATED_BODY()
public:
    UPROPERTY(BlueprintReadOnly, Category="Equipment Pose") float AimPitch = 0;
    UPROPERTY(BlueprintReadOnly, Category="Equipment Pose") float AimYaw = 0;
    UPROPERTY(BlueprintReadOnly, Category="Equipment Pose") float FlashlightWeight = 0;
    UPROPERTY(BlueprintReadOnly, Category="Equipment Pose") float NotebookWeight = 0;
    UPROPERTY(BlueprintReadOnly, Category="Equipment Pose") float ReadingWeight = 0;
protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override;
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override;
};

#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "PatrolAppearanceComponent.generated.h"

class UMaterialInterface;
class SWidget;

UCLASS(ClassGroup=(Patrol), meta=(BlueprintSpawnableComponent))
class NIGHTATTHEMUSEUM_API UPatrolAppearanceComponent : public UActorComponent
{
    GENERATED_BODY()

public:
    UPatrolAppearanceComponent();
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

    UPROPERTY(EditAnywhere, Category="Uniform")
    TObjectPtr<UMaterialInterface> TintMaterial;

    UFUNCTION(BlueprintCallable, Category="Uniform")
    void SetPaletteIndex(int32 Region, int32 Choice);

    UFUNCTION(BlueprintPure, Category="Uniform")
    int32 GetPaletteIndex(int32 Region) const;

    UFUNCTION(BlueprintPure, Category="Uniform")
    bool IsPickerOpen() const;

private:
    void OpenPicker();
    void ClosePicker();
    void ApplyAppearance();
    void LoadAppearance();
    void SaveAppearance() const;
    void ResetAppearance();

    int32 PaletteChoices[4] = {};
    bool bInitialized = false;
    TSharedPtr<SWidget> Picker;
};

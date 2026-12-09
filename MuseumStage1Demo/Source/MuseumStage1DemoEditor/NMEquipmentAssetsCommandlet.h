#pragma once
#include "CoreMinimal.h"
#include "Commandlets/Commandlet.h"
#include "NMEquipmentAssetsCommandlet.generated.h"

// Generates only the server-owned post-process asset; never edits team AnimBPs.
UCLASS()
class UNMEquipmentAssetsCommandlet : public UCommandlet
{
    GENERATED_BODY()
public:
    virtual int32 Main(const FString& Params) override;
};

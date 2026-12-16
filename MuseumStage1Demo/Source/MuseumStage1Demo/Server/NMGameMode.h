#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "NMGameMode.generated.h"

DECLARE_LOG_CATEGORY_EXTERN(LogMuseumServer, Log, All);
class ANMPlayerController;
class ANMInteractable;

UCLASS()
class MUSEUMSTAGE1DEMO_API ANMGameMode : public AGameModeBase
{
    GENERATED_BODY()
public:
    ANMGameMode();
    static constexpr int32 Capacity = 3;
    virtual void BeginPlay() override;
    virtual void PreLogin(const FString& Options, const FString& Address, const FUniqueNetIdRepl& UniqueId, FString& Error) override;
    virtual APlayerController* Login(UPlayer* Player, ENetRole Role, const FString& Portal, const FString& Options, const FUniqueNetIdRepl& UniqueId, FString& Error) override;
    virtual void PostLogin(APlayerController* Player) override;
    virtual void Logout(AController* Player) override;
    virtual void Tick(float DeltaSeconds) override;
    virtual bool AllowCheats(APlayerController* Player) override { return false; }
    int32 ConnectedCount() const;
    void BroadcastChat(ANMPlayerController* Sender, const FString& Text);
private:
    int32 NextPlayerNumber = 1;
    int32 ChatSequence = 0;
    // Development-only integration probe. No client can enable this on a running server.
    void TickNetworkProbe();
    void TickEquipmentProbe();
    void TickManualProbe();
    int32 ProbePhase = 0;
    double ProbeDeadline = 0;
    double ProbeSettleDeadline = 0;
    bool bProbeFailed = false;
    void ProbeCheck(bool bCondition, const TCHAR* Name);
    UPROPERTY() TArray<TObjectPtr<ANMInteractable>> Fixtures;
    TArray<TWeakObjectPtr<ANMPlayerController>> ProbePlayers;
    TArray<FVector> ProbeStartPositions;
};

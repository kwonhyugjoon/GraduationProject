#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "NMPlayerController.generated.h"

class ANMInteractable;
class SEditableTextBox;
class STextBlock;
class SWidget;
class ACameraActor;

USTRUCT()
struct FNMChatMessage
{
    GENERATED_BODY()
    UPROPERTY() int32 Sequence = 0;
    UPROPERTY() int32 SenderId = 0;
    UPROPERTY() FString Sender;
    UPROPERTY() FString Text;
};

// Public so the same policy is exercised by automation and the RPC entry point.
namespace NMChat
{
    constexpr int32 MaxLength = 200;
    bool Validate(const FString& Raw, FString& Clean);
}

UCLASS()
class MUSEUMSTAGE1DEMO_API ANMPlayerController : public APlayerController
{
    GENERATED_BODY()
public:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;
    virtual void Tick(float DeltaSeconds) override;
    void InteractFocused();
    void OpenChat();
    UFUNCTION(Server, Reliable) void ServerInteract(ANMInteractable* Target);
    UFUNCTION(Server, Reliable) void ServerDropItem();
    UFUNCTION(Server, Reliable, WithValidation) void ServerSendChat(const FString& Raw);
    UFUNCTION(Client, Reliable) void ClientReceiveChat(const FNMChatMessage& Message);
    UFUNCTION(Client, Reliable) void ClientNotice(const FString& Notice);

    // Only acts in a non-Shipping, explicitly opted-in network test process.
    UFUNCTION(Client, Reliable) void ClientProbe(int32 Command, ANMInteractable* Target);
    UFUNCTION(Server, Reliable) void ServerProbeResult(int32 Command, bool bPassed);
    UFUNCTION(Client, Reliable) void ClientEquipmentProbe(int32 Command);
    bool bProbeReady = false;
    TMap<int32, bool> ProbeResults;
    int32 AcceptedChatCount = 0;
private:
    bool ConsumeInteraction();
    void CloseChat();
    void RefreshChat();
    double NextInteraction = 0;
    double LastChatTime = 0;
    double ChatTokens = 4;
    TArray<FString> ChatLines;
    TSet<FString> ProbeMessages;
    TSharedPtr<SWidget> ChatPanel;
    TSharedPtr<SEditableTextBox> ChatInput;
    TSharedPtr<STextBlock> ChatHistory;
    bool bChatOpen = false;
    double ProbeMoveUntil = 0;
    int32 ProbeMoveMode = 0;
    TMap<TWeakObjectPtr<AActor>, FVector> ProbeFootPositions;
    TMap<TWeakObjectPtr<AActor>, uint8> ProbeMovementObservations;
    void TickEquipmentObservation();
    TSet<TWeakObjectPtr<AActor>> EquipmentInterpolationSeen;
    TWeakObjectPtr<ACameraActor> EquipmentTestCamera;
    TMap<TWeakObjectPtr<AActor>, FVector> EquipmentLevelHands;
    TMap<TWeakObjectPtr<AActor>, FQuat> EquipmentLevelHeads;
    double EquipmentMoveUntil = 0;
    TSet<TWeakObjectPtr<AActor>> ManualBlendSeen;
    FVector ManualMoveStart = FVector::ZeroVector;
};

#include "NMGameMode.h"
#include "NMCharacter.h"
#include "NMInteractable.h"
#include "NMPlayerController.h"
#include "Engine/World.h"
#include "GameFramework/GameSession.h"
#include "GameFramework/PlayerState.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

DEFINE_LOG_CATEGORY(LogMuseumServer);

ANMGameMode::ANMGameMode()
{
    DefaultPawnClass = ANMCharacter::StaticClass();
    PlayerControllerClass = ANMPlayerController::StaticClass();
    PrimaryActorTick.bCanEverTick = true;
    bUseSeamlessTravel = false;
    bPauseable = false;
}

void ANMGameMode::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_ListenServer)
    {
        UE_LOG(LogMuseumServer, Fatal, TEXT("Listen Server is unsupported. Start a dedicated server with -server."));
        return;
    }
    if (GameSession) GameSession->MaxPlayers = Capacity;
    UE_LOG(LogMuseumServer, Display, TEXT("SERVER_STARTED dedicated=%d capacity=%d map=%s"), GetNetMode() == NM_DedicatedServer, Capacity, *GetWorld()->GetMapName());
    // Fixtures are local to the NEW test map. Existing game maps and placed assets are untouched.
    if (GetWorld()->GetMapName().EndsWith(TEXT("L_ServerTest")))
    {
        const FVector Positions[] = {FVector(150, 0, 110), FVector(150, 400, 110), FVector(100, -130, 30), FVector(2000, 0, 30)};
        const ENMInteractionKind Kinds[] = {ENMInteractionKind::Door, ENMInteractionKind::Shutter, ENMInteractionKind::Item, ENMInteractionKind::Item};
        for (int32 Index = 0; Index < 4; ++Index)
        {
            FActorSpawnParameters Params;
            Params.Name = FName(*FString::Printf(TEXT("NMFixture%d"), Index));
            ANMInteractable* Object = GetWorld()->SpawnActor<ANMInteractable>(Positions[Index], FRotator::ZeroRotator, Params);
            Object->Kind = Kinds[Index];
            Object->SetActorScale3D(Index < 2 ? FVector(.2, 1.2, 2) : FVector(.35));
            Fixtures.Add(Object);
        }
    }
}

int32 ANMGameMode::ConnectedCount() const
{
    // Includes controllers already allocated by Login, closing the concurrent PreLogin race.
    int32 Count = 0;
    for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
        if (IsValid(It->Get()) && !It->Get()->IsActorBeingDestroyed()) ++Count;
    return Count;
}

void ANMGameMode::PreLogin(const FString& Options, const FString& Address, const FUniqueNetIdRepl& Id, FString& Error)
{
    Super::PreLogin(Options, Address, Id, Error);
    if (ConnectedCount() >= Capacity) Error = TEXT("SERVER_FULL");
    if (!Error.IsEmpty()) UE_LOG(LogMuseumServer, Warning, TEXT("LOGIN_REJECT reason=%s"), *Error);
}

APlayerController* ANMGameMode::Login(UPlayer* Player, ENetRole InRemoteRole, const FString& Portal, const FString& Options, const FUniqueNetIdRepl& Id, FString& Error)
{
    if (ConnectedCount() >= Capacity) { Error = TEXT("SERVER_FULL"); UE_LOG(LogMuseumServer, Warning, TEXT("LOGIN_REJECT reason=SERVER_FULL")); return nullptr; }
    return Super::Login(Player, InRemoteRole, Portal, Options, Id, Error);
}

void ANMGameMode::PostLogin(APlayerController* Player)
{
    Super::PostLogin(Player);
    if (Player->PlayerState) Player->PlayerState->SetPlayerName(FString::Printf(TEXT("경비원-%d"), NextPlayerNumber++));
    UE_LOG(LogMuseumServer, Display, TEXT("PLAYER_JOIN count=%d id=%d"), ConnectedCount(), Player->PlayerState ? Player->PlayerState->GetPlayerId() : -1);
}

void ANMGameMode::Logout(AController* Player)
{
    if (auto* Character = Cast<ANMCharacter>(Player->GetPawn()))
        if (IsValid(Character->HeldItem)) Character->HeldItem->Drop(Character, true);
    UE_LOG(LogMuseumServer, Display, TEXT("PLAYER_LEAVE id=%d"), Player->PlayerState ? Player->PlayerState->GetPlayerId() : -1);
    Super::Logout(Player);
}

void ANMGameMode::BroadcastChat(ANMPlayerController* Sender, const FString& Text)
{
    if (!Sender || !Sender->PlayerState) return;
    FNMChatMessage Message;
    Message.Sequence = ++ChatSequence;
    Message.SenderId = Sender->PlayerState->GetPlayerId();
    Message.Sender = Sender->PlayerState->GetPlayerName();
    Message.Text = Text;
    ++Sender->AcceptedChatCount;
    for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
        if (auto* PC = Cast<ANMPlayerController>(It->Get())) PC->ClientReceiveChat(Message);
    // Do not persist users' message bodies in production server logs.
    UE_LOG(LogMuseumServer, Log, TEXT("CHAT_ACCEPT seq=%d sender=%d length=%d"), Message.Sequence, Message.SenderId, Text.Len());
}

void ANMGameMode::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
#if !UE_BUILD_SHIPPING
    if (GetNetMode() == NM_DedicatedServer && FParse::Param(FCommandLine::Get(), TEXT("NMNetTest")))
    {
        if (FParse::Param(FCommandLine::Get(), TEXT("NMManualTest"))) TickManualProbe();
        else if (FParse::Param(FCommandLine::Get(), TEXT("NMEquipmentTest"))) TickEquipmentProbe();
        else TickNetworkProbe();
    }
#endif
}

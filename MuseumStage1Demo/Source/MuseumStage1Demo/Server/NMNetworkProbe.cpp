#include "NMGameMode.h"
#include "NMCharacter.h"
#include "NMInteractable.h"
#include "NMPlayerController.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"

void ANMGameMode::ProbeCheck(bool bCondition, const TCHAR* Name)
{
    bProbeFailed |= !bCondition;
    UE_LOG(LogMuseumServer, Display, TEXT("NETCHECK %s %s"), bCondition ? TEXT("PASS") : TEXT("FAIL"), Name);
}

void ANMGameMode::TickNetworkProbe()
{
#if !UE_BUILD_SHIPPING
    if (Fixtures.Num() != 4 || ProbePhase >= 100) return;
    const double Now = GetWorld()->GetTimeSeconds();
    TArray<ANMPlayerController*> Players;
    for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
        if (auto* PC = Cast<ANMPlayerController>(It->Get()); PC && PC->bProbeReady && PC->GetPawn()) Players.Add(PC);
    auto CheckResults = [&](int32 Command, const TCHAR* Name)
    {
        bool bPassed = Players.Num() == 3;
        for (auto* PC : Players) bPassed &= PC->ProbeResults.FindRef(Command);
        ProbeCheck(bPassed, Name);
    };
    auto Place = [&](int32 Index, FVector Position)
    {
        if (Players.IsValidIndex(Index))
        {
            auto* Character = CastChecked<ANMCharacter>(Players[Index]->GetPawn());
            Character->GetCharacterMovement()->StopMovementImmediately();
            Character->TeleportTo(Position, FRotator::ZeroRotator, false, true);
            Players[Index]->SetControlRotation(FRotator::ZeroRotator);
        }
    };
    auto SendAll = [&](int32 Command, ANMInteractable* Target = nullptr) { for (auto* PC : Players) PC->ClientProbe(Command, Target); };
    auto MovementFinished = [&](int32 Command)
    {
        bool bDone = Players.Num() == 3;
        for (auto* PC : Players) bDone &= PC->ProbeResults.FindRef(Command);
        if (!bDone && Now < ProbeDeadline + 10) return false;
        if (!bDone) ProbeCheck(false, TEXT("movement_completion_timeout"));
        // A reliable completion response can arrive before the last unreliable packed move.
        // Give the server one second to drain those moves before measuring displacement.
        if (ProbeSettleDeadline == 0) { ProbeSettleDeadline = Now + 1; return false; }
        if (Now < ProbeSettleDeadline) return false;
        ProbeSettleDeadline = 0;
        return true;
    };
    if (ProbePhase == 0)
    {
        if (Players.Num() != 2) return;
        Place(0, FVector(-20, -75, 95)); Place(1, FVector(-20, 25, 95));
        Players[0]->ClientProbe(1, Fixtures[3]);
        ProbeDeadline = Now + 2; ProbePhase = 1;
        return;
    }
    if (Now < ProbeDeadline) return;
    switch (ProbePhase)
    {
    case 1:
        ProbeCheck(Fixtures[3]->State.Revision == 0, TEXT("distance_rejected"));
        ProbeCheck(Players.Num() == 2 && Fixtures[2]->CanInteract(CastChecked<ANMCharacter>(Players[0]->GetPawn()))
            && Fixtures[2]->CanInteract(CastChecked<ANMCharacter>(Players[1]->GetPawn())), TEXT("both_contenders_in_range_and_sight"));
        SendAll(1, Fixtures[2]);
        ProbeDeadline = Now + 2; ++ProbePhase; break;
    case 2:
    {
        int32 Holders = 0;
        for (auto* PC : Players) if (CastChecked<ANMCharacter>(PC->GetPawn())->HeldItem == Fixtures[2]) ++Holders;
        ProbeCheck(Holders == 1 && Fixtures[2]->State.Holder && Fixtures[2]->State.Revision == 1, TEXT("concurrent_item_single_owner"));
        SendAll(10, Fixtures[2]);
        Players[0]->ClientProbe(1, Fixtures[0]);
        ProbeDeadline = Now + 2; ++ProbePhase; break;
    }
    case 3:
        ProbeCheck(Fixtures[0]->State.bOpen, TEXT("door_open"));
        UE_LOG(LogMuseumServer, Display, TEXT("READY_LATE_JOIN"));
        ProbeDeadline = Now; ++ProbePhase; break;
    case 4:
        if (Players.Num() != 3) return;
        ProbePlayers.Reset();
        for (auto* PC : Players) ProbePlayers.Add(PC);
        ProbeDeadline = Now + 3; ++ProbePhase; break;
    case 5:
        SendAll(7, Fixtures[0]); SendAll(10, Fixtures[2]); SendAll(3);
        ProbeDeadline = Now + 3; ++ProbePhase; break;
    case 6:
        CheckResults(7, TEXT("three_clients_late_join_door"));
        CheckResults(10, TEXT("item_owner_replicated_all_clients"));
        SendAll(8);
        Players[0]->ClientProbe(4, nullptr);
        ProbeDeadline = Now + 3; ++ProbePhase; break;
    case 7:
        CheckResults(8, TEXT("chat_received_all_clients"));
        ProbeCheck(Players[0]->AcceptedChatCount <= 5, TEXT("chat_input_and_rate_limit"));
        ProbeStartPositions.Reset();
        for (int32 Index = 0; Index < Players.Num(); ++Index)
        {
            Place(Index, FVector(-1400, 800 + Index * 200, 95));
            ProbeStartPositions.Add(Players[Index]->GetPawn()->GetActorLocation());
        }
        // Allow the authoritative teleport to arrive before autonomous movement.
        ProbeDeadline = Now + 2; ++ProbePhase; break;
    case 8:
        for (auto* PC : Players) PC->ProbeResults.Remove(5);
        SendAll(5); ProbeDeadline = Now + 3; ++ProbePhase; break;
    case 9:
        if (!MovementFinished(5)) return;
        for (int32 Index = 0; Index < Players.Num(); ++Index)
        {
            const float Travel = FVector::Dist2D(ProbeStartPositions[Index], Players[Index]->GetPawn()->GetActorLocation());
            UE_LOG(LogMuseumServer, Display, TEXT("PROBE_TRAVEL walk player=%d cm=%.2f"), Index, Travel);
            ProbeCheck(Travel > 200 && Travel < 900, TEXT("walk_authoritative_displacement"));
            ProbeCheck(FMath::Abs(FRotator::NormalizeAxis(Players[Index]->GetPawn()->GetActorRotation().Yaw - 90.f)) < 5.f, TEXT("rotation_authoritative"));
            ProbeStartPositions[Index] = Players[Index]->GetPawn()->GetActorLocation();
        }
        for (auto* PC : Players) PC->ProbeResults.Remove(6);
        SendAll(6); ProbeDeadline = Now + 3; ++ProbePhase; break;
    case 10:
        if (!MovementFinished(6)) return;
        for (int32 Index = 0; Index < Players.Num(); ++Index)
        {
            const float Travel = FVector::Dist2D(ProbeStartPositions[Index], Players[Index]->GetPawn()->GetActorLocation());
            UE_LOG(LogMuseumServer, Display, TEXT("PROBE_TRAVEL sprint player=%d cm=%.2f"), Index, Travel);
            ProbeCheck(Travel > 650 && Travel < 1350, TEXT("sprint_authoritative_displacement"));
            ProbeCheck(!CastChecked<ANMCharacter>(Players[Index]->GetPawn())->bSprinting, TEXT("sprint_released_on_server"));
            if (CastChecked<ANMCharacter>(Players[Index]->GetPawn())->HeldItem) Players[Index]->ClientProbe(2, nullptr);
        }
        SendAll(9); ProbeDeadline = Now + 2; ++ProbePhase; break;
    case 11:
        CheckResults(9, TEXT("remote_movement_animation_instance_and_jump"));
        ProbeCheck(!Fixtures[2]->State.Holder && Fixtures[2]->State.Revision == 2, TEXT("drop_item"));
        Place(0, FVector(-20, 400, 95));
        ProbeDeadline = Now + 2; ++ProbePhase; break;
    case 12:
        Players[0]->ClientProbe(1, Fixtures[1]);
        ProbeDeadline = Now + 2; ++ProbePhase; break;
    case 13:
        ProbeCheck(Fixtures[1]->State.bOpen, TEXT("shutter_open"));
        SendAll(12, Fixtures[1]);
        Place(0, FVector(-20, 0, 95));
        ProbeDeadline = Now + 2; ++ProbePhase; break;
    case 14:
        Players[0]->ClientProbe(1, Fixtures[0]);
        ProbeDeadline = Now + 2; ++ProbePhase; break;
    case 15:
        ProbeCheck(!Fixtures[0]->State.bOpen, TEXT("door_close"));
        SendAll(11, Fixtures[0]);
        // Third client picks up the dropped item before its process is terminated.
        Place(2, Fixtures[2]->GetActorLocation() + FVector(-100, 0, 70));
        ProbeDeadline = Now + 2; ++ProbePhase; break;
    case 16:
        Players[2]->ClientProbe(1, Fixtures[2]);
        ProbeDeadline = Now + 2; ++ProbePhase; break;
    case 17:
        CheckResults(11, TEXT("door_close_replicated"));
        CheckResults(12, TEXT("shutter_replicated"));
        ProbeCheck(Fixtures[2]->State.Holder == Players[2]->GetPawn(), TEXT("disconnect_client_holds_item"));
        UE_LOG(LogMuseumServer, Display, TEXT("READY_CAPACITY_AND_DISCONNECT"));
        ProbeDeadline = Now; ++ProbePhase; break;
    case 18:
        if (Players.Num() != 2 || ConnectedCount() != 2) return;
        ProbeCheck(!Fixtures[2]->State.Holder, TEXT("disconnect_releases_item"));
        ProbeStartPositions.Reset();
        for (auto* PC : Players) ProbeStartPositions.Add(PC->GetPawn()->GetActorLocation());
        SendAll(5); SendAll(3);
        ProbeDeadline = Now + 3; ++ProbePhase; break;
    case 19:
        ProbeCheck(ConnectedCount() == 2, TEXT("server_survives_disconnect"));
        for (int32 Index = 0; Index < Players.Num(); ++Index)
            ProbeCheck(FVector::Dist2D(ProbeStartPositions[Index], Players[Index]->GetPawn()->GetActorLocation()) > 100, TEXT("survivor_can_move"));
        UE_LOG(LogMuseumServer, Display, TEXT("NETWORK_SUITE_%s"), bProbeFailed ? TEXT("FAILED") : TEXT("PASSED"));
        ProbePhase = 100;
        break;
    default: break;
    }
#endif
}

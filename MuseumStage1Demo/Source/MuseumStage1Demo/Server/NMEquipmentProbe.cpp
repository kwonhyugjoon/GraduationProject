#include "NMGameMode.h"
#include "NMCharacter.h"
#include "NMPlayerController.h"
#include "../PatrolEquipmentComponent.h"
#include "../PatrolEquipmentAnimInstance.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GenericPlatform/GenericPlatformInputDeviceMapper.h"
#include "InputKeyEventArgs.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Materials/MaterialInterface.h"
#include "TimerManager.h"
#include "UnrealClient.h"

void ANMGameMode::TickEquipmentProbe()
{
#if !UE_BUILD_SHIPPING
    if (ProbePhase >= 100) return;
    TArray<ANMPlayerController*> Players;
    for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
        if (auto* PC = Cast<ANMPlayerController>(It->Get()); PC && PC->bProbeReady && Cast<ANMCharacter>(PC->GetPawn())) Players.Add(PC);
    const double Now = GetWorld()->GetTimeSeconds();
    if (Now < ProbeDeadline) return;
    auto Send = [&](int32 Command) { for (auto* PC : Players) PC->ClientEquipmentProbe(Command); };
    auto Check = [&](int32 Command, const TCHAR* Label)
    {
        bool bPass = Players.Num() == 3;
        for (auto* PC : Players) bPass &= PC->ProbeResults.FindRef(Command);
        ProbeCheck(bPass, Label);
    };
    auto Place = [&]
    {
        for (int32 Index = 0; Index < Players.Num(); ++Index)
        {
            auto* Pawn = CastChecked<ANMCharacter>(Players[Index]->GetPawn());
            Pawn->GetCharacterMovement()->StopMovementImmediately();
            Pawn->TeleportTo(FVector(-400 + Index * 240, -2450, 94), FRotator(0, -90, 0), false, true);
        }
    };
    auto CheckHeadless = [&]
    {
        bool bPass = !Players.IsEmpty();
        for (auto* PC : Players)
        {
            const auto* Pawn = CastChecked<ANMCharacter>(PC->GetPawn());
            bPass &= !Pawn->Equipment->HasRenderingObjects() && !Pawn->GetMesh()->GetPostProcessInstance();
            TArray<USkeletalMeshComponent*> Bodies; Pawn->GetComponents(Bodies);
            for (const auto* Body : Bodies) bPass &= Body->bPauseAnims && !Body->IsComponentTickEnabled();
        }
        ProbeCheck(bPass, TEXT("equipment_server_no_render_objects"));
    };
    switch (ProbePhase)
    {
    case 0:
        if (Players.Num() != 2) return;
        Place(); Send(100); break;
    case 1: CheckHeadless(); Send(101); break;
    case 2:
        Send(108);
        UE_LOG(LogMuseumServer, Display, TEXT("READY_EQUIPMENT_LATE_JOIN"));
        break;
    case 3:
        if (Players.Num() != 3) return;
        Place(); Send(126); break;
    case 4: Check(126, TEXT("equipment_late_join_current_state")); Send(100); break;
    case 5: Send(107); Send(127); break;
    case 6: Check(107, TEXT("equipment_flashlight_mesh_socket_light_and_owner_visibility")); Send(101); break;
    case 7: Send(108); break;
    case 8: Check(108, TEXT("equipment_off_replicated_all_clients")); Send(100); Send(105); break;
    case 9: Send(111); break;
    case 10: Check(111, TEXT("equipment_upward_aim_and_interpolation")); Send(106); break;
    case 11: Send(112); break;
    case 12: Check(112, TEXT("equipment_downward_aim")); Send(103); break;
    case 13: Send(109); Send(115); break;
    case 14: Check(109, TEXT("equipment_notebook_mesh_and_light_removed")); Send(113); break;
    case 15: Check(113, TEXT("equipment_first_person_manual_input_preserved")); Send(104); break;
    case 16: Send(110); Send(114); break;
    case 17:
        Check(110, TEXT("equipment_empty_hides_mesh_and_light"));
        for (auto* PC : Players) ProbeCheck(CastChecked<ANMCharacter>(PC->GetPawn())->Equipment->GetServerState().Slot == 3, TEXT("equipment_server_rejects_invalid_slot"));
        Send(110); break;
    case 18: Check(110, TEXT("equipment_owner_corrected_after_rejection")); Send(100); Send(120); break;
    case 19: Send(121); break;
    case 20: Send(101); break;
    case 21: Send(122); break;
    case 22: Send(130); Send(105); break;
    case 23: Send(123); break;
    case 24: Send(103); break;
    case 25: Send(124); break;
    case 26: Send(104); break;
    case 27: Send(125); break;
    case 28:
        CheckHeadless(); Send(100); Send(131); break;
    case 29: Send(135); Send(128); break;
    case 30: Check(135, TEXT("pose_level_grip_and_arm")); Send(105); break;
    case 31: Send(136); Send(123); break;
    case 32: Check(136, TEXT("pose_up_hand_head_spine")); Send(106); break;
    case 33: Send(137); Send(134); break;
    case 34: Check(137, TEXT("pose_down_hand_head_spine")); Send(103); break;
    case 35: Send(138); Send(124); break;
    case 36: Check(138, TEXT("pose_notebook_both_hands")); Send(104); break;
    case 37: Send(139); Send(125); break;
    case 38:
        Check(139, TEXT("pose_empty_returns_to_locomotion"));
        // Settle the replicated equip transition before measuring a held pose
        // during walking. Packet loss can legitimately delay the visual blend.
        Place(); Send(100); Send(131); Send(140); break;
    case 39:
        Send(141);
        ++ProbePhase; ProbeDeadline = Now + 1.4; return;
    case 40: Send(144); break;
    case 41:
        Check(144, TEXT("pose_walk_with_equipment")); Place(); Send(142);
        ++ProbePhase; ProbeDeadline = Now + 1.4; return;
    case 42: Send(145); break;
    case 43: Check(145, TEXT("pose_run_with_equipment")); Place(); Send(100); Send(131); break;
    case 44: Send(148); Send(147); break;
    case 45: Check(148, TEXT("pose_shadow_and_light_configuration")); CheckHeadless(); Send(149); break;
    case 46:
    {
        int32 Observer = 0;
        for (int32 I = 0; I < Players.Num(); ++I) if (Players[I]->ProbeResults.FindRef(149)) Observer = I;
        for (int32 SceneRole = 0; SceneRole < 3; ++SceneRole)
        {
            auto* PC = Players[(Observer + SceneRole) % 3];
            const FVector Positions[] = { FVector(800, -2450, 94), FVector(350, -2450, 94), FVector(450, -2780, 94) };
            CastChecked<ANMCharacter>(PC->GetPawn())->TeleportTo(Positions[SceneRole], FRotator(0, SceneRole == 2 ? 90 : -90, 0), false, true);
            PC->ClientEquipmentProbe(150 + SceneRole);
        }
        Send(146); break;
    }
    case 47: Send(147); break;
    case 48: Send(101); break;
    case 49: Send(154); break;
    case 50: Send(155); break;
    case 51: Send(156); break;
    case 52: Place(); Send(100); Send(157); Send(140); break;
    case 53: Send(160); break;
    case 54: Send(158); break;
    case 55: Send(161); break;
    case 56:
        Check(160, TEXT("pose_extreme_up_aim")); Check(161, TEXT("pose_extreme_down_aim"));
        UE_LOG(LogMuseumServer, Display, TEXT("EQUIPMENT_SUITE_%s"), bProbeFailed ? TEXT("FAILED") : TEXT("PASSED"));
        ProbePhase = 100;
        return;
    default: return;
    }
    ++ProbePhase;
    ProbeDeadline = Now + 3;
#endif
}

// A separate scenario keeps late-join reading and actual movement rejection
// independent from the existing flashlight regression suite.
void ANMGameMode::TickManualProbe()
{
#if !UE_BUILD_SHIPPING
    if (ProbePhase >= 100) return;
    TArray<ANMPlayerController*> Players;
    for (auto It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
        if (auto* PC = Cast<ANMPlayerController>(It->Get()); PC && PC->bProbeReady && Cast<ANMCharacter>(PC->GetPawn())) Players.Add(PC);
    const double Now = GetWorld()->GetTimeSeconds();
    if (Now < ProbeDeadline) return;
    auto Send = [&](int32 Command) { for (auto* PC : Players) PC->ClientEquipmentProbe(Command); };
    auto Check = [&](int32 Command, const TCHAR* Name)
    {
        bool bPass = Players.Num() == 3;
        for (auto* PC : Players) bPass &= PC->ProbeResults.FindRef(Command);
        ProbeCheck(bPass, Name);
    };
    switch (ProbePhase)
    {
    case 0:
        if (Players.Num() != 2) return;
        for (int32 I = 0; I < Players.Num(); ++I)
            Players[I]->GetPawn()->TeleportTo(FVector(-400 + I * 240, -2450, 94), FRotator(0, -90, 0), false, true);
        Send(200); break;
    case 1: Send(201); break;
    case 2:
        for (auto* PC : Players) ProbeCheck(CastChecked<ANMCharacter>(PC->GetPawn())->Equipment->IsManualReading(), TEXT("manual_server_stores_reading"));
        UE_LOG(LogMuseumServer, Display, TEXT("READY_MANUAL_LATE_JOIN")); break;
    case 3:
        if (Players.Num() != 3) return;
        break;
    case 4: Send(202); break;
    case 5: Check(202, TEXT("manual_late_join_current_reading")); Send(200); break;
    case 6: Send(203); Send(210); break;
    case 7: Check(203, TEXT("manual_closed_carry_two_hands")); Send(201); break;
    case 8: Send(204); Send(211); break;
    case 9: Check(204, TEXT("manual_reading_mesh_hands_head_and_ui")); Send(218); Send(205); break;
    case 10:
        Send(206);
        for (auto* PC : Players)
        {
            const auto* Pawn = CastChecked<ANMCharacter>(PC->GetPawn());
            ProbeCheck(Pawn->Equipment->IsManualReading() && Pawn->GetVelocity().Size() < 1 && Pawn->GetCharacterMovement()->GetMaxSpeed() == 0,
                TEXT("manual_authority_stops_movement"));
        }
        break;
    case 11: Check(206, TEXT("manual_movement_and_jump_blocked")); Send(207); break;
    case 12: Send(203); Send(212); break;
    case 13: Check(203, TEXT("manual_close_returns_carry")); Send(208); break;
    case 14: Send(209); break;
    case 15: Check(209, TEXT("manual_close_restores_movement")); Send(201); break;
    case 16: Send(100); break;
    case 17: Send(213); Send(214); break;
    case 18: Check(213, TEXT("manual_switch_to_flashlight_clears_action")); Send(215); break;
    case 19: Send(213); break;
    case 20: Check(213, TEXT("manual_invalid_action_rejected_and_owner_corrected")); Send(104); break;
    case 21: Send(216); Send(217); break;
    case 22:
        Check(216, TEXT("manual_empty_clears_both_leaves"));
        for (auto* PC : Players)
        {
            const auto* Pawn = CastChecked<ANMCharacter>(PC->GetPawn());
            ProbeCheck(!Pawn->Equipment->HasRenderingObjects() && !Pawn->GetMesh()->GetPostProcessInstance(), TEXT("manual_dedicated_no_render_or_pose"));
        }
        UE_LOG(LogMuseumServer, Display, TEXT("MANUAL_SUITE_%s"), bProbeFailed ? TEXT("FAILED") : TEXT("PASSED"));
        ProbePhase = 100; return;
    default: return;
    }
    ++ProbePhase; ProbeDeadline = Now + 3;
#endif
}

void ANMPlayerController::TickEquipmentObservation()
{
#if !UE_BUILD_SHIPPING
    if (auto* MovingCharacter = Cast<ANMCharacter>(GetPawn()); MovingCharacter && EquipmentMoveUntil > GetWorld()->GetTimeSeconds())
        MovingCharacter->AddMovementInput(FVector(0, 1, 0)); // Away from the interior inspection camera.
    for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It)
    {
        const float Read = It->Equipment->GetWorldReadingProgress();
        if (!It->IsLocallyControlled() && Read > .1f && Read < .9f)
        {
            if (!ManualBlendSeen.Contains(*It) && EquipmentTestCamera.IsValid() && FParse::Param(FCommandLine::Get(), TEXT("NMManualTest"))
                && FParse::Param(FCommandLine::Get(), TEXT("NMRenderCapture")))
                FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("EquipmentNetwork/manual-opening.png"), false, false);
            ManualBlendSeen.Add(*It);
        }
        if (It->IsLocallyControlled() || !It->Equipment->GetWorldLight() || It->Equipment->GetHandSlot() != 1) continue;
        const float Target = FRotator::NormalizeAxis(It->GetBaseAimRotation().Pitch) + 10;
        const float Actual = FRotator::NormalizeAxis(It->Equipment->GetWorldLight()->GetComponentRotation().Pitch);
        if (Target > 30 && Actual > -10 && Actual < Target - 1) EquipmentInterpolationSeen.Add(*It);
    }
#endif
}

void ANMPlayerController::ClientEquipmentProbe_Implementation(int32 Command)
{
#if !UE_BUILD_SHIPPING
    if (!FParse::Param(FCommandLine::Get(), TEXT("NMNetTest")) || !FParse::Param(FCommandLine::Get(), TEXT("NMEquipmentTest"))) return;
    auto* PlayerPawn = Cast<ANMCharacter>(GetPawn());
    if (!PlayerPawn) return;
    auto* Equipment = PlayerPawn->Equipment.Get();
    if (Command >= 200 && Command <= 218)
    {
        if (Command == 200) { ManualBlendSeen.Reset(); Equipment->SetManualReading(false); Equipment->SelectHandSlot(2); SetControlRotation(FRotator(0, -90, 0)); }
        if ((Command == 201 && !Equipment->IsManualReading()) || (Command == 207 && Equipment->IsManualReading()))
        {
            const FKey Key = Command == 201 ? EKeys::LeftMouseButton : EKeys::Escape;
            InputKey(FInputKeyEventArgs::CreateSimulated(Key, IE_Pressed, 1.f, -1,
                IPlatformInputDeviceMapper::Get().GetPrimaryInputDeviceForUser(GetPlatformUserId())));
            FTimerHandle Handle;
            GetWorld()->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, [this, Key]
            {
                InputKey(FInputKeyEventArgs::CreateSimulated(Key, IE_Released, 0.f, -1,
                    IPlatformInputDeviceMapper::Get().GetPrimaryInputDeviceForUser(GetPlatformUserId())));
            }), .15f, false);
        }
        if (Command == 205 || Command == 208)
        {
            ManualMoveStart = PlayerPawn->GetActorLocation();
            PlayerPawn->SetSprint(true);
            EquipmentMoveUntil = GetWorld()->GetTimeSeconds() + 2;
            if (Command == 205) PlayerPawn->Jump();
        }
        if (Command == 215)
        {
            Equipment->ServerRequestEquipment(1, true, 0xffff1000, EPatrolItemAction::Reading);
            Equipment->ServerRequestEquipment(1, true, 0xffff1001, static_cast<EPatrolItemAction>(255));
        }
        if (Command == 202 || Command == 203 || Command == 204 || Command == 206 || Command == 209 || Command == 213 || Command == 216)
        {
            bool bPass = true; int32 Count = 0, ReadingCount = 0;
            for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It)
            {
                ++Count;
                auto* Other = It->Equipment.Get();
                auto* Body = It->GetMesh();
                auto* Pose = Cast<UPatrolEquipmentAnimInstance>(Body->GetPostProcessInstance());
                auto* Right = Other->GetWorldItemMesh(); auto* Left = Other->GetBookLeftLeaf();
                if (!Pose || !Right || !Left) { bPass = false; continue; }
                const bool bReading = Other->IsManualReading();
                ReadingCount += bReading;
                if (Command == 202)
                {
                    if (bReading) bPass &= Right->GetStaticMesh() && Left->GetStaticMesh() && Pose->ReadingWeight > .98;
                    continue; // two reading peers plus the newly joined flashlight peer
                }
                if (Command == 203 || Command == 204)
                {
                    const bool bExpectedRead = Command == 204;
                    const FVector RP = Body->GetSocketTransform(TEXT("hand_r")).TransformPosition(PatrolGrip::RightPalm);
                    const FVector LP = Body->GetSocketTransform(TEXT("hand_l")).TransformPosition(PatrolGrip::LeftPalm);
                    const double RError = FVector::Distance(RP, Right->GetComponentTransform().TransformPosition(FVector(0, 12, 0)));
                    const double LError = FVector::Distance(LP, Left->GetComponentTransform().TransformPosition(PatrolGrip::BookSupport(Pose->ReadingWeight)));
                    bPass &= Other->GetHandSlot() == 2 && bReading == bExpectedRead && Right->GetStaticMesh() && Left->GetStaticMesh();
                    bPass &= Pose->NotebookWeight > .98 && Pose->FlashlightWeight < .01 && RError < 1 && LError < 2;
                    bPass &= bExpectedRead ? Pose->ReadingWeight > .98 : Pose->ReadingWeight < .01;
                    bPass &= Right->IsVisible() == !It->IsLocallyControlled() && Left->IsVisible() == !It->IsLocallyControlled();
                    const FQuat Head = Body->GetSocketTransform(TEXT("head"), RTS_Component).GetRotation();
                    if (!bExpectedRead) EquipmentLevelHeads.Add(*It, Head);
                    if (bExpectedRead)
                    {
                        const FQuat* CarryHead = EquipmentLevelHeads.Find(*It);
                        bPass &= CarryHead && FMath::RadiansToDegrees(Head.AngularDistance(*CarryHead)) > 15;
                        if (It->IsLocallyControlled()) bPass &= Other->IsManualReadingReady();
                        else bPass &= ManualBlendSeen.Contains(*It);
                    }
                    UE_LOG(LogMuseumServer, Display, TEXT("MANUAL_POSE command=%d actor=%s reading=%d blend=%.3f right_cm=%.3f left_cm=%.3f head=%s pass=%d"),
                        Command, *It->GetName(), bReading, Pose->ReadingWeight, RError, LError,
                        *Body->GetSocketTransform(TEXT("head"), RTS_Component).Rotator().ToCompactString(), bPass);
                }
                if (Command == 206) bPass &= bReading && It->GetVelocity().Size() < 1 && !It->GetCharacterMovement()->IsFalling();
                if (Command == 209) bPass &= !bReading && Other->GetHandSlot() == 2;
                if (Command == 213) bPass &= !bReading && Other->GetHandSlot() == 1 && !Left->GetStaticMesh() && Pose->ReadingWeight < .01 && Pose->FlashlightWeight > .98;
                if (Command == 216) bPass &= !bReading && Other->GetHandSlot() == 3 && !Right->GetStaticMesh() && !Left->GetStaticMesh() && Pose->NotebookWeight < .01;
            }
            if (Command == 202) bPass &= ReadingCount == 2;
            if (Command == 206) bPass &= FVector::Distance(ManualMoveStart, PlayerPawn->GetActorLocation()) < 2;
            if (Command == 209) bPass &= FVector::Distance(ManualMoveStart, PlayerPawn->GetActorLocation()) > 300;
            ServerProbeResult(Command, bPass && Count == 3);
        }
        if (FParse::Param(FCommandLine::Get(), TEXT("NMRenderCapture")) && (Command == 210 || Command == 211 || Command == 212 || Command == 214 || Command == 217 || Command == 218))
        {
            if (!EquipmentTestCamera.IsValid())
            {
                auto* Inspector = GetWorld()->SpawnActor<ACameraActor>(FVector(-600, -2800, 225), (FVector(-160, -2450, 130) - FVector(-600, -2800, 225)).Rotation());
                Inspector->GetCameraComponent()->FieldOfView = 65;
                auto* Fill = NewObject<UPointLightComponent>(Inspector, TEXT("ManualInspectionFill"));
                Fill->SetupAttachment(Inspector->GetRootComponent()); Fill->SetIntensityUnits(ELightUnits::Candelas);
                Fill->SetIntensity(500); Fill->SetAttenuationRadius(1200); Fill->SetCastShadows(false); Fill->RegisterComponent();
                EquipmentTestCamera = Inspector; SetViewTarget(Inspector);
            }
            if (Command == 218 && EquipmentTestCamera.IsValid())
            {
                // Select a remote reader rather than assuming a connection order.
                for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It)
                {
                    if (It->IsLocallyControlled() || It->Equipment->GetHandSlot() != 2) continue;
                    const FVector Target = It->Equipment->GetWorldItemMesh()->GetComponentLocation();
                    const FVector Location = Target + It->GetActorForwardVector() * 60 - It->GetActorRightVector() * 90 + FVector(0, 0, 90);
                    EquipmentTestCamera->GetCameraComponent()->FieldOfView = 55;
                    EquipmentTestCamera->SetActorLocationAndRotation(Location, (Target - Location).Rotation());
                    UE_LOG(LogMuseumServer, Display, TEXT("MANUAL_REMOTE_CAMERA actor=%s target=%s"), *It->GetName(), *Target.ToCompactString());
                    break;
                }
            }
            const TCHAR* Label = Command == 218 ? TEXT("pages") : Command == 210 ? TEXT("carry") : Command == 211 ? TEXT("reading") : Command == 212 ? TEXT("closed") : Command == 214 ? TEXT("flashlight") : TEXT("empty");
            FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("EquipmentNetwork") / (FString(TEXT("manual-")) + Label + TEXT(".png")), false, false);
        }
        if (Command == 211)
        {
            int32 Peer = 0; FParse::Value(FCommandLine::Get(), TEXT("NMRenderedPeer="), Peer);
            if (Peer > 1) FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("EquipmentNetwork") / FString::Printf(TEXT("manual-peer%d-ui.png"), Peer), true, false);
        }
        return;
    }
    if (Command == 100)
    {
        Equipment->SelectHandSlot(1);
        if (!Equipment->IsFlashlightOn()) Equipment->ToggleFlashlight();
        SetControlRotation(FRotator(-45, -90, 0));
    }
    if (Command == 101 && Equipment->GetHandSlot() == 1 && Equipment->IsFlashlightOn()) Equipment->ToggleFlashlight();
    if (Command == 103) Equipment->SelectHandSlot(2);
    if (Command == 104) Equipment->SelectHandSlot(3);
    if (Command == 105) SetControlRotation(FRotator(35, -80, 0));
    if (Command == 106) SetControlRotation(FRotator(-45, -100, 0));
    if (Command == 114)
    {
        Equipment->ServerRequestEquipment(MIN_int32, false, 0xffff0001);
        Equipment->ServerRequestEquipment(99, false, 0xffff0002);
    }
    if (Command == 115)
    {
        InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::LeftMouseButton, IE_Pressed, 1.f, -1,
            IPlatformInputDeviceMapper::Get().GetPrimaryInputDeviceForUser(GetPlatformUserId())));
        FTimerHandle Handle;
        GetWorld()->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, [this]
        {
            InputKey(FInputKeyEventArgs::CreateSimulated(EKeys::LeftMouseButton, IE_Released, 0.f, -1,
                IPlatformInputDeviceMapper::Get().GetPrimaryInputDeviceForUser(GetPlatformUserId())));
        }), .15f, false);
    }
    if (Command == 130 && Equipment->GetHandSlot() == 1 && !Equipment->IsFlashlightOn()) Equipment->ToggleFlashlight();
    if (Command == 131) SetControlRotation(FRotator(0, -90, 0));
    if (Command == 157) SetControlRotation(FRotator(80, -90, 0));
    if (Command == 158) SetControlRotation(FRotator(-80, -90, 0));
    if (Command == 149) ServerProbeResult(Command, FParse::Param(FCommandLine::Get(), TEXT("NMRenderCapture")));
    if (Command >= 150 && Command <= 152)
    {
        PlayerPawn->SetSprint(false);
        Equipment->SelectHandSlot(Command == 150 ? 3 : 1);
        if (Command == 151 && !Equipment->IsFlashlightOn()) Equipment->ToggleFlashlight();
        if (Command == 152 && Equipment->IsFlashlightOn()) Equipment->ToggleFlashlight();
        SetControlRotation(FRotator(0, Command == 152 ? 90 : -90, 0));
    }
    if (Command == 141 || Command == 142)
    {
        PlayerPawn->SetSprint(Command == 142);
        Equipment->SelectHandSlot(1);
        EquipmentMoveUntil = GetWorld()->GetTimeSeconds() + 2;
    }
    if ((Command >= 135 && Command <= 139) || Command == 144 || Command == 145 || Command == 148 || Command == 160 || Command == 161)
    {
        bool bPass = true; int32 Count = 0;
        for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It)
        {
            ++Count;
            auto* Body = It->GetMesh();
            auto* Pose = Cast<UPatrolEquipmentAnimInstance>(Body->GetPostProcessInstance());
            auto* Other = It->Equipment.Get();
            auto* Mesh = Other->GetWorldItemMesh();
            auto* Light = Other->GetWorldLight();
            const FTransform Wrist = Body->GetSocketTransform(TEXT("hand_r"));
            const FVector Hand = Body->GetSocketTransform(TEXT("hand_r"), RTS_Component).GetLocation();
            const FQuat Head = Body->GetSocketTransform(TEXT("head"), RTS_Component).GetRotation();
            const int32 Slot = Other->GetHandSlot();
            const FVector Palm = Wrist.TransformPosition(PatrolGrip::RightPalm);
            const FVector Grip = Mesh ? Mesh->GetComponentLocation() : FVector::ZeroVector;
            if (!Pose || !Mesh || !Light) { bPass = false; continue; }
            const FTransform Expected = Other->WorldItems[FMath::Clamp(Slot - 1, 0, 2)].GripOffset * Wrist;
            const double GripError = FVector::Distance(Expected.GetLocation(), Grip);
            const double RotationError = FMath::RadiansToDegrees(Expected.GetRotation().AngularDistance(Mesh->GetComponentQuat()));
            bPass &= GripError < .2 && RotationError < .2;
            bPass &= !Mesh->GetAttachParent()->IsUsingAbsoluteRotation();
            if (Command == 135)
            {
                EquipmentLevelHands.Add(*It, Hand); EquipmentLevelHeads.Add(*It, Head);
                const float ShoulderZ = Body->GetSocketTransform(TEXT("upperarm_r"), RTS_Component).GetLocation().Z;
                bPass &= Slot == 1 && Pose->FlashlightWeight > .98f && Hand.Z > ShoulderZ - 20;
            }
            if (Command == 136 || Command == 137)
            {
                const FVector* LevelHand = EquipmentLevelHands.Find(*It);
                const FQuat* LevelHead = EquipmentLevelHeads.Find(*It);
                bPass &= LevelHand && LevelHead;
                if (LevelHand && LevelHead)
                {
                    const double Height = Hand.Z - LevelHand->Z;
                    const double HeadAngle = FMath::RadiansToDegrees(Head.AngularDistance(*LevelHead));
                    bPass &= Command == 136 ? Height > 12 : Height < -10;
                    bPass &= HeadAngle > 12;
                    UE_LOG(LogMuseumServer, Display, TEXT("POSE_CHANGE command=%d actor=%s hand_delta_z=%.2f head_delta_deg=%.2f"), Command, *It->GetName(), Height, HeadAngle);
                }
            }
            if (Command == 138)
            {
                const FVector LeftPalm = Body->GetSocketTransform(TEXT("hand_l")).TransformPosition(PatrolGrip::LeftPalm);
                const FVector LeftEdge = Other->GetBookLeftLeaf()->GetComponentTransform().TransformPosition(PatrolGrip::BookSupport(Pose->ReadingWeight));
                const double LeftError = FVector::Distance(LeftPalm, LeftEdge);
                bPass &= Slot == 2 && Pose->NotebookWeight > .98f && Pose->FlashlightWeight < .01f && LeftError < 12;
                UE_LOG(LogMuseumServer, Display, TEXT("POSE_BOOK actor=%s left_edge_error_cm=%.2f"), *It->GetName(), LeftError);
            }
            if (Command == 139) bPass &= Slot == 3 && !Mesh->GetStaticMesh() && Pose->FlashlightWeight < .01f && Pose->NotebookWeight < .01f;
            if (Command == 160 || Command == 161)
            {
                const float ExpectedPitch = Command == 160 ? 80.f : -80.f;
                const FVector ExpectedAxis = FRotator(ExpectedPitch + 10.f, -90, 0).Vector();
                bPass &= Slot == 1 && FMath::Abs(Pose->AimPitch - ExpectedPitch) < 1.f;
                bPass &= FVector::DotProduct(ExpectedAxis, Mesh->GetForwardVector()) > .999f;
            }
            if (Command == 144 || Command == 145)
            {
                bPass &= Slot == 1 && Pose->FlashlightWeight > .98f && It->GetVelocity().Size2D() > (Command == 144 ? 100 : 350);
                UE_LOG(LogMuseumServer, Display, TEXT("POSE_MOVING actor=%s speed=%.2f"), *It->GetName(), It->GetVelocity().Size2D());
            }
            if (Command == 148)
            {
                bPass &= Body->CastShadow && Body->bCastHiddenShadow && Mesh->CastShadow && Mesh->bCastHiddenShadow;
                int32 VisibleBeams = 0;
                TArray<USpotLightComponent*> Lights; It->GetComponents(Lights);
                for (auto* Beam : Lights) if (Beam->IsVisible()) ++VisibleBeams;
                bPass &= VisibleBeams == 1 && Light->CastShadows;
                TArray<USkeletalMeshComponent*> Bodies; It->GetComponents(Bodies);
                for (auto* View : Bodies) if (View != Body) bPass &= !View->CastShadow;
                TArray<UStaticMeshComponent*> Props; It->GetComponents(Props);
                for (auto* View : Props) if (View != Mesh && View != Other->GetBookLeftLeaf()) bPass &= !View->CastShadow;
                const FVector ExpectedLens = Mesh->GetComponentTransform().TransformPosition(FVector(18.9, 0, 0));
                if (!It->IsLocallyControlled()) bPass &= FVector::Distance(ExpectedLens, Light->GetComponentLocation()) < .2;
                UE_LOG(LogMuseumServer, Display, TEXT("POSE_SHADOW actor=%s body_cast=%d hidden_cast=%d visible_beams=%d lens=%s"), *It->GetName(), Body->CastShadow, Body->bCastHiddenShadow, VisibleBeams, *ExpectedLens.ToCompactString());
            }
            UE_LOG(LogMuseumServer, Display, TEXT("POSE_CHECK command=%d actor=%s pitch=%.2f torch=%.3f book=%.3f grip_cm=%.4f grip_deg=%.4f palm_to_prop=%.2f pass=%d"),
                Command, *It->GetName(), Pose->AimPitch, Pose->FlashlightWeight, Pose->NotebookWeight, GripError, RotationError, FVector::Distance(Palm, Grip), bPass);
        }
        ServerProbeResult(Command, bPass && Count == 3);
    }

    if ((Command >= 107 && Command <= 113) || Command == 126)
    {
        bool bPass = true;
        int32 Count = 0, OffCount = 0, OnCount = 0;
        for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It)
        {
            ++Count;
            auto* Other = It->Equipment.Get();
            auto* Mesh = Other->GetWorldItemMesh();
            auto* Light = Other->GetWorldLight();
            const bool bLocal = It->IsLocallyControlled();
            const bool bMesh = Mesh && Mesh->GetStaticMesh();
            const bool bLightVisible = Light && Light->IsVisible();
            const int32 Slot = Other->GetHandSlot();
            if (Slot == 1 && Other->IsFlashlightOn()) ++OnCount;
            if (Slot == 1 && !Other->IsFlashlightOn()) ++OffCount;
            if (Command == 107 || Command == 108 || Command == 126)
            {
                bPass &= Slot == 1 && bMesh && Mesh->GetStaticMesh()->GetName().Contains(TEXT("FlashlightWorld"));
                if (Command == 107) bPass &= Other->IsFlashlightOn() && bLightVisible == !bLocal;
                if (Command == 108) bPass &= !Other->IsFlashlightOn() && !bLightVisible;
                if (Command == 126) bPass &= bLightVisible == (Other->IsFlashlightOn() && !bLocal);
            }
            if (Command == 109) bPass &= Slot == 2 && bMesh && Mesh->GetStaticMesh()->GetName().Contains(TEXT("Notebook")) && !bLightVisible;
            if ((Command == 107 || Command == 109) && bMesh)
            {
                for (int32 Index = 0; Index < Mesh->GetNumMaterials(); ++Index)
                {
                    const auto* ActualMaterial = Mesh->GetMaterial(Index);
                    const auto* AssetMaterial = Mesh->GetStaticMesh()->GetMaterial(Index);
                    bPass &= ActualMaterial && AssetMaterial && ActualMaterial->GetMaterial() == AssetMaterial->GetMaterial();
                }
            }
            if (Command == 110) bPass &= Slot == 3 && Mesh && !Mesh->IsVisible() && !bLightVisible;
            if (Command == 111 || Command == 112)
            {
                if (!bLocal)
                {
                    const FRotator Actual = Light ? Light->GetComponentRotation() : FRotator::ZeroRotator;
                    const FRotator Expected = Command == 111 ? FRotator(45, -80, 0) : FRotator(-35, -100, 0);
                    bPass &= Light && Actual.Equals(Expected, 2.f);
                    if (Command == 111) bPass &= EquipmentInterpolationSeen.Contains(*It);
                    UE_LOG(LogMuseumServer, Display, TEXT("EQUIPMENT_AIM command=%d actor=%s actual=%s interpolated=%d"), Command, *It->GetName(), *Actual.ToCompactString(), EquipmentInterpolationSeen.Contains(*It));
                }
            }
            if (Command == 113) { if (bLocal) bPass &= Other->IsManualReadingReady(); }
            if (Command == 107 || Command == 109 || Command == 126)
            {
                auto* Grip = Mesh ? Mesh->GetAttachParent() : nullptr;
                bPass &= Mesh && Mesh->IsVisible() == !bLocal && Grip && Grip->GetAttachParent() == It->GetMesh() && Grip->GetAttachSocketName() == TEXT("hand_r");
            }
            if (bLocal && Command == 107)
            {
                bool bViewVisible = false, bFirstLight = false;
                TArray<UStaticMeshComponent*> Views; It->GetComponents(Views);
                for (auto* View : Views) if (View->GetName() == TEXT("HeldFlashlight")) bViewVisible = View->IsVisible();
                TArray<USpotLightComponent*> Lights; It->GetComponents(Lights);
                for (auto* Beam : Lights) if (Beam->GetName() == TEXT("PatrolFlashlightBeam")) bFirstLight = Beam->IsVisible();
                bPass &= bViewVisible && bFirstLight && !bLightVisible;
            }
            UE_LOG(LogMuseumServer, Display, TEXT("EQUIPMENT_VIEW command=%d actor=%s local=%d slot=%d mesh=%d world_light=%d"), Command, *It->GetName(), bLocal, Slot, Mesh && Mesh->IsVisible(), bLightVisible);
        }
        if (Command == 126) bPass &= Count == 3 && OffCount == 2 && OnCount == 1;
        else bPass &= Count == (Command == 108 && Count == 2 ? 2 : 3);
        ServerProbeResult(Command, bPass);
    }

    int32 Peer = 0; FParse::Value(FCommandLine::Get(), TEXT("NMRenderedPeer="), Peer);
    if (Command == 127 && Peer > 1)
    {
        FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("EquipmentNetwork") / FString::Printf(TEXT("equipment-peer%d-first-person.png"), Peer), true, false);
    }
    if (!FParse::Param(FCommandLine::Get(), TEXT("NMRenderCapture"))) return;
    auto MoveCamera = [&](FVector Desired, const FVector& Target, float FOV)
    {
        if (!EquipmentTestCamera.IsValid()) return;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(EquipmentInspectionCamera), false);
        for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It) Query.AddIgnoredActor(*It);
        FHitResult Hit;
        if (GetWorld()->SweepSingleByChannel(Hit, Target, Desired, FQuat::Identity, ECC_Camera, FCollisionShape::MakeSphere(12), Query))
            Desired = Hit.Location + Hit.Normal * 15;
        EquipmentTestCamera->SetActorLocationAndRotation(Desired, (Target - Desired).Rotation());
        EquipmentTestCamera->GetCameraComponent()->FieldOfView = FOV;
        UE_LOG(LogMuseumServer, Display, TEXT("POSE_CAMERA command=%d location=%s target=%s blocked=%d"), Command, *Desired.ToCompactString(), *Target.ToCompactString(), Hit.bBlockingHit);
    };
    if (Command == 140 && EquipmentTestCamera.IsValid())
        MoveCamera(FVector(-160, -2800, 235), FVector(-160, -2350, 110), 80);
    if (Command == 146 && EquipmentTestCamera.IsValid())
    {
        MoveCamera(FVector(550, -2350, 215), FVector(450, -2780, 130), 75);
        if (auto* Fill = EquipmentTestCamera->FindComponentByClass<UPointLightComponent>()) Fill->DestroyComponent();
    }
    if (Command == 155 && EquipmentTestCamera.IsValid())
    {
        for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It)
        {
            if (It->IsLocallyControlled() || It->Equipment->GetHandSlot() != 1) continue;
            const FVector Palm = It->GetMesh()->GetSocketTransform(TEXT("hand_r")).TransformPosition(PatrolGrip::RightPalm);
            MoveCamera(Palm + It->GetActorForwardVector() * 80 + It->GetActorRightVector() * 70 + FVector(0, 0, 25), Palm, 60);
            auto* Fill = NewObject<UPointLightComponent>(EquipmentTestCamera.Get(), TEXT("EquipmentGripInspectionFill"));
            Fill->SetupAttachment(EquipmentTestCamera->GetRootComponent());
            Fill->SetIntensityUnits(ELightUnits::Candelas); Fill->SetIntensity(200);
            Fill->SetAttenuationRadius(600); Fill->SetCastShadows(false); Fill->RegisterComponent();
            break;
        }
    }
    if (Command == 120)
    {
        Equipment->SelectHandSlot(3); // Render only OTHER players' lighting in on/off comparison.
        FVector Eye(-160, -2450, 160), Desired(-160, -2800, 235);
        FCollisionQueryParams Query(SCENE_QUERY_STAT(EquipmentTestCamera), false);
        for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It) Query.AddIgnoredActor(*It);
        FHitResult Hit;
        if (GetWorld()->LineTraceSingleByChannel(Hit, Eye, Desired, ECC_Camera, Query)) Desired = Hit.Location + Hit.Normal * 15;
        auto* CameraActor = GetWorld()->SpawnActor<ACameraActor>(Desired, (FVector(-160, -2450, 90) - Desired).Rotation());
        CameraActor->GetCameraComponent()->FieldOfView = 100;
        EquipmentTestCamera = CameraActor;
        SetViewTarget(CameraActor);
    }
    FString Name;
    switch (Command)
    {
    case 121: Name = TEXT("on"); break;
    case 122: Name = TEXT("off"); break;
    case 123: Name = TEXT("up"); break;
    case 124: Name = TEXT("book"); break;
    case 125: Name = TEXT("empty"); break;
    case 127: Name = TEXT("first-person"); break;
    case 128: Name = TEXT("level"); break;
    case 134: Name = TEXT("down"); break;
    case 144: Name = TEXT("walk"); break;
    case 145: Name = TEXT("run"); break;
    case 147: Name = TEXT("shadow"); break;
    case 154: Name = TEXT("shadow-off"); break;
    case 156: Name = TEXT("grip-close"); break;
    case 160: Name = TEXT("extreme-up"); break;
    case 161: Name = TEXT("extreme-down"); break;
    default: break;
    }
    if (!Name.IsEmpty())
    {
        // Inspection fill is enabled ONLY after the on/off lighting measurement,
        // so dark book/hand geometry can be reviewed independently of the flashlight.
        if ((Command == 124 || Command == 125) && EquipmentTestCamera.IsValid()
            && !EquipmentTestCamera->FindComponentByClass<UPointLightComponent>())
        {
            auto* Fill = NewObject<UPointLightComponent>(EquipmentTestCamera.Get(), TEXT("EquipmentInspectionFill"));
            Fill->SetupAttachment(EquipmentTestCamera->GetRootComponent());
            Fill->SetIntensityUnits(ELightUnits::Candelas);
            Fill->SetIntensity(3000.f);
            Fill->SetAttenuationRadius(1200.f);
            Fill->SetCastShadows(false);
            Fill->RegisterComponent();
        }
        const FString File = FPaths::ProjectSavedDir() / TEXT("EquipmentNetwork") / (TEXT("equipment-") + Name + TEXT(".png"));
        FScreenshotRequest::RequestScreenshot(File, true, false);
        UE_LOG(LogMuseumServer, Display, TEXT("EQUIPMENT_CAPTURE %s"), *File);
    }
#endif
}

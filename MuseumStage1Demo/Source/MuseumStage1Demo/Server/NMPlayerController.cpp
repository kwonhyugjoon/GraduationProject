#include "NMPlayerController.h"
#include "NMCharacter.h"
#include "NMGameMode.h"
#include "NMInteractable.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/GameViewportClient.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerState.h"
#include "Framework/Application/SlateApplication.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "TimerManager.h"
#include "UnrealClient.h"
#include "Styling/CoreStyle.h"
#include "Widgets/Input/SEditableTextBox.h"
#include "Widgets/Layout/SBorder.h"
#include "Widgets/Layout/SBox.h"
#include "Widgets/SBoxPanel.h"
#include "Widgets/Text/STextBlock.h"

bool NMChat::Validate(const FString& Raw, FString& Clean)
{
    Clean.Reset();
    if (Raw.Len() > MaxLength) return false;
    for (int32 Index = 0; Index < Raw.Len(); ++Index)
    {
        const TCHAR Ch = Raw[Index];
        // Reject multiline, control and directional spoofing characters, including zero-width text.
        if (Ch < 32 || Ch == 127 || (Ch >= 0x80 && Ch <= 0x9f) || (Ch >= 0x200b && Ch <= 0x200f)
            || (Ch >= 0x2028 && Ch <= 0x202e) || (Ch >= 0x2060 && Ch <= 0x206f) || Ch == 0xfeff)
            return false;
        if (Ch >= 0xd800 && Ch <= 0xdbff)
        {
            if (Index + 1 >= Raw.Len() || Raw[Index + 1] < 0xdc00 || Raw[Index + 1] > 0xdfff) return false;
            ++Index;
        }
        else if (Ch >= 0xdc00 && Ch <= 0xdfff) return false;
    }
    Clean = Raw.TrimStartAndEnd();
    return !Clean.IsEmpty();
}

void ANMPlayerController::BeginPlay()
{
    Super::BeginPlay();
    if (!IsLocalController() || !GetLocalPlayer() || !GetLocalPlayer()->ViewportClient) return;
    ChatPanel = SNew(SBox).HAlign(HAlign_Left).VAlign(VAlign_Bottom).Padding(FMargin(24, 0, 0, 150))
    [
        SNew(SBox).WidthOverride(520)
        [
            SNew(SBorder).Padding(12)
            .BorderImage(FCoreStyle::Get().GetBrush(TEXT("WhiteBrush")))
            .BorderBackgroundColor(FLinearColor(.01f, .02f, .03f, .92f))
            [
                SNew(SVerticalBox)
                + SVerticalBox::Slot().AutoHeight()
                [SNew(STextBlock).AutoWrapText(true).Font(FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), 14))
                    .Text(FText::FromString(TEXT("전체 채팅 · Enter 입력/전송 · Esc 취소 | E 상호작용 · G 내려놓기")))]
                + SVerticalBox::Slot().AutoHeight().Padding(0, 5)
                [SAssignNew(ChatHistory, STextBlock).AutoWrapText(true).Font(FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), 16))]
                + SVerticalBox::Slot().AutoHeight()
                [
                    SAssignNew(ChatInput, SEditableTextBox)
                    .Visibility(EVisibility::Collapsed)
                    .Font(FCoreStyle::GetDefaultFontStyle(TEXT("Regular"), 16))
                    .ClearKeyboardFocusOnCommit(false)
                    .HintText(FText::FromString(TEXT("메시지 (최대 200자)")))
                    .OnKeyDownHandler_Lambda([this](const FGeometry&, const FKeyEvent& Event)
                    {
                        if (Event.GetKey() == EKeys::Escape) { CloseChat(); return FReply::Handled(); }
                        return FReply::Unhandled();
                    })
                    .OnTextChanged_Lambda([this](const FText& Text)
                    {
                        if (Text.ToString().Len() > NMChat::MaxLength) ChatInput->SetText(FText::FromString(Text.ToString().Left(NMChat::MaxLength)));
                    })
                    .OnTextCommitted_Lambda([this](const FText& Text, ETextCommit::Type Method)
                    {
                        // Focus can change on Alt-Tab or viewport updates. Only Enter submits;
                        // Escape has its explicit handler, so composition is not discarded.
                        if (!bChatOpen || Method != ETextCommit::OnEnter) return;
                        ServerSendChat(Text.ToString());
                        CloseChat();
                    })
                ]
            ]
        ]
    ];
    GetLocalPlayer()->ViewportClient->AddViewportWidgetForPlayer(GetLocalPlayer(), ChatPanel.ToSharedRef(), 10);
}

void ANMPlayerController::EndPlay(const EEndPlayReason::Type Reason)
{
    if (ChatPanel && GetLocalPlayer() && GetLocalPlayer()->ViewportClient)
        GetLocalPlayer()->ViewportClient->RemoveViewportWidgetForPlayer(GetLocalPlayer(), ChatPanel.ToSharedRef());
    ChatInput.Reset(); ChatHistory.Reset(); ChatPanel.Reset();
    Super::EndPlay(Reason);
}

void ANMPlayerController::OpenChat()
{
    if (!ChatInput || bChatOpen) return;
    bChatOpen = true;
    if (auto* PawnCharacter = Cast<ANMCharacter>(GetPawn())) { PawnCharacter->SetSprint(false); PawnCharacter->StopJumping(); }
    SetIgnoreMoveInput(true);
    SetIgnoreLookInput(true);
    ChatInput->SetVisibility(EVisibility::Visible);
    FInputModeUIOnly Mode;
    Mode.SetWidgetToFocus(ChatInput);
    SetInputMode(Mode);
    bShowMouseCursor = true;
    FSlateApplication::Get().SetKeyboardFocus(ChatInput);
}

void ANMPlayerController::CloseChat()
{
    if (!bChatOpen) return;
    bChatOpen = false;
    ChatInput->SetVisibility(EVisibility::Collapsed);
    ChatInput->SetText(FText::GetEmpty());
    SetIgnoreMoveInput(false);
    SetIgnoreLookInput(false);
    SetInputMode(FInputModeGameOnly());
    bShowMouseCursor = false;
    FSlateApplication::Get().SetAllUserFocusToGameViewport();
}

void ANMPlayerController::InteractFocused()
{
    if (bChatOpen || !GetPawn()) return;
    FVector Eye; FRotator Rotation;
    GetPlayerViewPoint(Eye, Rotation);
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(NMFocus), false, GetPawn());
    if (GetWorld()->LineTraceSingleByChannel(Hit, Eye, Eye + Rotation.Vector() * 300.f, ECC_Visibility, Query))
        if (auto* Target = Cast<ANMInteractable>(Hit.GetActor())) ServerInteract(Target);
}

bool ANMPlayerController::ConsumeInteraction()
{
    const double Now = GetWorld()->GetTimeSeconds();
    if (Now < NextInteraction) return false;
    NextInteraction = Now + .15;
    return true;
}

void ANMPlayerController::ServerInteract_Implementation(ANMInteractable* Target)
{
    if (!ConsumeInteraction()) return;
    auto* PawnCharacter = Cast<ANMCharacter>(GetPawn());
    const bool bAccepted = IsValid(Target) && Target->TryInteract(PawnCharacter);
    UE_LOG(LogMuseumServer, Log, TEXT("INTERACT player=%s target=%s accepted=%d"), *GetNameSafe(PlayerState), *GetNameSafe(Target), bAccepted);
    if (!bAccepted) ClientNotice(TEXT("상호작용 불가: 거리·시야·오브젝트 소유 상태를 확인하세요."));
}

void ANMPlayerController::ServerDropItem_Implementation()
{
    if (!ConsumeInteraction()) return;
    auto* PawnCharacter = Cast<ANMCharacter>(GetPawn());
    if (!PawnCharacter || !IsValid(PawnCharacter->HeldItem) || !PawnCharacter->HeldItem->Drop(PawnCharacter))
        ClientNotice(TEXT("지금은 아이템을 내려놓을 수 없습니다."));
}

bool ANMPlayerController::ServerSendChat_Validate(const FString& Raw) { return Raw.Len() <= 512; }
void ANMPlayerController::ServerSendChat_Implementation(const FString& Raw)
{
    const double Now = GetWorld()->GetTimeSeconds();
    ChatTokens = FMath::Min(4.0, ChatTokens + FMath::Max(0.0, Now - LastChatTime));
    LastChatTime = Now;
    if (ChatTokens < 1.0) { UE_LOG(LogMuseumServer, Log, TEXT("CHAT_REJECT rate")); return; }
    ChatTokens -= 1.0; // Invalid attempts also consume the budget.
    FString Clean;
    if (!NMChat::Validate(Raw, Clean)) { UE_LOG(LogMuseumServer, Log, TEXT("CHAT_REJECT input")); return; }
    if (auto* Mode = GetWorld()->GetAuthGameMode<ANMGameMode>()) Mode->BroadcastChat(this, Clean);
}

void ANMPlayerController::ClientReceiveChat_Implementation(const FNMChatMessage& Message)
{
    ChatLines.Add(FString::Printf(TEXT("%s: %s"), *Message.Sender, *Message.Text));
    if (ChatLines.Num() > 8) ChatLines.RemoveAt(0);
    RefreshChat();
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(), TEXT("NMNetTest")))
    {
        ProbeMessages.Add(Message.Text);
        UE_LOG(LogMuseumServer, Log, TEXT("CHAT_RECEIVED seq=%d sender=%d text=%s"), Message.Sequence, Message.SenderId, *Message.Text);
    }
#endif
}

void ANMPlayerController::ClientNotice_Implementation(const FString& Notice)
{
    ChatLines.Add(TEXT("[서버] ") + Notice);
    if (ChatLines.Num() > 8) ChatLines.RemoveAt(0);
    RefreshChat();
}
void ANMPlayerController::RefreshChat() { if (ChatHistory) ChatHistory->SetText(FText::FromString(FString::Join(ChatLines, TEXT("\n")))); }

void ANMPlayerController::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
#if !UE_BUILD_SHIPPING
    if (!IsLocalController() || !FParse::Param(FCommandLine::Get(), TEXT("NMNetTest"))) return;
    auto* PawnCharacter = Cast<ANMCharacter>(GetPawn());
    if (!PawnCharacter) return;
    if (!bProbeReady)
    {
        bProbeReady = true;
        ServerProbeResult(0, true);
        UE_LOG(LogMuseumServer, Log, TEXT("PROBE_CLIENT_READY"));
    }
    if (FParse::Param(FCommandLine::Get(), TEXT("NMEquipmentTest"))) { TickEquipmentObservation(); return; }
    if (GetWorld()->GetTimeSeconds() < ProbeMoveUntil)
    {
        PawnCharacter->AddMovementInput(FVector(1, 0, 0));
    }
    else if (ProbeMoveMode != 0)
    {
        PawnCharacter->SetSprint(false); PawnCharacter->StopJumping();
        if (ProbeMoveMode != 0)
        {
            const int32 CompletedCommand = ProbeMoveMode == 1 ? 5 : 6;
            ProbeMoveMode = 0;
            ServerProbeResult(CompletedCommand, true);
            UE_LOG(LogMuseumServer, Display, TEXT("PROBE_MOVE_FINISHED command=%d position=%s"), CompletedCommand, *PawnCharacter->GetActorLocation().ToCompactString());
        }
    }
    for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It)
    {
        if (*It == PawnCharacter) continue;
        uint8& Observed = ProbeMovementObservations.FindOrAdd(*It);
        if (It->GetVelocity().Size2D() > 50.f && It->GetMesh()->GetAnimInstance())
        {
            Observed |= 1;
            const FVector Foot = It->GetMesh()->GetSocketTransform(TEXT("foot_l"), RTS_Component).GetLocation();
            if (const FVector* Previous = ProbeFootPositions.Find(*It); Previous && FVector::DistSquared(*Previous, Foot) > 1.f) Observed |= 16;
            ProbeFootPositions.Add(*It, Foot);
        }
        if (It->GetCharacterMovement()->IsFalling() && It->GetVelocity().Z > 50.f) Observed |= 2;
        if (It->bSprinting && It->GetVelocity().Size2D() > 350.f) Observed |= 4;
        if (FMath::Abs(FRotator::NormalizeAxis(It->GetActorRotation().Yaw - 90.f)) < 5.f) Observed |= 8;
    }
#endif
}

void ANMPlayerController::ClientProbe_Implementation(int32 Command, ANMInteractable* Target)
{
#if !UE_BUILD_SHIPPING
    if (!FParse::Param(FCommandLine::Get(), TEXT("NMNetTest"))) return;
    auto* PawnCharacter = Cast<ANMCharacter>(GetPawn());
    if (!PawnCharacter) return;
    if (Command == 1) ServerInteract(Target);
    if (Command == 2) ServerDropItem();
    if (Command == 3) ServerSendChat(FString::Printf(TEXT("probe-%d"), PlayerState->GetPlayerId()));
    if (Command == 4)
    {
        ServerSendChat(TEXT("   ")); ServerSendChat(TEXT("bad\ninput"));
        ServerSendChat(FString::ChrN(201, TEXT('x')));
        for (int32 Index = 0; Index < 12; ++Index) ServerSendChat(TEXT("flood"));
    }
    if (Command == 5 || Command == 6)
    {
        ProbeMoveMode = Command == 5 ? 1 : 2;
        PawnCharacter->SetSprint(ProbeMoveMode == 2);
        SetControlRotation(FRotator(0, 90, 0));
        ProbeMoveUntil = GetWorld()->GetTimeSeconds() + 2;
        UE_LOG(LogMuseumServer, Display, TEXT("PROBE_MOVE_BEGIN command=%d position=%s"), Command, *PawnCharacter->GetActorLocation().ToCompactString());
        if (Command == 6)
        {
            // Build ground speed before jumping; jumping from rest with the default
            // air control measures air acceleration rather than the sprint speed.
            FTimerHandle JumpHandle;
            GetWorld()->GetTimerManager().SetTimer(JumpHandle, FTimerDelegate::CreateWeakLambda(this, [this]
            {
                if (auto* TestPawn = Cast<ANMCharacter>(GetPawn())) TestPawn->Jump();
            }), .5f, false);
        }
    }
    if (Command == 7)
    {
        int32 Count = 0;
        for (TActorIterator<ANMCharacter> It(GetWorld()); It; ++It) ++Count;
        ServerProbeResult(Command, Count == 3 && Target && Target->State.bOpen);
        UE_LOG(LogMuseumServer, Log, TEXT("PROBE_LATE_STATE players=%d door=%d"), Count, Target && Target->State.bOpen);
    }
    if (Command == 8)
    {
        ServerProbeResult(Command, ProbeMessages.Num() >= 3);
        if (FParse::Param(FCommandLine::Get(), TEXT("NMRenderCapture")))
        {
            OpenChat();
            if (ChatInput)
            {
                ChatInput->SetText(FText::FromString(TEXT("UI 입력 테스트")));
                FScreenshotRequest::RequestScreenshot(FPaths::ProjectSavedDir() / TEXT("ServerPhase1/RenderedClient.png"), true, false);
                FTimerHandle Handle;
                GetWorld()->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, [this]
                {
                    const bool bFocused = bChatOpen && ChatInput.IsValid();
                    if (ChatInput) FSlateApplication::Get().SetKeyboardFocus(ChatInput, EFocusCause::SetDirectly);
                    FSlateApplication::Get().ProcessKeyDownEvent(FKeyEvent(EKeys::Enter, FModifierKeysState(), 0, false, 0, 0));
                    UE_LOG(LogMuseumServer, Display, TEXT("PROBE_CHAT_UI focused=%d committed=%d"), bFocused, !bChatOpen);
                }), .5f, false);
            }
        }
    }
    if (Command == 9)
    {
        bool bPassed = ProbeMovementObservations.Num() == 2;
        for (const auto& Entry : ProbeMovementObservations)
        {
            bPassed &= Entry.Value == 31;
            UE_LOG(LogMuseumServer, Display, TEXT("PROBE_REMOTE actor=%s mask=%d expected=31"), *GetNameSafe(Entry.Key.Get()), Entry.Value);
        }
        ServerProbeResult(Command, bPassed);
    }
    if (Command == 10) ServerProbeResult(Command, Target && Target->State.Holder && Target->State.Holder->HeldItem == Target);
    if (Command == 11) ServerProbeResult(Command, Target && !Target->State.bOpen);
    if (Command == 12) ServerProbeResult(Command, Target && Target->State.bOpen);
#endif
}

void ANMPlayerController::ServerProbeResult_Implementation(int32 Command, bool bPassed)
{
#if !UE_BUILD_SHIPPING
    if (!FParse::Param(FCommandLine::Get(), TEXT("NMNetTest"))) return;
    if (Command == 0) bProbeReady = bPassed;
    ProbeResults.Add(Command, bPassed);
    UE_LOG(LogMuseumServer, Log, TEXT("PROBE_RESULT player=%s command=%d passed=%d"), *GetNameSafe(PlayerState), Command, bPassed);
#endif
}

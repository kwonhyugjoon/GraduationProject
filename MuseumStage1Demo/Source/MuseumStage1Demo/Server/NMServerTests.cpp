#include "NMPlayerController.h"
#include "NMMovementComponent.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FNMChatPolicyTest, "Museum.Server.ChatPolicy", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FNMChatPolicyTest::RunTest(const FString& Parameters)
{
    FString Clean;
    TestFalse(TEXT("Empty"), NMChat::Validate(TEXT(""), Clean));
    TestFalse(TEXT("Whitespace"), NMChat::Validate(TEXT("   "), Clean));
    TestFalse(TEXT("Multiline"), NMChat::Validate(TEXT("hello\nworld"), Clean));
    TestFalse(TEXT("Bidi spoof"), NMChat::Validate(FString(TEXT("abc")) + TCHAR(0x202e), Clean));
    TestFalse(TEXT("Zero width"), NMChat::Validate(FString::ChrN(1, TCHAR(0x200b)), Clean));
    TestFalse(TEXT("Unpaired surrogate"), NMChat::Validate(FString::ChrN(1, TCHAR(0xd800)), Clean));
    TestTrue(TEXT("Paired emoji"), NMChat::Validate(FString::ChrN(1, TCHAR(0xd83d)) + TCHAR(0xde00), Clean));
    TestFalse(TEXT("201 units"), NMChat::Validate(FString::ChrN(201, TEXT('a')), Clean));
    TestTrue(TEXT("200 units"), NMChat::Validate(FString::ChrN(200, TEXT('a')), Clean));
    TestTrue(TEXT("Korean"), NMChat::Validate(TEXT("  안녕하세요  "), Clean));
    TestEqual(TEXT("Trim"), Clean, FString(TEXT("안녕하세요")));
    return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FNMSprintPredictionTest, "Museum.Server.SprintSavedMoves", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FNMSprintPredictionTest::RunTest(const FString& Parameters)
{
    UNMMovementComponent* Movement = NewObject<UNMMovementComponent>();
    Movement->MovementMode = MOVE_Walking;
    Movement->UpdateFromCompressedFlags(0);
    TestEqual(TEXT("Walk speed"), Movement->GetMaxSpeed(), 300.f);
    Movement->UpdateFromCompressedFlags(FSavedMove_Character::FLAG_Custom_0);
    TestEqual(TEXT("Sprint speed fixed on server"), Movement->GetMaxSpeed(), 520.f);
    auto* Prediction = static_cast<FNetworkPredictionData_Client_Character*>(Movement->GetPredictionData_Client());
    FSavedMovePtr Sprint = Prediction->AllocateNewMove();
    FSavedMovePtr Walk = Prediction->AllocateNewMove();
    Walk->Clear(); Sprint->Clear();
    TestEqual(TEXT("Clear resets compressed sprint flag"), Sprint->GetCompressedFlags() & FSavedMove_Character::FLAG_Custom_0, 0);
    return true;
}
#endif

#include "NMPlayerController.h"
#include "NMMovementComponent.h"
#include "Misc/AutomationTest.h"
#include "../PatrolEquipmentComponent.h"

#if WITH_DEV_AUTOMATION_TESTS
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FNMEquipmentDefinitionTest, "Museum.Server.EquipmentDefinitions", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
bool FNMEquipmentDefinitionTest::RunTest(const FString& Parameters)
{
    auto* Equipment = NewObject<UPatrolEquipmentComponent>();
    TestTrue(TEXT("Replicated by default"), Equipment->GetIsReplicated());
    TestTrue(TEXT("Flashlight slot"), Equipment->IsValidSlot(1));
    TestTrue(TEXT("Notebook slot"), Equipment->IsValidSlot(2));
    TestTrue(TEXT("Empty slot"), Equipment->IsValidSlot(3));
    TestFalse(TEXT("Negative overflow input"), Equipment->IsValidSlot(MIN_int32));
    TestFalse(TEXT("Unknown slot"), Equipment->IsValidSlot(99));
    TestFalse(TEXT("Zero slot"), Equipment->IsValidSlot(0));
    TestTrue(TEXT("Torch definition produces light"), Equipment->WorldItems[0].bHasLight);
    TestFalse(TEXT("Book definition has no light"), Equipment->WorldItems[1].bHasLight);
    TestEqual(TEXT("Grip bone/socket"), Equipment->WorldItems[0].GripSocket, FName(TEXT("hand_r")));
    TestTrue(TEXT("World props are separate assets"), Equipment->WorldItems[0].Mesh.ToString().Contains(TEXT("/Game/Server/Equipment/")));
    return true;
}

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

#include "NMCharacter.h"
#include "NMInteractable.h"
#include "NMMovementComponent.h"
#include "NMPlayerController.h"
#include "../PatrolEquipmentComponent.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/InputComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/SpringArmComponent.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"
#include "Animation/AnimInstance.h"

ANMCharacter::ANMCharacter(const FObjectInitializer& Initializer)
    : Super(Initializer.SetDefaultSubobjectClass<UNMMovementComponent>(ACharacter::CharacterMovementComponentName))
{
    bReplicates = true;
    SetReplicateMovement(true);
    PrimaryActorTick.bCanEverTick = true;
    GetCapsuleComponent()->InitCapsuleSize(35.f, 90.f);
    bUseControllerRotationYaw = true;
    GetCharacterMovement()->bOrientRotationToMovement = false;
    GetCharacterMovement()->JumpZVelocity = 420.f;
    GetCharacterMovement()->GravityScale = 1.2f;
    GetCharacterMovement()->MaxStepHeight = 35.f;
    GetCharacterMovement()->MaxWalkSpeed = 300.f;

    USpringArmComponent* Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraArm"));
    Arm->SetupAttachment(GetRootComponent());
    Arm->SetRelativeLocation(FVector(0, 0, 65));
    Arm->SetRelativeRotation(FRotator(0, 180, 0));
    Arm->TargetArmLength = 28.f;
    Arm->ProbeSize = 5.f;
    Arm->bInheritPitch = Arm->bInheritRoll = false;
    Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
    Camera->SetupAttachment(Arm);
    Camera->bUsePawnControlRotation = true;
    Camera->FieldOfView = 85.f;

    static ConstructorHelpers::FObjectFinder<USkeletalMesh> WorldMesh(TEXT("/Game/Stage1/FirstPerson/Patrol/SK_PatrolWorld"));
    static ConstructorHelpers::FObjectFinder<USkeletalMesh> ViewMesh(TEXT("/Game/Stage1/FirstPerson/Patrol/SK_PatrolBody"));
    static ConstructorHelpers::FClassFinder<UAnimInstance> Anim(TEXT("/Game/Stage1/FirstPerson/Patrol/Animations/ABP_PatrolLocomotion"));
    GetMesh()->SetSkeletalMesh(WorldMesh.Object);
    GetMesh()->SetAnimInstanceClass(Anim.Class);
    GetMesh()->SetRelativeLocationAndRotation(FVector(-18, 0, -90), FRotator(0, 270, 0));
    GetMesh()->SetOwnerNoSee(true);
    GetMesh()->SetCollisionProfileName(TEXT("NoCollision"));
    GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones;
    USkeletalMeshComponent* View = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("FirstPersonBody"));
    View->SetupAttachment(GetRootComponent());
    View->SetSkeletalMesh(ViewMesh.Object);
    View->SetAnimInstanceClass(Anim.Class);
    View->SetRelativeLocationAndRotation(FVector(-18, 0, -90), FRotator(0, 270, 0));
    View->SetOnlyOwnerSee(true);
    View->SetCastShadow(false);
    View->SetCollisionProfileName(TEXT("NoCollision"));
    Equipment = CreateDefaultSubobject<UPatrolEquipmentComponent>(TEXT("PatrolEquipment"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Flashlight(TEXT("/Game/Stage1/Equipment/SM_PatrolFlashlightView"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Notebook(TEXT("/Game/Stage1/Equipment/SM_PatrolNotebookView"));
    Equipment->FlashlightViewMesh = Flashlight.Object;
    Equipment->NotebookViewMesh = Notebook.Object;
}

void ANMCharacter::SetupPlayerInputComponent(UInputComponent* Input)
{
    Super::SetupPlayerInputComponent(Input);
    Input->BindAxis(TEXT("MoveForward"), this, &ANMCharacter::Forward);
    Input->BindAxis(TEXT("MoveRight"), this, &ANMCharacter::Right);
    Input->BindAxis(TEXT("Turn"), this, &ANMCharacter::Turn);
    Input->BindAxis(TEXT("LookUp"), this, &ANMCharacter::Look);
    Input->BindAction(TEXT("Jump"), IE_Pressed, this, &ACharacter::Jump);
    Input->BindAction(TEXT("Jump"), IE_Released, this, &ACharacter::StopJumping);
    Input->BindAction(TEXT("Sprint"), IE_Pressed, this, &ANMCharacter::SprintOn);
    Input->BindAction(TEXT("Sprint"), IE_Released, this, &ANMCharacter::SprintOff);
    Input->BindKey(EKeys::E, IE_Pressed, this, &ANMCharacter::Interact);
    Input->BindKey(EKeys::G, IE_Pressed, this, &ANMCharacter::Drop);
    Input->BindKey(EKeys::Enter, IE_Pressed, this, &ANMCharacter::Chat);
}

void ANMCharacter::Forward(float Value) { if (Controller) AddMovementInput(FRotationMatrix(FRotator(0, Controller->GetControlRotation().Yaw, 0)).GetUnitAxis(EAxis::X), Value); }
void ANMCharacter::Right(float Value) { if (Controller) AddMovementInput(FRotationMatrix(FRotator(0, Controller->GetControlRotation().Yaw, 0)).GetUnitAxis(EAxis::Y), Value); }
void ANMCharacter::Turn(float Value) { AddControllerYawInput(Value); }
void ANMCharacter::Look(float Value) { AddControllerPitchInput(Value); }
void ANMCharacter::SprintOn() { SetSprint(true); }
void ANMCharacter::SprintOff() { SetSprint(false); }
void ANMCharacter::SetSprint(bool bEnabled) { CastChecked<UNMMovementComponent>(GetCharacterMovement())->bWantsSprint = bEnabled; }
void ANMCharacter::Interact() { if (auto* PC = Cast<ANMPlayerController>(Controller)) PC->InteractFocused(); }
void ANMCharacter::Drop() { if (auto* PC = Cast<ANMPlayerController>(Controller)) PC->ServerDropItem(); }
void ANMCharacter::Chat() { if (auto* PC = Cast<ANMPlayerController>(Controller)) PC->OpenChat(); }

void ANMCharacter::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    const bool bSprint = CastChecked<UNMMovementComponent>(GetCharacterMovement())->bWantsSprint;
    if (HasAuthority()) bSprinting = bSprint;
    if (IsLocallyControlled()) Equipment->bSprinting = bSprint;
}

void ANMCharacter::EndPlay(const EEndPlayReason::Type Reason)
{
    if (HasAuthority() && IsValid(HeldItem)) HeldItem->Drop(this, true);
    Super::EndPlay(Reason);
}

void ANMCharacter::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ANMCharacter, HeldItem);
    DOREPLIFETIME_CONDITION(ANMCharacter, bSprinting, COND_SimulatedOnly);
}

#include "NMInteractable.h"
#include "NMCharacter.h"
#include "NMGameMode.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"

ANMInteractable::ANMInteractable()
{
    bReplicates = true;
    SetReplicateMovement(true);
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
    Mesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ObjectMesh"));
    Mesh->SetupAttachment(GetRootComponent());
    Mesh->SetCollisionProfileName(TEXT("BlockAllDynamic"));
    static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube"));
    Mesh->SetStaticMesh(Cube.Object);
}

void ANMInteractable::BeginPlay() { Super::BeginPlay(); ApplyState(); }

bool ANMInteractable::CanInteract(const ANMCharacter* Character) const
{
    if (!HasAuthority() || !IsValid(Character) || Character->GetWorld() != GetWorld()
        || !Character->GetController() || IsActorBeingDestroyed()) return false;
    const float Range = FMath::Clamp(UseDistance, 50.f, 300.f);
    if (FVector::DistSquared(Character->GetActorLocation(), GetActorLocation()) > FMath::Square(Range)) return false;
    FVector Eye; FRotator Rotation;
    Character->GetActorEyesViewPoint(Eye, Rotation);
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(NMInteraction), false, Character);
    const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, Eye, GetActorLocation(), ECC_Visibility, Query);
    return !bHit || Hit.GetActor() == this;
}

bool ANMInteractable::TryInteract(ANMCharacter* Character)
{
    if (!CanInteract(Character)) return false;
    if (Kind == ENMInteractionKind::Item)
    {
        // A server game-thread transaction: the first request assigns BOTH references.
        if (IsValid(State.Holder) || IsValid(Character->HeldItem)) return false;
        State.Holder = Character;
        Character->HeldItem = this;
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        AttachToComponent(Character->GetRootComponent(), FAttachmentTransformRules::SnapToTargetNotIncludingScale);
        SetActorRelativeLocation(FVector(55, 0, 15));
    }
    else
    {
        const double Now = GetWorld()->GetTimeSeconds();
        if (Now - LastToggle < .25) return false;
        LastToggle = Now;
        State.bOpen = !State.bOpen;
    }
    CommitState();
    return true;
}

bool ANMInteractable::Drop(ANMCharacter* Character, bool bDisconnect)
{
    if (!HasAuthority() || !IsValid(Character) || State.Holder != Character || Character->HeldItem != this) return false;
    FVector Direction = Character->GetActorForwardVector();
    FVector Position = Character->GetActorLocation() + Direction * 100.f;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(NMDrop), false, Character);
    Query.AddIgnoredActor(this);
    FHitResult Hit;
    const FVector Start = Character->GetActorLocation();
    if (GetWorld()->SweepSingleByChannel(Hit, Start, Position, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(22.f), Query))
        Position = Hit.Location - Direction * 5.f;
    if (GetWorld()->LineTraceSingleByChannel(Hit, Position, Position - FVector(0, 0, 250), ECC_Visibility, Query))
        Position = Hit.Location + FVector(0, 0, 22);
    if (!bDisconnect && GetWorld()->OverlapBlockingTestByChannel(Position, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(20.f), Query)) return false;
    DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
    SetActorLocation(Position);
    State.Holder = nullptr;
    Character->HeldItem = nullptr;
    CommitState();
    return true;
}

void ANMInteractable::CommitState()
{
    ++State.Revision;
    ApplyState();
    ForceNetUpdate();
    UE_LOG(LogMuseumServer, Log, TEXT("OBJECT name=%s kind=%d revision=%d open=%d holder=%s"), *GetName(), int32(Kind), State.Revision, State.bOpen, *GetNameSafe(State.Holder));
}

void ANMInteractable::OnRep_State() { ApplyState(); }
void ANMInteractable::ApplyState()
{
    // Visual offsets are absolute, so repeated RepNotify and late join are idempotent.
    Mesh->SetRelativeRotation(Kind == ENMInteractionKind::Door && State.bOpen ? FRotator(0, 90, 0) : FRotator::ZeroRotator);
    Mesh->SetRelativeLocation(Kind == ENMInteractionKind::Shutter && State.bOpen ? FVector(0, 0, 220) : FVector::ZeroVector);
    Mesh->SetCollisionEnabled(State.Holder || (Kind != ENMInteractionKind::Item && State.bOpen)
        ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
    StateChanged();
}

void ANMInteractable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(ANMInteractable, Kind);
    DOREPLIFETIME(ANMInteractable, State);
}

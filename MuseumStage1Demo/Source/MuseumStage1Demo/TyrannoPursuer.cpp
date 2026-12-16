#include "TyrannoPursuer.h"

#include "PatrolEquipmentComponent.h"
#include "Animation/AnimSequence.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Animation/Skeleton.h"
#include "Components/PoseableMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"

namespace
{
constexpr float WalkSpeed = 125.f;
constexpr float RunSpeed = 480.f;
constexpr float RunTurnRadius = 600.f;
constexpr float HitPlaneDistance = 260.54f;
constexpr float ScrapePlaneDistance = 136.f;
constexpr float PoseFade = .22f;
constexpr float StunLength = 1.35f;
constexpr float PlayerStunLength = 1.5f;
constexpr float ExitDistance = 485.f;
constexpr float PlinthRadiusX = 255.f;
constexpr float PlinthRadiusY = 225.f;

struct FTyrannoRefPoint
{
    const TCHAR* Bone;
    FVector Rest;
};
#include "TyrannoContactData.inl"

float YawTowards(const FVector& Offset)
{
    return FMath::RadiansToDegrees(FMath::Atan2(Offset.Y, Offset.X));
}

FVector Forward(float Yaw)
{
    return FRotator(0, Yaw, 0).Vector();
}

float TurnBy(float From, float To, float MaxDegrees)
{
    return From + FMath::Clamp(FMath::FindDeltaAngleDegrees(From, To), -MaxDegrees, MaxDegrees);
}

float Smooth(float Alpha)
{
    return FMath::SmoothStep(0.f, 1.f, FMath::Clamp(Alpha, 0.f, 1.f));
}
}

ATyrannoPursuer::ATyrannoPursuer()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.TickGroup = TG_PrePhysics;
    Body = CreateDefaultSubobject<UPoseableMeshComponent>(TEXT("TyrannoBody"));
    SetRootComponent(Body);
    Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Body->SetCastShadow(true);
    Body->bUseAttachParentBound = false;
    Body->BoundsScale = 1.55f;

    ExhibitBlocker = CreateDefaultSubobject<UCapsuleComponent>(TEXT("ExhibitBlocker"));
    ExhibitBlocker->SetupAttachment(Body);
    ExhibitBlocker->InitCapsuleSize(86.f, 130.f);
    ExhibitBlocker->SetRelativeLocation(FVector(0,0,130));
    ExhibitBlocker->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    ExhibitBlocker->SetCollisionResponseToAllChannels(ECR_Ignore);
    ExhibitBlocker->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
    ExhibitBlocker->CanCharacterStepUpOn = ECB_No;
    ExhibitBlocker->SetGenerateOverlapEvents(false);
}

void ATyrannoPursuer::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    if (FossilMesh != Body->GetSkinnedAsset()) Body->SetSkinnedAssetAndUpdate(FossilMesh);
}

void ATyrannoPursuer::BeginPlay()
{
    Super::BeginPlay();
    if (!FossilMesh || !Idle || !Walk || !Run || PatrolPoints.IsEmpty())
    {
        UE_LOG(LogTemp, Error, TEXT("Tyranno needs its mesh, locomotion clips and patrol points."));
        SetActorTickEnabled(false);
        return;
    }
    if (const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0))
        PlayerStartPosition = Player->GetActorLocation();
    ExhibitPose = GetActorTransform();
    LastSafe = GetActorLocation();
    ReturnZ = FloorAt(ExhibitPose.GetLocation() + ExhibitPose.GetRotation().GetForwardVector() * ExitDistance, 0.f);
    PreparePose();
    bInitialized = true;
    EvaluatePose(0.f);
}

void ATyrannoPursuer::SetPattern(ETyrannoPattern Next)
{
    if (Next == Pattern) return;
    if (bInitialized && Body->GetBoneSpaceTransforms().Num() == Reference.Num())
    {
        BlendFrom = Body->GetBoneSpaceTransforms();
        BlendTime = 0.f;
    }
    if (Pattern == ETyrannoPattern::Exhibit)
    {
        ExhibitBlocker->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    }
    Pattern = Next;
    Elapsed = 0.f;
    UE_LOG(LogTemp, Log, TEXT("Tyranno pattern %s"), *UEnum::GetValueAsString(Pattern));
}

void ATyrannoPursuer::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!bInitialized) return;
    float Remaining = FMath::Min(DeltaSeconds, .10f);
    while (Remaining > KINDA_SMALL_NUMBER)
    {
        const float Dt = FMath::Min(Remaining, 1.f / 60.f);
        Step(Dt);
        Remaining -= Dt;
    }
    EvaluatePose(FMath::Min(DeltaSeconds, .10f));
    UpdatePlayerContact(DeltaSeconds);
}

void ATyrannoPursuer::EndPlay(EEndPlayReason::Type Reason)
{
    RecoverPlayer();
    Super::EndPlay(Reason);
}

bool ATyrannoPursuer::CanRestoreNear(const APawn* Player) const
{
    const ACharacter* Character = Cast<ACharacter>(Player);
    if (!Character) return false;
    const float Clearance = ExhibitBlocker->GetScaledCapsuleRadius() +
        Character->GetCapsuleComponent()->GetScaledCapsuleRadius() + 4.f;
    return FVector::DistSquared2D(ExhibitPose.GetLocation(), Player->GetActorLocation()) > FMath::Square(Clearance);
}

void ATyrannoPursuer::RestoreExhibit()
{
    RecoverPlayer();
    TargetMemory = 0.f;
    Action = nullptr;
    SetPattern(ETyrannoPattern::Exhibit);
    BlendTime = PoseFade;
    SetActorTransform(ExhibitPose);
    EvaluatePose(0.f);
    ExhibitBlocker->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    SetActorTickEnabled(false);
}

bool ATyrannoPursuer::TouchesPlayer(const ACharacter* Player)
{
    const FVector Center = Player->GetActorLocation();
    if (FVector::DistSquared(Center, GetActorLocation()) > FMath::Square(660.f)) return false;
    const UCapsuleComponent* Capsule = Player->GetCapsuleComponent();
    const float Radius = Capsule->GetScaledCapsuleRadius();
    const float Shaft = Capsule->GetScaledCapsuleHalfHeight() - Radius;

    // Test the final animated bone envelopes, including the feet and the swinging tail.
    ToComponentSpace(Pose, ComponentPose);
    for (int32 i = 0; i < ComponentPose.Num(); ++i)
    {
        if (BodySamples[i].IsEmpty()) continue;
        const FTransform BoneWorld = ComponentPose[i] * GetActorTransform();
        FBox Bounds(ForceInit);
        for (const FVector& Sample : BodySamples[i]) Bounds += BoneWorld.TransformPosition(Sample);
        const FBox Extended = Bounds.ExpandBy(FVector(0,0,Shaft));
        if (Extended.ComputeSquaredDistanceToPoint(Center) > FMath::Square(Radius)) continue;
        // A long limb can swing over a barrier. Do not hit a player sheltered behind it.
        FCollisionQueryParams Query(SCENE_QUERY_STAT(TyrannoContact), false, this);
        Query.AddIgnoredActor(Player);
        return !GetWorld()->LineTraceTestByChannel(GetActorLocation() + FVector(0,0,134), Center, ECC_Visibility, Query);
    }
    return false;
}

void ATyrannoPursuer::UpdatePlayerContact(float Dt)
{
    ACharacter* Player = UGameplayStatics::GetPlayerCharacter(this, 0);
    if (bPlayerStunned)
    {
        PlayerStunTime += Dt;
        if (!Player || Player != LaunchedPlayer.Get() || PlayerStunTime >= PlayerStunLength)
        {
            RecoverPlayer();
        }
        else if (PlayerStunTime > .10f && Player->GetCharacterMovement()->IsMovingOnGround())
        {
            bLaunchInFlight = false;
        }
        return;
    }
    if (!Player || Pattern == ETyrannoPattern::Exhibit) return;
    if (bWaitingForPlayerInput && !Player->GetCharacterMovement()->GetCurrentAcceleration().IsNearlyZero())
    {
        bWaitingForPlayerInput = false;
    }
    if (!TouchesPlayer(Player))
    {
        bContactLatched = false;
        return;
    }
    if (bContactLatched || Pattern == ETyrannoPattern::Stunned) return;

    bContactLatched = true;
    bPlayerStunned = true;
    bWaitingForPlayerInput = true;
    PlayerStunTime = 0.f;
    TargetMemory = 0.f;
    TargetSeen = FVector::ZeroVector;
    NoTargetTime = 0.f;
    if (Pattern == ETyrannoPattern::Chase || Pattern == ETyrannoPattern::RunStop || Pattern == ETyrannoPattern::SkidTurn)
    {
        EnterPatrol();
    }

    LaunchedPlayer = Player;
    StunnedController = Cast<APlayerController>(Player->GetController());
    if (APlayerController* PC = StunnedController.Get())
    {
        PC->SetIgnoreMoveInput(true);
        if (PC->PlayerCameraManager)
            PC->PlayerCameraManager->StartCameraFade(.58f, 0.f, PlayerStunLength, FLinearColor::Black, false, false);
    }
    if (UPatrolEquipmentComponent* Gear = Player->FindComponentByClass<UPatrolEquipmentComponent>())
        Gear->SetIncapacitated(true);
    Player->StopJumping();
    SavedJumpCount = Player->JumpMaxCount;
    Player->JumpMaxCount = 0;
    Player->ConsumeMovementInputVector();
    FVector Away = (Player->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
    if (Away.IsNearlyZero()) Away = GetActorForwardVector();
    bLaunchInFlight = true;
    Player->GetCapsuleComponent()->OnComponentHit.AddUniqueDynamic(this, &ATyrannoPursuer::OnPlayerHit);
    Player->LaunchCharacter(Away * 780.f + FVector(0,0,325), true, true);
    ++PlayerHits;
    OnContact(TEXT("PlayerLaunched"));
}

void ATyrannoPursuer::OnPlayerHit(UPrimitiveComponent* Component, AActor* Other, UPrimitiveComponent* OtherComponent,
    FVector NormalImpulse, const FHitResult& Hit)
{
    if (!bLaunchInFlight || !Hit.bBlockingHit || Other == this) return;
    if (Hit.ImpactNormal.Z > .55f)
    {
        bLaunchInFlight = false;
        return;
    }
    if (FMath::Abs(Hit.ImpactNormal.Z) > .2f || Hit.bStartPenetrating) return;

    // Check that the same vertical surface continues above display cases and benches.
    const FVector High = Hit.ImpactPoint + FVector(0,0,165);
    FHitResult Upper;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(LaunchedPlayerWall), false, Component->GetOwner());
    if (GetWorld()->LineTraceSingleByChannel(Upper, High + Hit.ImpactNormal * 22.f,
        High - Hit.ImpactNormal * 22.f, ECC_Visibility, Query) &&
        Upper.GetComponent() == OtherComponent && FVector::DotProduct(Upper.ImpactNormal,Hit.ImpactNormal) > .95f)
    {
        bLaunchInFlight = false;
        ++PlayerWallHits;
        OnContact(TEXT("PlayerWallImpact"));
    }
}

void ATyrannoPursuer::RecoverPlayer()
{
    if (!bPlayerStunned) return;
    bPlayerStunned = false;
    bLaunchInFlight = false;
    if (ACharacter* Player = LaunchedPlayer.Get())
    {
        Player->GetCapsuleComponent()->OnComponentHit.RemoveDynamic(this, &ATyrannoPursuer::OnPlayerHit);
        Player->JumpMaxCount = SavedJumpCount;
        if (UPatrolEquipmentComponent* Gear = Player->FindComponentByClass<UPatrolEquipmentComponent>())
            Gear->SetIncapacitated(false);
    }
    if (APlayerController* PC = StunnedController.Get()) PC->SetIgnoreMoveInput(false);
    LaunchedPlayer.Reset();
    StunnedController.Reset();
}

void ATyrannoPursuer::Step(float Dt)
{
    Elapsed += Dt;
    BlendTime += Dt;
    TurnCooldown = FMath::Max(0.f, TurnCooldown - Dt);
    ChaseRetryDelay = FMath::Max(0.f, ChaseRetryDelay - Dt);
    if (Pattern == ETyrannoPattern::Exhibit)
    {
        const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
        if (!Player) return;
        if (!PlayerStartPosition.IsSet()) PlayerStartPosition = Player->GetActorLocation();
        if (FVector::DistSquared2D(Player->GetActorLocation(), PlayerStartPosition.GetValue()) >= FMath::Square(WakeDistance))
        {
            SetPattern(ETyrannoPattern::Dismount);
            SpeedNow = WalkSpeed;
        }
        return;
    }
    if (Pattern == ETyrannoPattern::Dismount)
    {
        DismountPattern(Dt);
        return;
    }

    FVector Detected;
    if (!bPlayerStunned && !bWaitingForPlayerInput && ChaseRetryDelay <= 0.f && SeesMovingPlayer(Detected))
    {
        TargetSeen = Detected;
        TargetMemory = 1.65f;
        NoTargetTime = 0.f;
    }
    else
    {
        TargetMemory = FMath::Max(0.f, TargetMemory - Dt);
        NoTargetTime += Dt;
    }

    switch (Pattern)
    {
    case ETyrannoPattern::Patrol:
    {
        if (TargetMemory > 0.f)
        {
            SetPattern(ETyrannoPattern::Chase);
            break;
        }
        if (ScrapePatrolEntry.IsNearlyZero() && NoTargetTime >= ScrapeAfterSeconds)
        {
            SetPattern(ETyrannoPattern::ScrapeApproach);
            break;
        }
        if (FVector::DistSquared2D(GetActorLocation(), PatrolPoints[PatrolIndex]) < FMath::Square(155.f))
        {
            const bool bReadyToScrape = NoTargetTime >= ScrapeAfterSeconds &&
                PatrolPoints[PatrolIndex].Equals(ScrapePatrolEntry, 1.f) && GetActorForwardVector().Y > .45;
            PatrolIndex = (PatrolIndex + 1) % PatrolPoints.Num();
            if (bReadyToScrape)
            {
                SetPattern(ETyrannoPattern::ScrapeApproach);
                break;
            }
        }
        const FVector PreviousOrigin = GetActorLocation();
        WalkPattern(Dt, PatrolPoints[PatrolIndex], WalkSpeed, 68.f, true);
        RecordPatrolProgress(Dt, PreviousOrigin);
        break;
    }

    case ETyrannoPattern::Chase:
        ChasePattern(Dt);
        break;

    case ETyrannoPattern::ScrapeApproach:
        if (TargetMemory > 0.f)
        {
            SetPattern(ETyrannoPattern::Chase);
            break;
        }
        if (FVector::DistSquared2D(GetActorLocation(), ScrapePosition) < FMath::Square(155.f) &&
            FMath::Abs(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw, 90.f)) < 100.f)
        {
            FHitResult Face;
            const FVector Start = ScrapePosition + FVector(60, 0, 160);
            FCollisionQueryParams Query(SCENE_QUERY_STAT(TyrannoScrapeWall), false, this);
            if (ScrapeRight && GetWorld()->LineTraceSingleByChannel(Face, Start, Start - FVector(310,0,0),
                    ECC_Visibility, Query) && Face.ImpactNormal.X > .7)
            {
                BeginAction(ETyrannoPattern::WallScrape, ScrapeRight, false);
                WallNormal = FVector(-1,0,0);
                WallPlane = FVector::DotProduct(Face.ImpactPoint, WallNormal);
                const FVector AtWall(Face.ImpactPoint.X + ScrapePlaneDistance, ScrapePosition.Y, ScrapePosition.Z);
                ActionAnchor = FTransform(FRotator(0,90,0), AtWall);
                break;
            }
        }
        if (Elapsed > 18.f)
        {
            const bool bFromRoute = !ScrapePatrolEntry.IsNearlyZero();
            NoTargetTime = bFromRoute ? 0.f : ScrapeAfterSeconds * .65f;
            EnterPatrol(bFromRoute);
            break;
        }
        // Meet the lane from the south so the long tail stays inside the atrium.
        {
            const FVector Lane(ScrapePosition.X + 185.f, ScrapePosition.Y - 240.f, 0);
            const bool bInLane = GetActorLocation().X < Lane.X + 130.f &&
                GetActorLocation().Y < ScrapePosition.Y + 160.f;
            const FVector Target = bInLane ? ScrapePosition + FVector(90,0,0) : Lane;
            WalkPattern(Dt, Target, WalkSpeed, 80.f, true);
        }
        break;

    case ETyrannoPattern::SkidTurn:
    case ETyrannoPattern::RunStop:
    case ETyrannoPattern::WallImpact:
    case ETyrannoPattern::WallScrape:
        ActionPattern(Dt);
        break;

    case ETyrannoPattern::Stunned:
        if (Elapsed >= StunLength)
        {
            TargetMemory = 0.f;
            bRecoveringPatrol = false;
            BackAwayEntry = GetActorLocation();
            BackAwayTarget = ActionStart.GetLocation();
            BackAwayYaw = FMath::RoundToFloat(ActionStart.Rotator().Yaw / 90.f) * 90.f;
            Action = nullptr;
            SetPattern(ETyrannoPattern::BackAway);
        }
        break;

    case ETyrannoPattern::BackAway:
        BackAwayPattern(Dt);
        break;

    default:
        break;
    }
}

bool ATyrannoPursuer::SeesMovingPlayer(FVector& Position) const
{
    const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0);
    if (!Player || Player->GetVelocity().SizeSquared2D() < FMath::Square(42.f)) return false;
    Position = Player->GetActorLocation();
    const FVector ToPlayer = Position - GetActorLocation();
    if (ToPlayer.SizeSquared2D() > FMath::Square(1670.f) || FMath::Abs(ToPlayer.Z) > 270.f) return false;
    if (FVector::DotProduct(GetActorForwardVector(), ToPlayer.GetSafeNormal2D()) < .40f) return false;
    const FVector Eye = GetActorLocation() + GetActorForwardVector() * 170.f + FVector(0,0,224);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(TyrannoVision), false, this);
    Query.AddIgnoredActor(Player);
    return !GetWorld()->LineTraceTestByChannel(Eye, Position + FVector(0,0,32), ECC_Visibility, Query);
}

float ATyrannoPursuer::FloorAt(const FVector& Point, float Fallback) const
{
    FHitResult Hit;
    FCollisionQueryParams Query(SCENE_QUERY_STAT(TyrannoFloor), false, this);
    if (const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0)) Query.AddIgnoredActor(Player);
    const FVector Start(Point.X, Point.Y, FMath::Max(Point.Z + 53., 106.));
    const FVector End(Point.X, Point.Y, -84.);
    if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Query) && Hit.ImpactNormal.Z > .55)
    {
        return static_cast<float>(Hit.ImpactPoint.Z + (Hit.ImpactPoint.Z > 40 && Hit.ImpactPoint.Z < 49 ? 4.f : 0.f));
    }
    return Fallback;
}

bool ATyrannoPursuer::IsClear(const FVector& Position, float Yaw, float HalfWidth) const
{
    // The long tail and head clear low furniture. The legs still have to step around it.
    const FVector Center = Position - Forward(Yaw) * 58.f + FVector(0,0,249);
    FCollisionQueryParams Query(SCENE_QUERY_STAT(TyrannoTurn), false, this);
    if (const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0)) Query.AddIgnoredActor(Player);
    const FQuat Rotation = FRotator(0,Yaw,0).Quaternion();
    return !GetWorld()->OverlapBlockingTestByChannel(Center, Rotation,
        ECC_Visibility, FCollisionShape::MakeBox(FVector(428, HalfWidth, 101)), Query) &&
        !GetWorld()->OverlapBlockingTestByChannel(Position + FVector(0,0,76), Rotation,
            ECC_Visibility, FCollisionShape::MakeBox(FVector(130,FMath::Min(HalfWidth, 111.f),70)), Query);
}

bool ATyrannoPursuer::IsTorsoPathClear(const FVector& From, const FVector& To, float Radius) const
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(TyrannoTorsoPath), false, this);
    if (const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0)) Query.AddIgnoredActor(Player);
    const FVector Offset(0, 0, 146);
    return !GetWorld()->SweepTestByChannel(From + Offset, To + Offset,
        FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(Radius), Query);
}

void ATyrannoPursuer::DismountPattern(float Dt)
{
    const float Distance = FMath::Min(Elapsed * WalkSpeed, ExitDistance);
    FVector Position = ExhibitPose.GetLocation() + ExhibitPose.GetRotation().GetForwardVector() * Distance;
    GaitPhase = FMath::Fmod(GaitPhase + Dt / Walk->GetPlayLength(), 1.f);
    if (DismountDropDistance < 0.f && Distance > 157.f)
    {
        // Keep the pelvis high until a complete foot, including the ankle, clears the rim.
        SampleClip(Walk, GaitPhase * Walk->GetPlayLength(), Pose);
        ToComponentSpace(Pose, ComponentPose);
        const FTransform Candidate(ExhibitPose.GetRotation(), Position);
        for (const FLeg& Leg : Legs)
        {
            bool bOnPlinth = false;
            for (int32 Bone : {Leg.Foot, Leg.Hock})
            {
                const FTransform WorldBone = ComponentPose[Bone] * Candidate;
                for (const FVector& Point : BodySamples[Bone])
                {
                    bOnPlinth |= IsOverPlinth(WorldBone.TransformPosition(Point));
                }
            }
            if (!bOnPlinth)
            {
                DismountDropDistance = Distance;
                break;
            }
        }
    }
    const float Drop = DismountDropDistance >= 0.f ? Smooth((Distance - DismountDropDistance) / 155.f) : 0.f;
    Position.Z = FMath::Lerp(ExhibitPose.GetLocation().Z, static_cast<double>(ReturnZ), Drop);
    SetActorLocation(Position);
    if (Distance >= ExitDistance)
    {
        LastSafe = Position;
        EnterPatrol();
    }
}

void ATyrannoPursuer::BackAwayPattern(float Dt)
{
    const FVector Origin = GetActorLocation();
    const float Yaw = GetActorRotation().Yaw;
    const float AlignmentTime = FMath::Max(.65f, FVector::Dist2D(BackAwayEntry, BackAwayTarget) / 114.f);
    const FVector LaneForward = Forward(BackAwayYaw);
    const FVector Next = Elapsed < AlignmentTime || bRecoveringPatrol ?
        FMath::Lerp(BackAwayEntry, BackAwayTarget, Smooth(Elapsed / AlignmentTime)) :
        Origin - LaneForward * (WalkSpeed * Dt);
    const float NextYaw = TurnBy(Yaw, BackAwayYaw, 63.f * Dt);
    const bool bCanRetreat = IsTorsoPathClear(Origin, Next, 82.f);
    if (bCanRetreat)
    {
        SetActorLocationAndRotation(Next, FRotator(0,NextYaw,0));
        GaitPhase = FMath::Fmod(GaitPhase - Dt / Walk->GetPlayLength() + 1.f, 1.f);
    }
    if (!bCanRetreat || (bRecoveringPatrol && Elapsed >= AlignmentTime))
    {
        LastSafe = GetActorLocation();
        WallNormal = FVector::ZeroVector;
        EnterPatrol();
        if (!bCanRetreat) RecoverBlockedPatrol();
        return;
    }
    if (Elapsed > AlignmentTime + .5f)
    {
        if (HasTurnSpace(GetActorLocation(), BackAwayYaw) || Elapsed > AlignmentTime + 10.f)
        {
            LastSafe = GetActorLocation();
            WallNormal = FVector::ZeroVector;
            EnterPatrol();
        }
    }
}

void ATyrannoPursuer::EnterPatrol(bool bKeepNextPoint, int32 SkippedPoint)
{
    Action = nullptr;
    bUseActionRoot = false;
    bRecoveringPatrol = false;
    PatrolProgressTime = 0.f;
    SpeedBlend = 0.f;
    SpeedNow = WalkSpeed;
    if (bKeepNextPoint)
    {
        SetPattern(ETyrannoPattern::Patrol);
        return;
    }
    const FVector Origin = GetActorLocation();
    float Best = TNumericLimits<float>::Max();
    int32 BestReachable = INDEX_NONE;
    for (int32 i = 0; i < PatrolPoints.Num(); ++i)
    {
        if (i == SkippedPoint) continue;
        const FVector To = PatrolPoints[i] - Origin;
        const float Facing = FVector::DotProduct(GetActorForwardVector(), To.GetSafeNormal2D());
        // Discourage a U-turn as soon as we reach the first point after a chase.
        const FVector Outgoing = PatrolPoints[(i + 1) % PatrolPoints.Num()] - PatrolPoints[i];
        const float Alignment = FVector::DotProduct(To.GetSafeNormal2D(), Outgoing.GetSafeNormal2D());
        const float Score = To.Size2D() + 310.f * (1.f - Facing) + 580.f * FMath::Max(0.f, -Alignment);
        // Only select a nearby point on this side of the wall or closed exhibit.
        if (Score < Best && IsTorsoPathClear(Origin, PatrolPoints[i], 108.f))
        {
            Best = Score;
            BestReachable = i;
        }
    }
    if (BestReachable != INDEX_NONE) PatrolIndex = BestReachable;
    SetPattern(ETyrannoPattern::Patrol);
}

void ATyrannoPursuer::RememberClearLane(const FVector& Position)
{
    if (!ClearLanes.IsEmpty())
    {
        const double Gap = FVector::DistSquared2D(ClearLanes.Last(), Position);
        if (Gap < FMath::Square(96.f)) return;
        if (Gap > FMath::Square(650.f)) ClearLanes.Reset();
    }
    if (ClearLanes.Num() == 12) ClearLanes.RemoveAt(0);
    ClearLanes.Add(Position);
}

void ATyrannoPursuer::RecordPatrolProgress(float Dt, const FVector& PreviousOrigin)
{
    if (PatrolProgressTime <= 0.f)
    {
        PatrolProgressOrigin = PreviousOrigin;
        PatrolProgressYaw = GetActorRotation().Yaw;
    }
    PatrolProgressTime += Dt;
    if (PatrolProgressTime < 2.45f) return;
    PatrolProgressTime = 0.f;
    // Tiny alternating turns at an obstruction must not keep restarting the recovery timer.
    if (FVector::DistSquared2D(GetActorLocation(), PatrolProgressOrigin) < FMath::Square(100.f) &&
        FMath::Abs(FMath::FindDeltaAngleDegrees(PatrolProgressYaw, GetActorRotation().Yaw)) < 45.f)
    {
        RecoverBlockedPatrol();
    }
}

bool ATyrannoPursuer::HasTurnSpace(const FVector& Point, float Yaw) const
{
    for (int32 i = 0; i < 12; ++i)
    {
        if (!IsClear(Point, Yaw + i * 30.f, 140.f)) return false;
    }
    return true;
}

void ATyrannoPursuer::RecoverBlockedPatrol()
{
    const FVector Origin = GetActorLocation();
    const float Yaw = GetActorRotation().Yaw;
    // Prefer space for the entire skeleton to turn. Keep a short fallback in narrow aisles.
    FVector Retreat = Origin;
    const auto TryRetreat = [&](const FVector& Point)
    {
        const double Distance = FVector::DistSquared2D(Point, Origin);
        if (Distance < FMath::Square(145.f) || Distance > FMath::Square(530.f) ||
            !IsTorsoPathClear(Origin, Point) || !IsClear(Point, Yaw, 114.f)) return false;
        if (Retreat.Equals(Origin)) Retreat = Point;
        if (!HasTurnSpace(Point, Yaw)) return false;
        Retreat = Point;
        return true;
    };
    bool bHasTurnSpace = false;
    for (int32 i = ClearLanes.Num() - 1; i >= 0 && !bHasTurnSpace; --i)
    {
        bHasTurnSpace = TryRetreat(ClearLanes[i]);
    }
    for (float Direction : {180.f, 135.f, -135.f, 90.f, -90.f})
    {
        if (bHasTurnSpace) break;
        const FVector Offset = Forward(Yaw + Direction);
        bHasTurnSpace = TryRetreat(Origin + Offset * 340.f) || TryRetreat(Origin + Offset * 500.f);
    }
    TargetMemory = 0.f;
    ChaseRetryDelay = 2.6f;
    if (Retreat.Equals(Origin))
    {
        EnterPatrol(false, PatrolIndex);
        return;
    }
    BackAwayEntry = Origin;
    BackAwayTarget = Retreat;
    BackAwayYaw = Yaw;
    bRecoveringPatrol = true;
    UE_LOG(LogTemp, Log, TEXT("Tyranno recovering from a blocked patrol approach."));
    SetPattern(ETyrannoPattern::BackAway);
}

void ATyrannoPursuer::WalkPattern(float Dt, const FVector& Target, float Speed, float TurnRate, bool bCanBackUp)
{
    const FVector Origin = GetActorLocation();
    const float Yaw = GetActorRotation().Yaw;
    const float TargetYaw = YawTowards(Target - Origin);
    const float Error = FMath::Abs(FMath::FindDeltaAngleDegrees(Yaw, TargetYaw));
    const float Travel = Speed * Dt * FMath::GetMappedRangeValueClamped(FVector2D(28,125), FVector2D(1,.16), Error);
    const float HalfWidth = Pattern == ETyrannoPattern::ScrapeApproach ? 117.f : 140.f;
    if (Pattern == ETyrannoPattern::Patrol && Error > 70.f)
    {
        const float NextYaw = TurnBy(Yaw, TargetYaw, TurnRate * Dt);
        if (IsClear(Origin, NextYaw, HalfWidth))
        {
            SetActorRotation(FRotator(0,NextYaw,0));
            GaitPhase = FMath::Fmod(GaitPhase + Dt * .5f / Walk->GetPlayLength(), 1.f);
            return;
        }
    }
    bool bMoved = false;
    for (float Offset : {0.f, 24.f, -24.f, 60.f, -60.f})
    {
        const float NextYaw = TurnBy(Yaw, TargetYaw + Offset, TurnRate * Dt);
        FVector Next = Origin + Forward(NextYaw) * Travel;
        Next.Z = FMath::FInterpTo(Origin.Z, static_cast<double>(FloorAt(Next, Origin.Z)), Dt, 10.f);
        if (IsClear(Next, NextYaw, HalfWidth))
        {
            SetActorLocationAndRotation(Next, FRotator(0,NextYaw,0));
            LastSafe = Next;
            RememberClearLane(Next);
            GaitPhase = FMath::Fmod(GaitPhase + Dt * Travel / FMath::Max(WalkSpeed * Dt, .001f) / Walk->GetPlayLength(), 1.f);
            bMoved = true;
            break;
        }
        if (IsClear(Origin, NextYaw, HalfWidth)) SetActorRotation(FRotator(0,NextYaw,0));
    }
    if (!bMoved && bCanBackUp)
    {
        // The conservative turning footprint may overlap after a close wall animation.
        // A previous clear pose along the wall can leave the skeleton too close to turn.
        const bool bBackingOffPreviousWall = !WallNormal.IsNearlyZero() &&
            WallPlane - FVector::DotProduct(Origin, WallNormal) < 550.f;
        const FVector SafeDirection = (LastSafe - Origin).GetSafeNormal2D();
        const FVector Retreat = bBackingOffPreviousWall ? -WallNormal :
            (SafeDirection.IsNearlyZero() ? -GetActorForwardVector() : SafeDirection);
        const FVector Next = Origin + Retreat * Speed * .52f * Dt;
        FCollisionQueryParams Query(SCENE_QUERY_STAT(TyrannoRetreat), false, this);
        if (const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0)) Query.AddIgnoredActor(Player);
        const FVector TorsoHeight(0,0,139);
        const bool bTorsoCanRetreat = bBackingOffPreviousWall &&
            !GetWorld()->SweepTestByChannel(Origin + TorsoHeight, Next + TorsoHeight, FQuat::Identity,
                ECC_Visibility, FCollisionShape::MakeSphere(87.f), Query);
        if (IsClear(Next, GetActorRotation().Yaw, 105.f) || bTorsoCanRetreat)
        {
            SetActorLocation(Next);
            GaitPhase = FMath::Fmod(GaitPhase + Dt * .22f, 1.f);
        }
    }
}

void ATyrannoPursuer::ChasePattern(float Dt)
{
    if (TargetMemory <= 0.f || FVector::DistSquared2D(TargetSeen, GetActorLocation()) < FMath::Square(163.f))
    {
        if (RunStop) BeginAction(ETyrannoPattern::RunStop, RunStop, IsRootPathClear(RunStop));
        else EnterPatrol();
        return;
    }
    const FVector Origin = GetActorLocation();
    const float Yaw = GetActorRotation().Yaw;
    const float TargetYaw = YawTowards(TargetSeen - Origin);
    const float Angle = FMath::FindDeltaAngleDegrees(Yaw, TargetYaw);
    SpeedNow = FMath::FInterpConstantTo(SpeedNow, RunSpeed, Dt, 620.f);
    SpeedBlend = FMath::GetMappedRangeValueClamped(FVector2D(WalkSpeed,RunSpeed), FVector2D(0,1), SpeedNow);
    if (TurnCooldown <= 0.f && SpeedNow > 420.f && FMath::Abs(Angle) > 33.f && FMath::Abs(Angle) < 98.f)
    {
        UAnimSequence* Turn = Angle < 0.f ? SkidLeft : SkidRight;
        if (Turn && IsRootPathClear(Turn))
        {
            TurnCooldown = 2.35f;
            BeginAction(ETyrannoPattern::SkidTurn, Turn, true);
            return;
        }
    }
    const float NextYaw = TurnBy(Yaw, TargetYaw, FMath::RadiansToDegrees(SpeedNow / RunTurnRadius) * Dt);
    FVector Next = Origin + Forward((Yaw + NextYaw) * .5f) * SpeedNow * Dt;
    Next.Z = FMath::FInterpTo(Origin.Z, static_cast<double>(FloorAt(Next, Origin.Z)), Dt, 10.f);
    if (!IsClear(Next, NextYaw))
    {
        if (!TryWallImpact())
        {
            // A blocked chase must make progress on patrol before acquiring the same target again.
            TargetMemory = 0.f;
            ChaseRetryDelay = RunStop ? RunStop->GetPlayLength() + 2.2f : 2.2f;
            if (RunStop) BeginAction(ETyrannoPattern::RunStop, RunStop, false);
            else
            {
                EnterPatrol();
                RecoverBlockedPatrol();
            }
        }
        return;
    }
    SetActorLocationAndRotation(Next, FRotator(0,NextYaw,0));
    LastSafe = Next;
    RememberClearLane(Next);
    const float Rate = FMath::Lerp(1.f / Walk->GetPlayLength(), 1.f / Run->GetPlayLength(), SpeedBlend);
    GaitPhase = FMath::Fmod(GaitPhase + Rate * Dt, 1.f);
}

bool ATyrannoPursuer::FindWall(float Distance, FHitResult& Hit) const
{
    FCollisionQueryParams Query(SCENE_QUERY_STAT(TyrannoWallFace), false, this);
    if (const APawn* Player = UGameplayStatics::GetPlayerPawn(this, 0)) Query.AddIgnoredActor(Player);
    const FVector Origin = GetActorLocation() + FVector(0,0,171);
    float Best = TNumericLimits<float>::Max();
    for (float Angle : {0.f, -18.f, 18.f, -36.f, 36.f, -58.f, 58.f, -80.f, 80.f})
    {
        FHitResult Candidate;
        const FVector Direction = Forward(GetActorRotation().Yaw + Angle);
        if (GetWorld()->LineTraceSingleByChannel(Candidate, Origin, Origin + Direction * Distance, ECC_Visibility, Query)
            && FMath::Abs(Candidate.ImpactNormal.Z) < .18f)
        {
            // A case or bench in the way calls for a stop. Wall impact requires the
            // same vertical surface to continue above the furniture.
            const FVector UpperOrigin = Origin + FVector(0, 0, 171);
            FHitResult Upper;
            if (!GetWorld()->LineTraceSingleByChannel(Upper, UpperOrigin, UpperOrigin + Direction * Distance,
                    ECC_Visibility, Query) ||
                FVector::DotProduct(Upper.ImpactNormal, Candidate.ImpactNormal) < .94f ||
                FMath::Abs(FVector::DotProduct(Upper.ImpactPoint - Candidate.ImpactPoint, Candidate.ImpactNormal)) > 25.f)
            {
                continue;
            }
            const float Approach = FVector::DotProduct(-Candidate.ImpactNormal, GetActorForwardVector());
            const float Score = Candidate.Distance + FMath::Abs(Angle) * 1.3f - Approach * 115.f;
            if (Score < Best)
            {
                Best = Score;
                Hit = Candidate;
            }
        }
    }
    return Hit.bBlockingHit;
}

bool ATyrannoPursuer::TryWallImpact()
{
    FHitResult Hit;
    if (!HitLeft || !HitRight || !FindWall(625.f, Hit)) return false;
    const FVector ImpactNormal = -Hit.ImpactNormal.GetSafeNormal2D();
    const double ImpactPlane = FVector::DotProduct(ImpactNormal, Hit.ImpactPoint);
    const float FaceYaw = YawTowards(ImpactNormal);
    const float LeftYaw = FaceYaw + 50.f;
    const float RightYaw = FaceYaw - 50.f;
    const float Current = GetActorRotation().Yaw;
    const bool bLeft = FMath::Abs(FMath::FindDeltaAngleDegrees(Current, LeftYaw)) <
                       FMath::Abs(FMath::FindDeltaAngleDegrees(Current, RightYaw));
    const float ClipYaw = bLeft ? LeftYaw : RightYaw;
    FVector Anchor = GetActorLocation();
    Anchor += ImpactNormal * (ImpactPlane - FVector::DotProduct(Anchor, ImpactNormal) - HitPlaneDistance);
    Anchor.Z = FloorAt(Anchor, GetActorLocation().Z);
    UAnimSequence* Clip = bLeft ? HitLeft : HitRight;
    const FTransform ProposedAnchor(FRotator(0, ClipYaw, 0), Anchor);
    FVector Previous = GetActorLocation();
    for (int32 i = 1; i <= 12; ++i)
    {
        const float Time = Clip->GetPlayLength() * i / 12.f;
        const FVector Point = FMath::Lerp(GetActorLocation(),
            (RootDelta(Clip, Time) * ProposedAnchor).GetLocation(), Smooth(Time / .43f));
        if (!IsTorsoPathClear(Previous, Point, 78.f)) return false;
        Previous = Point;
    }
    WallNormal = ImpactNormal;
    WallPlane = ImpactPlane;
    BeginAction(ETyrannoPattern::WallImpact, Clip, true);
    ActionAnchor = ProposedAnchor;
    return true;
}

void ATyrannoPursuer::BeginAction(ETyrannoPattern Next, UAnimSequence* Clip, bool bUseRootMotion)
{
    Action = Clip;
    bUseActionRoot = bUseRootMotion;
    ActionStart = GetActorTransform();
    ActionAnchor = ActionStart;
    SetPattern(Next);
}

FTransform ATyrannoPursuer::RootDelta(UAnimSequence* Clip, float Seconds) const
{
    const FSkeletonPoseBoneIndex RootIndex(AnimIndices[0]);
    FTransform Start, End;
    Clip->GetBoneTransform(Start, RootIndex, FAnimExtractContext(0.), false);
    Clip->GetBoneTransform(End, RootIndex, FAnimExtractContext(static_cast<double>(Seconds)), false);
    return Start.Inverse() * End;
}

bool ATyrannoPursuer::IsRootPathClear(UAnimSequence* Clip) const
{
    const FTransform Origin = GetActorTransform();
    for (int32 i = 1; i <= 14; ++i)
    {
        const FTransform P = RootDelta(Clip, Clip->GetPlayLength() * i / 14.f) * Origin;
        if (!IsClear(P.GetLocation(), P.Rotator().Yaw)) return false;
    }
    return true;
}

void ATyrannoPursuer::ActionPattern(float Dt)
{
    if (!Action)
    {
        EnterPatrol();
        return;
    }
    const float Time = FMath::Min(Elapsed, Action->GetPlayLength());
    const bool bHit = Pattern == ETyrannoPattern::WallImpact;
    const bool bScrape = Pattern == ETyrannoPattern::WallScrape;
    const FTransform Motion = bUseActionRoot ? RootDelta(Action, Time) : FTransform::Identity;
    FTransform Next = Motion * ActionAnchor;
    if (bHit || bScrape)
    {
        FTransform Aligned = Next;
        Next.Blend(ActionStart, Aligned, Smooth(Time / (bHit ? .43f : .51f)));
    }
    SetActorLocationAndRotation(Next.GetLocation(), FRotator(0,Next.Rotator().Yaw,0));

    auto Crossed = [this, Dt](float Marker) { return Elapsed - Dt < Marker && Elapsed >= Marker; };
    if (bHit && Crossed(.50f))
    {
        ++BodyImpacts;
        OnContact(TEXT("BodyWallImpact"));
    }
    if (bHit && Crossed(2.f / 3.f))
    {
        ++TailImpacts;
        OnContact(TEXT("TailWallImpact"));
    }
    if (bScrape && (Crossed(.725f) || Crossed(176.f / 120.f)))
    {
        ++ScrapeStrikes;
        OnContact(TEXT("WallScrape"));
    }

    if (Elapsed < Action->GetPlayLength()) return;
    if (bHit)
    {
        SetPattern(ETyrannoPattern::Stunned);
        return;
    }
    if (bScrape) NoTargetTime = 0.f;
    if (Pattern == ETyrannoPattern::SkidTurn && TargetMemory > 0.f)
    {
        Action = nullptr;
        SetPattern(ETyrannoPattern::Chase);
        return;
    }
    // Sightings collected during the braking clip can already be behind the skeleton.
    if (Pattern == ETyrannoPattern::RunStop) TargetMemory = 0.f;
    const bool bRecoverFromStop = Pattern == ETyrannoPattern::RunStop && ChaseRetryDelay > 0.f;
    EnterPatrol(bScrape && !ScrapePatrolEntry.IsNearlyZero());
    if (bRecoverFromStop) RecoverBlockedPatrol();
}

void ATyrannoPursuer::PreparePose()
{
    const FReferenceSkeleton& Ref = FossilMesh->GetRefSkeleton();
    const FReferenceSkeleton& AnimationRef = Idle->GetSkeleton()->GetReferenceSkeleton();
    Reference = Ref.GetRefBonePose();
    Parents.SetNum(Reference.Num());
    AnimIndices.SetNum(Reference.Num());
    BodySamples.SetNum(Reference.Num());
    for (int32 Bone = 0; Bone < Reference.Num(); ++Bone)
    {
        Parents[Bone] = Ref.GetParentIndex(Bone);
        AnimIndices[Bone] = AnimationRef.FindBoneIndex(Ref.GetBoneName(Bone));
    }
    ToComponentSpace(Reference, ComponentPose);
    for (const FTyrannoRefPoint& Sample : ContactSamples)
    {
        const int32 Bone = Ref.FindBoneIndex(FName(Sample.Bone));
        if (BodySamples.IsValidIndex(Bone))
        {
            BodySamples[Bone].Add(ComponentPose[Bone].InverseTransformPosition(Sample.Rest));
        }
    }
    for (int32 Side = 0; Side < 2; ++Side)
    {
        const FString Suffix = Side == 0 ? TEXT("_L") : TEXT("_R");
        FLeg& Leg = Legs[Side];
        Leg.Hip = Ref.FindBoneIndex(FName(*(FString(TEXT("Thigh")) + Suffix)));
        Leg.Knee = Ref.FindBoneIndex(FName(*(FString(TEXT("Shin")) + Suffix)));
        Leg.Hock = Ref.FindBoneIndex(FName(*(FString(TEXT("Metatarsus")) + Suffix)));
        Leg.Foot = Ref.FindBoneIndex(FName(*(FString(TEXT("Foot")) + Suffix)));
    }
}

void ATyrannoPursuer::SampleClip(UAnimSequence* Clip, float Seconds, TArray<FTransform>& Out) const
{
    Out = Reference;
    if (!Clip) return;
    const FAnimExtractContext Context(static_cast<double>(Seconds));
    for (int32 Bone = 0; Bone < Out.Num(); ++Bone)
    {
        if (AnimIndices[Bone] != INDEX_NONE)
        {
            Clip->GetBoneTransform(Out[Bone], FSkeletonPoseBoneIndex(AnimIndices[Bone]), Context, false);
        }
    }
}

void ATyrannoPursuer::ToComponentSpace(const TArray<FTransform>& Local, TArray<FTransform>& Component) const
{
    Component.SetNumUninitialized(Local.Num());
    for (int32 Bone = 0; Bone < Local.Num(); ++Bone)
    {
        const int32 Parent = Parents[Bone];
        Component[Bone] = Parent == INDEX_NONE ? Local[Bone] : Local[Bone] * Component[Parent];
    }
}

FVector ATyrannoPursuer::FootSupportPoint(int32 Foot, const FTransform& Transform) const
{
    FVector Support = Transform.GetLocation();
    for (const FVector& Sample : BodySamples[Foot])
    {
        const FVector Point = Transform.TransformPosition(Sample);
        if (Point.Z < Support.Z) Support = Point;
    }
    return Support;
}

bool ATyrannoPursuer::IsOverPlinth(const FVector& Point) const
{
    const FVector Offset = Point - ExhibitPose.GetLocation();
    // Include a small rim margin so a toe or heel doesn't drop at the bevel.
    return FMath::Square(Offset.X / (PlinthRadiusX + 1.5)) +
           FMath::Square(Offset.Y / (PlinthRadiusY + 1.5)) <= 1.;
}

void ATyrannoPursuer::FitFeet(float Dt, TArray<FTransform>& Local, bool bSteppingOff)
{
    ToComponentSpace(Local, ComponentPose);
    const FTransform World = GetActorTransform();
    LowestFootClearance = TNumericLimits<float>::Max();
    LowestPlinthClearance = 0.f;
    for (FLeg& Leg : Legs)
    {
        if (Leg.Foot == INDEX_NONE || Leg.Hock == INDEX_NONE || Leg.Knee == INDEX_NONE || Leg.Hip == INDEX_NONE) continue;
        const FVector Sole = FootSupportPoint(Leg.Foot, ComponentPose[Leg.Foot] * World);
        float ActualFloor = FloorAt(Sole, GetActorLocation().Z);
        float RequiredPlinthLift = -TNumericLimits<float>::Max();
        if (bSteppingOff)
        {
            for (int32 Bone : {Leg.Foot, Leg.Hock})
            {
                const FTransform BoneWorld = ComponentPose[Bone] * World;
                for (const FVector& Point : BodySamples[Bone])
                {
                    const FVector Sample = BoneWorld.TransformPosition(Point);
                    if (IsOverPlinth(Sample))
                    {
                        ActualFloor = FMath::Max(ActualFloor, static_cast<float>(ExhibitPose.GetLocation().Z));
                        RequiredPlinthLift = FMath::Max(RequiredPlinthLift,
                            static_cast<float>(ExhibitPose.GetLocation().Z - Sample.Z));
                    }
                }
            }
        }
        if (!Leg.bHasFloor) Leg.Floor = ActualFloor;
        Leg.bHasFloor = true;
        Leg.Floor = bSteppingOff ? FMath::Max(ActualFloor, FMath::FInterpTo(Leg.Floor, ActualFloor, Dt, 15.f)) : ActualFloor;
        const float Flight = FMath::Max(0.f, static_cast<float>(Sole.Z - World.GetLocation().Z));
        const float Correction = bSteppingOff ?
            FMath::Max(RequiredPlinthLift + .15f, static_cast<float>(Leg.Floor + Flight + .10f - Sole.Z)) :
            FMath::Max(0., ActualFloor + .10f - Sole.Z);
        if (FMath::Abs(Correction) < .035f)
        {
            LowestFootClearance = FMath::Min(LowestFootClearance, static_cast<float>(Sole.Z - ActualFloor));
            continue;
        }
        FTransform Hip = ComponentPose[Leg.Hip];
        FTransform Knee = ComponentPose[Leg.Knee];
        FTransform Hock = ComponentPose[Leg.Hock];
        const FVector H = Hip.GetLocation(), K = Knee.GetLocation(), A = Hock.GetLocation();
        const double Upper = FVector::Dist(H,K), Lower = FVector::Dist(K,A);
        const FVector Aim = A + World.InverseTransformVectorNoScale(FVector(0,0,Correction)) - H;
        const FVector Axis = Aim.GetSafeNormal();
        if (Axis.IsNearlyZero()) continue;
        const double D = FMath::Clamp(Aim.Length(), FMath::Abs(Upper - Lower) + .08, Upper + Lower - .08);
        const FVector Bend = ((K-H) - FVector::DotProduct(K-H, Axis) * Axis).GetSafeNormal();
        if (Bend.IsNearlyZero()) continue;
        const double Along = (Upper*Upper - Lower*Lower + D*D) / (2*D);
        const FVector NewA = H + Axis * D;
        const FVector NewK = H + Axis * Along + Bend * FMath::Sqrt(FMath::Max(Upper*Upper - Along*Along, 0.));
        Hip.SetRotation(FQuat::FindBetweenVectors(K-H, NewK-H) * Hip.GetRotation());
        Knee.SetLocation(NewK);
        Knee.SetRotation(FQuat::FindBetweenVectors(A-K, NewA-NewK) * Knee.GetRotation());
        Hock.SetLocation(NewA);
        Local[Leg.Hip] = Hip.GetRelativeTransform(ComponentPose[Parents[Leg.Hip]]);
        Local[Leg.Knee] = Knee.GetRelativeTransform(Hip);
        Local[Leg.Hock] = Hock.GetRelativeTransform(Knee);
        const FVector SoleAfter = FootSupportPoint(Leg.Foot, (Local[Leg.Foot] * Hock) * World);
        LowestFootClearance = FMath::Min(LowestFootClearance, static_cast<float>(SoleAfter.Z - ActualFloor));
        if (bSteppingOff)
        {
            for (int32 Bone : {Leg.Foot, Leg.Hock})
            {
                const FTransform BoneWorld = (Bone == Leg.Hock ? Hock : Local[Leg.Foot] * Hock) * World;
                for (const FVector& Point : BodySamples[Bone])
                {
                    const FVector Sample = BoneWorld.TransformPosition(Point);
                    if (IsOverPlinth(Sample))
                    {
                        LowestPlinthClearance = FMath::Min(LowestPlinthClearance,
                            static_cast<float>(Sample.Z - ExhibitPose.GetLocation().Z));
                    }
                }
            }
        }
    }
}

void ATyrannoPursuer::SeparateFromWall(TArray<FTransform>& Local)
{
    if (WallNormal.IsNearlyZero()) return;
    ToComponentSpace(Local, ComponentPose);
    const FTransform World = GetActorTransform();
    double Limit = -TNumericLimits<double>::Max();
    for (int32 Bone = 0; Bone < ComponentPose.Num(); ++Bone)
    {
        const FTransform BoneWorld = ComponentPose[Bone] * World;
        for (const FVector& Point : BodySamples[Bone])
        {
            Limit = FMath::Max(Limit, FVector::DotProduct(BoneWorld.TransformPosition(Point), WallNormal));
        }
    }
    if (Limit > WallPlane - .58) SetActorLocation(GetActorLocation() - WallNormal * (Limit - WallPlane + .58));
}

void ATyrannoPursuer::EvaluatePose(float Dt)
{
    if (Pattern == ETyrannoPattern::Exhibit)
    {
        SampleClip(Idle, 0.f, Pose);
    }
    else if (Action)
    {
        const float Time = Pattern == ETyrannoPattern::Stunned ? Action->GetPlayLength() : FMath::Min(Elapsed, Action->GetPlayLength());
        SampleClip(Action, Time, Pose);
        Action->GetBoneTransform(Pose[0], FSkeletonPoseBoneIndex(AnimIndices[0]), FAnimExtractContext(0.), false);
    }
    else
    {
        SampleClip(Walk, GaitPhase * Walk->GetPlayLength(), Pose);
        if (Pattern == ETyrannoPattern::Chase && SpeedBlend > 0.f)
        {
            SampleClip(Run, GaitPhase * Run->GetPlayLength(), OtherPose);
            for (int32 Bone = 0; Bone < Pose.Num(); ++Bone)
            {
                Pose[Bone].Blend(Pose[Bone], OtherPose[Bone], SpeedBlend);
            }
        }
    }
    if (BlendTime < PoseFade && BlendFrom.Num() == Pose.Num())
    {
        const float Alpha = Smooth(BlendTime / PoseFade);
        for (int32 Bone = 1; Bone < Pose.Num(); ++Bone)
        {
            FTransform Target = Pose[Bone];
            Pose[Bone].Blend(BlendFrom[Bone], Target, Alpha);
        }
    }
    if (Pattern == ETyrannoPattern::WallImpact || Pattern == ETyrannoPattern::WallScrape)
    {
        SeparateFromWall(Pose);
    }
    if (Pattern != ETyrannoPattern::Exhibit) FitFeet(Dt, Pose, Pattern == ETyrannoPattern::Dismount);
    Body->BoneSpaceTransforms = Pose;
    Body->MarkRefreshTransformDirty();
}

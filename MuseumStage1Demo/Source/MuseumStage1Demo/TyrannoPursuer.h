#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "TyrannoPursuer.generated.h"

class ACharacter;
class APlayerController;
class UCapsuleComponent;
class UAnimSequence;
class UPoseableMeshComponent;
class USkeletalMesh;

UENUM(BlueprintType)
enum class ETyrannoPattern : uint8
{
    Exhibit,
    Dismount,
    Patrol,
    Chase,
    SkidTurn,
    RunStop,
    WallImpact,
    Stunned,
    BackAway,
    ScrapeApproach,
    WallScrape
};

// This actor is the single-player prototype's pursuit and animation driver.
UCLASS()
class MUSEUMSTAGE1DEMO_API ATyrannoPursuer : public AActor
{
    GENERATED_BODY()

public:
    ATyrannoPursuer();
    virtual void OnConstruction(const FTransform& Transform) override;
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(EEndPlayReason::Type Reason) override;

    bool CanRestoreNear(const APawn* Player) const;
    void RestoreExhibit();

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Tyranno")
    bool bPlayerStunned = false;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Tyranno")
    int32 PlayerHits = 0;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Tyranno")
    int32 PlayerWallHits = 0;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category="Tyranno")
    TObjectPtr<UPoseableMeshComponent> Body;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<USkeletalMesh> FossilMesh;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> Idle;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> Walk;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> Run;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> RunStop;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> SkidLeft;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> SkidRight;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> HitLeft;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> HitRight;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> ScrapeLeft;

    UPROPERTY(EditAnywhere, Category="Tyranno|Animation")
    TObjectPtr<UAnimSequence> ScrapeRight;

    UPROPERTY(EditAnywhere, Category="Tyranno|Route")
    TArray<FVector> PatrolPoints;

    UPROPERTY(EditAnywhere, Category="Tyranno|Route")
    FVector ScrapePosition = FVector(-1040, -690, 0);

    // When set, begin the scrape approach only after reaching this patrol waypoint.
    UPROPERTY(EditAnywhere, Category="Tyranno|Route")
    FVector ScrapePatrolEntry = FVector::ZeroVector;

    UPROPERTY(EditAnywhere, Category="Tyranno|Route", meta=(ClampMin="100"))
    float WakeDistance = 400.f;

    UPROPERTY(EditAnywhere, Category="Tyranno|Route", meta=(ClampMin="1"))
    float ScrapeAfterSeconds = 60.f;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Tyranno")
    ETyrannoPattern Pattern = ETyrannoPattern::Exhibit;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Tyranno")
    int32 BodyImpacts = 0;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Tyranno")
    int32 TailImpacts = 0;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Tyranno")
    int32 ScrapeStrikes = 0;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Tyranno")
    float LowestFootClearance = 0.f;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category="Tyranno")
    float LowestPlinthClearance = 0.f;

    // PlayerWallImpact is emitted once for a wall hit during a launch.
    UFUNCTION(BlueprintImplementableEvent, Category="Tyranno")
    void OnContact(FName ContactName);

private:
    void UpdatePlayerContact(float Dt);
    bool TouchesPlayer(const ACharacter* Player);
    void RecoverPlayer();
    UFUNCTION()
    void OnPlayerHit(UPrimitiveComponent* Component, AActor* Other, UPrimitiveComponent* OtherComponent,
        FVector NormalImpulse, const FHitResult& Hit);

    UPROPERTY()
    TObjectPtr<UCapsuleComponent> ExhibitBlocker;
    TWeakObjectPtr<ACharacter> LaunchedPlayer;
    TWeakObjectPtr<APlayerController> StunnedController;
    float PlayerStunTime = 0.f;
    int32 SavedJumpCount = 0;
    bool bContactLatched = false;
    bool bWaitingForPlayerInput = false;
    TOptional<FVector> PlayerStartPosition;
    bool bLaunchInFlight = false;

    void SetPattern(ETyrannoPattern Next);
    void Step(float Dt);
    void WalkPattern(float Dt, const FVector& Target, float Speed, float TurnRate, bool bCanBackUp);
    void ChasePattern(float Dt);
    void DismountPattern(float Dt);
    void BackAwayPattern(float Dt);
    void ActionPattern(float Dt);
    void BeginAction(ETyrannoPattern Next, UAnimSequence* Clip, bool bUseRootMotion);
    bool TryWallImpact();
    bool FindWall(float Distance, FHitResult& Hit) const;
    bool SeesMovingPlayer(FVector& Position) const;
    bool IsClear(const FVector& Position, float Yaw, float HalfWidth = 150.f) const;
    bool IsRootPathClear(UAnimSequence* Clip) const;
    void EnterPatrol(bool bKeepNextPoint = false, int32 SkippedPoint = INDEX_NONE);
    bool IsTorsoPathClear(const FVector& From, const FVector& To, float Radius = 87.f) const;
    void RecordPatrolProgress(float Dt, const FVector& PreviousOrigin);
    void RecoverBlockedPatrol();
    bool HasTurnSpace(const FVector& Point, float Yaw) const;
    void RememberClearLane(const FVector& Position);
    void PreparePose();
    void EvaluatePose(float Dt);
    void SampleClip(UAnimSequence* Clip, float Seconds, TArray<FTransform>& Out) const;
    void ToComponentSpace(const TArray<FTransform>& Local, TArray<FTransform>& Component) const;
    void FitFeet(float Dt, TArray<FTransform>& Local, bool bSteppingOff);
    float FloorAt(const FVector& Point, float Fallback) const;
    FVector FootSupportPoint(int32 Foot, const FTransform& Transform) const;
    bool IsOverPlinth(const FVector& Point) const;
    FTransform RootDelta(UAnimSequence* Clip, float Seconds) const;
    void SeparateFromWall(TArray<FTransform>& Local);

    struct FLeg
    {
        int32 Hip = INDEX_NONE, Knee = INDEX_NONE, Hock = INDEX_NONE, Foot = INDEX_NONE;
        float Floor = 0.f;
        bool bHasFloor = false;
    };
    FLeg Legs[2];

    TArray<int32> Parents;
    TArray<int32> AnimIndices;
    TArray<FTransform> Reference;
    TArray<TArray<FVector>> BodySamples;
    TArray<FTransform> Pose, OtherPose, ComponentPose, BlendFrom;

    UPROPERTY(Transient)
    TObjectPtr<UAnimSequence> Action;

    FTransform ExhibitPose, ActionStart, ActionAnchor;
    FVector BackAwayEntry = FVector::ZeroVector;
    FVector BackAwayTarget = FVector::ZeroVector;
    FVector TargetSeen = FVector::ZeroVector;
    FVector WallNormal = FVector::ZeroVector;
    FVector LastSafe = FVector::ZeroVector;
    FVector PatrolProgressOrigin = FVector::ZeroVector;
    TArray<FVector> ClearLanes;
    double WallPlane = 0.0;
    float Elapsed = 0.f;
    float GaitPhase = 0.f;
    float SpeedNow = 0.f;
    float SpeedBlend = 0.f;
    float BlendTime = 1.f;
    float TargetMemory = 0.f;
    float NoTargetTime = 0.f;
    float TurnCooldown = 0.f;
    float ChaseRetryDelay = 0.f;
    float PatrolProgressTime = 0.f;
    float PatrolProgressYaw = 0.f;
    float ReturnZ = 0.f;
    float DismountDropDistance = -1.f;
    float BackAwayYaw = 0.f;
    int32 PatrolIndex = 0;
    bool bUseActionRoot = false;
    bool bRecoveringPatrol = false;
    bool bInitialized = false;
};

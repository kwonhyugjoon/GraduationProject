#include "PatrolEquipmentAnimInstance.h"
#include "PatrolEquipmentComponent.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimNode_LinkedInputPose.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Character.h"
#include "TwoBoneIK.h"

namespace
{
// All UObject reads happen in PreUpdate on the game thread. Evaluate only touches
// the cached input pose and value snapshots; it is safe for parallel animation.
struct FPatrolEquipmentAnimProxy : FAnimInstanceProxy
{
    explicit FPatrolEquipmentAnimProxy(UAnimInstance* Instance) : FAnimInstanceProxy(Instance) {}
    FAnimNode_LinkedInputPose* Input = nullptr;
    float Pitch = 0, Yaw = 0, Torch = 0, Book = 0, Read = 0;
    FQuat ActorToMesh = FQuat::Identity;
    FTransform TorchGrip, BookGrip;
    bool bInitialized = false;

    virtual void PreUpdate(UAnimInstance* Instance, float Dt) override
    {
        FAnimInstanceProxy::PreUpdate(Instance, Dt);
        Input = Instance->GetLinkedInputPoseNode();
        auto* Character = Cast<ACharacter>(Instance->GetOwningActor());
        auto* Mesh = Instance->GetSkelMeshComponent();
        auto* Equipment = Character ? Character->FindComponentByClass<UPatrolEquipmentComponent>() : nullptr;
        if (!Character || !Mesh || !Equipment || Character->GetNetMode() == NM_DedicatedServer)
        { Torch = Book = Read = 0; return; }
        ActorToMesh = Mesh->GetComponentQuat().Inverse() * Character->GetActorQuat();
        // Player view point can belong to a spectator/inspection camera. The
        // locally controlled body must follow input aim, not that camera's view.
        const FRotator Aim = Character->IsLocallyControlled() ? Character->GetControlRotation() : Character->GetBaseAimRotation();
        const float TargetPitch = FMath::Clamp(FRotator::NormalizeAxis(Aim.Pitch), -89.9f, 89.9f);
        const float TargetYaw = FMath::Clamp(FRotator::NormalizeAxis(Aim.Yaw - Character->GetActorRotation().Yaw), -60.f, 60.f);
        const float Speed = Equipment->AimInterpolationSpeed;
        Pitch = bInitialized ? FMath::FInterpTo(Pitch, TargetPitch, Dt, Speed) : TargetPitch;
        Yaw = bInitialized ? FMath::FInterpTo(Yaw, TargetYaw, Dt, Speed) : TargetYaw;
        bInitialized = true;
        Read = Equipment->GetWorldReadingProgress();
        const int32 Slot = Equipment->GetHandSlot();
        const FPatrolWorldItem* Item = Equipment->IsValidSlot(Slot) ? &Equipment->WorldItems[Slot - 1] : nullptr;
        const EPatrolCarryPose Style = Item ? Item->CarryPose : EPatrolCarryPose::None;
        Torch = FMath::FInterpTo(Torch, Style == EPatrolCarryPose::Flashlight ? 1.f : 0.f, Dt, 10.f);
        Book = FMath::FInterpTo(Book, Style == EPatrolCarryPose::Notebook ? 1.f : 0.f, Dt, 10.f);
        if (Style == EPatrolCarryPose::Flashlight) TorchGrip = Item->GripOffset;
        if (Style == EPatrolCarryPose::Notebook) BookGrip = Item->GripOffset;
        auto* Pose = CastChecked<UPatrolEquipmentAnimInstance>(Instance);
        Pose->AimPitch = Pitch; Pose->AimYaw = Yaw;
        Pose->FlashlightWeight = Torch; Pose->NotebookWeight = Book; Pose->ReadingWeight = Read;
    }

    virtual bool Evaluate(FPoseContext& Output) override
    {
        if (!Input) { Output.ResetToRefPose(); return true; }
        Input->Evaluate_AnyThread(Output);
        const float Weight = FMath::Clamp(Torch + Book, 0.f, 1.f);
        if (Weight < .001f) return true;
        const FBoneContainer& Bones = Output.Pose.GetBoneContainer();
        const int32 Num = Output.Pose.GetNumBones();
        TArray<FTransform, TInlineAllocator<64>> Local, CS;
        TArray<int32, TInlineAllocator<64>> Parent;
        Local.SetNum(Num); CS.SetNum(Num); Parent.SetNum(Num);
        for (int32 I = 0; I < Num; ++I)
        {
            const FCompactPoseBoneIndex Index(I);
            Parent[I] = Bones.GetParentBoneIndex(Index).GetInt();
            Local[I] = Output.Pose[Index];
            CS[I] = Parent[I] == INDEX_NONE ? Local[I] : Local[I] * CS[Parent[I]];
        }
        auto Find = [&](FName Name)
        {
            const int32 Index = Bones.GetPoseBoneIndexForBoneName(Name);
            return Index == INDEX_NONE ? INDEX_NONE : Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Index)).GetInt();
        };
        auto Descends = [&](int32 Child, int32 Ancestor)
        { for (int32 I = Child; I != INDEX_NONE; I = Parent[I]) if (I == Ancestor) return true; return false; };
        auto SetSubtree = [&](int32 Bone, const FTransform& New)
        {
            const FTransform Old = CS[Bone];
            for (int32 I = Bone + 1; I < Num; ++I)
                if (Descends(I, Bone)) CS[I] = CS[I].GetRelativeTransform(Old) * New;
            CS[Bone] = New;
        };
        auto Look = [&](FName Name, float PitchShare, float YawShare)
        {
            const int32 I = Find(Name); if (I == INDEX_NONE) return;
            FTransform New = CS[I];
            const FQuat Delta = ActorToMesh * FRotator(FMath::Lerp(FMath::Clamp(Pitch, -65.f, 65.f), -35.f, Read) * PitchShare, Yaw * (1.f - Read) * YawShare, 0).Quaternion() * ActorToMesh.Inverse();
            New.SetRotation((Delta * New.GetRotation()).GetNormalized());
            SetSubtree(I, New);
        };
        // Small distributed rotations avoid folding this short-necked stylized rig.
        Look(TEXT("spine_01"), .07f, .08f);
        Look(TEXT("spine_02"), .08f, .10f);
        Look(TEXT("spine_03"), .10f, .12f);
        Look(TEXT("neck"), .12f, .15f);
        Look(TEXT("head"), .28f, .25f);

        const FVector Forward = ActorToMesh.RotateVector(FVector::ForwardVector);
        const FVector Right = ActorToMesh.RotateVector(FVector::RightVector);
        const FVector Up = ActorToMesh.RotateVector(FVector::UpVector);
        const float BookRatio = Book / FMath::Max(Torch + Book, .001f);
        const FQuat TorchRotation = ActorToMesh * FRotator(Pitch + 10.f, Yaw, 0).Quaternion();
        const FQuat BookRotation = ActorToMesh * FRotator(FMath::Lerp(-10.f, -60.f, Read), Yaw * .4f * (1.f - Read), 0).Quaternion();
        auto Arm = [&](bool bLeft)
        {
            const int32 A = Find(bLeft ? TEXT("upperarm_l") : TEXT("upperarm_r"));
            const int32 B = Find(bLeft ? TEXT("lowerarm_l") : TEXT("lowerarm_r"));
            const int32 C = Find(bLeft ? TEXT("hand_l") : TEXT("hand_r"));
            if (A == INDEX_NONE || B == INDEX_NONE || C == INDEX_NONE) return;
            const FVector Shoulder = CS[A].GetLocation();
            const FVector TorchPalm = Shoulder + TorchRotation.GetForwardVector() * 32.f - Up * 7.f;
            FVector BookPalm = Shoulder + Forward * FMath::Lerp(27.f, 30.f, Read)
                + Right * FMath::Lerp(-2.f, 8.f, Read) - Up * FMath::Lerp(15.f, 10.f, Read);
            // Use the solved prop's edge as the support target; independent
            // shoulder offsets drift apart when the torso bends or locomotion sways.
            if (bLeft)
            {
                const int32 RightHand = Find(TEXT("hand_r"));
                if (RightHand == INDEX_NONE) return;
                BookPalm = (BookGrip * CS[RightHand]).TransformPosition(PatrolGrip::BookLeftLeaf(Read).TransformPosition(PatrolGrip::BookSupport(Read)));
            }
            const FQuat TorchHand = TorchRotation * TorchGrip.GetRotation().Inverse();
            const FQuat BookHand = BookRotation * BookGrip.GetRotation().Inverse();
            const FQuat HandRotation = bLeft ? (BookRotation * PatrolGrip::BookLeftLeaf(Read).GetRotation() * BookGrip.GetRotation().Inverse()) : FQuat::Slerp(TorchHand, BookHand, BookRatio).GetNormalized();
            // Imported hand bones are wrist joints. Place the actual mitten's
            // measured palm center at the prop contact, including the left hand.
            const FVector Palm = bLeft ? BookPalm : FMath::Lerp(TorchPalm, BookPalm, BookRatio);
            const FVector Effector = Palm - HandRotation.RotateVector(bLeft ? PatrolGrip::LeftPalm : PatrolGrip::RightPalm);
            const FVector Pole = Shoulder + Right * (bLeft ? -40.f : 40.f) - Up * 35.f;
            FTransform Upper = CS[A], Lower = CS[B], Hand = CS[C];
            AnimationCore::SolveTwoBoneIK(Upper, Lower, Hand, Pole, Effector, false, 1.0, 1.0);
            Hand.SetRotation(HandRotation);
            SetSubtree(A, Upper); SetSubtree(B, Lower); SetSubtree(C, Hand);
        };
        Arm(false);
        if (Book > .001f) Arm(true);
        const int32 Spine = Find(TEXT("spine_01"));
        const int32 Left = Find(TEXT("upperarm_l"));
        for (int32 I = 0; I < Num; ++I)
        {
            if (Spine == INDEX_NONE || !Descends(I, Spine)) continue; // pelvis/legs/root remain bit-for-bit locomotion
            const FTransform Target = Parent[I] == INDEX_NONE ? CS[I] : CS[I].GetRelativeTransform(CS[Parent[I]]);
            const float Alpha = Left != INDEX_NONE && Descends(I, Left) ? Book : Weight;
            Output.Pose[FCompactPoseBoneIndex(I)].Blend(Local[I], Target, Alpha);
        }
        return true;
    }
};
}

FAnimInstanceProxy* UPatrolEquipmentAnimInstance::CreateAnimInstanceProxy() { return new FPatrolEquipmentAnimProxy(this); }
void UPatrolEquipmentAnimInstance::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) { delete Proxy; }

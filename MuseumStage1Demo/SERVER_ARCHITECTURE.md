# 서버 구조와 실행 방법

## 기존 프로젝트 분석

- Git 루트는 상위 `GraduationProject`이며 초기 HEAD는 `prototype/museum-presentation`의 `26b69e0`이었다. 작업 트리는 깨끗했다. 기존 `main`, `Server`, 백업 브랜치는 그대로 보존했다.
- 분석 당시 런타임 모듈은 `Source/MuseumStage1Demo` 하나였다. 기존 C++은 PatrolEquipment/PatrolAppearance, Slate 장비 HUD·업무지침서, PresentationBone, TyrannoPursuer와 에디터 입력 검사로 구성되어 있었다. 상체 보완에서 에셋 생성·읽기 전용 진단을 위한 Editor 모듈 하나만 추가했다.
- 기존 캐릭터는 Epic ThirdPerson BP에서 파생/복제한 `BP_Stage1_FirstPerson`, `BP_NightMuseumPatrol`이다. Patrol의 1인칭/전신 메시와 `ABP_PatrolLocomotion`을 사용한다. 맵 `L_GrandMuseum`은 `BP_NightMuseumMode`를 직접 지정한다.
- 기존 걷기/점프는 ACharacter 기반이다. PatrolEquipment는 로컬 Shift 키를 매 프레임 읽어 MaxWalkSpeed를 바꾸므로 서버 예측 상태로 쓰기에 부적합했다.
- 기존 PresentationBone은 첫 PlayerController의 E키로 로컬 상태만 변경한다. TyrannoPursuer도 단일 플레이어 시연이다. 재사용 가능한 네트워크 문·셔터/아이템 구조와 채팅은 없었다.
- 현재 체크아웃의 C++에는 기존 Listen/Replication/RPC 구현이 없었다. 과거 `Server` 브랜치 내용을 병합하거나 현재 기능 위에 덮어쓰지 않았다.
- `Saved/ServerPhase1/asset-audit.json`에 에디터에서 읽은 BP 컴포넌트·메시·AnimBP·속도 연결을 기록한다. 기존 BP·맵·에셋은 저장하지 않는다.

## 클래스 역할

| 파일/클래스 | 역할 |
| --- | --- |
| MuseumStage1DemoServer.Target.cs | TargetType.Server, 게임 로컬 플레이어 없는 배포용 서버 타겟 |
| MuseumStage1DemoClient.Target.cs | TargetType.Client, 클라이언트 빌드 분리 |
| ANMGameMode | 서버에만 존재, 접속 상한 3, Login 재검사, 이름 할당, 접속/종료 로그, 채팅 fan-out |
| ANMCharacter | 표준 Character replication·입력, 기존 Patrol 메시/AnimBP/장비·카메라 재사용, HeldItem 복제 |
| UNMMovementComponent | 고정 걷기/달리기 속도, 압축 입력 FLAG_Custom_0, FSavedMove 저장/재생/결합 판단 |
| ANMInteractable | Door/Shutter/Item 공통 서버 트랜잭션, 거리/LOS/유효성, RepNotify 상태와 revision, 줍기/내려놓기 |
| ANMPlayerController | 자신이 소유한 RPC 입구, 요청 빈도 제한, 채팅 정책·Client RPC·Slate UI |
| NMNetworkProbe.cpp | 명시적 개발 테스트의 서버 시나리오 진행, 원격 관측 결과 검사 |
| NMServerTests.cpp | 실제 UE Automation 테스트 |
| UPatrolEquipmentAnimInstance | 기존 이동 입력 자세 뒤에서 팔 IK·상체 조준·장착 가중치를 계산하는 클라이언트 후처리 |
| NMEquipmentAssetsCommandlet (Editor 모듈) | 새 후처리 BP 생성 및 Unreal 반입 손 정점/역 바인드 행렬의 읽기 전용 그립 실측 |

기본 GameState와 PlayerState의 플레이어 목록·식별자·이름 복제를 사용한다. 불필요한 별도 PlayerState/서비스 계층/외부 서버를 추가하지 않았다.

## 데이터 흐름

```mermaid
sequenceDiagram
    participant C as 소유 클라이언트
    participant P as 서버 PlayerController
    participant O as 서버 Interactable
    participant A as 모든 클라이언트
    C->>P: ServerInteract(대상)
    P->>P: 0.15초 요청 제한
    P->>O: TryInteract(소유 Pawn)
    O->>O: 거리·시야·대상·Holder/HeldItem 검증
    O->>O: 서버 상태와 revision 변경
    O-->>A: State RepNotify + 이동/attachment 복제
```

이동은 엔진의 packed movement RPC, saved move, 클라이언트 예측과 서버 보정을 그대로 사용한다. 별도 Tick 위치 RPC나 Multicast 애니메이션을 만들지 않는다. 원격 AnimBP는 복제된 Velocity·MovementMode와 기본 aim pitch를 읽어 각 클라이언트에서 재생한다. bSprinting은 simulated proxy에 전달한다.

보정 시에는 각 과거 이동의 달리기 플래그로 재생하고, 재생이 끝나면 현재 키 입력 상태를 복원한다. 서버가 처리하는 과거 상태와 사용자가 지금 누르거나 뗀 입력을 혼동하지 않는다. 통합 검증도 달리기 시작/종료 때만 입력 상태를 바꾸며 해제 상태가 서버에 도착하는지 검사한다.

문 상태는 일회성 Multicast가 아닌 현재 bOpen으로 저장한다. 아이템 Holder도 현재 상태이며, Actor attachment와 함께 늦은 접속에 전달된다. 서버 게임 스레드에서 두 참조를 원자적인 순서로 변경하므로 두 명의 요청이 도착해도 첫 요청만 성공한다. 빈 손으로 되돌리는 종료 처리는 Logout과 캐릭터 EndPlay 양쪽에서 멱등적으로 실행한다.

채팅은 클라이언트가 문자열만 전송한다. 서버가 입력/빈도를 검사하고 실제 PlayerState의 발신자 정보를 붙여 접속 중인 각 PlayerController에 Reliable Client RPC를 보낸다. 과거 채팅 이력은 늦은 접속에 재전송하지 않는다. 화면에는 최근 8줄만 유지한다. 서버의 일반 로그에는 메시지 본문을 남기지 않는다.

## 서버 및 클라이언트 실행

먼저 Editor C++을 빌드하고 새 테스트 맵을 준비한다. 아래 명령은 PowerShell에서 프로젝트 폴더 `MuseumStage1Demo` 기준이다.

```powershell
$EngineRoot = 'C:\Program Files\Epic Games\UE_5.7'
$ProjectFile = Join-Path $PWD 'MuseumStage1Demo.uproject'
& "$EngineRoot\Engine\Build\BatchFiles\Build.bat" MuseumStage1DemoEditor Win64 Development "-Project=$ProjectFile" -WaitMutex -NoHotReloadFromIDE
& "$EngineRoot\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $ProjectFile -run=pythonscript "-script=$PWD\Scripts\Server\prepare_server_test.py" -NullRHI -nosound -unattended
.\Scripts\Server\Start-Server.ps1 -Port 7777
```

다른 PowerShell 창에서 클라이언트 명령을 최대 3번 실행한다.

```powershell
.\Scripts\Server\Start-Client.ps1 -ServerAddress '127.0.0.1:7777'
```

다른 PC에서는 서버의 LAN IPv4 주소로 접속한다. UDP 7777의 인바운드 방화벽 허용은 관리자가 환경에 맞게 설정한다. 원격 인터넷 접속/NAT 포트 전달은 이번 로컬 테스트에 포함되지 않는다. 로그는 `Saved/Logs/DedicatedServer-*.log`, `NetworkClient-*.log`에 기록된다.

기존 박물관 맵으로 서버를 실행하려면 다음을 사용한다. URL의 game override가 맵 내부의 기존 시연 GameMode보다 우선한다.

```powershell
.\Scripts\Server\Start-Server.ps1 -Map '/Game/Redesign/Maps/L_GrandMuseum'
```

WASD/마우스: 이동/회전, Shift: 달리기, Space: 점프, E: 바라보는 대상 상호작용, G: 아이템 내려놓기, Enter: 채팅 열기/전송, Esc: 채팅 취소. 기존 장비 1/2/3·좌클릭 표시를 재사용한다. 장비·의상 커스터마이징의 다른 플레이어 표시 동기화는 이번 범위에서 제외한다.

## 소스 엔진에서 배포용 빌드

Launcher 엔진은 Server/Client 전용 타겟을 지원하지 않을 수 있다. UE 5.7 소스 빌드를 준비한 후 다음을 수행한다. 현재 저장소에서 EngineAssociation을 임의로 변경하지 않았다.

```powershell
$EngineRoot = 'D:\UnrealEngine-5.7'
$ProjectFile = Join-Path $PWD 'MuseumStage1Demo.uproject'
& "$EngineRoot\Engine\Build\BatchFiles\Build.bat" MuseumStage1DemoServer Win64 Development "-Project=$ProjectFile" -WaitMutex
& "$EngineRoot\Engine\Build\BatchFiles\Build.bat" MuseumStage1DemoClient Win64 Development "-Project=$ProjectFile" -WaitMutex
& "$EngineRoot\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$ProjectFile" -noP4 -build -cook -stage -pak -archive -server -noclient -serverplatform=Win64 -serverconfig=Development '-map=/Game/Server/Maps/L_ServerTest' "-archivedirectory=$PWD\Build\StagedBuilds\Server"
& "$EngineRoot\Engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$ProjectFile" -noP4 -build -cook -stage -pak -archive -client -clientplatform=Win64 -clientconfig=Development '-map=/Game/Server/Maps/L_ServerTest' "-archivedirectory=$PWD\Build\StagedBuilds\Client"
```

cook된 전체 배포 폴더를 보존한다. exe 하나만 복사하지 않는다. 실행 스크립트의 `-ServerExecutable`/`-ClientExecutable`로 배포 폴더의 exe를 지정한다. 이 소스 엔진 배포 절차는 현재 환경에서 실행 검증되지 않았다.

## 오브젝트 및 기능 확장

- 에디터에서 NMInteractable의 자식 BP를 **새로** 만들고 Kind와 Mesh를 지정한다. 서버 모드로 실행할 맵에 팀 합의 후 배치한다. Door는 Mesh의 로컬 Yaw 90도, Shutter는 로컬 Z 220 cm로 열린다. 실제 아트의 피벗/충돌에 맞춘 StateChanged 연출을 추가할 수 있다.
- 클라이언트에서 State나 HeldItem을 바꾸지 않는다. 새 행동은 서버 검증과 상태 전이를 추가하고 RepNotify에서 표현한다.
- 애니메이션 블렌딩/사운드는 StateChanged 이벤트로 추가하되 권한 상태를 다시 변경하지 않는다.
- 대기실/승패는 GameMode·GameState에, 인증/플랫폼 통합은 별도 향후 작업에 추가한다. 현재 접속 중 3명 구조에 로그인·영속성 의미를 부여하지 않는다.
- 테스트용 RPC는 비 Shipping 및 `-NMNetTest` 실행에서만 동작한다. 일반 서버에서 이 옵션을 사용하지 않는다.

## 장착 장비·손전등 동기화 추가

기존 `UPatrolEquipmentComponent`를 확장했다. 별도 장비 Actor나 매 프레임 조준 RPC를 추가하지 않았다. 소유자의 기존 1인칭 모델·벽 회피·장비 전환·업무지침서 읽기·HUD는 유지한다.

| 데이터/객체 | 역할 |
| --- | --- |
| FPatrolEquipmentState | 서버 권한 슬롯, 저장된 ON/OFF 선호, 요청 확인 번호. 컴포넌트 RepNotify로 현재 상태 복제 |
| ServerRequestEquipment | 소유한 캐릭터의 장비 변경 요청. 서버 정의 슬롯 검증, 버킷 용량 8/초당 8회 회복 제한 |
| ClientCorrectEquipment | 거절된 요청의 소유자 예측을 서버 상태로 되돌림 |
| FPatrolWorldItem / WorldItems | 서버 측 장비 정의. 3인칭 메시 soft reference, 손 본/소켓 이름, 부착 오프셋, 조명 유무 |
| PatrolWorldGrip / PatrolWorldItem | 기존 CharacterMesh0의 hand_r 본/소켓에 부착한 클라이언트 표시 객체 |
| PatrolWorldBeam | 원격 플레이어의 실제 환경을 비추는 동적 SpotLight |

소유자는 키 입력 즉시 기존 장비 전환과 HUD를 예측 갱신한다. 확인 번호를 비교해 이전 서버 응답이 더 최근의 입력을 되돌리지 않게 한다. 서버가 슬롯/빈도 검증을 거절하면 확인 응답으로 소유자도 복구한다. 클라이언트가 에셋 경로·조명 세기·소켓·월드 위치를 제출하지 않는다.

원격 조준은 이미 CharacterMovement/APawn이 복제하는 Yaw와 RemoteViewPitch16을 `GetBaseAimRotation()`으로 읽는다. `UPatrolEquipmentAnimInstance`가 피치(-89.9~89.9도), 몸체 기준 상대 Yaw(-60~60도)를 제한하고 보간 속도 16으로 조준 값을 갱신한다. 머리·상체 회전에 사용하는 피치만 ±65도로 제한해 과도한 접힘을 막으며 손전등은 전체 시선 범위를 따른다. 원래 손전등의 +10도 광축 오프셋을 유지한다. 메시와 광원은 IK로 보정한 손을 그대로 따르며 손과 독립적인 절대 회전을 사용하지 않는다. 시야에서 렌즈까지 sweep하여 벽 안에서 빛이 시작하지 않게 한다.

소유자의 3인칭 메시·조명은 끄고 기존 1인칭 조명만 사용한다. 원격 캐릭터의 1인칭 조명은 끈다. 원격 메시에는 OwnerNoSee도 설정하여 중복 표시를 막는다. 지침서/빈손으로 바꾸면 손전등 조명을 끄며, ON/OFF 선호는 보관했다가 손전등을 다시 장착할 때 적용한다. 늦은 접속도 현재 RepNotify 상태를 받는다.

Dedicated Server는 장비용 메시·Grip·SpotLight·PointLight를 만들지 않고 장비 Tick을 끈다. 전신/1인칭 Skeletal Mesh도 bPauseAnims=true 및 컴포넌트 Tick 중지로 뼈 계산을 하지 않는다. 기존 이동 클립은 root motion을 사용하지 않으며 이동/충돌/상호작용/내려놓기는 캡슐 기준으로 처리한다. 서버의 상태 복제/RPC는 계속 작동하고 서버에서 3인칭 soft prop을 LoadSynchronous하지 않는다. 향후 서버 root motion 또는 뼈 기반 타격 판정을 추가한다면 필요한 본 계산만 별도 정책으로 다시 활성화해야 한다.

원래 손전등/지침서 View 메시에는 손·소매가 합쳐져 있다. 원본 Blend/FBX/uasset은 유지하고 `Assets/Player/PatrolEquipment/export_world_props.py`로 손·소매 면을 제거한 파생 모델만 `World/`에 생성한다. 새 에셋은 `/Game/Server/Equipment/SM_PatrolFlashlightWorld`, `SM_PatrolNotebookWorld`이며 기존 재질과 기존 Patrol locomotion AnimBP를 사용한다. 소켓은 기존 hand_r 부착 지점을 사용하며 기존 Skeleton/BP/맵은 수정하지 않는다.

### 상체 후처리와 손 부착

- 원본 `ABP_PatrolLocomotion`은 계속 정지·걷기·달리기·점프를 계산한다. 새 `/Game/Server/Equipment/ABP_PatrolEquipmentPose`의 Input Pose가 그 결과를 받는다. C++ 부모 `UPatrolEquipmentAnimInstance`의 proxy가 상체만 후처리한다. 기존 Skeleton과 이동 BP의 그래프를 덮어쓰지 않는다.
- `AnimationCore::SolveTwoBoneIK`로 upperarm → lowerarm → hand 체인을 풀고, 척추 3개·목·머리에 작은 조준 회전을 분배한다. 기존 클립에 상체 가중치를 뼈별로 혼합하는 구조다. 별도의 Aim Offset 클립·Control Rig·FABRIK는 필요하지 않아 추가하지 않았다. 로컬은 `GetControlRotation`, 원격은 `GetBaseAimRotation`을 읽어 관찰 카메라와 입력 조준을 구분한다.
- 손전등은 오른팔, 지침서는 두 팔에 서로 다른 목표와 손목 방향을 사용한다. 장착 가중치는 속도 10으로 보간하고 빈손은 원본 자세로 복귀한다. pelvis/root/다리의 로컬 Transform은 입력 이동 자세 그대로 유지한다.
- FBX 반입으로 Blender의 본 로컬 Y 부호가 바뀌므로, **Unreal 반입 후** 손 정점을 해당 손의 역 바인드 행렬로 변환해 중심을 실측했다. 오른손 (.311129, -9.588279, -1.501423) cm, 왼손 (-.197142, -9.156408, -1.816034) cm를 사용한다. `NMEquipmentAssets -AuditGrip`의 `Saved/EquipmentNetwork/unreal-hand-grip.json`에서 재현한다. 손전등 +X 광축과 실제 손의 회전이 일치한다. 조명 방향을 별도로 보간하지 않으므로 손·소품·빛의 시간차가 생기지 않는다. 이 리그에는 손가락 본이 없어 손가락 개별 파지 애니메이션은 추가하지 않는다.
- `FPatrolWorldItem.CarryPose`는 None/Flashlight/Notebook 중 자세를 선택한다. 향후 아이템은 메시·GripOffset과 함께 한손/양손 자세를 지정한다. 지침서 왼손 목표는 오른손에 부착된 책의 반대쪽 가장자리에서 계산한다. 새 리깅은 팔/척추 본 이름과 손목 축에 맞춘 별도 보정이 필요하다.
- UObject와 네트워크 상태는 game-thread `PreUpdate`에서 읽어 값으로 복사한다. 병렬 `Evaluate`에서는 입력 자세와 복사한 값만 사용한다. Dedicated Server에는 후처리 AnimInstance를 설치하지 않는다.
- Editor 전용 `MuseumStage1DemoEditor` 모듈의 `NMEquipmentAssets` commandlet은 새 후처리 BP를 생성한다. Game/Server 빌드에 UnrealEd/AnimGraph 의존성이 들어가지 않는다. 이미 존재하는 BP는 재실행해도 덮어쓰지 않는다.

```powershell
& "$UE/Engine/Binaries/Win64/UnrealEditor-Cmd.exe" ./MuseumStage1Demo.uproject -run=NMEquipmentAssets -NullRHI -unattended -nosound
python ./Scripts/Server/run_network_suite.py --equipment --render-all --port 18778 --timeout 240
```

### 광원·그림자

3인칭 본체와 장비는 CastShadow/CastHiddenShadow를 사용해 소유자에게 숨겨진 경우에도 한 벌의 올바른 월드 그림자를 만든다. headless 1인칭 몸체와 손이 합쳐진 View 소품은 CastShadow=false이므로 그림자가 중복되지 않는다. 소유자는 기존 1인칭 소품을 보며 빈손 슬롯은 3인칭 StaticMesh 자체를 비워 숨긴 장비 그림자가 남지 않게 한다. 슬롯별 활성 SpotLight는 로컬 1개 또는 원격 1개다. 손 채움 PointLight는 조명 채널 1만 비추며 환경 조준광을 중복하지 않는다.

기존 원격 광원은 렌즈 앞면(+17.4 cm)과 동일 위치에서 시작했고, 내려간 손목 위치에 조준 방향만 적용했다. 광원을 렌즈보다 1.5 cm 앞(+18.9 cm)으로 옮겨 불투명 렌즈/케이싱과 겹치지 않게 하고, 팔과 함께 이동하도록 수정했다. source radius 1.5 cm, shadow bias .35/slope .5를 사용한다. 몸체와 소품 그림자는 유지하며 기존 박물관 조명은 수정하지 않는다. 실제 그림자 품질·중복 광원 여부는 TEST_REPORT의 화면·런타임 검사 결과와 구분한다.

새 열쇠·뼛조각 표시를 추가할 때 WorldItems에 서버 측 메시/소켓/오프셋을 정의하고 필요한 입력·HUD·1인칭 표현을 추가한다. 현재 1/2/3은 기본 지급 장비다. 추후 획득형 아이템의 소유권·잠금 조건은 서버 인벤토리 검증으로 추가해야 한다.

에디터는 새 USTRUCT/프로퍼티/RPC가 적용되도록 빌드 후 다시 연다. 박물관의 기존 맵 GameMode를 임의 변경하지 않았으므로 Dedicated 테스트는 기존 `Start-Server.ps1 -Map '/Game/Redesign/Maps/L_GrandMuseum'` 경로의 NMGameMode override를 사용한다. 직접 PIE를 설정할 때도 서버 GameMode/폰이 NMGameMode/NMCharacter인지 확인한다.

```powershell
python .\Scripts\Server\run_network_suite.py --equipment --render-client1 --port 17801
python .\Scripts\Server\run_network_suite.py --equipment --lag 120 --loss 3 --port 17802
```

추가 검증은 비 Shipping 빌드의 `-NMNetTest -NMEquipmentTest`에서만 동작한다. 조명 비교 때 렌더링 클라이언트 본인은 빈손으로 바꾸므로 원격 두 플레이어의 빛만 비교한다. 실행별 로그/화면/밝기 수치는 `Saved/EquipmentNetwork`에 기록한다.

GPU 픽셀 비교에는 Python Pillow가 필요하다(이 작업의 번들 Python에는 포함됨). 최종 자세 검수의 level/up/down/book/empty/walk/run 화면은 3000 cd 보조광을 사용한다. 손잡이 근접 화면은 200 cd 보조광을 사용하고 이후 극단 각도 화면에도 유지한다. **환경 밝기 on/off 및 단일 원격 광원의 shadow/shadow-off 화면에는 검수 보조광을 사용하지 않는다.** 이 카메라/보조광은 테스트 옵션에서만 생성하며 일반 게임에 존재하지 않는다. `--render-all`은 3개 D3D12 클라이언트를 800×600으로 렌더링한다. `--d3d11`은 메모리 제한 시 선택 가능한 별도 검사 경로이며 최종 검증에서 사용했는지는 TEST_REPORT/실행 JSON에 기록한다.

## 추가 참고

- [Epic: Actor Component Replication](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicating-actor-components-in-unreal-engine)
- [Epic: GetBaseAimRotation](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/APawn/GetBaseAimRotation)
- [Epic: Two Bone IK](https://dev.epicgames.com/documentation/unreal-engine/animation-blueprint-two-bone-ik-in-unreal-engine)

- [Epic: Dedicated Server 설정](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-dedicated-servers-in-unreal-engine)
- [Epic: CharacterMovement 네트워크](https://dev.epicgames.com/documentation/en-us/unreal-engine/character-movement-component)
- 정확한 API는 설치된 UE 5.7.4의 CharacterMovementComponent.h, GameModeBase.cpp, NetEmulationHelper.cpp와 실제 컴파일로 확인했다.


## 업무지침서 장착·열람 분리 (2026-12-10)

장비 종류는 기존 `Slot`/서버 소유 `WorldItems` 정의를 유지하고, 행동은 `EPatrolItemAction { None, Reading }`으로 분리한다. 현재 조합은 빈손(3/None), 손전등(1/None), 업무지침서 장착(2/None), 열람(2/Reading)이다. 이후 장비도 정의와 허용 행동을 추가하며 슬롯마다 별도 복제 bool을 늘리지 않는다.

`FPatrolEquipmentState.Action`을 기존 Slot·ON 선호·RequestId와 한 RepNotify 구조체로 복제한다. 좌클릭·Esc·슬롯 전환 때만 기존 Reliable 요청을 보낸다. 소유자는 먼저 UI/자세를 예측하고, 서버가 슬롯·행동 조합, 지상 여부, 기존 토큰 제한을 검증하여 승인 또는 정정한다. Reading을 임의의 손전등/빈손에 붙이거나 미정의 enum을 보내면 거절한다. 늦은 접속은 현재 Action을 받아 자세를 재구성한다. 관절 Transform/책 각도/블렌드 가중치는 전송하지 않는다.

열람 시작 시 이동 입력과 현재 속도를 정리하고 Jump를 해제한다. `UNMMovementComponent`는 소유자의 예측 상태와 서버의 승인 상태에서 MaxSpeed/MaxAcceleration을 0으로 하고 CanAttemptJump를 차단한다. UI 포커스만으로 제한하지 않으므로 직접 이동 패킷을 보내도 서버에서 움직이지 않는다. 닫기·다른 슬롯 선택은 Action=None으로 전환하여 기존 걷기/달리기/점프 규칙으로 돌아간다. 카메라 회전·기존 채팅 입력은 유지한다. 공중에서는 열람 시작을 허용하지 않는다. 이 정책은 Dedicated Server의 NMCharacter 경로에 적용한다.

원본 `PatrolEquipment.blend`/1인칭 에셋/팀 애니메이션은 저장하지 않는다. `export_notebook_leaves.py`가 복사한 책에서 피부·소매를 제거하고 종이 중앙면을 나누어 Right/LeftWorld FBX를 파생한다. 절단면은 기존 Paper 머티리얼로 닫는다. 새 uasset 2개만 `/Game/Server/Equipment`에 반입한다. 닫힌 상태는 두 절반을 겹쳐 원래 책을 구성하고, 열람 시 왼쪽 절반을 책등 `(0,-11,0)` 중심으로 150도 펼친다. 오른손 그립을 기준으로 책·오른손이 함께 움직이고, 왼손 TwoBoneIK는 실제 왼쪽 책장 변환의 가장자리를 따라간다. 기존 양손이 같은 가장자리를 향하던 그립 부호도 수정한다.

기존 `ABP_PatrolEquipmentPose`의 native 후처리가 ReadingWeight를 읽어 고개/상체를 책 쪽으로 숙이고, 책과 팔을 읽기 각도로 보간한다. 하체 이동 입력 자세는 유지한다. 열람 가중치는 클라이언트에서만 계산하고 Dedicated Server에서는 책 메시·조명·IK를 생성/계산하지 않는다. 양쪽 책 절반은 TP 그림자를 생성하며 owner-hidden shadow 설정은 기존 단일 월드 그림자 경로를 따른다. 슬롯 해제 시 양쪽 StaticMesh를 비워 잔상 그림자를 방지한다.

검증 명령(프로젝트 폴더 기준):

```powershell
$EngineRoot = 'C:/Program Files/Epic Games/UE_5.7'
$TestPython = "$EngineRoot/Engine/Binaries/ThirdParty/Python3/Win64/python.exe"
& 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe' -b --python ../Assets/Player/PatrolEquipment/export_notebook_leaves.py
# Editor 빌드 후: 기존 반입 스크립트에 -NMNotebookLeaves를 주면 새 절반 2개만 반입
& 'C:/Program Files/Epic Games/UE_5.7/Engine/Binaries/Win64/UnrealEditor-Cmd.exe' "$PWD/MuseumStage1Demo.uproject" -run=pythonscript "-script=$PWD/Scripts/Server/import_world_equipment.py" -NMNotebookLeaves -NullRHI -nosound -unattended
& $TestPython ./Scripts/Server/run_network_suite.py --manual --render-all --port 17811 --timeout 240
& $TestPython ./Scripts/Server/run_network_suite.py --manual --render-all --port 17812 --lag 120 --loss 3 --timeout 240
```

`--manual`도 비 Shipping + 명시적 `-NMNetTest`에서만 작동한다. 실제 로그/캡처는 `Saved/EquipmentNetwork/manual-*`에 두며 Git에 넣지 않는다. inspector 보조광은 테스트 전용 카메라에만 있고 게임 맵에 저장하지 않는다. 실행 결과와 미검증 범위는 TEST_REPORT의 가장 최근 업무지침서 항목을 따른다.

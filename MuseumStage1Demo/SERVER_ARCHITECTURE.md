# 서버 구조와 실행 방법

## 기존 프로젝트 분석

- Git 루트는 상위 `GraduationProject`이며 초기 HEAD는 `prototype/museum-presentation`의 `26b69e0`이었다. 작업 트리는 깨끗했다. 기존 `main`, `Server`, 백업 브랜치는 그대로 보존했다.
- 런타임 모듈은 `Source/MuseumStage1Demo` 하나이다. 기존 C++은 PatrolEquipment/PatrolAppearance, Slate 장비 HUD·업무지침서, PresentationBone, TyrannoPursuer와 에디터 입력 검사로 구성되어 있었다.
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

## 참고

- [Epic: Dedicated Server 설정](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-dedicated-servers-in-unreal-engine)
- [Epic: CharacterMovement 네트워크](https://dev.epicgames.com/documentation/en-us/unreal-engine/character-movement-component)
- 정확한 API는 설치된 UE 5.7.4의 CharacterMovementComponent.h, GameModeBase.cpp, NetEmulationHelper.cpp와 실제 컴파일로 확인했다.

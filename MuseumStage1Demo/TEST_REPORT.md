# 1차 서버 빌드 및 테스트 결과

검증일: 2026-12-09 (Asia/Seoul). 모든 결과는 이 PC에서 실제 실행한 결과이다. 소스 검사, Editor 기반 독립 서버, 배포용 Server 실행 파일을 구분한다.

## 빌드 환경 및 결과

| 항목 | 실제 결과 |
| --- | --- |
| 엔진 | Epic Launcher Unreal Engine 5.7.4, CL 51494982, InstalledBuild |
| 도구 | VS 2022 Community, MSVC 14.44.35229, Windows SDK 10.0.22621.0 |
| PC | Windows 11, i3-10105F, RAM 16GB, GTX 1650 |
| MuseumStage1DemoEditor Win64 Development | 성공: UHT, C++ 컴파일, DLL 링크 |
| MuseumStage1Demo Win64 Development | 성공: 일반 Game 실행 파일 링크 |
| MuseumStage1DemoServer Win64 Development | 실패: `Server targets are not currently supported from this engine distribution.` |
| MuseumStage1DemoClient Win64 Development | 실패: `Client targets are not currently supported from this engine distribution.` |
| 배포용 Server/Client cook·package | 미실행: 해당 타겟을 지원하는 UE 5.7 소스 빌드 엔진 필요 |

로그: `Saved/ServerPhase1/build-editor.log`, `build-game.log`, `build-server.log`, `build-client.log`.

일반 Game 빌드 성공을 Server/Client 전용 타겟 빌드 성공으로 간주하지 않는다. 현재의 서버 실행 검증은 별도 `UnrealEditor-Cmd.exe -server -NullRHI` 프로세스이며, 클라이언트는 별도 `-game` 프로세스이다. 서버에 호스트 플레이어는 없고 Listen Server를 사용하지 않는다. 배포용 `MuseumStage1DemoServer.exe`는 만들어지지 않았다.

## 요구된 10개 검증

| 번호 | 검증 항목 | 결과 및 관측 방법 |
| --- | --- | --- |
| 1 | 독립 Dedicated Server | 개발 환경 통과. 다른 PID의 서버에서 `dedicated=1`, GameNetDriver 및 실제 UDP 접속 확인. 배포용 exe는 미검증 |
| 2 | 클라이언트 3개 동시 접속 | 통과. 초기 2개 접속 후 세 번째가 늦게 접속, 3개 Pawn과 서버 인원 3 확인 |
| 3 | 네 번째 접속 제한 | 통과. 4번째 실제 프로세스에 `SERVER_FULL`, 기존 3개 유지 |
| 4 | 이동 및 애니메이션 | 통과. 서버에서 3명 각각의 걷기/달리기 이동량·회전 확인. 각 클라이언트가 원격 2명 각각의 속도·상승 점프·달리기 상태·Yaw·foot_l 컴포넌트 좌표 변화 관측 |
| 5 | 문/오브젝트 상호작용 | 통과. 문 열기/닫기, 셔터 열기, 아이템 소유/내려놓기와 클라이언트 상태 확인 |
| 6 | 동일 아이템 동시 획득 | 통과. 두 요청자 모두 사전 거리/시야 조건 충족 확인 후 양쪽 RPC 실행, Holder 1개·HeldItem 1개·revision 1만 허용 |
| 7 | 거리 검증 | 통과. 2,000 cm 떨어진 실제 복제 아이템에 클라이언트 요청, 서버 거절 및 revision 0 유지 |
| 8 | 플레이어 간 채팅 | 통과. 3명 각각 발신, 각 클라이언트에서 3개 메시지 수신. 빈 입력/줄바꿈/길이 초과/폭주 거절 검사 |
| 9 | 지연·패킷 손실 | 최종 35/35 통과. 서버와 각 클라이언트 송신에 120 ms 지연, 3% 손실을 적용한 전체 시나리오 실행. 적용 로그와 달리기 해제까지 확인. 이전 실패 및 검사 보완 기록은 아래에 보존 |
| 10 | 클라이언트 종료 후 유지 | 통과. 아이템을 든 3번째 클라이언트를 강제 종료. 서버에서 종료·아이템 해제 후 나머지 2명의 이동 및 채팅 처리 확인 |

지연 설정은 각 송신 방향 기준이다. 왕복 지연은 약 240 ms에 처리 지연이 더해질 수 있으며, 실제 인터넷 RTT 측정값을 의미하지 않는다. 정상망과 손실망에서 모두 실제 Reliable RPC와 CharacterMovement 패킷을 사용했다.

테스트의 초기 위치·이동 구간과 오브젝트 접근 위치는 서버에서 준비한다. 이동 구간의 실제 이동은 클라이언트의 AddMovementInput/Jump/달리기 입력과 CharacterMovement의 정상 예측/RPC/서버 시뮬레이션으로 수행한다. 위치를 매 프레임 직접 설정하여 이동 성공을 만드는 검사는 아니다.

## 추가 검증

- 늦은 접속: 먼저 열린 문과 이미 다른 플레이어가 든 아이템의 현재 상태를 세 번째 클라이언트가 받는지 검사했다. 과거 Multicast 재생에 의존하지 않는다.
- UE Automation: `Museum.Server.ChatPolicy`, `Museum.Server.SprintSavedMoves` 2개 성공, 실패 0. 공백·제어/방향/제로폭 문자·잘못된 surrogate·한글·이모지·200/201단위 경계를 포함한다.
- 프로젝트 전체 에셋: 기존 `verify_project_assets.py` 실행 성공. 에셋 386개, 누락된 프로젝트 의존성 0개.
- 기존 BP 분석: 실제 에디터에서 컴포넌트·메시·AnimBP·속도를 읽고 `Saved/ServerPhase1/asset-audit.json`에 기록했다.
- Python 구문, PowerShell 파서, `git diff --check` 검사 통과.
- 최종 GPU 채팅 UI: 실제 렌더링 화면을 확인했고, Slate Enter 이벤트로 한글 메시지를 서버에 전송한 뒤 수신했다. 글꼴/배경 대비와 입력창 표시를 확인했다.
- 기존 박물관 맵: 수정하지 않은 `/Game/Redesign/Maps/L_GrandMuseum`에서 3개 실제 클라이언트의 맵 로드·Pawn 배정과 서버 인원 3을 확인했다. 이 검사는 접속/스폰 검사이며 전체 박물관 동선의 3인 수동 검수는 아니다.

## 최종 실행 기록

아래 세 실행은 모두 같은 최종 DLL에서 성공했다. 결과 경로는 프로젝트 폴더 기준이다.

| 실행 | 결과 | 실제 결과 파일 |
| --- | --- | --- |
| 정상망 + GPU UI + 실제 Enter | 36/36 성공 | [result.json](Saved/ServerPhase1/network-lag0-loss0-20261209-005337/result.json) |
| 송신 120 ms 지연 + 3% 손실 | 35/35 성공 | [result.json](Saved/ServerPhase1/network-lag120-loss3-20261209-005532/result.json) |
| 기존 GrandMuseum 3인 접속/Pawn 배정 | 4/4 성공 | [result.json](Saved/ServerPhase1/museum-smoke-lag0-loss0-20261209-005725/result.json) |

최종 이동량: 정상망 걷기 576.16~576.18 cm, 달리기 974.37~974.38 cm. 손실망 걷기 576.15~576.19 cm, 달리기 974.65~976.52 cm. 세 명 모두 키 해제 후 서버의 bSprinting이 false로 돌아왔다.

검증 DLL SHA-256: `2f8f311bc88cc994c4d5ef410a690a3e70dd6e5a94e02d0aa149b55a696c73aa`.

실행별 `result.json`은 결과·검사 목록·PID·명령행·소스별 SHA-256을 포함한다. 검증기는 DLL이 C++ 소스보다 오래되면 실행을 거절한다. [실제 GPU 화면](Saved/ServerPhase1/network-lag0-loss0-20261209-005337/rendered-client.png)도 보존했다. Saved 산출물은 Git에 포함하지 않으므로 다른 체크아웃에서는 재현 명령으로 생성한다.

## 발견한 실패와 조치

- GPU 검증 1회에서 입력창이 포커스 변경 시 닫혀 Enter 입력이 전송되지 않았다. Enter/Esc로만 완료/취소하도록 수정하고 글꼴·배경 대비도 조정했다. 수정 후 `network-lag0-loss0-20261209-003659`에서 실제 Slate Enter 전송과 GPU 캡처를 포함한 33개 검사 모두 통과했다.
- `network-lag120-loss3-20261209-003925`는 32개 중 달리기 이동량 검사 1개가 실패했다. 나머지 원격 캐릭터의 이동/점프/달리기 상태/회전/포즈 검사와 접속·상호작용·채팅·종료는 통과했다. 이 실패를 삭제하거나 통과로 바꾸지 않았다.
- 이전 이동량 검사는 서버가 이동 명령을 보낸 뒤 고정 3초 후 측정했다. 클라이언트의 실제 명령 수신·입력 종료를 확인하지 않는 문제를 보완했다. 클라이언트의 2초 입력 종료 응답과 서버의 추가 1초 처리 구간을 기다린 뒤 측정하고, 실제 이동량(cm)을 기록한다. 기존 실패에는 수치 로그가 없어 정확한 원인을 확정할 수 없다. 보완 후 재현 결과로 최종 판단한다.
- 수치 기록을 추가한 `network-lag120-loss3-20261209-004455`는 32개 모두 통과했지만, 달리기 이동량이 655.84~656.04 cm로 하한에 가까웠다. 정지 상태에서 즉시 점프하면 기본 공중 가속이 이동량을 제한하여 달리기 속도 검사가 프레임/전송 타이밍에 민감해진다. 달리기를 시작하고 0.5초 후 점프하도록 테스트 입력을 분리했다. 기존 걷기/달리기 속도, 공중 제어, 판정 범위는 변경하지 않았다.
- 보완 후 `004839` 실행에서도 손실망 전체 통과 및 달리기 약 974 cm를 확인했다. 이후 입력을 실제 키 누름/해제 방식으로 강화하고, 보정 재생 후 현재 달리기 입력을 복원하는 처리를 추가했다. 위 최종 정상망/손실망 결과는 이 구현과 키 해제 검사를 포함한다.

## 재현 방법

프로젝트 폴더 `MuseumStage1Demo`에서 Editor 모듈을 먼저 빌드하고 `Scripts/Server/prepare_server_test.py`로 테스트 맵을 준비한다. 상세 명령은 SERVER_ARCHITECTURE.md에 있다. Python 3 표준 라이브러리만 필요하다.

```powershell
python .\Scripts\Server\run_network_suite.py --port 17777 --render-client1
python .\Scripts\Server\run_network_suite.py --port 17778 --lag 120 --loss 3
python .\Scripts\Server\run_network_suite.py --port 17779 --museum-smoke
```

검증기가 자신이 생성한 프로세스만 정리한다. 다른 에디터/게임 프로세스를 종료하지 않는다. 성공은 `NETWORK_SUITE_PASSED`와 모든 체크의 성공을 함께 요구한다. 로그가 중간에 끊기거나 시간 초과되면 실패로 기록한다.

실제 UE 단위 테스트 실행:

```powershell
$EngineRoot = 'C:\Program Files\Epic Games\UE_5.7'
$ProjectFile = Join-Path $PWD 'MuseumStage1Demo.uproject'
& "$EngineRoot\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $ProjectFile /Game/Server/Maps/L_ServerTest '-ExecCmds=Automation RunTests Museum.Server' '-TestExit=Automation Test Queue Empty' "-ReportExportPath=$PWD\Saved\ServerPhase1\Automation" -NullRHI -nosound -unattended
& "$EngineRoot\Engine\Binaries\Win64\UnrealEditor-Cmd.exe" $ProjectFile -run=pythonscript "-script=$PWD\Scripts\verify_project_assets.py" -NullRHI -nosound -unattended
```

Automation 상세 결과는 `Saved/ServerPhase1/Automation/index.json`/`index.html`, 에셋 결과는 `Saved/Validation/project_assets_validation.json`이다. 일반 서버/클라이언트 실행은 Scripts/Server/Start-Server.ps1과 Start-Client.ps1을 사용한다. 테스트 전용 `-NMNetTest`는 일반 플레이 실행에 넣지 않는다.

## 제한 및 미해결 항목

1. 소스 엔진의 Server/Client 전용 타겟 빌드와 cook된 배포 폴더 실행을 아직 검증하지 못했다. 이것이 배포 전 남은 핵심 환경 과제이다.
2. 단일 Windows PC의 loopback UDP 테스트이다. 서로 다른 PC·외부 인터넷·NAT·실제 회선·장시간 부하·정량적인 보정 오차/주관적인 순간이동 체감 평가는 별도로 필요하다.
3. 이동 애니메이션은 실제 포즈 변경까지 자동 검사했다. 모든 시점의 시각적 품질, Windows 한글 IME 조합, 실제 키보드를 이용한 3인 수동 플레이는 별도 검수가 필요하다.
4. 테스트 맵의 문·셔터·아이템은 공통 네트워크 클래스를 사용하는 검증용 메시이다. 기존 팀 맵에 실제 아트를 배치하고 피벗·문 충돌·열림 연출을 조정하는 작업은 팀과 합의 후 진행한다. 기존 PresentationBone의 고정 거치대 목표/AI·미션 진행을 멀티플레이화하지 않았다.
5. NullRHI 클라이언트에서 기존 업무지침서 HUD 텍스처 크기 경고가 관측된다. 렌더링 자원을 만들지 않는 검증 모드의 경고이며, 해당 기존 에셋을 수정하지 않았다.
6. 새 문/셔터는 열린 동안 충돌을 끈다. 실제 문짝 경로의 끼임/안전 처리와 연속 개폐 애니메이션은 현재의 단순한 열림/닫힘 상태 이후 확장 범위이다.
7. 내려놓기는 서버의 앞쪽 sweep·바닥 trace·겹침 검사로 계산한다. 복잡한 메시/경사/좁은 공간에서의 아트별 배치 품질은 추가 플레이 검수가 필요하다.

## 다음 개발 순서

UE 5.7 소스 빌드 엔진 확보 → Server/Client cook·배포 및 3대 PC 검증 → 팀 맵에 공통 상호작용 BP 배치 → 실제 아트/충돌/연출 조정 → 정식 대기실·게임 규칙 등 별도 범위 설계. 이번에 제외된 인증/DB/Steam/AI/카오스/승패는 별도 승인된 작업에서 추가한다.

# 서버 및 장비 동기화 빌드·테스트 결과

검증일: **2026-12-10 (Asia/Seoul)**. 아래는 업무지침서 열람 구현 이후 새로 빌드하고 실제 실행한 최신 결과이다. 이전 날짜의 검증은 하단의 과거 기록으로 보존한다.

## 업무지침서 장착·열람: 최신 결과

| 실제 실행 | 결과 | 로그·검사·명령행·소스 해시 |
| --- | --- | --- |
| 박물관 업무지침서 3GPU 정상망 | **26/26 성공** | [result.json](Saved/EquipmentNetwork/manual-lag0-loss0-20261210-005550/result.json) |
| 박물관 업무지침서 3GPU 120ms/3% | **27/27 성공** | [result.json](Saved/EquipmentNetwork/manual-lag120-loss3-20261210-005756/result.json) |
| 박물관 손전등·장비 3GPU 120ms/3% | **45/45 성공** | [result.json](Saved/EquipmentNetwork/equipment-lag120-loss3-20261210-010002/result.json) |
| 기존 서버 기능 정상망 + GPU 채팅 UI | **36/36 성공** | [result.json](Saved/ServerPhase1/network-lag0-loss0-20261210-010348/result.json) |
| 기존 서버 기능 120ms/3% + GPU 채팅 UI | **37/37 성공** | [result.json](Saved/ServerPhase1/network-lag120-loss3-20261210-010542/result.json) |
| Editor / 일반 Game 타겟 | **모두 Succeeded** | `Saved/EquipmentNetwork/build-reading-editor.log`, `build-reading-game.log` |
| UE Automation | **3/3 성공, 실패 0** | [ReadingAutomation](Saved/EquipmentNetwork/ReadingAutomation/index.json) |
| 전체 에셋 의존성 | **누락 0 / 레지스트리 392항목** | [에셋 검사](Saved/Validation/project_assets_validation.json) |

최종 Editor DLL SHA-256: `24eefed1eb41277b081d89297e29e1e827b206c9313297041e7a66a0c59f7020`. 다섯 UDP 통합 실행이 같은 DLL을 사용했고 각 결과의 C++ 소스 해시가 현재 파일과 일치한다. Game 실행 파일은 컴파일·링크를 검증했으며, GPU 플레이 실행은 별도 UnrealEditor-Cmd `-game` 프로세스이다. 생성 결과는 Git에서 제외한다.

### 실제로 확인한 내용

- 변경하지 않은 `/Game/Redesign/Maps/L_GrandMuseum`에서 독립 `-server -NullRHI` 서버와 별도 **D3D12 GPU 클라이언트 3개**를 실행했다. 각 클라이언트는 800×600 offscreen, 최대 30fps 설정이다. 3대 PC가 아닌 단일 PC의 실제 UDP loopback 시험이다.
- 기존 좌클릭 입력으로 열람을 시작하고 Esc 입력으로 닫았다. 먼저 읽고 있던 2명의 현재 Reading 상태·책 메시·수렴한 후처리 자세를 늦게 접속한 세 번째 클라이언트까지 확인했다.
- 장착/열람/닫기에서 3개 클라이언트가 각 3개 캐릭터의 양손 접점을 검사했다. 최종 로그에서 오른손·왼손 모두 3자리 표기 **0.000cm**였다. 판정 기준은 오른손 1cm 미만, 왼손 2cm 미만이며 완화하지 않았다. 이는 실측한 mitten 손바닥 중심과 지정 그립의 비교이며 손가락별 접촉 IK 검사는 아니다.
- 읽는 동안 고개 회전이 장착 자세에서 15도 이상 달라지고 원격 클라이언트에서 ReadingWeight 중간값이 관측되는지 검사했다. 펼친 두 페이지·양손·숙인 고개와 장착 복귀를 실제 GPU 이미지로 열어 확인했다.
- 열람 중 걷기/달리기 입력과 Jump를 실제 CharacterMovement 경로에 넣어 위치 변화 2cm 미만, 비낙하, 서버 속도 0을 확인했다. Esc 이후 업무지침서를 든 채 300cm 이상 다시 이동했다.
- 손전등/빈손 전환 시 Reading 해제, 양쪽 책 메시 제거, 잘못된 행동/슬롯 조합·미정의 행동 거절 및 소유자 정정, Dedicated 서버의 렌더 객체·후처리 미생성을 확인했다.
- 손전등 ON/OFF·위/아래/극단 조준·그립·장착 이동·환경 조명 픽셀 차이·그림자 비교도 같은 DLL로 재검증했다. 피어별 120ms 지연과 3% 손실 적용 로그를 모두 확인했다. 이 값은 각 송신 방향 기준으로 실제 WAN RTT 측정값을 뜻하지 않는다.
- 문/셔터·동시 획득·거리 거절·내려놓기·걷기/달리기/점프·원격 이동 애니메이션·채팅 송수신/검증/Slate Enter·4번째 접속 거절·3번째 종료 후 나머지 이동/채팅 유지 회귀는 **L_ServerTest의 공통 네트워크 오브젝트**로 정상망·손실망에서 통과했다. 실제 박물관에 별도 팀 상호작용 아트를 새로 배치하거나 전체 동선을 수동 플레이한 검사는 아니다.
- Automation은 EquipmentDefinitions(허용 행동·미정의 입력·책등 피벗 보존 포함), ChatPolicy, SprintSavedMoves 3개이다. Python 구문과 `git diff --check`도 검사했다.

### 실제 화면

| 장면 | 정상망 캡처 |
| --- | --- |
| 닫힌 책 장착 | [carry](Saved/EquipmentNetwork/manual-lag0-loss0-20261210-005550/manual-carry.png) |
| 열리는 중간 프레임 | [opening](Saved/EquipmentNetwork/manual-lag0-loss0-20261210-005550/manual-opening.png) |
| 원격 열람 자세 | [reading](Saved/EquipmentNetwork/manual-lag0-loss0-20261210-005550/manual-reading.png) |
| 펼친 페이지·양손 근접 | [pages](Saved/EquipmentNetwork/manual-lag0-loss0-20261210-005550/manual-pages.png) |
| 닫기 후 장착 복귀 | [closed](Saved/EquipmentNetwork/manual-lag0-loss0-20261210-005550/manual-closed.png) |
| 기존 1인칭 UI | [peer2](Saved/EquipmentNetwork/manual-lag0-loss0-20261210-005550/manual-peer2-ui.png), [peer3](Saved/EquipmentNetwork/manual-lag0-loss0-20261210-005550/manual-peer3-ui.png) |
| 손실망의 펼친 책/복귀 | [pages](Saved/EquipmentNetwork/manual-lag120-loss3-20261210-005756/manual-pages.png), [closed](Saved/EquipmentNetwork/manual-lag120-loss3-20261210-005756/manual-closed.png) |

inspector 카메라에는 형상 관찰을 위한 **500cd, 그림자 없는 테스트 보조광**을 사용했다. 근접 화면의 밝기/구도는 일반 게임 시점의 조명 품질·노출 평가 자료가 아니다. 원본 맵 조명은 저장/변경하지 않았다. 넓은 inspector 화면의 소유자 본체에는 Owner 전용 3인칭 prop 숨김 규칙이 적용되므로, pages 근접 촬영은 접속 순서와 무관하게 실제 **원격** 플레이어를 선택한다. 각 소유자의 1인칭 UI는 별도 peer2/peer3 캡처로 확인했다.

### 실패 이력과 제한

- 첫 빌드의 DLL 잠금 오류는 에디터 정상 종료 후 해결했다. `build-reading-editor-locked.log`에 보존했다. 강제 종료/미저장 변경 버리기를 하지 않았다.
- `manual-lag0-loss0-20261210-004433`은 오른손 24cm 보정 오류로 실패했다. 회전 기반 그립 Translation과 왼손 회전 합성 순서를 수정했다.
- `manual-lag0-loss0-20261210-004805`은 닫힌 책의 왼손 3.8~4.1cm 오차와 첫 접속 프레임의 조기 자세 판정으로 실패했다. 닫힌/열린 지지점을 분리하고 초기화 후 검사하도록 수정했다. 두 실패 결과를 보존했다. 보완 이후 `005113` 25/25 통과했고, 근접 원격 촬영/중간 프레임 저장까지 포함한 최종 결과는 위 26/26·27/27이다.
- 현재 Launcher UE 5.7.4는 이전에 Server/Client 전용 타겟을 지원하지 않음을 확인했다. 이번에 해당 타겟을 재시도하지 않았으며 **cook된 Server.exe/Client.exe 배포 실행은 미검증**이다. 별도 Editor 기반 Dedicated 실행과 구분한다.
- **미검증:** 3대 PC/LAN/인터넷, 장시간 수동 조작과 모든 프레임의 주관적인 전환 품질, 전체 박물관 동선에서의 충돌/가림, 고해상도 성능 벤치마크. 보간 중간값과 시작/중간/종료의 실제 정지 화면 확인을 연속 영상 검수로 간주하지 않는다.
- 기존 손 리그는 손가락 분리가 없는 mitten 형태이다. 새 손가락 리깅/안구 시선 추적/새로운 읽기 클립은 만들지 않았다. 기존 native 상체 후처리·TwoBoneIK와 원본 아트를 재사용했다.

재현 명령과 이동 제한 정책은 SERVER_ARCHITECTURE의 업무지침서 장착·열람 항목에 있다. 이 PC의 `python` 실행 별칭은 사용할 수 없어 UE 내장 Python 3.11.8로 실행했다. 기존 손전등 GPU 픽셀 검사에 필요한 Pillow는 `Saved/ReadingPython`에만 설치했고 전역 Python을 변경하지 않았다. Saved의 에셋 의존성 JSON은 최신 검사로 갱신되므로 아래 과거 390항목 표시는 당시 실행 기록이다.


---

## 이전 빌드·테스트 기록

검증일: 2026-12-09 (Asia/Seoul). 모든 결과는 이 PC에서 실제 실행한 결과이다. 소스 검사, Editor 기반 독립 서버, 배포용 Server 실행 파일을 구분한다.

커밋 전 재확인: 2026-12-10. 아래 네 통합 결과의 소스 해시 및 DLL 해시가 현재 파일과 일치하고 Editor/Game 성공 로그, Automation 3/3, 에셋 참조 누락 0을 확인했다. 이번 로컬 커밋 정리에서는 빌드·게임 테스트를 새로 실행하지 않았다. 실행 로그·JSON·화면은 Saved에 보존하며 Git에 포함하지 않는다.

## 상체 자세·그림자 보완 검증 (이전 작업: 2026-12-09)

이번 검증은 아래의 기존 장비 작업과 구분한다. 기준은 동일 브랜치의 미커밋 장비 구현이며 기존 맵/Skeleton/이동 AnimBP/1인칭 원본 에셋을 보존한다.

### 최종 결과

| 실제 검사 | 결과 | 실행 결과 |
| --- | --- | --- |
| 박물관 3 GPU 정상망 | **44/44 성공** | [result.json](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/result.json) |
| 박물관 3 GPU 피어별 120 ms/3% 손실 | **45/45 성공** | [result.json](Saved/EquipmentNetwork/equipment-lag120-loss3-20261209-225134/result.json) |
| 기존 기능 정상망 회귀 + 채팅 UI | **36/36 성공** | [result.json](Saved/ServerPhase1/network-lag0-loss0-20261209-225520/result.json) |
| 기존 기능 120 ms/3% 손실 회귀 + 채팅 UI | **37/37 성공** | [result.json](Saved/ServerPhase1/network-lag120-loss3-20261209-225713/result.json) |
| UE Automation | **3/3 성공** | [자동화 결과](Saved/EquipmentNetwork/PoseAutomation/index.json) |
| 에셋 참조 | **누락 0 / 레지스트리 390항목** | [에셋 검사](Saved/Validation/project_assets_validation.json) |

네 통합 실행은 같은 최종 DLL `11cc19a086248524b55633e9adb30096a32ee450a2133dd02f1d432abb0f9ce5`을 사용했다. 각 JSON은 명령행, PID, 소스 해시와 실제 검사를 포함한다. Editor/Game 빌드 로그의 최종 결과는 Succeeded이다.

정상망 환경 밝기 ROI(0~255): ON 37.36, OFF 28.97, 차이 +8.39. 단일 원격 광원의 shadow/shadow-off 영역 평균 절대 차이는 74.35이다. 두 비교 모두 검사 보조광이 없다. 그림자의 실루엣은 저장 화면을 별도로 열어 검수했다.

### 시각 검수와 비교 화면

- [수정 전 상향 조준](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-180208/equipment-up.png) / [수정 후 상향 조준](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-up.png) / [하향](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-down.png). 전후 해상도와 검수 조명이 달라 정량 화질 비교가 아닌 자세 비교이다.
- [손잡이 근접](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-grip-close.png), [책 양손](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-book.png), [빈손](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-empty.png). 실제 반입 손 중심과 소품이 맞는지 확인했다.
- [걷기](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-walk.png), [달리기](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-run.png), [극단 상향](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-extreme-up.png), [극단 하향](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-extreme-down.png). 상체 유지와 하체 이동 자세를 확인했다.
- [그림자 ON](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-shadow.png) / [OFF](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-shadow-off.png). 몸체·소품 그림자를 유지하며 광원 변화에 맞는 실루엣을 확인했다.
- [1인칭 유지](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-first-person.png), [피어 2](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-peer2-first-person.png), [피어 3](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-224729/equipment-peer3-first-person.png).
- [손실망 파지](Saved/EquipmentNetwork/equipment-lag120-loss3-20261209-225134/equipment-grip-close.png), [손실망 걷기](Saved/EquipmentNetwork/equipment-lag120-loss3-20261209-225134/equipment-walk.png), [손실망 달리기](Saved/EquipmentNetwork/equipment-lag120-loss3-20261209-225134/equipment-run.png), [손실망 그림자](Saved/EquipmentNetwork/equipment-lag120-loss3-20261209-225134/equipment-shadow.png). 지연/손실 상태에서도 저장 프레임의 부착과 자세를 확인했다. 연속 움직임 체감 평가는 아래 미검증 범위로 남긴다.

### 재현 명령

프로젝트 폴더에서 실행한다. 빌드 후 에디터를 다시 열어 새 C++ 클래스/후처리 BP를 적용한다. 서버 1개와 클라이언트 3개는 각각 별도 PowerShell 창에서 실행할 수 있다.

```powershell
.\Scripts\Server\Start-Server.ps1 -Map '/Game/Redesign/Maps/L_GrandMuseum' -Port 7777
.\Scripts\Server\Start-Client.ps1 -ServerAddress '127.0.0.1:7777'
python .\Scripts\Server\run_network_suite.py --equipment --render-all --port 18790 --timeout 240
python .\Scripts\Server\run_network_suite.py --equipment --render-all --lag 120 --loss 3 --port 18791 --timeout 240
python .\Scripts\Server\run_network_suite.py --render-client1 --port 18792 --timeout 240
python .\Scripts\Server\run_network_suite.py --render-client1 --lag 120 --loss 3 --port 18793 --timeout 240
```

일반 실행에는 NMNetTest 옵션을 넣지 않는다. 테스트 실행기는 비 Shipping 개발 검사에만 해당 옵션을 넣고 이번 실행에서 만든 프로세스만 정리한다. GPU 검사는 빌드나 다른 UE 검사와 겹치지 않게 실행한다.

### 중간 실행 및 보정 기록

- `equipment-lag120-loss3-20261209-193456`은 달리기 시작 0.8초 후 한 원격 관측 속도가 341 cm/s로 아직 가속 중이어서 실패했다. 파지와 다른 관측자의 520 cm/s는 정상이었다. 속도 기준을 낮추지 않고 이동 복제/가속 대기를 1.4초로 늘린 최종 네 실행이 위 표의 결과이다.

- 수정 전 비교 실행: `Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-180208/result.json`. 기존 검사 성공, 렌더링 1개+NullRHI 2개. `equipment-on.png`, `equipment-up.png`에 팔이 내려가 있고 소품만 조준하는 기존 상태를 저장했다.
- Editor/Game 실제 빌드 성공: `Saved/EquipmentNetwork/build-pose-editor.log`, `build-pose-game.log`. 일반 Game 타겟에는 Editor 전용 에셋 생성 모듈이 포함되지 않는다.
- 새 후처리 BP 생성 성공: `Saved/EquipmentNetwork/generate-pose-asset.log`. 첫 생성 시 새 패키지가 아직 없다는 경고 2개, 컴파일 오류 0개였다. 생성 도구는 이후 존재 여부를 먼저 확인하도록 개선했다.
- 중간 실행 `equipment-lag0-loss0-20261209-181336`: 3개 모두 D3D12 렌더링. 원격 상하 조준과 손 부착, 걷기/달리기 장착 자세는 확인했으나 로컬 관찰 카메라 기준/지침서 왼손 간격 검사가 실패했다. 완료로 처리하지 않고 보정했다.
- 재실행 `equipment-lag0-loss0-20261209-182010`: client3의 `ID3D12Device::CreateCommandQueue`가 `E_OUTOFMEMORY`로 실패해 접속하지 못했다. 동시 Game 빌드가 진행된 실행이며 자세 테스트 완료 결과가 아니다. 로그와 `interrupted-result.json`을 보존했다. 실행기가 예기치 않은 클라이언트 종료를 즉시 감지하도록 개선했다.

- `equipment-lag0-loss0-20261209-182340` 자동 38/38 성공. 단, 저장 화면의 이동/벽 촬영 위치가 가려져 있어 해당 시각 항목은 성공으로 인정하지 않았다.
- `equipment-lag0-loss0-20261209-183321`은 수정된 이동·벽 그림자·±80도 자세 화면을 저장했다. 근접 화면에서 파지 간격을 발견했고, Unreal 반입 후 손 본의 Y축 차이를 실측하여 보정했다. 소켓 오차 검사만으로 물리적인 손 파지를 확인할 수 없다는 한계를 확인한 중간 실행이다.
- 실측 그립 적용 후 `equipment-lag0-loss0-20261209-184228`은 3 GPU 자동 44/44와 실제 근접 파지가 성공했다. `equipment-lag120-loss3-20261209-184629`에서는 걷기 1개가 실패했다. 실제 속도/부착은 정상이나 장착 전환 중 가중치 .868을 완료 기준 >.98과 비교한 검사 순서 문제였다. 장착 안정화 후 걷기를 시작하도록 분리했다. 검사 기준을 낮추거나 제품 코드를 변경하지 않았다.

위 최종 결과와 중간 실행을 구분한다. 실패 결과는 로그와 함께 보존했다.

### 최종 구현 및 검증 방법

- 기존 `SK_PatrolWorld`, `SK_PatrolBody_Skeleton`, `ABP_PatrolLocomotion`을 유지하고 새 C++ 후처리/새 BP만 추가했다. 원본은 비무장 보행이며 손가락 본은 없다. 팔 Two Bone IK와 척추·목·머리 회전/뼈별 상체 혼합을 사용한다.
- 실제 UE 반입 손 정점의 중심: 오른손 (.311129, -9.588279, -1.501423) cm / 왼손 (-.197142, -9.156408, -1.816034) cm. 소켓의 Transform 오차 검사와 별도로 실제 근접 렌더링을 검수했다.
- 실제 GrandMuseum, 독립 `UnrealEditor-Cmd -server -NullRHI` 1개, 별도 `-game` **D3D12 GPU 클라이언트 3개**를 800×600 offscreen 렌더링했다. RenderOffscreen은 화면을 창으로 표시하지 않는 실제 게임 렌더링이다. NullRHI 클라이언트로 대체한 실행과 구분한다.
- 상태·입력은 실제 소유 PlayerController RPC/CharacterMovement를 거친다. 개별 뼈 Transform이나 새 매 프레임 조준 RPC는 없다. 서버의 장비 렌더 객체·후처리 AnimInstance 미생성을 확인한다.
- 몸체와 소품의 그림자는 유지한다. 1인칭 몸/손/소품의 CastShadow=false, 전신과 3인칭 소품의 CastShadow/CastHiddenShadow=true, 소유자의 3인칭 소품 숨김, 플레이어당 활성 SpotLight 1개를 검사한다. 본인에게 숨긴 월드 소품도 한 번의 그림자를 만들며 빈손은 StaticMesh=null을 검사해 잔상 그림자를 막는다. 원본 박물관 조명은 변경하지 않는다.
- 밝기 on/off는 관찰 플레이어를 빈손으로 바꾸고 원격 손전등 2개만 비교한다. shadow/shadow-off는 관찰자를 빈손, 원격 1명을 발광자, 나머지 1명을 그림자 대상으로 배치한다. 두 비교 모두 검사 보조광을 제거했다. 스크린샷 차이는 광원 반영 검증이며 그림자의 모양은 실제 저장 화면을 별도로 열어 확인했다.
- level/up/down/book/empty/walk/run은 어두운 손·팔을 보기 위한 3000 cd 검사 보조광, grip-close는 200 cd 보조광을 사용한다. 극단 각도 화면에도 후자의 보조광이 유지된다. 게임용 조명/맵에 이 보조광을 저장하지 않는다.

### 환경 제약 및 미검증

- 실제 GPU 화면은 한 PC의 3개 클라이언트로 검증했다. 3대 PC/LAN 및 인터넷 환경은 미검증이다. 지연/손실 수치는 각 피어의 outgoing 설정이며 실측 RTT 수치가 아니다.
- 저장된 정지 프레임을 직접 열어 외형·파지·자세·조명을 검수하고 중간 보간 각도를 자동 관측했다. 연속 동영상의 움직임/손목 체감 품질과 장시간 수동 플레이 평가는 미검증으로 남긴다.
- 손가락 본이 없는 원본 리그의 장갑형 손을 재사용한다. 손가락 개별 파지/손가락 IK는 구현하지 않았으며 향후 별도 리깅과 손 포즈 에셋이 필요하다.
- 800×600, 최대 30 FPS 제한의 3 GPU 검사이다. 고해상도 3인 성능 벤치마크는 수행하지 않았다. 한 중간 실행에서 D3D12 초기화 E_OUTOFMEMORY가 발생했으므로 최종 GPU 검사는 빌드/다른 UE 작업과 겹치지 않게 실행했다.
- 설치된 Launcher UE 5.7.4는 Server/Client 타겟 빌드를 지원하지 않는다. 독립 Editor `-server` 검증과 일반 Game 컴파일 성공을 배포용 Server.exe/Client.exe 빌드·cook·패키지 실행 성공으로 표시하지 않는다. 소스 엔진 기반 패키지 검증이 남아 있다.
- 서버 본 Tick 중지는 현재의 캡슐 기반 이동/상호작용 및 root motion 없는 클립을 전제로 한다. 향후 root motion/본 기반 타격 판정은 별도 서버 애니메이션 정책과 테스트가 필요하다.

## 추가 장비 동기화 검증 (상체 보완 이전 기록)

기준 브랜치 `codex/dedicated-server-phase1`, 시작 커밋 `7e9a620`. 기존 팀 맵·Skeleton·BP·애니메이션·1인칭 원본 에셋은 보존했다. 장비 메시 두 개만 새 `/Game/Server/Equipment` 경로에 추가했다.

- 장비 구현과 새 검증 코드를 포함한 **Editor 및 일반 Game 타겟 실제 빌드 성공**. 로그는 `Saved/EquipmentNetwork/build-editor.log`, `build-game.log`이다.
- UE Automation의 채팅 정책/달리기 저장 이동/장비 정의·슬롯 경계 **3개 성공, 실패 0**. 결과: `Saved/EquipmentNetwork/Automation/index.json`.
- 전체 에셋 **388개**, 누락 프로젝트 참조 **0개**. 기존 386개에 새 장비 메시 2개를 더했다.
- 최초 박물관 GPU 실행(`equipment-lag0-loss0-20261209-081802`) **21/21 성공**. 원격 두 손전등만의 환경 밝기 비교에서 검사 영역 평균 밝기 ON 36.51, OFF 26.71, 차이 +9.79(0~255)를 확인했다.
- 해당 실행은 소유자 중복 숨김, 원격 메시/손 부착/조명, ON/OFF, 늦은 접속, 위/아래 조준과 중간 보간, 지침서/빈손, 실제 마우스 입력에 의한 지침서 읽기, 비정상 슬롯 거절/복구, 서버 렌더링 객체 미생성 검사를 포함한다.
- 화면 확인 후 책 표지가 손 안에 옆으로 묻히지 않도록 부착 오프셋을 조정했다. 엔진의 SetStaticMesh가 기존 재질 오버라이드를 유지함을 확인하여, 슬롯 교체 시 동적 재질을 비운 뒤 현재 메시 재질로 다시 생성하도록 수정하고 실제 재질 일치 검사도 추가했다.

책 배치를 추가 검수한 최종 장비 검사도 정상망 21/21, 120 ms 지연·3% 손실망 15/15 성공했다. 최종 정상망 조명 비교 수치와 결과 파일은 아래 표에 기록한다. 책/빈손 외형 캡처에는 검수용 보조광을 사용했으며, 손전등 ON/OFF·상향 캡처와 픽셀 측정에는 사용하지 않았다.

| 추가 검사 | 결과 | 결과 파일(프로젝트 기준) |
| --- | --- | --- |
| GrandMuseum 장비·GPU 화면·원격 조명 픽셀 | 21/21 성공 | [장비 정상망](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-084649/result.json) |
| GrandMuseum 장비·송신 120 ms/3% 손실 | 15/15 성공 | [장비 손실망](Saved/EquipmentNetwork/equipment-lag120-loss3-20261209-084920/result.json) |
| 기존 이동·상호작용·채팅 정상망 회귀 | 34/34 성공 | [정상망 회귀](Saved/ServerPhase1/network-lag0-loss0-20261209-085210/result.json) |
| 기존 기능 송신 120 ms/3% 손실 회귀 | 35/35 성공 | [손실망 회귀](Saved/ServerPhase1/network-lag120-loss3-20261209-085403/result.json) |

최종 검사 영역 평균 밝기(0~255): 원격 손전등 ON **36.55**, OFF **26.71**, 차이 **+9.85**. 관찰자 본인은 빈손이며 이 두 캡처에는 검수 보조광이 없으므로 원격 손전등이 환경에 실제 반영된 차이다.

네 실행은 같은 DLL(`23e5b58a2d66d019f9b44b059eb2e47b0deb203ccfee46dac9167971354c7fdc`)을 사용했다. 정상망 회귀는 GPU 채팅 캡처 옵션을 사용하지 않아 이전 GPU 포함 36개 대신 34개이며, 검사 누락/실패로 줄어든 수치가 아니다. 채팅 송수신·입력/빈도 제한은 모두 검사했다. 네 번째 접속 거절과 아이템 소지 클라이언트 강제 종료 후 서버/생존자 유지도 다시 통과했다.

[원격 손전등 ON](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-084649/equipment-on.png), [OFF](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-084649/equipment-off.png), [상향](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-084649/equipment-up.png), [책 외형 검수](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-084649/equipment-book.png), [1인칭 유지](Saved/EquipmentNetwork/equipment-lag0-loss0-20261209-084649/equipment-first-person.png)를 실제 렌더링해 확인했다.

검증 실행은 독립 `UnrealEditor-Cmd -server` + 실제 클라이언트 3개이다. GPU 실행은 클라이언트 1개를 실제 렌더링하고 나머지는 NullRHI로 실행했다. 세 클라이언트 각각에서 원격 2개 캐릭터의 상태/표시/부착을 자동 검사하며, GPU 화면 6종도 직접 확인한다. 서로 다른 PC 3대의 수동 PIE 플레이와 전용 Server exe/cook 검증은 수행하지 않았다.

손전등 메시와 광축은 시선 피치를 따르지만 손·팔 포즈는 기존 locomotion 애니메이션을 사용한다. 전용 손가락 그립/팔 IK를 새로 제작하지 않았다. 예술적 포즈 품질 및 서로 다른 PC의 수동 검수는 후속 확인 항목이다. 현재 장비는 기본 지급 3슬롯이며 새 획득형 아이템의 인벤토리/소유권 규칙은 별도 서버 검증이 필요하다.

새 구조체·복제 프로퍼티·RPC가 추가되었으므로 적용 시 에디터를 다시 연다. 실제 검증은 NMGameMode/NMCharacter 경로에서 했으며, 기존 맵에 저장된 단일 플레이어 BP GameMode를 임의 변경하지 않았다. 실행/접속 및 GameMode override 방법은 SERVER_ARCHITECTURE.md를 따른다.

재현 명령은 프로젝트 폴더 기준이다. 기존 기능 검증 옵션은 그대로 유지한다.

```powershell
python .\Scripts\Server\run_network_suite.py --equipment --render-client1 --port 17801
python .\Scripts\Server\run_network_suite.py --equipment --lag 120 --loss 3 --port 17802
python .\Scripts\Server\run_network_suite.py --port 17803
python .\Scripts\Server\run_network_suite.py --lag 120 --loss 3 --port 17804
```

서버와 각 클라이언트에 `-NMNetTest -NMEquipmentTest`가 명시된 개발 검사에서만 장비 테스트 RPC/카메라/입력 주입을 실행한다. 기존 박물관 맵을 저장하지 않는다. 결과·명령행·소스/DLL 해시·캡처는 `Saved/EquipmentNetwork`에 저장한다. 실행기는 이번 실행에서 생성한 프로세스만 종료한다.

아래는 장비 확장 **이전의 1차 서버 구현 당시 기록**이다. 최신 장비 확장의 결과와 구분하여 보존한다.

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

## 1차 서버 구현 당시 실행 기록

아래 세 실행은 당시의 같은 DLL에서 성공했다. 결과 경로는 프로젝트 폴더 기준이다.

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

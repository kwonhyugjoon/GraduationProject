# 1차 서버 개발 기록

## 2026-12-09: 분석 및 작업 보존

- 기획서 PDF 13쪽의 전체 텍스트를 확인하고 렌더링한 페이지를 검토했다. 게임의 장기 기획과 이번 사용자의 구현 지시를 분리했다.
- 저장소 최상위, 모든 C++ 클래스, 설정, 기존 에셋 생성/검증 스크립트와 맵·캐릭터·장비·목표 연결을 분석했다. 초기 Git 상태는 깨끗했다.
- 최신 발표 맵/캐릭터가 있는 `prototype/museum-presentation` (`26b69e0`)에서 `codex/dedicated-server-phase1`을 생성했다. main·Server·백업 브랜치는 변경하지 않았다. 커밋·push·병합은 하지 않았다.
- Git LFS가 샌드박스에서 MSYS 오브젝트 생성 오류를 내어, 권한 검토를 통과한 읽기/브랜치 전환 명령으로 Git 상태를 확인했다.
- 설치 엔진은 Launcher UE 5.7.4, VS 2022 MSVC 14.44, Windows SDK 10.0.22621.0이다. 실제 Server 및 Client 전용 타겟 빌드는 엔진 배포판 미지원으로 실패했다.

## 구조 및 구현

1. Server/Client Target을 추가했다. 서버 프로세스·클라이언트 프로세스·로그·실행 스크립트를 분리했다. Listen Server 실행은 서버 GameMode에서 거절한다.
2. NMGameMode는 3명 상한을 PreLogin 및 실제 Login 단계에서 확인한다. Login 중 컨트롤러도 인원에 포함한다. 연결 종료 시 소지 아이템을 해제한다. 클라이언트의 서버 일시정지/치트는 허용하지 않는다.
3. NMCharacter는 기존 Patrol 전신/1인칭 메시, ABP_PatrolLocomotion, 카메라 설정 및 PatrolEquipment를 사용한다. 기존 BP를 reparent하거나 저장하지 않았다.
4. NMMovementComponent의 저장 이동·압축 입력으로 달리기를 예측/재생한다. 서버 속도는 고정 300/520이다. 기존 장비 컴포넌트의 MaxWalkSpeed 변경은 원래 단일 플레이어 실행에서 유지한다. Dedicated Server에서 장비용 메시/조명 생성을 생략한다.
5. NMInteractable에 문/셔터/아이템의 공통 상태와 서버 전이를 구현했다. 거리/시야/대상 검사, 요청 빈도·토글 제한, 독점 획득, 서버 계산 내려놓기 위치, RepNotify 및 attachment 복제를 사용한다.
6. PlayerController 소유 RPC를 통해 채팅을 서버에서 검증/중계한다. 200 UTF-16 단위, 빈 입력/제어문자/방향문자/잘못된 surrogate 검사, 토큰 버킷 제한과 발신자 정보가 있는 기본 Slate UI를 추가했다.
7. 기존 PresentationBone 목표와 TyrannoPursuer AI는 네트워크 실행에서 시연 로직을 멈춘다. 기존 Standalone 동작은 유지한다. AI의 멀티플레이화를 구현하지 않았다.
8. 새 `/Game/Server/Maps/L_ServerTest`와 런타임 테스트 문·셔터·아이템을 추가했다. 기존 맵·블루프린트·에셋의 저장/수정은 하지 않았다.

## 실제 검증 및 개선

- UHT와 Editor C++을 실제 빌드했다. 첫 빌드에서 include 경로, UE replication 매크로의 인자 이름, 기반 클래스 별칭, 이름 가림 및 문자열 생성 오류를 발견하고 수정했다.
- 실제 Unreal Python commandlet에서 기존 BP의 컴포넌트/메시/애니메이션/속도를 읽고 새 테스트 맵을 저장했다. UE Python의 CharacterMovement 접근 API 오류를 수정하고 성공 실행했다.
- UE Automation Framework에 채팅 경계/잘못된 문자열과 달리기 저장 이동 검사를 추가했다.
- 독립 `-server`와 실제 UDP 클라이언트 3개, 4번째 접속 시도, late join, 강제 프로세스 종료를 포함하는 통합 실행을 작성했다. 서버·클라이언트 각각의 로그와 구조화된 result.json을 저장한다.
- 최초 통합 실행 후 동시 획득의 양쪽 거리/시야 전제를 명시적으로 검사하도록 강화했다. 원격 이동뿐 아니라 회전·달리기 상태·점프와 실제 foot_l 로컬 포즈 변화도 검사한다.
- 최종 관측은 각 클라이언트가 나머지 두 캐릭터 각각에 대해 이동/점프/달리기/회전/뼈 포즈 5개 항목을 모두 확인해야 통과한다.
- GPU 화면 검사에서 채팅 글자 크기/대비와 포커스 상실 시 입력창이 닫히는 문제를 발견했다. 글꼴·배경을 조정하고 Enter/Esc로만 완료/취소하도록 수정했다. Slate의 실제 Enter 이벤트로 서버 전송 및 수신을 검사한다.
- 일반 Game 타겟도 실제 링크까지 성공했다. 기존 에셋 검사기는 386개 에셋에서 누락된 프로젝트 참조가 없음을 확인했다.
- 손실망의 달리기 이동량 검사 1건 실패를 발견해 보존했다. 완료 응답을 기다리고 실제 이동량을 기록하도록 검증기를 보완했다. 약 656 cm의 수치가 하한에 가까운 원인은 정지 상태에서 점프와 달리기를 동시에 시작한 검사 입력의 공중 가속 영향임을 확인했다. 달리기 후 0.5초에 점프하도록 검사 순서를 분리했다. 게임의 속도·공중 제어나 수용 범위를 완화하지 않았다.
- 이동 보정의 저장 이동 재생 후 현재 달리기 키 상태를 복원하도록 보강했다. 검증기의 매 프레임 달리기 설정을 제거하고 실제 누름/해제처럼 두 번만 상태를 바꾼다. 서버에서 해제 상태까지 확인한다.
- 최종 빌드/정상망/지연·손실/에셋 검사의 확정 결과와 한계는 TEST_REPORT.md에 기록한다. 미검증 배포용 Server exe를 완료로 표시하지 않는다.

## 변경 범위

최종 결과: Editor/Game 실제 빌드 성공, UE Automation 2/2, 정상망 통합 검사 36/36, 120 ms 지연·3% 손실 검사 35/35, 기존 GrandMuseum 접속/캐릭터 배정 4/4. 세 통합 실행의 DLL 해시가 일치한다. 전용 Server/Client 타겟은 Launcher 엔진 배포판 제한으로 빌드 불가이며 소스 엔진 배포 검증이 남아 있다. 상세 증거·실패 이력·재현 방법은 TEST_REPORT.md에 기록했다.

변경 파일은 총 29개(기존 텍스트 5개 수정, 신규 24개)이다. 기존 Content의 팀 에셋에는 변경이 없다.

- 신규: 루트 AGENTS.md, 프로젝트의 요구사항/구조/개발기록/검증 문서, Source/*Server.Target.cs 및 *Client.Target.cs, Source/MuseumStage1Demo/Server/*, Scripts/Server/*, Content/Server/Maps/L_ServerTest.umap.
- 기존 텍스트 수정: DefaultEngine.ini, DefaultGame.ini, PatrolEquipmentComponent.cpp, PresentationBone.cpp, TyrannoPursuer.cpp.
- 기존 에셋·맵·BP·외부 원본 삭제 없음. 생성된 로그·빌드 산출물·Saved 결과는 Git에서 제외된다.

## 2026-12-09 추가 작업: 장비 외형·손전등 조명 동기화

- 시작 HEAD는 서버 1차 구현 커밋 `7e9a620`, 브랜치는 `codex/dedicated-server-phase1`이며 작업 트리는 깨끗했다.
- 기존 장비는 로컬 입력/OnlyOwnerSee 모델만 갱신하고 장착 슬롯·ON/OFF를 복제하지 않음을 확인했다. 원래 메시에는 손·소매가 합쳐져 있어 그대로 3인칭 손에 부착하면 중복 손과 잘못된 피벗이 생긴다.
- 원본 Blend/FBX/uasset을 보존하고 손/소매를 제외한 새 World 메시 2개를 만들었다. 기존 재질을 그대로 재사용했다. 새 `/Game/Server/Equipment`만 반입·저장하며 cook 경로에도 추가했다.
- 장비 컴포넌트를 복제하고 서버 상태·RepNotify·요청 확인 번호·소유자 예측과 거절 복구를 추가했다. 슬롯/빈도를 서버에서 검사한다.
- 기존 Character의 hand_r 부착 지점에 표시 메시를 연결하고 원격 SpotLight를 추가했다. 기존 Yaw/RemoteViewPitch16을 재사용해 추가 조준 RPC 없이 방향을 보간한다. Dedicated Server에는 장비 렌더링 객체를 생성하지 않는다.
- 1인칭 전환·벽 회피·지침서 읽기·HUD는 유지한다. 기존 맵·Skeleton·블루프린트·애니메이션은 저장하거나 변경하지 않았다.
- 박물관 맵의 3클라이언트 장비 시나리오, 늦은 접속, 상/하 조준·보간, 비정상 슬롯, 원격 조명의 실제 픽셀 차이, 기존 입력 검증을 추가했다. 실제 빌드/실행 결과는 TEST_REPORT의 추가 장비 항목에 기록한다.
- 최초 코드 Editor 빌드와 파생 에셋 반입은 성공했다. 중간에 승인 검토 서비스의 사용량 제한 오류로 명령이 실행되지 않았고, 사용자 재개 후 동일 승인 절차로 다시 실행해 정상 진행했다.
- 파생 에셋 반입 시 Python Rotator 위치 인자의 순서와 기존 FBX 반입 설정 유지 문제를 실측했다. 명명 인자 및 새 에셋의 반입 설정 갱신으로 손전등의 +X 광축/피벗을 맞췄다. 원본 반입 설정은 바꾸지 않았다.
- 메시 교체 시 이전 동적 재질이 남지 않도록 EmptyOverrideMaterials를 적용했다. 원격 책의 몸통 겹침을 줄이기 위해 손 부착 오프셋을 조정하고, 책/빈손 캡처에만 별도 검수용 보조광을 사용한다. 손전등 환경 조명 비교에는 보조광을 사용하지 않는다.

### 추가 변경 파일

- 장비 구현: `PatrolEquipmentComponent.h/.cpp`, 신규 `PatrolEquipmentNetwork.cpp`.
- 개발 검증: 신규 `Server/NMEquipmentProbe.cpp`, `Server/NMGameMode.h/.cpp`, `Server/NMPlayerController.h/.cpp`, `Server/NMServerTests.cpp`, `Scripts/Server/run_network_suite.py`.
- 에셋 도구: 신규 `Assets/Player/PatrolEquipment/export_world_props.py`, `Scripts/Server/audit_equipment_assets.py`, `import_world_equipment.py`.
- 파생 원본: 신규 `Assets/Player/PatrolEquipment/World/SM_PatrolFlashlightWorld.fbx`, `SM_PatrolNotebookWorld.fbx`, `world-props.json`.
- 파생 게임 에셋: 신규 `Content/Server/Equipment/SM_PatrolFlashlightWorld.uasset`, `SM_PatrolNotebookWorld.uasset`.
- cook 경로: `Config/DefaultGame.ini`에 새 장비 폴더만 추가.
- 문서: `SERVER_REQUIREMENTS.md`, `SERVER_ARCHITECTURE.md`, `DEVELOPMENT_LOG.md`, `TEST_REPORT.md`.

기존 파일 13개 수정·새 파일 10개 추가이며 기존 에셋/맵/블루프린트 변경은 없다. 커밋·push·병합은 수행하지 않았다.

### 추가 작업 최종 검증

- Editor/Game 빌드 성공. 장비 정상망 GPU 21/21, 장비 120 ms·3% 손실 15/15, 기존 기능 정상망 회귀 34/34, 기존 기능 손실망 회귀 35/35 성공.
- 네 통합 실행의 DLL 해시가 일치한다. 세 플레이어의 장비 상태·손 부착·소유자 중복 숨김·늦은 접속·상하 방향/보간·책/빈손·기존 지침서 입력과 비정상 슬롯 거절을 확인했다.
- 원격 손전등만의 ON/OFF 화면 검사 영역 평균 밝기 차이 +9.85(0~255)를 확인했다. 책/빈손 보조광 캡처는 이 측정 이후에만 수행했다.
- UE Automation 3개 및 전체 에셋 388개 참조 검사 성공, 누락 0개. 자세한 결과 파일·이미지·재현 명령·환경 한계는 TEST_REPORT.md에 기록했다.

## 2026-12-09 상체 자세·손 부착·그림자 보완

- 시작 상태: `codex/dedicated-server-phase1`, HEAD `7e9a620`, 앞선 장비 동기화 작업의 미커밋 파일 23개를 보존하고 이어서 수정했다. main/다른 브랜치 및 팀 에셋을 변경하지 않는다.
- 원인 분석: 원격 Grip이 absolute rotation으로 시선만 따르고 원본 locomotion은 비무장 자세였다. 손목 위치는 유지되지만 팔은 올라가지 않는 구조였다. View 소품에는 손/소매가 합쳐져 있으므로 기존 분리 파생 메시를 계속 사용한다.
- 수정 전 실제 GrandMuseum 3인 실행 및 화면을 `equipment-lag0-loss0-20261209-180208`에 저장했다. 이 실행은 렌더링 1개와 NullRHI 2개이며 기존 장비 검사 성공 기준이다.
- 신규 C++ 후처리 AnimInstance와 새 `ABP_PatrolEquipmentPose`를 추가했다. 기존 이동 AnimBP 입력을 받아 팔 Two Bone IK, 제한된 척추/목/머리 회전, 상체 장착 가중치 보간을 계산한다. root/pelvis/하체 로컬 자세와 1인칭 장비 코드는 유지한다.
- Grip의 독립 절대 회전을 제거했다. 손전등·광원은 실제 손을 따르며, 렌즈 앞면보다 1.5 cm 앞에서 광원을 시작한다. 본체·원격 소품 그림자는 유지하고 View 전용 몸/손/소품의 중복 그림자를 막는다.
- 재사용 가능한 CarryPose 정의를 장비별로 추가했다. 새 열쇠 등은 메시·GripOffset·CarryPose를 설정해 기존 한손/양손 자세를 선택할 수 있다. 뼈/추가 조준 Transform은 복제하지 않는다.
- Editor 전용 에셋 생성 commandlet은 새 경로의 후처리 BP만 생성하며 기존 파일을 덮어쓰지 않는다. Runtime/Game 모듈에는 Editor 라이브러리를 추가하지 않았다.
- 첫 3 GPU 실행(`equipment-lag0-loss0-20261209-181336`)에서 원격 상하 손 이동, 걷기/달리기 중 자세, 그림자 설정은 통과했다. 관찰 카메라가 로컬 GetBaseAimRotation에 영향을 주는 문제와 책의 양손 간격 검사 실패를 발견해 성공으로 처리하지 않았다.
- 로컬은 입력 ControlRotation, 원격은 복제 GetBaseAimRotation을 사용하도록 보정했다. 손목 roll 축 부호를 보정하고 왼손 목표를 실제 책 반대쪽 가장자리에서 계산한다. 최종 재검증 결과는 TEST_REPORT에 별도 기록한다.
- 후속 3 GPU 자동 검사 `182340`은 38개 모두 성공했지만 이동/벽 그림자 촬영 카메라가 맵 구조물에 가려져 있었다. 해당 화면을 시각 검증 성공으로 처리하지 않고 박물관 내부의 충돌 검사된 카메라 위치로 수정했다.
- `183321`은 이동·벽 그림자·±80도 조준을 촬영했으나 근접 그립 화면에서 실제 손과 소품의 간격을 발견했다. Blender 손 중심을 그대로 적용한 값이 Unreal 반입 본 좌표의 Y 부호와 달랐다. 자동 소켓 오차 0만으로 실제 파지 성공을 판단하지 않았다.
- Editor commandlet의 `-AuditGrip`로 반입 후 손 정점(오른손 310개/왼손 319개)을 역 바인드 행렬로 변환해 실측했다. `unreal-hand-grip.json`의 본 좌표 중심과 손목 축에 맞게 그립/IK 목표를 최종 보정했다. 원본 Skeletal Mesh/FBX/Blend는 저장하지 않았다.
- 팔/광원은 전체 시선 범위를 따르고 머리/척추만 ±65도로 제한한다. ±80도 시선 검사와 근접 파지, 단일 원격 광원의 그림자 ON/OFF 화면 검사를 추가했다. 뼈 Transform 전송은 추가하지 않았다.
- 실측 그립 적용 후 정상망 `184228`의 3 GPU 검사 44/44와 근접 화면이 성공했다. 지연망 `184629`에서는 걷기 검사 1개가 실패했다. 두 원격 대상의 장착 전환 가중치가 .868인 순간에 >.98을 요구한 검사 순서 문제였으며 실제 속도 300 cm/s, 부착 오차 0은 정상이었다. 장착 복제/자세 전환의 안정화와 걷기 시작을 별도 단계로 나누고 제품 동작은 유지했다.
- 마지막 서버 비용 점검에서 기존 전신/1인칭 Skeletal Mesh의 항상 Tick 설정을 발견했다. Dedicated Server에서만 bPauseAnims 및 컴포넌트 Tick 중지를 적용했다. 기존 클립은 root motion이 없고 이동/상호작용/내려놓기는 캡슐 기준이므로 클라이언트에만 뼈 계산을 남긴다. 해당 서버 플래그와 후처리 미생성을 통합 검사에 추가했다.
- 소유자의 1인칭 소품은 그림자를 끄고, 숨긴 3인칭 몸체와 소품이 한 벌의 월드 그림자를 담당하도록 통일했다. 빈손에서는 메시 자체를 비우는 것을 검사해 숨긴 장비의 잔상 그림자를 방지한다. 이 최종 시각 설정을 포함해 전체 정상망/손실망 검사를 다시 실행한다.
- 최종 손실망 `193456`에서 달리기 시작 0.8초 후 한 원격 대상의 속도가 341 cm/s로 아직 가속 중이었다. 다른 관측자는 같은 대상을 520 cm/s로 관측했고 장착/부착은 정상이었다. 이동 복제 도착과 가속을 고려해 걷기/달리기 검사를 시작 1.4초 후 수행하도록 변경했다. 속도·파지 기준은 유지한다.

### 이번 상체 보완의 파일 범위

- 신규 런타임: `Source/MuseumStage1Demo/PatrolEquipmentAnimInstance.h/.cpp`.
- 신규 에셋: `Content/Server/Equipment/ABP_PatrolEquipmentPose.uasset` 한 파일. 기존 전신/1인칭 메시·Skeleton·이동 AnimBP·맵은 저장하지 않았다.
- 신규 Editor 모듈: `Source/MuseumStage1DemoEditor/MuseumStage1DemoEditor.Build.cs`, `NMEquipmentAssetsCommandlet.h/.cpp`. 새 BP 생성과 반입 손 정점 실측에 한정한다.
- 신규 읽기 전용 진단: `Scripts/Server/audit_equipment_rig.py`.
- 모듈 연결: `.uproject`, `MuseumStage1DemoEditor.Target.cs`, 런타임 `.Build.cs`의 AnimationCore 의존성.
- 기존 미커밋 장비 코드·검사·문서를 확장했다. 시작 시 23개 미커밋 파일을 보존했고 현재 전체 작업 트리는 수정 16개·신규 17개(합계 33개)이다. 이번 작업에서 추가된 파일 경로는 7개, 새로 수정 대상으로 편입한 기존 파일은 3개다.
- 서버 및 클라이언트 일반 실행 스크립트는 기존 것을 유지한다. `Saved/`의 빌드 로그·실행 JSON·화면·자동화 출력은 버전 관리하지 않는다. 커밋·push·병합은 수행하지 않았다.

### 최종 검증 확정

- 박물관 3 GPU 정상망: 44/44 성공, `equipment-lag0-loss0-20261209-224729`.
- 박물관 3 GPU 피어별 120 ms/3% 손실: 45/45 성공, `equipment-lag120-loss3-20261209-225134`.
- 기존 기능 정상망 회귀 + 채팅 UI: 36/36 성공, `network-lag0-loss0-20261209-225520`.
- 기존 기능 120 ms/3% 손실 회귀 + 채팅 UI: 37/37 성공, `network-lag120-loss3-20261209-225713`.
- 네 통합 실행의 최종 DLL 해시 일치. UE Automation 3/3, 에셋 누락 0. 실제 렌더링 원본·실행 로그·제약·재현 방법은 TEST_REPORT에 기록했다.

## 2026-12-10 로컬 커밋 정리

- 앞선 항목의 미커밋·커밋 미수행 표현은 각 개발 시점의 기록이다. 기존 1차 서버 커밋 `7e9a620`을 유지하고 장비 기능과 검증·문서를 두 단위로 기록했다.
- 기능 구현 20개 파일: `54902677a795a949b3918b43b3bc4bb21de983c6` — 손전등 네트워크 동기화 및 캐릭터 장착 애니메이션 개선.
- 검증·문서 13개 파일: 장비 개발 검사 진입점/시나리오, 자동화·진단 도구, 요구사항·구조·진행·테스트 기록을 별도 커밋으로 정리한다. 기본 서버·이동·상호작용·채팅을 새로 구현한 것으로 중복 기록하지 않는다.
- 기존 변경 33개에 포함된 소스·설정·에셋·도구·문서를 모두 검토했다. 빌드/캐시/로그/화면/임시 메시지 파일은 제외하고 FBX 2개와 uasset 3개는 Git LFS 포인터를 확인했다. 주요 토큰·비밀키·인증 URL·비밀번호 할당 패턴 검사에서 포함 대상의 일치 항목은 없었다.
- 2026-12-09의 실제 Editor/Game 빌드 성공 로그와 네 통합 실행의 소스/DLL 해시 일치, Automation 3/3, 참조 누락 0을 재확인했다. 이번 커밋 정리는 소스 변경 없이 수행하며 빌드/게임 실행을 반복하지 않았다.
- 업무지침서 보유 자세와 기존 1인칭 열람 기능 보존까지만 포함한다. 새 업무지침서 열람 자세 개발은 별도 작업이다.
- 로컬 전용 브랜치에 기록하며 Push·원격 URL 변경·main 병합·기존 이력 수정·전역 Git 설정 및 인증 변경은 수행하지 않는다.


## 2026-12-10 업무지침서 열람 연출 추가

- 시작 시 `codex/dedicated-server-phase1`, HEAD `829c9d5e66b5ce735049f47a61bbb8cf679e42ff`, 작업 트리 깨끗함을 확인했다. 기존 2개 커밋이 실제 GitHub 원격 HEAD와 일치하는 이전 확인 이후의 새 기능 작업이다. 이번 열람 구현은 아직 커밋/Push하지 않았다.
- 원인: `bManualReading`은 로컬 1인칭/UI 변수였으며 복제 구조체에 없었다. 원격 후처리는 Notebook carry 하나만 알았고 월드 책은 단일 닫힌 메시였다. `Action` 복제와 서버 허용 행동 검증을 기존 장비 컴포넌트에 추가했다.
- 원본 blend/기존 1인칭 메시·UI 텍스처/팀 AnimBP·Skeleton·박물관 맵을 보존했다. 복사한 책을 종이 중앙에서 두 절반으로 나눠 새 FBX/uasset 2개를 생성하고, 원래 Paper/Cover/Brass/Label 머티리얼을 재사용했다. 책등 피벗을 기준으로 왼쪽 절반을 펼친다.
- 읽는 자세는 기존 클라이언트 native 후처리의 상체 조절과 TwoBoneIK를 재사용했다. 오른손 고정 그립, 펼쳐지는 책을 따라가는 왼손, 책 쪽을 향하는 고개/상체를 블렌딩한다. 하체 애니메이션은 유지하고 읽는 동안 실제 이동·점프만 서버와 소유 클라이언트에서 제한한다. 좌클릭/Esc 닫기·다른 장비 선택 시 해제한다.
- 첫 Editor 링크는 실행 중인 UnrealEditor.exe가 DLL을 잠가 실패했다. UI에서 L_GrandMuseum에 수정 표시/PIE가 없는 것을 확인하고 정상 종료했다. 저장 경고가 없었고 강제 종료/Discard/팀 에셋 저장을 하지 않았다. 재빌드 성공. 실패 로그는 `Saved/EquipmentNetwork/build-reading-editor-locked.log`에 보존했다.
- 첫 3GPU 실행 `manual-lag0-loss0-20261210-004433`: 열람 상태/늦은 접속/이동·점프 차단은 통과했지만 그립 검사 실패. 오른손 24cm 오차를 확인하여 그립 Translation을 회전 기반 식으로 수정했고 왼손 회전 합성 순서도 수정했다. 실패를 통과로 바꾸지 않았다.
- 두 번째 `manual-lag0-loss0-20261210-004805`: 열린 책은 양손 접점 0cm, 열람/이동 차단·복귀·슬롯 전환 통과. 닫힌 책의 왼손 3.8~4.1cm 오차를 실제로 확인해 닫힌 책의 반대쪽 지지점과 열린 책의 자유 가장자리를 구분했다. 새 접속자의 첫 프레임에 애니메이션 생성 전 자세를 검사한 테스트 순서도 초기화 대기 후 판정하도록 수정했다. 그립 오차 허용치를 늘리지 않았다.
- 새 `--manual --render-all` 시나리오는 실제 좌클릭/Esc 키 입력, 현재 열람 상태의 늦은 접속, 양손 접점, 고개 회전 차이, 원격 보간 중간값, UI 캡처, 이동/점프 거절과 닫기 후 이동, 잘못된 행동 거절/정정, 손전등/빈손 전환과 Dedicated 무렌더링을 검사한다. 최신 실제 결과는 TEST_REPORT의 업무지침서 항목에 기록한다.

- 최종 실행: 업무지침서 정상망 26/26·120ms/3% 손실 27/27, 박물관 장비/손전등 손실망 45/45, L_ServerTest 서버 회귀 정상망 36/36·손실망 37/37. 모두 같은 최종 DLL에서 성공했다. UE Automation 3/3, 에셋 레지스트리 392항목/누락 0, Editor/Game 빌드 성공. 실제 캡처를 직접 확인했고 상세 경로·제한·실패 이력은 TEST_REPORT 최신 항목에 기록했다.
- 원본 맵/리그/기존 BP/기존 장비 에셋 변경 없음. 이번 신규 파일은 책 절반 FBX/uasset 2쌍, 재현용 exporter와 보고 JSON이다. 새 코드·문서는 현재 전용 브랜치의 미커밋 작업으로 남겨 두며 기존 커밋/원격/전역 Git 설정은 변경하지 않았다.

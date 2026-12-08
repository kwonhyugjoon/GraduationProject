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

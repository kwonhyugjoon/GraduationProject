# Night at the Museum 1차 서버 요구사항

기준일: 2026-12-09 (한국 시간). 작업 브랜치: `codex/dedicated-server-phase1`.

## 근거와 범위

사용자의 이번 요청을 구현 범위로 삼았다. 외부 `졸업작품 기획서.pdf` 13쪽을 텍스트 추출·렌더링하여 검토했다. 기획서 1~2쪽의 실시간 3인 협동, 10쪽의 유물 운반, 12쪽의 문·셔터·열쇠는 확장 방향의 근거이다. 기획서의 로그인·서버 선택·AI·카오스·승패·재화는 이번 구현 지시가 아니며 제외한다. 2인 공동 운반과 운반 감속도 이번 범위에 포함하지 않는다.

## 수용 기준

| 구분 | 요구사항 | 구현/검증 지점 |
| --- | --- | --- |
| A | 독립 Dedicated Server, 최대 3명, 4번째 거절, 종료와 무관하게 서버 유지 | Server/Client Target, NMGameMode, 독립 프로세스 통합 검사 |
| B | 위치·회전·걷기·달리기·점프, 예측·보정, 애니메이션 | ACharacter/UNMMovementComponent, 기존 Patrol 메시·AnimBP |
| C | 문/셔터 상태, 아이템 획득/내려놓기, 서버 거리·시야·대상 검증 | NMInteractable, 소유한 PlayerController의 RPC |
| C | 동시 획득 방지, 늦은 접속 시 현재 상태 | 서버 단일 트랜잭션, RepNotify 상태/Actor attachment |
| D | 발신자 포함 전체 채팅, 서버 중계, 입력·길이·빈도 제한, 기본 UI | NMPlayerController, NMGameMode.BroadcastChat, Slate |
| 검증 | 정상망과 지연/손실, 3개 클라이언트, 4번째 거절, 강제 종료 | Scripts/Server/run_network_suite.py |
| 문서 | 실제 결과·미검증·실행법·확장법을 한국어로 작성 | 본 문서, SERVER_ARCHITECTURE, DEVELOPMENT_LOG, TEST_REPORT, 루트 AGENTS |

## 정책

- 클라이언트가 속도·위치·발신자·아이템 소유자를 결정하지 않는다.
- 달리기는 300 → 520 cm/s. 기존 점프 420 cm/s, 중력 1.2, 단차 35 cm를 재사용한다.
- 기본 상호작용 거리는 235 cm, 서버 설정 허용 범위는 50~300 cm이다. 벽 너머 요청을 거절한다.
- 한 플레이어가 한 아이템만 들고, 아이템의 Holder와 캐릭터 HeldItem을 서버에서 함께 변경한다.
- 상호작용 요청 간격은 플레이어당 0.15초, 같은 문의 토글 간격은 0.25초이다.
- 채팅은 최대 200 UTF-16 코드 단위이다. 한글은 통상 1단위, 일부 이모지는 2단위 이상이다. 512단위 초과 RPC는 validation 실패로 연결을 종료한다.
- 채팅 버킷 용량 4, 초당 1개 회복. 잘못된 입력도 버킷을 소비한다. 공백만/줄바꿈/제어문자/방향 위장 문자를 거절한다.
- 이름과 PlayerId는 서버 PlayerState에서 가져온다. 정식 인증을 의미하지 않는다.
- 최대 인원은 spectator와 Login 중 컨트롤러까지 포함한다. PreLogin 이후 Login에서 다시 검사한다.
- 접속 종료 시 들고 있던 아이템을 서버에서 내려놓는다. 정식 재접속 복구·영속 저장은 구현하지 않는다.

## 제외 기능

로그인·회원가입, DB, Steam, 서버 목록·매칭, 정식 대기실, 유물 AI, 카오스, 구역·스테이지 관리, 승패, 보상·코스튬, 음성 채팅, 정식 재접속/상태 복구. 기존 단일 플레이어 시연의 AI와 뼈 목표는 네트워크 실행에서만 비활성화한다.

## 환경 제약

설치된 엔진은 Epic Launcher UE 5.7.4이다. Server Target 실제 빌드 시 `Server targets are not currently supported from this engine distribution.`가 발생했다. 소스 엔진에서 Server/Client 타겟 빌드·cook·배포 검증이 별도로 필요하다. 현재 가능한 검증은 Editor 모듈을 사용한 독립 `-server` 프로세스와 `-game` 클라이언트이다. 실제 결과는 TEST_REPORT.md를 기준으로 판단한다.

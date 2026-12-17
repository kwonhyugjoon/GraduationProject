# GraduationProject

**[Windows 64비트 데모 다운로드 · ZIP 약 266 MB](https://github.com/kwonhyugjoon/GraduationProject/raw/refs/heads/main/MuseumStage1Demo/MuseumStage1Demo-Win64.zip)**

발표 PC에서는 위 파일 하나만 받아 **모두 압축 풀기**를 선택하고, 압축을 푼 폴더의 `MuseumStage1Demo.exe`를 실행합니다. `Engine`과 `MuseumStage1Demo` 폴더를 실행 파일과 함께 두세요. Git, Git LFS, 언리얼 엔진은 설치할 필요가 없습니다. [조작키](#조작키) · [시연 순서](MuseumStage1Demo/README.md#시연-순서)

졸업작품 전체를 관리하는 팀 공유 저장소입니다. 현재는 1스테이지 발표용 프로토타입과 순찰자 모델 원본을 포함합니다.

초기 버전: **AI를 사용한 1차 데모 — 1스테이지 맵과 맵 이동만 구현**

```text
GraduationProject/
├─ MuseumStage1Demo/           Unreal Engine 프로젝트
│  ├─ MuseumStage1Demo.uproject
│  ├─ Config/                 공통 프로젝트 설정
│  ├─ Content/                맵·블루프린트·재질·플레이어·애니메이션
│  ├─ Source/                 플레이어·장비·티라노·전시 복구 C++ 코드
│  ├─ Scripts/                맵 생성·모델 반입·검사 도구
│  └─ References/FirstPersonBody/  1인칭용 파생 FBX
├─ Assets/Player/night_patrol_v15/  최신 Blender·FBX 편집 원본
├─ Assets/Player/PatrolEquipment/  손전등·노트 및 손 모델 원본
├─ Docs/TEAM_WORKFLOW.md      Git 및 공동 작업 방법
├─ .gitignore
└─ .gitattributes
```

## 처음 실행

1. **Unreal Engine 5.7.4**, **Git**, **Git LFS**, **Visual Studio 2022**의 **C++를 사용한 게임 개발** 워크로드와 **.NET Framework 4.8 SDK**를 준비합니다.
2. Git LFS를 설치한 상태에서 저장소를 clone합니다. 웹사이트의 Download ZIP 대신 Git clone을 사용합니다.
3. 저장소 최상위에서 `git lfs install --local`을 실행한 뒤 `git lfs pull`로 에셋을 받습니다.
4. 한글이 없는 경로에 저장소를 두고 `MuseumStage1Demo/MuseumStage1Demo.uproject`를 엽니다. 모듈 빌드 안내가 나오면 빌드한 뒤 Play를 누릅니다.

`main`의 기본 맵은 발표용 박물관입니다. Windows의 `Open_Editor.cmd`와 `Run_FirstPerson.cmd`도 같은 기본 맵을 사용합니다.

첫 실행에는 셰이더와 캐시를 다시 만드는 시간이 필요합니다.

## 조작키

**시연 목표**는 2층에서 작은 뼈 한 개를 찾아 1층 중앙의 티라노 전시대에 돌려놓는 것입니다. [시연 순서와 뼈 위치](MuseumStage1Demo/README.md#시연-순서)를 확인하세요.

| 입력 | 동작 |
| --- | --- |
| `W` `A` `S` `D` / 마우스 이동 | 이동 / 시점 조절 |
| 왼쪽 `Shift` 누른 채 이동 / `Space` | 달리기 / 점프 |
| `1` → 좌클릭 | 손전등을 들고 켜기·끄기 |
| `2` → 좌클릭 | 업무지침서를 들고 펼치기·닫기 |
| `3` | 주운 작은 뼈를 손에 들기. 없으면 빈손 |
| `E` | 가까이에서 뼈를 바라보고 줍기 / 전시대 앞쪽 홈을 바라보고 반납 |
| `Q` | 보유한 뼈를 앞쪽 평지에 내려놓기 |
| `C` | 색상 변경 창 열기·닫기. 피부·상의·하의·신발 색을 클릭해 선택 |

손전등은 켜진 상태로 시작하며 장비를 바꿔도 스위치 상태를 기억합니다. 색상은 선택 즉시 로컬에 저장되며, 색상 창의 **Reset**으로 초기화할 수 있습니다.

## 작업 위치

발표용 기본 맵은 `MuseumStage1Demo/Content/Redesign/Maps/L_GrandMuseum.umap`입니다. 공용 캐릭터 원본은 `Assets/Player/night_patrol_v15/`에서 편집합니다.

실행 데모를 만들 때는 언리얼에서 패키징하고 출력 폴더를 `MuseumStage1Demo/Build/PlayableDemo/`로 지정합니다.

## 관련 문서

- [협업 절차와 Git 관리 규칙](Docs/TEAM_WORKFLOW.md)
- [외부 자료 기록](Docs/EXTERNAL_RESOURCES.md)
- [맵 생성·모델 반입·검사 도구](MuseumStage1Demo/Scripts/README.md)

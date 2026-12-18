# Night Museum · 클라이언트 1

`client-1` 브랜치에서 1인칭 조작과 장비의 상호작용을 시험한다. UE 5.7의 기본 테스트 맵을 사용한다. 박물관 전체와 발표용 실행 파일은 [demo 브랜치](https://github.com/kwonhyugjoon/GraduationProject/tree/demo)에 보관한다.

## 실행

1. Git LFS를 설치하고 `client-1`에서 `git lfs pull`을 실행한다.
2. Windows에서 Visual Studio 2022 C++ 게임 개발 도구와 Unreal Engine 5.7을 준비한다.
3. [MuseumStage1Demo.uproject](MuseumStage1Demo/MuseumStage1Demo.uproject)를 열어 에디터 모듈을 빌드하고 Play를 누른다. 기존 블루프린트 참조를 유지하기 위해 프로젝트와 모듈 이름을 유지했다.

| 조작 | 동작 |
| --- | --- |
| WASD · 마우스 | 이동 · 시점 조절 |
| 왼쪽 Shift · Space | 달리기 · 점프 |
| 1 → 좌클릭 | 손전등 장착 후 켜기·끄기 |
| 2 → 좌클릭 | 업무지침서 장착 후 펼치기·닫기 |
| 3 | 빈손 전환 |
| C | 피부·상의·하의·신발 색상 선택 |

새 브랜치에는 보행·달리기·점프 애니메이션, 장비 교체, 손과 벽 사이의 간격 조절, 장비 HUD와 색상 선택이 포함된다. 뼈를 줍고 반납하는 E 키와 내려놓는 Q 키는 박물관의 전시물에 연결된 기능이라 현재 `demo`에서만 시험할 수 있다.

## 조작과 장비 점검

에디터를 닫고 저장소 최상위에서 다음 PowerShell 명령을 실행한다. 설치 경로가 다르면 첫 줄을 맞춘다.

```powershell
$engine = 'C:\Program Files\Epic Games\UE_5.7\Engine'
$project = (Resolve-Path 'MuseumStage1Demo\MuseumStage1Demo.uproject').Path
$test = (Resolve-Path 'MuseumStage1Demo\Scripts\verify_patrol_equipment.py').Path
& "$engine\Build\BatchFiles\Build.bat" MuseumStage1DemoEditor Win64 Development "-Project=$project" -WaitMutex -NoHotReloadFromIDE
if ($LASTEXITCODE -ne 0) { throw 'Editor build failed' }
& "$engine\Binaries\Win64\UnrealEditor.exe" $project "-ExecutePythonScript=$test" -unattended -NoSourceControl -nosound -d3d11 -RenderOffscreen -NoSplash -Windowed -ResX=1200 -ResY=720 | Out-Null
```

[검사 스크립트](MuseumStage1Demo/Scripts/verify_patrol_equipment.py)는 테스트 맵에 임시 바닥과 벽을 만들고 에디터 플레이에서 입력을 전달한다. 맵은 저장하지 않는다. 실행 후 `MuseumStage1Demo/Saved/Validation/patrol_equipment.json`의 갱신 시각과 `passed`, `error`를 확인한다. 화면 캡처는 `Saved/Review`에 기록한다.

[12월 18일 데모 점검 결과와 재사용 범위](Docs/2026-12-18-client-1.md)

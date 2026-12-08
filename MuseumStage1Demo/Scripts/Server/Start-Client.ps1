[CmdletBinding()]
param(
    [string]$EngineRoot = 'C:\Program Files\Epic Games\UE_5.7',
    [string]$ClientExecutable,
    [ValidatePattern('^[a-zA-Z0-9.:-]+$')][string]$ServerAddress = '127.0.0.1:7777'
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$LogRoot = Join-Path $ProjectRoot 'Saved/Logs'
New-Item -ItemType Directory -Force -Path $LogRoot | Out-Null
$LogPath = Join-Path $LogRoot ('NetworkClient-' + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.log')
Write-Host "서버 $ServerAddress 접속 / 로그 $LogPath"
if ($ClientExecutable) {
    if (-not (Test-Path -LiteralPath $ClientExecutable)) { throw 'Client executable not found' }
    & $ClientExecutable $ServerAddress '-windowed' '-ResX=1280' '-ResY=720' "-abslog=$LogPath"
} else {
    $Editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor.exe'
    $Project = Join-Path $ProjectRoot 'MuseumStage1Demo.uproject'
    if (-not (Test-Path -LiteralPath $Editor)) { throw 'UnrealEditor.exe not found' }
    & $Editor $Project $ServerAddress '-game' '-windowed' '-ResX=1280' '-ResY=720' "-abslog=$LogPath"
}
exit $LASTEXITCODE

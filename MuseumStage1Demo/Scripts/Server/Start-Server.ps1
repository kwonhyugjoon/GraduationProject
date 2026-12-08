[CmdletBinding()]
param(
    [string]$EngineRoot = 'C:\Program Files\Epic Games\UE_5.7',
    [string]$ServerExecutable,
    [string]$Map = '/Game/Server/Maps/L_ServerTest',
    [ValidateRange(1024,65535)][int]$Port = 7777
)
$ErrorActionPreference = 'Stop'
$ProjectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$LogRoot = Join-Path $ProjectRoot 'Saved/Logs'
New-Item -ItemType Directory -Force -Path $LogRoot | Out-Null
$LogPath = Join-Path $LogRoot ('DedicatedServer-' + (Get-Date -Format 'yyyyMMdd-HHmmss') + '.log')
$Url = $Map + '?game=/Script/MuseumStage1Demo.NMGameMode'
Write-Host "Dedicated Server UDP $Port / 맵 $Map / 로그 $LogPath"
if ($ServerExecutable) {
    if (-not (Test-Path -LiteralPath $ServerExecutable)) { throw 'Server executable not found' }
    & $ServerExecutable $Url "-port=$Port" '-unattended' '-nosound' "-abslog=$LogPath" '-FORCELOGFLUSH'
} else {
    $Editor = Join-Path $EngineRoot 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
    $Project = Join-Path $ProjectRoot 'MuseumStage1Demo.uproject'
    if (-not (Test-Path -LiteralPath $Editor)) { throw 'UnrealEditor-Cmd.exe not found' }
    & $Editor $Project $Url '-server' '-NullRHI' '-unattended' '-nosound' "-port=$Port" "-abslog=$LogPath" '-FORCELOGFLUSH'
}
exit $LASTEXITCODE

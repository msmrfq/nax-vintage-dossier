#Requires -Version 5.1
<#
  start-git-monitor.ps1
  Starts OpenCode (optional) and git-monitor.js as a detached process.

  Settings are read from git-monitor.env next to this script. If that file is
  absent, the git-monitor keys are read from .env.local instead.
#>
[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$scriptDir = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($scriptDir)) {
    $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
}
$repoRoot = Split-Path -Parent $scriptDir
if ([string]::IsNullOrWhiteSpace($repoRoot)) {
    Write-Host "[git-monitor] Cannot resolve the repository root from $scriptDir" -ForegroundColor Red
    exit 1
}
Set-Location -LiteralPath $repoRoot

$monitorKeys = @('GIT_MONITOR_TOKEN', 'OPENCODE_URL', 'PORT', 'HOST', 'OPENCODE_EXE')

function Import-EnvFile {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [string[]]$OnlyKeys = @()
    )
    if (-not (Test-Path -LiteralPath $Path)) { return }
    foreach ($rawLine in Get-Content -LiteralPath $Path) {
        $line = $rawLine.Trim()
        if ($line.Length -eq 0) { continue }
        if ($line.StartsWith('#')) { continue }
        $eq = $line.IndexOf('=')
        if ($eq -lt 1) { continue }
        $key = $line.Substring(0, $eq).Trim()
        if ($OnlyKeys.Count -gt 0 -and ($OnlyKeys -notcontains $key)) { continue }
        $value = $line.Substring($eq + 1).Trim()
        if ($value.Length -ge 2) {
            $isDouble = $value.StartsWith('"') -and $value.EndsWith('"')
            $isSingle = $value.StartsWith("'") -and $value.EndsWith("'")
            if ($isDouble -or $isSingle) { $value = $value.Substring(1, $value.Length - 2) }
        }
        Set-Item -Path ('Env:' + $key) -Value $value
    }
}

$envFile = Join-Path $scriptDir 'git-monitor.env'
$legacyMode = $false
if (-not (Test-Path -LiteralPath $envFile)) {
    $legacy = Join-Path $repoRoot '.env.local'
    if (Test-Path -LiteralPath $legacy) {
        Write-Host '[git-monitor] git-monitor.env not found; reading monitor keys from .env.local'
        $envFile = $legacy
        $legacyMode = $true
    }
}
if (-not (Test-Path -LiteralPath $envFile)) {
    Write-Host "[git-monitor] Missing git-monitor.env in $scriptDir" -ForegroundColor Red
    Write-Host '             Expected keys: GIT_MONITOR_TOKEN, OPENCODE_URL, PORT, HOST, OPENCODE_EXE.'
    exit 1
}
if ($legacyMode) {
    Import-EnvFile -Path $envFile -OnlyKeys $monitorKeys
} else {
    Import-EnvFile -Path $envFile
}

$token = $env:GIT_MONITOR_TOKEN
if ([string]::IsNullOrWhiteSpace($token)) { $token = '' }
$token = $token.Trim()
if ($token.Length -lt 32) {
    Write-Host "[git-monitor] GIT_MONITOR_TOKEN is missing or shorter than 32 characters in $envFile" -ForegroundColor Red
    Write-Host '             Generate one with:'
    Write-Host "             powershell -NoProfile -Command `"-join (1..64 | ForEach-Object { '{0:x}' -f (Get-Random -Maximum 16) })`""
    exit 1
}

$nodeCmd = Get-Command node -ErrorAction SilentlyContinue
if (-not $nodeCmd) {
    Write-Host "[git-monitor] 'node' was not found on PATH." -ForegroundColor Red
    Write-Host '             Install Node.js 18+ from https://nodejs.org and reopen this window.'
    exit 1
}

$port = 4097
if ($env:PORT -and $env:PORT.Trim().Length -gt 0) {
    $parsedPort = 0
    if ([int]::TryParse($env:PORT.Trim(), [ref]$parsedPort) -and $parsedPort -gt 0 -and $parsedPort -le 65535) {
        $port = $parsedPort
    } else {
        Write-Host "[git-monitor] Invalid PORT '$($env:PORT)' in $envFile - using 4097." -ForegroundColor Yellow
    }
}

function Get-AccessUrls {
    param([int]$Port, [string]$Token)
    $urls = New-Object 'System.Collections.Generic.List[string]'
    $urls.Add("http://127.0.0.1:$Port/?token=$Token")
    try {
        $addresses = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction Stop |
            Where-Object {
                $_.IPAddress -ne '127.0.0.1' -and
                $_.IPAddress -notlike '169.254.*' -and
                $_.AddressState -eq 'Preferred'
            } |
            Select-Object -ExpandProperty IPAddress -Unique
        foreach ($ip in $addresses) { $urls.Add("http://$($ip):$Port/?token=$Token") }
    } catch {
        # LAN discovery is best effort; the loopback URL is always printed.
    }
    return $urls
}

function Write-AccessUrls {
    param([int]$Port, [string]$Token)
    foreach ($url in (Get-AccessUrls -Port $Port -Token $Token)) {
        Write-Host "  -> $url"
    }
}

function Get-Listener {
    param([int]$Port)
    try {
        return @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction Stop)
    } catch {
        return @()
    }
}

# --- Optional OpenCode launch ---------------------------------------------
$openCodeExe = $env:OPENCODE_EXE
if ($openCodeExe -and $openCodeExe.Trim().Length -gt 0) {
    $openCodeExe = $openCodeExe.Trim().Trim('"')
    if (-not (Test-Path -LiteralPath $openCodeExe)) {
        Write-Host "[git-monitor] OPENCODE_EXE does not exist: $openCodeExe (skipping auto-launch)" -ForegroundColor Yellow
    } else {
        $openCodeName = [IO.Path]::GetFileNameWithoutExtension($openCodeExe)
        $alreadyRunning = Get-Process -Name $openCodeName -ErrorAction SilentlyContinue
        if ($alreadyRunning) {
            Write-Host "[git-monitor] OpenCode already running ($openCodeName)"
        } else {
            Write-Host "[git-monitor] launching OpenCode: $openCodeExe"
            try {
                Start-Process -FilePath $openCodeExe | Out-Null
            } catch {
                Write-Host "[git-monitor] Could not launch OpenCode: $($_.Exception.Message)" -ForegroundColor Yellow
            }
            $openCodePort = 4096
            if ($env:OPENCODE_URL -match '^https?://[^/:]+:(\d+)') { $openCodePort = [int]$Matches[1] }
            $deadline = (Get-Date).AddSeconds(15)
            while ((Get-Date) -lt $deadline) {
                if (Test-NetConnection -ComputerName '127.0.0.1' -Port $openCodePort -InformationLevel Quiet -WarningAction SilentlyContinue) {
                    Write-Host "[git-monitor] OpenCode is answering on 127.0.0.1:$openCodePort"
                    break
                }
                Start-Sleep -Milliseconds 500
            }
        }
    }
}

# --- Already running? ------------------------------------------------------
$existing = @(Get-Listener -Port $port)
if ($existing.Count -gt 0) {
    $ownerPid = $existing[0].OwningProcess
    Write-Host "[git-monitor] Already running on port $port (pid $ownerPid) - not starting a second instance."
    Write-AccessUrls -Port $port -Token $token
    exit 0
}

# --- Start the daemon detached --------------------------------------------
$logPath = Join-Path $scriptDir 'git-monitor.log'
try { Set-Content -LiteralPath $logPath -Value '' -ErrorAction Stop } catch { }

$daemonPath = Join-Path $scriptDir 'git-monitor.js'
if (-not (Test-Path -LiteralPath $daemonPath)) {
    Write-Host "[git-monitor] git-monitor.js not found in $scriptDir" -ForegroundColor Red
    exit 1
}
$folderLeaf = Split-Path -Leaf $scriptDir
$daemonRel = Join-Path $folderLeaf 'git-monitor.js'
$logRel = Join-Path $folderLeaf 'git-monitor.log'

$comspec = $env:ComSpec
if ([string]::IsNullOrWhiteSpace($comspec)) { $comspec = 'cmd.exe' }
$arguments = '/d /c "node ' + $daemonRel + ' > ' + $logRel + ' 2>&1"'

try {
    Start-Process -FilePath $comspec -ArgumentList $arguments -WorkingDirectory $repoRoot -WindowStyle Hidden -ErrorAction Stop | Out-Null
} catch {
    Start-Process -FilePath $comspec -ArgumentList $arguments -WorkingDirectory $repoRoot -NoNewWindow | Out-Null
}

# --- Wait for the daemon to answer ----------------------------------------
$stateUri = "http://127.0.0.1:$port/api/state"
$ready = $false
$deadline = (Get-Date).AddSeconds(10)
while ((Get-Date) -lt $deadline) {
    try {
        $response = Invoke-WebRequest -Uri $stateUri -UseBasicParsing -Headers @{ 'x-auth-token' = $token } -TimeoutSec 2 -ErrorAction Stop
        if ([int]$response.StatusCode -eq 200) {
            $ready = $true
            break
        }
    } catch {
        Start-Sleep -Milliseconds 400
    }
}

if ($ready) {
    Write-Host "[git-monitor] Running on port $port (log: git-monitor.log)"
    Write-AccessUrls -Port $port -Token $token
    exit 0
}

Write-Host "[git-monitor] Daemon did not answer $stateUri within 10 seconds." -ForegroundColor Red
if (Test-Path -LiteralPath $logPath) {
    Write-Host '----- last 40 log lines -----'
    Get-Content -LiteralPath $logPath -Tail 40 | ForEach-Object { Write-Host $_ }
    Write-Host '-----------------------------'
}
exit 1

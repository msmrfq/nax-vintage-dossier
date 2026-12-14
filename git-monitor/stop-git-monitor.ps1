#Requires -Version 5.1
<#
  stop-git-monitor.ps1
  Stops whatever is listening on the configured git-monitor port.
  Safe to run repeatedly: exits 0 with "not running" when nothing is active.
#>
[CmdletBinding()]
param([switch]$Yes)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$scriptDir = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($scriptDir)) {
    $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
}
$repoRoot = Split-Path -Parent $scriptDir
Set-Location -LiteralPath $scriptDir

$port = 4097
$envFile = Join-Path $scriptDir 'git-monitor.env'
if (-not (Test-Path -LiteralPath $envFile)) {
    $legacy = Join-Path $repoRoot '.env.local'
    if (Test-Path -LiteralPath $legacy) { $envFile = $legacy }
}
if (Test-Path -LiteralPath $envFile) {
    foreach ($rawLine in Get-Content -LiteralPath $envFile) {
        $line = $rawLine.Trim()
        if ($line.Length -eq 0) { continue }
        if ($line.StartsWith('#')) { continue }
        $eq = $line.IndexOf('=')
        if ($eq -lt 1) { continue }
        if ($line.Substring(0, $eq).Trim() -ne 'PORT') { continue }
        $value = $line.Substring($eq + 1).Trim()
        if ($value.Length -ge 2) {
            $isDouble = $value.StartsWith('"') -and $value.EndsWith('"')
            $isSingle = $value.StartsWith("'") -and $value.EndsWith("'")
            if ($isDouble -or $isSingle) { $value = $value.Substring(1, $value.Length - 2) }
        }
        $parsed = 0
        if ([int]::TryParse($value, [ref]$parsed) -and $parsed -gt 0 -and $parsed -le 65535) { $port = $parsed }
    }
}
if ($env:PORT -and $env:PORT.Trim().Length -gt 0) {
    $parsed = 0
    if ([int]::TryParse($env:PORT.Trim(), [ref]$parsed) -and $parsed -gt 0 -and $parsed -le 65535) { $port = $parsed }
}

$listeners = @()
try {
    $listeners = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction Stop)
} catch {
    $listeners = @()
}

if ($listeners.Count -eq 0) {
    Write-Host "git-monitor: not running on port $port"
    exit 0
}

$processIds = @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)
foreach ($procId in $processIds) {
    $info = $null
    try { $info = Get-CimInstance Win32_Process -Filter "ProcessId=$procId" -ErrorAction Stop } catch { }
    Write-Host "git-monitor: pid=$procId"
    if ($info -and $info.CommandLine) { Write-Host "  $($info.CommandLine)" }
}

if (-not $Yes) {
    $answer = Read-Host "Stop git-monitor on port ${port}? [Y/n]"
    if ($answer -and $answer.Trim().ToLowerInvariant() -notin @('y', 'yes')) {
        Write-Host 'git-monitor: aborted - nothing stopped.'
        exit 0
    }
}

foreach ($procId in $processIds) {
    try {
        Stop-Process -Id $procId -Force -ErrorAction Stop
    } catch {
        # Ignore races where the process already exited.
    }
}

$deadline = (Get-Date).AddSeconds(3)
while ((Get-Date) -lt $deadline) {
    $still = @()
    try { $still = @(Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction Stop) } catch { $still = @() }
    if ($still.Count -eq 0) { break }
    Start-Sleep -Milliseconds 200
}

Write-Host "git-monitor: stopped (port $port)"
exit 0

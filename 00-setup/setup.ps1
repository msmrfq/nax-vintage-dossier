<#
.SYNOPSIS
    Vintage Dossier PRO - One-command setup for Windows PowerShell
.DESCRIPTION
    Idempotent setup script. Installs dependencies, generates textures/SFX, 
    fetches map data, runs self-test. Prints "SETUP OK" at the end.
.NOTES
    Run from the pack root:  .\00-setup\setup.ps1
    Requires: Administrator for some package installations
#>

param(
    [switch]$Force,
    [switch]$SkipSelfTest
)

$ErrorActionPreference = "Stop"
$ROOT = Split-Path -Parent $MyInvocation.MyCommand.Definition
$ROOT = Split-Path -Parent $ROOT
$S = "$ROOT\00-setup"
$E = "$S\engine"

function Say($msg) { Write-Host "`n== $msg" -ForegroundColor Cyan }
function Ok($msg) { Write-Host "  ✅ $msg" -ForegroundColor Green }
function Warn($msg) { Write-Host "  ⚠️  $msg" -ForegroundColor Yellow }
function Fail($msg) { Write-Host "  ❌ $msg" -ForegroundColor Red; $global:fail = 1 }

$global:fail = 0

# --- 1/8 System Tools ---
Say "1/8 System tools (ffmpeg, rubberband)"

# Check if running as admin for package installs
$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

# Try winget first (Windows 10/11), then choco, then scoop
$pkgMgr = $null
if (Get-Command winget -ErrorAction SilentlyContinue) { $pkgMgr = "winget" }
elseif (Get-Command choco -ErrorAction SilentlyContinue) { $pkgMgr = "choco" }
elseif (Get-Command scoop -ErrorAction SilentlyContinue) { $pkgMgr = "scoop" }

function Install-Package($name, $wingetId = $null, $chocoId = $null, $scoopId = $null) {
    if (Get-Command $name -ErrorAction SilentlyContinue) { return $true }
    try {
        switch ($pkgMgr) {
            "winget" { if ($wingetId) { winget install --id $wingetId --accept-source-agreements --accept-package-agreements } }
            "choco"  { if ($chocoId)  { choco install $chocoId -y } }
            "scoop"  { if ($scoopId)  { scoop install $scoopId } }
        }
        return (Get-Command $name -ErrorAction SilentlyContinue) -ne $null
    } catch { return $false }
}

# Install ffmpeg
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Say "Installing ffmpeg..."
    if ($pkgMgr -eq "winget") { Install-Package "ffmpeg" -wingetId "Gyan.FFmpeg" }
    elseif ($pkgMgr -eq "choco") { Install-Package "ffmpeg" -chocoId "ffmpeg" }
    elseif ($pkgMgr -eq "scoop") { Install-Package "ffmpeg" -scoopId "ffmpeg" }
    else { Warn "No package manager found. Please install ffmpeg manually." }
}
if (Get-Command ffmpeg -ErrorAction SilentlyContinue) { Ok "ffmpeg" } else { Fail "MISSING ffmpeg" }

# Install rubberband-cli
if (-not (Get-Command rubberband -ErrorAction SilentlyContinue)) {
    Say "Installing rubberband-cli..."
    if ($pkgMgr -eq "winget") { Install-Package "rubberband" -wingetId "breakfastdust.rubberband" }
    elseif ($pkgMgr -eq "choco") { Install-Package "rubberband" -chocoId "rubberband" }
    elseif ($pkgMgr -eq "scoop") { Install-Package "rubberband" -scoopId "rubberband" }
}
if (Get-Command rubberband -ErrorAction SilentlyContinue) { Ok "rubberband" } else { Warn "rubberband missing -> warp_to_timeline.py unavailable" }

# Check required tools
foreach ($c in @("node", "npm", "python", "ffmpeg", "ffprobe")) {
    if (Get-Command $c -ErrorAction SilentlyContinue) { Ok $c } else { Fail "MISSING $c" }
}

# Check Node version
$nodeVer = (node -p "process.versions.node.split('.')[0]" 2>$null) -as [int]
if ($nodeVer -ge 18) { Ok "Node >= 18 (found $nodeVer)" } else { Fail "Node >= 18 required (found $nodeVer)" }

# --- 2/8 Python Libraries ---
Say "2/8 Python libraries"

$pipFlags = ""
if (python -m pip install --help 2>$null | Select-String "break-system-packages") { $pipFlags = "--break-system-packages" }

$pyPkgs = @("numpy", "pillow", "scipy", "soundfile", "pyloudnorm")
foreach ($pkg in $pyPkgs) {
    try {
        python -c "import $pkg" 2>$null | Out-Null
        Ok "python: $pkg"
    } catch {
        Say "Installing $pkg..."
        python -m pip install -q $pipFlags $pkg
        if (python -c "import $pkg" 2>$null) { Ok "python: $pkg installed" } else { Fail "python: $pkg failed" }
    }
}

# Try pocketsphinx (optional)
try {
    python -c "import pocketsphinx" 2>$null | Out-Null
    Ok "python: pocketsphinx"
} catch {
    Say "Installing pocketsphinx..."
    python -m pip install -q $pipFlags pocketsphinx 2>$null
    if (python -c "import pocketsphinx" 2>$null) { Ok "python: pocketsphinx installed" } else { Warn "pocketsphinx failed -> word alignment falls back to silence-map estimate" }
}

# --- 3/8 Engine (Remotion) ---
Say "3/8 Engine (Remotion 4.0.250 + noise + d3-geo, pinned)"
Set-Location $E
try {
    npm install --no-audit --no-fund --loglevel=error
    Ok "npm install"
} catch { Fail "npm install failed" }

# --- 4/8 Textures + STUDIO SFX ---
Say "4/8 Textures (desk, fibre paper, map plate, grain) + STUDIO SFX pack"
Set-Location $S
python "$S\tools\make_textures.py" "$E\public" --seed 7
python "$S\tools\make_textures_pro.py" "$E\public" --seed 7
python "$S\tools\make_sfx_studio.py" "$E\public\sfx" | Select-Object -Last 1 | ForEach-Object { Ok $_ }

# --- 5/8 Map Data ---
Say "5/8 Map data (Natural Earth, public domain) + historical basemap smoke test"
$mapsDir = "$ROOT\01-assets\maps"
New-Item -ItemType Directory -Force -Path $mapsDir | Out-Null

# Natural Earth modern borders
$neFiles = @("ne_50m_land.geojson", "ne_50m_admin_0_countries.geojson", "ne_10m_admin_0_countries.geojson")
$neBase = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson"
$neOk = $true
foreach ($f in $neFiles) {
    $dest = "$mapsDir\$f"
    if (-not (Test-Path $dest) -or (Get-Item $dest).Length -lt 1000) {
        try {
            Invoke-WebRequest -Uri "$neBase/$f" -OutFile $dest -TimeoutSec 180 -ErrorAction Stop
            Ok "Downloaded $f"
        } catch {
            Warn "Natural Earth download failed: $f"
            $neOk = $false
        }
    } else { Ok "Cached $f" }
}
if ($neOk) { Ok "Natural Earth 50m/10m" } else { Warn "Natural Earth download failed -> globe/charts need another source" }

# Historical basemap (1938 default)
$histYear = 1938
$histFile = "$mapsDir\world_$histYear.geojson"
if (-not (Test-Path $histFile) -or (Get-Item $histFile).Length -lt 1000) {
    $histUrl = "https://raw.githubusercontent.com/aourednik/historical-basemaps/master/geojson/world_$histYear.geojson"
    try {
        Invoke-WebRequest -Uri $histUrl -OutFile $histFile -TimeoutSec 60 -ErrorAction Stop
        Ok "Historical basemap $histYear"
    } catch {
        Warn "Historical basemap host unreachable"
    }
} else { Ok "Cached historical basemap $histYear" }

# --- 6/8 Environment Report ---
Say "6/8 Environment report"
python "$S\tools\env_report.py" "$ROOT\ENV-REPORT.md" | Select-Object -First 8 | ForEach-Object { Write-Host "  $_" }

# --- 7/8 TypeCheck + Self-Test Still ---
Say "7/8 TypeCheck + Self-Test Still"
Set-Location $E
try {
    npx tsc -p . -ErrorAction Stop
    Ok "TypeScript check passed"
} catch { Fail "TypeScript check failed" }

New-Item -ItemType Directory -Force -Path "$ROOT\99-exports" | Out-Null
try {
    npx remotion still SelfTest "$ROOT\99-exports\selftest.jpg" --frame=100 --log=error
    Ok "Self-test still -> 99-exports\selftest.jpg"
} catch { Fail "Self-test still failed" }

# --- 8/8 Render Speed ---
if (-not $SkipSelfTest) {
    Say "8/8 Render speed (2s of PRO self-test) - using shared config (local-standard)"
    $t0 = Get-Date
    try {
        # Get default concurrency from shared config
        $renderConfig = python -c "import sys; sys.path.insert(0, '$S\..\system\rendering'); from config_loader import load_render_config; cfg = load_render_config(); print(cfg['concurrency'])"
        $concurrency = $renderConfig.Trim()
        if (-not $concurrency) { $concurrency = 1 }
        
        npx remotion render SelfTest "$ROOT\99-exports\selftest.mp4" --frames=0-59 --concurrency=$concurrency --muted --log=error
        $t1 = Get-Date
        $spf = [math]::Round(($t1 - $t0).TotalSeconds / 60, 3)
        $est10min = [math]::Round($spf * 18000 / 60 * 2.0)
        Write-Host "  Render speed ~${spf}s/frame -> 10-min video ~ ${est10min} min (PRO scenes ~2x self-test)"
        "render_s_per_frame=$spf" | Out-File -FilePath "$ROOT\ENV-REPORT.md" -Encoding utf8 -Append
    } catch { Fail "Self-test render failed" }
}

# --- Final ---
if ($global:fail -eq 0) {
    "SETUP OK" | Out-File -FilePath "$S\SETUP-OK" -Encoding utf8
    Write-Host "`n🎉 SETUP OK" -ForegroundColor Green
} else {
    Write-Host "`n❌ SETUP FINISHED WITH ERRORS (see above)" -ForegroundColor Red
    exit 1
}
# Vintage Dossier PRO - Windows Setup Guide

This guide covers setting up the Vintage Dossier PRO documentary production system on Windows.

## Prerequisites

### Required Software
| Tool | Version | Installation |
|------|---------|--------------|
| **Node.js** | ≥ 18 | [Download](https://nodejs.org/) or `winget install OpenJS.NodeJS` |
| **Python** | ≥ 3.8 | [Download](https://python.org/) or `winget install Python.Python.3.11` |
| **FFmpeg** | ≥ 4.0 | `winget install Gyan.FFmpeg` |
| **Git** | Latest | `winget install Git.Git` |

### Optional but Recommended
| Tool | Purpose | Installation |
|------|---------|--------------|
| **rubberband-cli** | Time-stretching for re-voicing | `winget install breakfastdust.rubberband` |
| **pocketsphinx** | Forced alignment | `pip install pocketsphinx` |

## Quick Setup (PowerShell)

```powershell
# 1. Clone or open the project in OpenCode
# 2. Run the setup script
.\00-setup\setup.ps1

# The script will:
# - Check/install system tools (ffmpeg, rubberband)
# - Install Python packages (numpy, scipy, pillow, soundfile, pyloudnorm, pocketsphinx)
# - Install Node.js dependencies (Remotion 4.0.250)
# - Generate procedural textures (desk, paper, map plate, grain)
# - Generate STUDIO SFX library (33 sounds)
# - Download Natural Earth map data
# - Run TypeScript check
# - Render self-test (still + 2s video)
# - Print render speed benchmark

# 3. When you see "SETUP OK", you're ready!
```

## Manual Setup Steps (If Script Fails)

### 1. Install System Tools
```powershell
# Using winget (Windows 10/11)
winget install Gyan.FFmpeg
winget install breakfastdust.rubberband
winget install OpenJS.NodeJS.LTS
winget install Python.Python.3.11
winget install Git.Git

# Or using Chocolatey
choco install ffmpeg rubberband nodejs python git

# Or using Scoop
scoop install ffmpeg rubberband nodejs python git
```

### 2. Install Python Packages
```powershell
python -m pip install numpy pillow scipy soundfile pyloudnorm
# Optional (for forced alignment)
python -m pip install pocketsphinx
```

### 3. Install Node Dependencies
```powershell
cd 00-setup/engine
npm install --no-audit --no-fund --loglevel=error
```

### 4. Generate Assets
```powershell
cd 00-setup
python tools/make_textures.py engine/public --seed 7
python tools/make_textures_pro.py engine/public --seed 7
python tools/make_sfx_studio.py engine/public/sfx
```

### 5. Download Map Data
```powershell
# Natural Earth (modern borders)
$mapsDir = "01-assets/maps"
New-Item -ItemType Directory -Force -Path $mapsDir
$neFiles = @("ne_50m_land.geojson", "ne_50m_admin_0_countries.geojson", "ne_10m_admin_0_countries.geojson")
foreach ($f in $neFiles) {
    $dest = "$mapsDir\$f"
    if (-not (Test-Path $dest)) {
        Invoke-WebRequest -Uri "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/$f" -OutFile $dest
    }
}

# Historical basemap (1938 default)
$histFile = "$mapsDir\world_1938.geojson"
if (-not (Test-Path $histFile)) {
    Invoke-WebRequest -Uri "https://raw.githubusercontent.com/aourednik/historical-basemaps/master/geojson/world_1938.geojson" -OutFile $histFile
}
```

### 6. Verify Setup
Uses shared rendering configuration from `system/rendering/` (defaults: 720p, concurrency=1).

```powershell
cd 00-setup/engine
npx tsc -p .                    # TypeScript check
npx remotion still SelfTest ../../99-exports/selftest.jpg --frame=100 --log=error  # Still test
# Video test - uses shared config (concurrency=1)
npx remotion render SelfTest ../../99-exports/selftest.mp4 --frames=0-59 --muted --log=error
```

## Running a Documentary

### STEP Mode (Default - Approve Each Stage)
```powershell
# In OpenCode:
"Read AGENTS.md and MASTER-PROMPT.md and start."
```

### AUTO Mode (Agent Does Stages 1-5)
```powershell
# In OpenCode:
"Read AGENTS.md and MASTER-PROMPT.md and start in AUTO mode."
```

## Troubleshooting

### "MISSING ffmpeg" or "MISSING rubberband"
- Ensure they're in PATH: `where ffmpeg` and `where rubberband`
- Restart PowerShell after installing
- Check Windows Defender isn't blocking them

### "Node >= 18 required"
```powershell
node --version
# Should show v18.x.x or higher
# If not, reinstall Node.js LTS
```

### Python packages fail to install
```powershell
# Try with --break-system-packages flag
python -m pip install --break-system-packages numpy pillow scipy soundfile pyloudnorm

# Or use virtual environment
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install numpy pillow scipy soundfile pyloudnorm
```

### pocketsphinx install fails (Windows)
```powershell
# Try pre-built wheels
python -m pip install --only-binary :all: pocketsphinx

# Or install from conda
conda install -c conda-forge pocketsphinx

# Note: If pocketsphinx fails, word alignment falls back to silence-map estimate
```

### TypeScript errors
```powershell
cd 00-setup/engine
npx tsc -p .
# Check for specific errors - usually missing types or version mismatches
```

### Remotion render fails
- Check Chrome/Edge is installed: `where chrome` or `where msedge`
- Remotion will download its own Chromium if needed
- Ensure sufficient disk space (several GB for long videos)

### "ENOENT: no such file or directory" for textures
```powershell
# Regenerate textures
python 00-setup/tools/make_textures.py 00-setup/engine/public --seed 7
python 00-setup/tools/make_textures_pro.py 00-setup/engine/public --seed 7
```

### Map data download fails
- Check internet connectivity
- Manually download from GitHub and place in `01-assets/maps/`
- The system works with cached data if available

## Performance Tips

### Render Speed
- Use `--concurrency` flag matching CPU cores: `npx remotion render ... --concurrency=8`
- For long videos, use chunked rendering: `python 00-setup/windows/render_long.py ...`
- Lower quality for drafts: `--crf=23 --scale=0.5`

### Memory
- Close other applications during render
- Use `--scale=0.5` for QA stills
- Monitor RAM usage with Task Manager

## Environment Verification

Run the environment report:
```powershell
python 00-setup/windows/env_report.py ENV-REPORT.md
```

Check for:
- ✅ Node.js ≥ 18
- ✅ FFmpeg + ffprobe
- ✅ Python ≥ 3.8 + numpy/scipy/pillow/soundfile/pyloudnorm
- ✅ rubberband-cli (optional)
- ✅ Chrome/Edge for Remotion
- ✅ Network access to npm, GitHub, PyPI

## File Structure After Setup

```
VintageDossier-OpenCode/
├── 00-setup/
│   ├── engine/                 # Remotion engine (node_modules, src, public)
│   │   ├── public/             # Generated textures + SFX
│   │   │   ├── desk.jpg
│   │   │   ├── desk_big.jpg
│   │   │   ├── paper.jpg
│   │   │   ├── paper_fiber.jpg
│   │   │   ├── mapplate.jpg
│   │   │   ├── grain0-3.png
│   │   │   └── sfx/            # 33 studio SFX files
│   │   └── src/                # TypeScript source
│   ├── tools/                  # Python utilities
│   └── windows/                # Cross-platform tools
├── 01-assets/maps/             # Geographic data
├── 02-videos/                  # Projects + reference
├── 99-exports/                 # Final outputs
└── docs/                       # Documentation
```

## Next Steps

1. **Read the workflow guide**: `docs/WORKFLOW_GUIDE.md`
2. **Study the reference**: `02-videos/_example-falklands-1982/`
3. **Start your first documentary** in OpenCode!
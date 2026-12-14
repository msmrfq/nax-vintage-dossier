# VintageDossier PRO Pack - Dependency Inventory

**Date:** 2026-12-11  
**Source:** `C:\Users\Masum Rafique\.config\opencode\skills\VintageDossier-PRO-Pack`

---

## Runtime Dependencies

### Node.js / npm (Engine)
| Package | Version | Type | Purpose |
|---------|---------|------|---------|
| `remotion` | 4.0.250 | prod | Core rendering engine |
| `@remotion/cli` | 4.0.250 | prod | CLI for render/still/bundle |
| `@remotion/bundler` | 4.0.250 | prod | Webpack-based bundler |
| `@remotion/renderer` | 4.0.250 | prod | Chromium-based renderer |
| `@remotion/noise` | 4.0.250 | prod | Perlin/simplex noise for animation |
| `react` | 18.3.1 | prod | UI framework |
| `react-dom` | 18.3.1 | prod | React DOM renderer |
| `d3-geo` | 3.1.2 | prod | Geographic projections, paths |
| `@fontsource/courier-prime` | 5.3.0 | prod | Typewriter font |
| `@fontsource/libre-baskerville` | 5.3.0 | prod | Serif font for labels |
| `typescript` | 5.5.4 | dev | Type checking |
| `@types/react` | 18.3.31 | dev | React types |
| `@types/d3-geo` | 3.1.1 | dev | d3-geo types |

**Node Version Requirement:** >= 18 (checked in setup.sh)

### Python 3 (Tools)
| Package | Version | Purpose |
|---------|---------|---------|
| `numpy` | latest | Numerical computation (SFX, textures, geo) |
| `pillow` | latest | Image generation (textures, contact sheets) |
| `scipy` | latest | Signal processing (SFX, audio mixing) |
| `soundfile` | latest | Audio file I/O (mix_studio, alignment) |
| `pyloudnorm` | latest | EBU R128 loudness measurement |
| `pocketsphinx` | latest | Forced alignment (voice/align.py) |

**Python Version:** 3.8+ (assumed, not explicitly pinned)

### System Tools (External)
| Tool | Version | Purpose | Install Method |
|------|---------|---------|----------------|
| `ffmpeg` | 4.0+ | Video/audio encoding, muxing | apt/brew |
| `ffprobe` | 4.0+ | Media inspection | apt/brew (with ffmpeg) |
| `rubberband-cli` | 1.8+ | Time-stretching (warp_to_timeline) | apt/brew |
| `node` | 18+ | Remotion runtime | System |
| `npm` | 9+ | Package manager | System |
| `python3` | 3.8+ | Tool runtime | System |
| `pip3` | latest | Python packages | System |
| `curl` | any | Download geo data | System |
| `git` | any | Version control | System |

### Optional / AI-Enhanced (Platform Dependent)
| Capability | Provider | Used By | Fallback |
|------------|----------|---------|----------|
| Text-to-Speech | Platform voice (Abacus/ElevenLabs) | Stage 6 voiceover | Manual recording |
| Sound Effect Generation | ElevenLabs SFX | Setup SFX upgrade | Studio-synth (make_sfx_studio.py) |
| Image Generation | Not used in engine | N/A | Procedural only |

---

## Build-Time Dependencies

### Remotion Bundler
- Webpack 5 (internal to @remotion/bundler)
- Babel/TypeScript transpilation
- Chromium headless (downloaded by Remotion or system)

### Python Tools (No Build Required)
All Python tools are executable scripts - no compilation needed.

---

## Asset Dependencies

### Generated at Setup (Procedural)
| Asset | Generator | Location |
|-------|-----------|----------|
| `desk.jpg` | make_textures.py | engine/public/ |
| `paper.jpg` | make_textures.py | engine/public/ |
| `mapplate.jpg` | make_textures.py | engine/public/ |
| `grain0-3.png` | make_textures.py | engine/public/ |
| `desk_big.jpg` | make_textures_pro.py | engine/public/ |
| `paper_fiber.jpg` | make_textures_pro.py | engine/public/ |
| SFX library (30 files) | make_sfx_studio.py | engine/public/sfx/ |

### Downloaded at Setup (External)
| Asset | Source | Location | License |
|-------|--------|----------|---------|
| `ne_50m_land.geojson` | Natural Earth | 01-assets/maps/ | Public Domain |
| `ne_50m_admin_0_countries.geojson` | Natural Earth | 01-assets/maps/ | Public Domain |
| `ne_10m_admin_0_countries.geojson` | Natural Earth | 01-assets/maps/ | Public Domain |
| `world_<year>.geojson` | Historical Basemaps | 01-assets/maps/ | CC BY 4.0 (credit required) |

### Per-Video Assets (Generated)
| Asset | Generator | Location |
|-------|-----------|----------|
| `geo.json` | make_geo.py | engine/src/videos/<slug>/ |
| `timeline.json` | Manual/Stage 5 | engine/src/videos/<slug>/ |
| `World.tsx` | Manual/Stage 8 | engine/src/videos/<slug>/ |
| Additional scenes | Manual/Stage 8 | engine/src/videos/<slug>/ |

---

## Version Compatibility Matrix

| Component | Min Version | Tested Version | Notes |
|-----------|-------------|----------------|-------|
| Node.js | 18.0.0 | 20.x | Required by Remotion 4 |
| npm | 9.0.0 | 10.x | |
| Python | 3.8 | 3.10+ | pocketsphinx needs 3.8+ |
| FFmpeg | 4.0 | 6.x | rubberband filter needed |
| rubberband | 1.8 | 2.0 | CLI version for warp_to_timeline |
| Chromium | 100+ | 120+ | Remotion downloads if missing |

---

## Platform-Specific Notes

### Linux (Ubuntu/Debian)
```bash
sudo apt-get update && sudo apt-get install -y ffmpeg rubberband-cli nodejs npm python3 python3-pip
```

### macOS (Homebrew)
```bash
brew install ffmpeg rubberband node python3
```

### Windows (Current Gap - NO SUPPORT)
- No PowerShell setup script
- Bash scripts won't run natively
- Path separators hardcoded in some tools
- `nproc` command not available
- `apt-get`/`brew` not available

---

## Dependency Risk Assessment

| Risk | Level | Mitigation |
|------|-------|------------|
| Remotion 4 breaking changes | Medium | Pin exact version (4.0.250) |
| pocketsphinx install failure | High | Graceful fallback to silence-map estimate |
| Natural Earth download blocked | Medium | Use cached geo.json, simplify borders |
| Historical basemap host down | Medium | Graceful degradation, warn user |
| rubberband missing | Low | Warn only (re-voicing unavailable) |
| Node < 18 | High | Fail fast with clear message |
| FFmpeg missing | High | Fail fast with clear message |

---

## Lockfile Status

### package-lock.json
- **Status:** NOT COMMITTED (should be added)
- **Location:** `00-setup/engine/package-lock.json`
- **Action:** Run `npm install` in engine dir, commit lockfile

### Python Requirements
- **Status:** NO requirements.txt
- **Action:** Create `00-setup/tools/requirements.txt` with pinned versions

---

## Recommended Dependency Pins (for Reproducibility)

### npm (package-lock.json should capture)
```
remotion@4.0.250
@remotion/cli@4.0.250
@remotion/bundler@4.0.250
@remotion/renderer@4.0.250
@remotion/noise@4.0.250
react@18.3.1
react-dom@18.3.1
d3-geo@3.1.2
@fontsource/courier-prime@5.3.0
@fontsource/libre-baskerville@5.3.0
typescript@5.5.4
@types/react@18.3.31
@types/d3-geo@3.1.1
```

### Python (requirements.txt)
```
numpy==1.26.4
pillow==10.2.0
scipy==1.13.0
soundfile==0.12.1
pyloudnorm==0.1.0
pocketsphinx==0.1.15
```

---

## Network Dependencies (at Setup)

| Host | Purpose | Fallback |
|------|---------|----------|
| `registry.npmjs.org` | npm packages | None (required) |
| `raw.githubusercontent.com` (nvkelso/natural-earth-vector) | Modern geo data | Cached geo.json |
| `raw.githubusercontent.com` (aourednik/historical-basemaps) | Historical geo data | Skip, warn |
| `pypi.org` | Python packages | None (required) |

---

## Disk Space Requirements

| Component | Estimated Size |
|-----------|----------------|
| Node modules (engine) | ~150 MB |
| Python packages | ~200 MB |
| FFmpeg + rubberband | ~50 MB |
| Geo data (Natural Earth) | ~50 MB |
| Generated textures | ~10 MB |
| Generated SFX | ~5 MB |
| Per-video geo.json | ~1-5 MB |
| Render output (30s) | ~50 MB |
| Render output (10 min) | ~2 GB |
| **Total (base)** | **~450 MB** |
| **Total (per 10-min video)** | **~2.5 GB** |

---

## Dependency Validation Checklist

- [ ] Node.js >= 18
- [ ] npm available
- [ ] Python 3.8+
- [ ] pip available
- [ ] FFmpeg + ffprobe in PATH
- [ ] rubberband-cli in PATH (optional)
- [ ] Network access to npm registry
- [ ] Network access to GitHub raw (geo data)
- [ ] Write access to project directory
- [ ] Sufficient disk space (> 5 GB for long videos)
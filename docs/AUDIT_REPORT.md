# VintageDossier PRO Pack - Complete Source Audit Report

**Date:** 2026-12-11  
**Source:** `C:\Users\Masum Rafique\.config\opencode\skills\VintageDossier-PRO-Pack`  
**Auditor:** Migration Engineer

---

## A1. Repository Inventory

### Root Level Files
| File | Size | Purpose |
|------|------|---------|
| `CLAUDE.md` | 1,781 bytes | Main instruction file for Claude Code |
| `MASTER-PROMPT.md` | 16,104 bytes | Complete production orchestration document |
| `START-HERE.md` | 5,106 bytes | Quick-start guide for users |

### Directory Structure
```
VintageDossier-PRO-Pack/
├── .claude/
│   └── skills/                    # 7 Claude skills
│       ├── dossier-style/
│       ├── dossier-pipeline/
│       ├── dossier-voice/
│       ├── dossier-script/
│       ├── dossier-sound/
│       ├── dossier-illustration/
│       └── dossier-creative-toolkit/
├── .codegraph/                    # CodeGraph index
├── 00-setup/
│   ├── setup.sh                   # Bash setup script (Linux/macOS)
│   ├── engine/                    # Remotion/React/TypeScript engine
│   │   ├── package.json
│   │   ├── tsconfig.json
│   │   ├── remotion.config.ts
│   │   ├── public/                # Static assets
│   │   │   └── _example-falklands-1982/mix.mp3
│   │   └── src/
│   │       ├── index.ts           # Remotion entry point
│   │       ├── Root.tsx           # Composition registry
│   │       ├── styles/dossier/    # Design system (6 files)
│   │       ├── selftest/          # Self-test compositions
│   │       └── videos/            # Video projects
│   │           └── _example-falklands-1982/
│   │               ├── World.tsx  # Main composition (30s)
│   │               ├── Diorama.tsx # Living illustration
│   │               ├── timeline.json
│   │               └── geo.json
│   └── tools/                     # Python/Shell utilities (20 files)
│       ├── voice/                 # Voice processing (3 files)
│       ├── *.py                   # Texture, SFX, geo, mix, render
│       └── *.sh                   # Shell scripts
├── 01-assets/
│   └── maps/                      # Geographic data (empty, fetched at setup)
├── 02-videos/
│   ├── _ledger.md                 # Anti-template ledger
│   └── _example-falklands-1982/   # Reference documentary
│       ├── reference/             # Quality reference media
│       │   ├── screens/           # 16 HD screenshots
│       │   ├── study/             # Frame-by-frame study sheets
│       │   ├── demo_falklands_720p.mp4
│       │   └── clip_1080p_LIVING-ILLUSTRATION_10.6-13.5s.mp4
│       ├── script.txt
│       ├── script_spoken.txt
│       ├── spoken.json
│       ├── words.json
│       ├── words_demo_voice.json
│       ├── credits.txt
│       ├── contact_sheet.jpg
│       └── README.md
└── 99-exports/                    # Output directory (empty .keep)
```

### Core Engine Files (Remotion/TypeScript)
| File | Lines | Purpose |
|------|-------|---------|
| `src/styles/dossier/tokens.ts` | 29 | Design tokens (colors, fonts, motion) |
| `src/styles/dossier/kit.tsx` | ~300 | Base components (Print, TypeLabel, Roll, PenPath, Camera, World system) |
| `src/styles/dossier/pro.tsx` | ~600+ | PRO layer: Cam3D, Globe, PaperCard, Split-flap, Geometry, InkHighlight, ShipPro, JetPro, etc. |
| `src/styles/dossier/anim.tsx` | ~136 | Animation components: Flag, WakeTrail, Wisps, CloudShadows, SeaShimmer, ForeLayer, Letterbox, DayNight, WaveRow, CloudPuff, Gull, Helo, DeckJet, Smokestack, BowWave |
| `src/styles/dossier/env.tsx` | ~87 | Living illustration environments: SkyEngraved, Moon, Skyline, Rain, Searchlights, StreetLamp, VintageCar, SteamTrain, Hills |
| `src/styles/dossier/variety.tsx` | ~123 | Themes (8) and alternative map styles (SketchChart, ReliefChart, WarTable) |

### Python/Shell Tools (20 files)
| Tool | Purpose |
|------|---------|
| `setup.sh` | One-command setup (idempotent) |
| `make_textures.py` | Procedural textures (desk, paper, grain) |
| `make_textures_pro.py` | Large desk + fibrous paper (themeable) |
| `make_sfx_studio.py` | Procedural SFX library (48 kHz stereo) |
| `sfx_prompts.json` | Prompts for AI SFX generation |
| `import_sfx.py` | Import external SFX into pack format |
| `fetch_geo.sh` | Download Natural Earth modern borders |
| `fetch_basemap.sh` | Download historical basemaps |
| `make_geo.py` | Build compact geo pack for a video |
| `make_map.py` | Legacy flat map plate generator |
| `mix_studio.py` | Studio mix: loudness, ducking, -14 LUFS |
| `mux.sh` | Mux muted video + mix audio |
| `render_long.sh` | Chunked, resumable render for long videos |
| `stills.mjs` | QA stills at given seconds |
| `contact_sheets.py` | Tiled frames for QA |
| `bench_render.sh` | Speed benchmark |
| `env_report.sh` | Environment capability report |
| `voice/trim.py` | Trim pauses, normalize voice |
| `voice/align.py` | Forced alignment (pocketsphinx) |
| `voice/warp_to_timeline.py` | Re-time new voice onto existing timeline |

### Reference Documentary (Falklands 1982 - 30s)
- **World.tsx**: 401 lines - Complete desk world, camera, globe, chart, blueprint, calendar, casualty card, living illustration
- **Diorama.tsx**: 83 lines - Living illustration (HMS Hermes departure)
- **timeline.json**: 675 lines - All events, flips, SFX (30s duration)
- **geo.json**: 1.26 MB - Geographic data (land, countries, detail)
- **Reference media**: 16 screenshots + 3 study sheets + 2 videos

---

## A2. Architecture Audit

### Dependency Graph
```
Root.tsx (Composition Registry)
    ├── SelfTest (4s test composition)
    ├── MapStyles (6s map style showcase)
    └── ExampleFalklands1982 (30s reference)
            └── World.tsx
                ├── tokens.ts (design tokens)
                ├── kit.tsx (base components)
                │   ├── Print, TypeLabel, Roll, PenPath, Arrow, StringLine, Stamp
                │   ├── Cam, WorldCam, WorldDesk, WPrint, printBox, pinAt
                │   ├── NATION, CountryFocus, CartoonUnit, CartoonShip
                │   └── Scene, BurnFlash, Shutter, Gate, FilmLayer, Desk
                ├── pro.tsx (PRO layer)
                │   ├── Cam3D, ProDesk, LampPools, Blinds, DustBeam
                │   ├── DepthOfField, LightGrade, Fade
                │   ├── PaperCard, flipSeq, FlapCell, flipTimes
                │   ├── fixWinding, geoDense, along, subPath, dOf, qPts
                │   ├── Globe, GlobeCtx, InkHighlight, RGB
                │   ├── SvgTape, Leader, Engrave
                │   ├── ShipPro, JetPro, MissilePro, Explosion, FirePro, RoutePro, PulsePro, PenArrow
                │   └── FlagArt (internal)
                ├── anim.tsx (Animation layer)
                │   ├── Flag, WakeTrail, Wisps, CloudShadows, SeaShimmer
                │   ├── ForeLayer, Letterbox, DayNight, SectionGrade, rackFocus
                │   ├── WaveRow, CloudPuff, Gull, Helo, DeckJet, Smokestack, BowWave, MonoText
                ├── env.tsx (Environment layer)
                │   ├── SkyEngraved, Moon, Skyline, Rain, Searchlights
                │   ├── StreetLamp, VintageCar, SteamTrain, Hills
                ├── variety.tsx (Themes + Map Styles)
                │   ├── THEMES (8 presets), ThemeGrade
                │   ├── fitProj, SketchChart, ReliefChart, WarTable, WoodBlock, pick
                └── Diorama.tsx (Living illustration scene)
```

### Data Flow
1. **Script** → `script_spoken.txt` (numbers spelled out)
2. **Voice Recording** → `voice/trim.py` → `voice/align.py` → `words.json` (word timestamps)
3. **Storyboard** → `timeline.json` (events, flips, SFX)
4. **Geographic Data** → `make_geo.py` → `geo.json` (land, countries, detail)
5. **Code** → `World.tsx` + `Diorama.tsx` → Remotion compositions
6. **QA Stills** → `stills.mjs` → visual verification
7. **Render** → `remotion render` (muted) → `mix_studio.py` → `mux.sh` → final MP4

### Rendering Pipeline
```
Timeline (30 fps) → Remotion (React + useCurrentFrame)
    → Chromium (headless) → Frame sequence (JPEG 92%)
    → FFmpeg (H.264 CRF 17/18) → Muted MP4
    → mix_studio.py (voice chain + SFX bus + ducking + glue + loudnorm)
    → mux.sh (copy video + AAC 320k) → Master MP4 + Share MP4
```

---

## A3. Quality Baseline (Falklands Reference)

### Visual Standards (from REFERENCE.md)
- **Resolution**: 1920×1080, 30 fps
- **Section variety**: 11 sections, each with unique environment + editing device
- **Living illustration**: 10.6-13.5s (viewer's favorite), 4+ parallax layers
- **Camera**: Perspective (0-33° tilt), handheld drift, motion blur, crash zooms
- **Materials**: Fibre paper, tape, red ink, brass, engraved globe
- **Lighting**: Lamp pools, venetian blinds, dust beam, tilt-shift DoF

### Audio Standards (from dossier-sound)
- **Voice**: -17 LUFS normalized, HPF 70Hz, de-ess, 2.2:1 comp
- **SFX**: ~12 LU under voice, warm EQ (+2.5dB @110Hz, -4dB @3.2kHz)
- **Ducking**: SFX -7dB, big hits -5dB under speech
- **Master**: -14 LUFS, true peak ≤ -1.5 dBTP
- **Stems**: voice.wav, sfx.wav, beds.wav

### Prohibited Patterns
- Static frames > 1s
- Two identical neighbouring sections
- Background drones/beds/beeps
- Camera whooshes/whip/riser/flash sounds
- Modern UI, neon, glossy gradients
- Cartoon people faces
- Music beds

---

## A4. Existing Test Results (Expected)

### Setup Verification
```bash
# From setup.sh step 7-8:
npx tsc -p .                          # TypeScript check
npx remotion still SelfTest ...       # Self-test still
npx remotion render SelfTest ...      # 60-frame render benchmark
```

### Expected Outputs
- `99-exports/selftest.jpg` - Self-test frame at 100
- `99-exports/selftest.mp4` - 2s render for speed measurement
- `ENV-REPORT.md` - Environment capabilities
- `00-setup/SETUP-OK` - Success marker

---

## A5. Audit Summary

### Strengths
1. **Complete production engine** - Remotion + React + TypeScript + d3-geo
2. **Procedural assets** - No external dependencies for textures, SFX, geo
3. **Studio audio pipeline** - Loudness-based mixing, ducking, stems
4. **Living illustrations** - Signature animated 2D scenes with parallax
5. **Anti-template system** - Ledger tracks themes, map styles, devices
5. **Modular component architecture** - kit/pro/anim/env/variety layers
6. **Quality reference** - Falklands 30s demo with full media

### Migration Challenges
1. **Claude-specific instructions** - CLAUDE.md, MASTER-PROMPT.md reference "Claude" throughout
2. **Bash-only setup** - `setup.sh` assumes Linux/macOS with apt/brew
3. **AI voice generation** - Assumes platform voice feature (Abacus/ElevenLabs)
4. **AI SFX generation** - Assumes ElevenLabs Sound Effects or similar
5. **Path assumptions** - Some hardcoded paths in scripts
6. **No Windows support** - No PowerShell setup, path separators
7. **Conversation-based workflow** - Relies on chat history for state

### Files Requiring Migration
| Category | Files | Action |
|----------|-------|--------|
| Instructions | CLAUDE.md, MASTER-PROMPT.md, START-HERE.md | Rewrite for OpenCode, model-independent |
| Skills | 7 SKILL.md files | Migrate to .opencode/skills/ |
| Setup | setup.sh | Create setup.ps1 for Windows |
| Skills references | Tool paths in skills | Update to OpenCode conventions |
| Workflow | Stage-gated chat workflow | Implement persistent state + approvals |
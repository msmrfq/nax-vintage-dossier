# Vintage Dossier PRO — OpenCode Native Documentary Production System

A complete, model-independent documentary video production studio that runs through OpenCode. Creates "dark archival desk" style documentaries with animated globes, living illustrations, split-flap calendars, and studio sound — all synchronized word-perfect to your voiceover.

## What It Does

- **Generates** 10 documentary topic ideas with visual hooks
- **Researches** topics with sourced facts, timelines, and fact-checking
- **Writes** narration scripts in simple, human English
- **Storyboards** every section (environment, camera, animation, sound)
- **Processes** your voiceover (or generates via TTS) with word-level alignment
- **Builds** every visual: globes, charts, blueprints, living illustrations, documents
- **Renders** via Remotion (React) with frame-driven animation
- **Mixes** studio audio (loudness-based, ducking, -14 LUFS master)
- **Delivers** final MP4 + share copy + stems + credits + contact sheets

## Reference Quality

`02-videos/_example-falklands-1982/` — 30s approved "top class" reference with:
- Full demo video (`demo_falklands_720p.mp4`)
- Living illustration clip (`clip_1080p_LIVING-ILLUSTRATION_10.6-13.5s.mp4`)
- 16 HD section screenshots + 3 frame-by-frame study sheets
- Complete source code (`World.tsx`, `Diorama.tsx`, `timeline.json`, `geo.json`)

## Quick Start

```bash
# 1. Clone/Open in OpenCode
# 2. Run setup (first time)
# Windows:
.\00-setup\setup.ps1
# Linux/macOS/Git Bash:
bash 00-setup/setup.sh

# 3. Start a documentary
# STEP mode (default):
"Read AGENTS.md and MASTER-PROMPT.md and start."

# AUTO mode:
"Read AGENTS.md and MASTER-PROMPT.md and start in AUTO mode."
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    AGENT (OpenCode)                         │
│  • Reads AGENTS.md + 7 skills                               │
│  • Manages 9-stage workflow state (STATUS.md)              │
│  • Generates structured JSON for each stage                │
│  • Writes World.tsx / Diorama.tsx from storyboard          │
└─────────────────────┬───────────────────────────────────────┘
                      │ Structured JSON contracts
                      ▼
┌─────────────────────────────────────────────────────────────┐
│              PRODUCTION ENGINE                              │
│  00-setup/engine/          → Remotion + React + TypeScript  │
│  00-setup/tools/           → Python (textures, SFX, geo,    │
│                              audio mix, render, alignment)  │
│  01-assets/maps/           → Natural Earth + historical      │
└─────────────────────────────────────────────────────────────┘
```

## Key Features

| Feature | Description |
|---------|-------------|
| **Model Independent** | Works with any AI agent (no Claude/GPT hardcoding) |
| **Cross-Platform** | Windows (PowerShell), Linux, macOS |
| **Persistent State** | `STATUS.md` survives session restarts |
| **Approval Gates** | Explicit APPROVE/REJECT/REVISE per stage |
| **Anti-Template** | `_ledger.md` enforces visual variety per video |
| **Living Illustrations** | Mandatory animated 2D scenes with parallax |
| **Studio Audio** | Loudness-based mix, -14 LUFS, stems delivered |
| **Re-Voicing** | `warp_to_timeline.py` re-times new voice to old video |

## Project Structure

```
VintageDossier-OpenCode/
├── AGENTS.md                 # OpenCode instructions
├── MASTER-PROMPT.md          # Production orchestration
├── START-HERE.md             # Quick start guide
├── .opencode/
│   ├── skills/               # 7 production skills
│   ├── commands/             # Custom slash commands
│   └── agents/               # Agent definitions
├── system/
│   ├── contracts/            # JSON schemas
│   ├── workflow/             # State machine
│   ├── state/                # STATUS.md utilities
│   ├── validation/           # QC gates
│   └── adapters/             # TTS/SFX/Research adapters
├── 00-setup/
│   ├── engine/               # Remotion engine
│   ├── tools/                # Python utilities
│   └── windows/              # PowerShell tools
├── 01-assets/maps/           # Geographic data
├── 02-videos/                # Projects + reference
├── 99-exports/               # Final outputs
├── docs/                     # Documentation
└── tests/                    # Test suite
```

## Skills (Auto-Discovered)

| Skill | Stages | Purpose |
|-------|--------|---------|
| `dossier-script` | 1-5 | Topics, research, script, storyboard |
| `dossier-voice` | 6 | Voiceover intake, alignment, re-voicing |
| `dossier-pipeline` | 8-9 | Build, render, mix, QC, revisions |
| `dossier-style` | All | Visual language reference |
| `dossier-illustration` | 5,8 | Living illustration recipes |
| `dossier-sound` | 8 | SFX library, mixing rules |
| `dossier-creative-toolkit` | 5,8 | Component catalogue + recipes |

## Documentation

- `docs/WORKFLOW_GUIDE.md` — Stage-by-stage walkthrough
- `docs/ENGINE_GUIDE.md` — Remotion component architecture
- `docs/SKILL_REFERENCE.md` — Complete skill docs
- `docs/WINDOWS_SETUP.md` — Windows-specific setup
- `docs/TROUBLESHOOTING.md` — Common issues
- `docs/TEST_REPORT.md` — Benchmarks & test results

## Requirements

- **Node.js** ≥ 18
- **Python** ≥ 3.8 (+ numpy, scipy, pillow, soundfile, pyloudnorm)
- **FFmpeg** + **ffprobe**
- **OpenCode** (latest)

Optional (feature degrades gracefully without them):
- **pocketsphinx** — exact word alignment (falls back to approximate silence-map alignment)
- **rubberband-cli** — re-voicing an existing video (`warp_to_timeline.py`)

## License

Proprietary — Vintage Dossier PRO Pack. See original license terms.

---

**Built for OpenCode** • Model-independent • Production-ready
# VintageDossier PRO Pack - Architecture Map

**Date:** 2026-12-11  
**Source:** `C:\Users\Masum Rafique\.config\opencode\skills\VintageDossier-PRO-Pack`

---

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        VINTAGE DOSSIER PRODUCTION SYSTEM                    │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────┐  │
│  │   AGENT      │    │   STATE      │    │   ENGINE     │    │  TOOLS   │  │
│  │  (OpenCode)  │◄───│  MACHINE     │◄───│  (Remotion)  │◄───│ (Python) │  │
│  └──────────────┘    └──────────────┘    └──────────────┘    └──────────┘  │
│        │                    │                    │                │         │
│        ▼                    ▼                    ▼                ▼         │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    ┌──────────┐  │
│  │   SKILLS     │    │  PROJECT     │    │  COMPONENTS  │    │  ASSETS  │  │
│  │  (7 skills)  │    │  (per video) │    │  (kit/pro/   │    │ (textures,│  │
│  └──────────────┘    └──────────────┘    │   anim/env/  │    │  SFX, geo)│  │
│                                           │   variety)   │    └──────────┘  │
│                                           └──────────────┘                  │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Component Architecture (Remotion Engine)

### Layer Structure (Dependency Order)
```
tokens.ts (design tokens - no deps)
    │
    ├── kit.tsx (base components)
    │       │
    │       ├── pro.tsx (PRO layer - depends on kit)
    │       │       │
    │       │       ├── anim.tsx (Animation layer - depends on pro, kit)
    │       │       │
    │       │       ├── env.tsx (Environment layer - depends on pro, anim)
    │       │       │
    │       │       └── variety.tsx (Themes + Map Styles - depends on pro)
    │       │
    │       └── (used by video compositions)
    │
    └── (used by all layers)
```

### Component Registry (Root.tsx)
```typescript
// 00-setup/engine/src/Root.tsx
<Composition id="SelfTest" ... />           // 4s self-test
<Composition id="MapStyles" ... />          // 6s map style showcase  
<Composition id="ExampleFalklands1982" ... /> // 30s reference documentary
// NEW VIDEOS ADDED HERE:
<Composition id="NewVideoSlug" component={NewVideo} width={1920} height={1080} fps={30} durationInFrames={...} />
```

---

## Video Project Structure

### Per-Video Directory Layout
```
00-setup/engine/src/videos/<slug>/
├── World.tsx           # Main composition (REQUIRED)
├── Diorama.tsx         # Living illustration(s) (OPTIONAL)
├── timeline.json       # Events, flips, SFX (REQUIRED)
├── geo.json            # Geographic data (REQUIRED)
└── *.tsx               # Additional scene components

00-setup/engine/public/<slug>/
├── mix.wav             # Studio mix (generated)
└── *.jpg/.png          # Custom assets (if any)

02-videos/<slug>/
├── STATUS.md           # Workflow state (agent-maintained)
├── script.md           # Full narration
├── script_spoken.txt   # Numbers spelled for TTS
├── spoken.json         # Alignment overrides
├── words.json          # Word timestamps (from align.py)
├── voice/
│   ├── vo_full.wav     # Original voiceover
│   ├── voiceover-trimmed.wav
│   ├── voiceover-trimmed.mp3
│   └── cuts.json
├── in/                 # Real-people photos (Stage 7)
├── research/
│   ├── research.md
│   ├── sources.json
│   └── fact_check.md
├── storyboard/
│   └── storyboard.json
├── renders/
├── audio/
├── qc/
├── credits.txt
└── revisions/
```

---

## Data Flow Architecture

### Stage 1-5: Pre-Production (Agent-Driven)
```
User Input
    │
    ▼
┌─────────────────┐
│  Stage 1:       │  →  topics.json (10 ideas)
│  Topics         │
└─────────────────┘
    │
    ▼ (user picks)
┌─────────────────┐
│  Stage 2:       │  →  research.md, sources.json, fact_check.md
│  Research       │
└─────────────────┘
    │
    ▼ (user picks length)
┌─────────────────┐
│  Stage 3:       │  →  length_spec.json
│  Length Spec    │
└─────────────────┘
    │
    ▼
┌─────────────────┐
│  Stage 4:       │  →  script.md, script_spoken.txt
│  Script         │
└─────────────────┘
    │
    ▼
┌─────────────────┐
│  Stage 5:       │  →  storyboard.json, timeline.json (draft)
│  Storyboard     │  →  recording_instructions.txt
└─────────────────┘
```

### Stage 6: Voiceover
```
User provides:  OR  Agent generates via TTS:
  - vo.mp3/wav        - script_spoken.txt + voice selection
       │                    │
       └────────┬───────────┘
                ▼
       ┌─────────────────┐
       │  trim.py        │  → voiceover-trimmed.wav
       │  align.py       │  → words.json (word timestamps)
       └─────────────────┘
                │
                ▼
       ┌─────────────────┐
       │  Stage 7:       │  → material_checklist.json
       │  Material Check │
       └─────────────────┘
```

### Stage 8: Production (Engine-Driven)
```
storyboard.json + words.json + geo.json
         │
         ▼
┌──────────────────────────────────────┐
│  Agent writes: World.tsx, Diorama.tsx │  (code generation)
│  Register in Root.tsx                 │
└──────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────┐
│  QA Stills (stills.mjs)              │  → Visual verification
└──────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────┐
│  Render (remotion render)            │  → muted.mp4
│  - Muted, chunked if long            │
└──────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────┐
│  mix_studio.py                       │  → mix.wav + stems/
│  - Voice chain, SFX placement        │
│  - Ducking, glue, loudnorm           │
└──────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────┐
│  mux.sh                              │  → final.mp4 + _share.mp4
│  - Copy video, AAC audio             │
└──────────────────────────────────────┘
         │
         ▼
┌──────────────────────────────────────┐
│  contact_sheets.py                   │  → QC sheets
└──────────────────────────────────────┘
```

---

## State Machine Architecture

### Workflow States
```
INITIALIZED
    │
    ▼ (agent generates 10 topics)
TOPIC_SELECTION ────[user picks]───► RESEARCH
    │                                    │
    │                                    ▼ (agent researches)
    │                              RESEARCH ────[user approves]──► LENGTH_SPECIFICATION
    │                                    │
    │                                    ▼ (user picks length)
    │                              SCRIPT
    │                                    │
    │                                    ▼ (agent writes script)
    │                              STORYBOARD
    │                                    │
    │                                    ▼ (agent creates storyboard)
    │                              VOICEOVER
    │                                    │
    │              ┌─────────────────────┴─────────────────────┐
    │              ▼                                           ▼
    │       [User provides]                              [Agent generates TTS]
    │       recording                                     (with approval)
    │              │                                           │
    │              └─────────────────────┬─────────────────────┘
    │                                    ▼
    │                              MATERIAL_CHECK
    │                                    │
    │              ┌─────────────────────┴─────────────────────┐
    │              ▼                                           ▼
    │       [User sends]                                   [User skips]
    │       photos zip                                        │
    │              │                                           │
    │              └─────────────────────┬─────────────────────┘
    │                                    ▼
    │                              READY_FOR_PRODUCTION
    │                                    │
    │                                    ▼ [User types "start" or AUTO]
    │                              PRODUCTION
    │                                    │
    │                                    ▼ (full pipeline)
    │                              QUALITY_CONTROL
    │                                    │
    │                                    ▼
    │                              DELIVERED
    │                                    │
    │                                    ▼ [User requests changes]
    │                              REVISION
    │                                    │
    └────────────────────────────────────┘
```

### State Persistence (STATUS.md)
```markdown
# Project Status: <slug>

## Current State: STORYBOARD
## Mode: STEP
## Created: 2026-12-11T10:00:00Z
## Updated: 2026-12-11T10:30:00Z

## Stage History
| Stage | Status | Completed By | Timestamp | Artifacts |
|-------|--------|--------------|-----------|-----------|
| 1. Topics | ✅ Done | Agent | 2026-12-11T10:05:00Z | topics.json |
| 2. Research | ✅ Done | Agent | 2026-12-11T10:15:00Z | research.md, sources.json |
| 3. Length | ✅ Done | User | 2026-12-11T10:20:00Z | length_spec.json |
| 4. Script | ✅ Done | Agent | 2026-12-11T10:25:00Z | script.md, script_spoken.txt |
| 5. Storyboard | 🔄 In Progress | Agent | 2026-12-11T10:30:00Z | storyboard.json (draft) |
| 6. Voiceover | ⏳ Pending | - | - | - |
| 7. Material | ⏳ Pending | - | - | - |
| 8. Production | ⏳ Pending | - | - | - |
| 9. QC | ⏳ Pending | - | - | - |

## Approvals
| Stage | Decision | By | Timestamp | Notes |
|-------|----------|-----|-----------|-------|
| 1. Topics | APPROVE | User | 2026-12-11T10:05:00Z | Picked #3 |
| 2. Research | APPROVE | User | 2026-12-11T10:15:00Z | - |
| 3. Length | APPROVE | User | 2026-12-11T10:20:00Z | 2 min |
| 4. Script | APPROVE | User | 2026-12-11T10:25:00Z | - |

## Configuration
- Target Duration: 120s (2 min)
- Target Words: ~300
- Theme: (pending)
- Map Style: (pending)
- Voiceover: User will provide
```

---

## Tool Integration Architecture

### Python Tools as CLI Commands
```python
# All tools follow this pattern:
# python3 tool.py <args> -> stdout (logs), stderr (errors), exit code
# Output files written to specified paths

# Example: mix_studio.py
# python3 mix_studio.py timeline.json voice.wav sfx_dir out_dir
# Reads: timeline.json, voice.wav, sfx_dir/*.wav
# Writes: out_dir/mix.wav, out_dir/stems/voice.wav, out_dir/stems/sfx.wav, out_dir/stems/beds.wav
# Prints: placed counts, loudness report
```

### Node.js Tools
```javascript
// stills.mjs - Run from 00-setup/engine/
// node ../tools/stills.mjs <CompositionId> <outDir> <sec> [sec...]
// Uses @remotion/bundler + @remotion/renderer
// Outputs: outDir/f_<sec>.jpg (half-res JPEG)
```

### Shell Scripts (Need Cross-Platform Rewrite)
```bash
# mux.sh - Can run in Git Bash on Windows
# bash mux.sh muted.mp4 mix.wav out.mp4 [share_crf]
# Uses ffmpeg only

# render_long.sh - Needs Python rewrite for Windows
# bash render_long.sh CompId out.mp4 mix.wav [chunk_sec] [scale]
```

---

## Capability Abstraction Layer

### External AI Capabilities (Optional)
```typescript
interface AICapabilities {
  // Text-to-Speech
  tts?: {
    generate(text: string, voice: string): Promise<Buffer>;  // Returns audio
    listVoices(): Promise<string[]>;
  };
  
  // Sound Effect Generation
  sfx?: {
    generate(prompt: string, duration: number): Promise<Buffer>;
  };
  
  // Research / Web Search
  research?: {
    search(query: string): Promise<SearchResult[]>;
    fetch(url: string): Promise<string>;
  };
  
  // Image Generation (not currently used)
  image?: {
    generate(prompt: string): Promise<Buffer>;
  };
}

// Engine checks availability at runtime
// Falls back to manual/procedural if unavailable
```

### Capability Detection (Startup)
```python
# env_report.py equivalent
def detect_capabilities() -> Dict[str, bool]:
    return {
        "tts": check_tts_provider(),
        "sfx": check_sfx_provider(),
        "research": check_web_access(),
        "rubberband": check_rubberband(),
        "pocketsphinx": check_pocketsphinx(),
    }
```

---

## Quality Gate Architecture

### Pre-Render Gates
```
┌─────────────────────────────────────────────────────────────┐
│                    PRE-RENDER VALIDATION                      │
├─────────────────────────────────────────────────────────────┤
│  1. TypeScript Compile    │ npx tsc -p .                     │
│  2. Timeline Validation   │ Schema check (JSON)              │
│  3. Geo Data Validation   │ Required countries present       │
│  4. Voice Alignment       │ words.json matches script        │
│  5. Asset Checklist       │ All required photos present      │
│  6. Storyboard Completeness│ All sections have env+device   │
└─────────────────────────────────────────────────────────────┘
```

### Post-Render Gates
```
┌─────────────────────────────────────────────────────────────┐
│                    POST-RENDER QC                             │
├─────────────────────────────────────────────────────────────┤
│  1. Duration Check        │ Video = voice + 1s tail         │
│  2. Frame Check           │ No black frames, no static >1s  │
│  3. Audio Levels          │ Master -14 LUFS, TP ≤ -1.5 dBTP │
│  4. FX Placement          │ FX ~12 LU under voice           │
│  5. Word Sync             │ 10 key words ±2 frames          │
│  6. Contact Sheet Review  │ Visual comparison to reference  │
│  7. Credits Complete      │ All sources attributed           │
└─────────────────────────────────────────────────────────────┘
```

---

## Anti-Template System (Ledger)

### _ledger.md Structure
```markdown
# Anti-template ledger

## Video-level choices
| video | theme | main map style | opener | living illustrations |
|-------|-------|----------------|--------|---------------------|
| falklands-1982 | classicSepia | engraved globe + operational chart | flip calendar | harbour departure |

## Section-level rows
| video | section | environment | device | what moves | camera | sounds |
|-------|---------|-------------|--------|------------|--------|--------|

## Topics already made
- Falklands War 1982 (30s reference)
```

### Variety Enforcement (Agent Responsibility)
- Check `_ledger.md` before every video
- Pick NEW theme (8 options, avoid last 3)
- Pick NEW main map style (avoid last 1, globe max every 3rd)
- Pick NEW opener (never repeat)
- Pick NEW living illustration scenes
- Prefer least-used editing devices

---

## Scalability Considerations

### Long Videos (> 2 min)
- `render_long.sh` chunks rendering (60s default)
- Resumable: completed chunks preserved
- Memory: scale 0.5 for QA stills
- Timeline: single `timeline.json` spans full duration

### Multiple Concurrent Projects
- Each video in own `02-videos/<slug>/`
- Each video in own `00-setup/engine/src/videos/<slug>/`
- Shared engine, textures, SFX
- Independent `STATUS.md` per project

### Asset Reuse
- Textures: regenerated per video with new seed
- SFX: shared studio library (upgraded per session)
- Geo: cached in `01-assets/maps/`
- Components: shared via `src/styles/dossier/`

---

## Security Boundaries

```
┌─────────────────────────────────────────────────────────────┐
│                      TRUST BOUNDARIES                         │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  AGENT (OpenCode)                                          │
│  ├── Reads: Project config, skills, reference docs         │
│  ├── Writes: STATUS.md, script, storyboard, code (World.tsx)│
│  ├── Executes: Python tools, npm scripts, ffmpeg           │
│  └── NO: Direct file system access outside project         │
│                                                             │
│  PYTHON TOOLS                                              │
│  ├── Read: Input files (audio, json, geo)                  │
│  ├── Write: Output files (audio, json, images)             │
│  ├── Execute: ffmpeg, rubberband (subprocess)              │
│  └── NO: Network access (except setup download)            │
│                                                             │
│  REMOTION ENGINE                                           │
│  ├── Read: Source code, static assets                      │
│  ├── Write: Rendered frames (temp), video output           │
│  ├── Execute: Chromium headless (isolated)                 │
│  └── NO: Network access during render                      │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## Migration Architecture (OpenCode Target)

### New Directory Structure
```
VintageDossier-OpenCode/
├── AGENTS.md                 # Project instructions for OpenCode
├── MASTER-PROMPT.md          # Production orchestration (updated)
├── START-HERE.md             # Quick start (updated)
├── README.md                 # Project overview
│
├── .opencode/
│   ├── skills/               # 7 migrated skills
│   │   ├── dossier-style/
│   │   ├── dossier-pipeline/
│   │   ├── dossier-voice/
│   │   ├── dossier-script/
│   │   ├── dossier-sound/
│   │   ├── dossier-illustration/
│   │   └── dossier-creative-toolkit/
│   ├── commands/             # Custom slash commands
│   └── agents/               # Agent definitions
│
├── system/
│   ├── contracts/            # JSON schemas for all stage I/O
│   ├── workflow/             # State machine implementation
│   ├── state/                # STATUS.md read/write utilities
│   ├── validation/           # Pre/post-render gate checks
│   └── adapters/             # Capability adapters (TTS, SFX, etc.)
│
├── 00-setup/
│   ├── engine/               # Remotion engine (UNCHANGED)
│   ├── tools/                # Python tools (UNCHANGED logic)
│   │   ├── voice/
│   │   └── *.py
│   ├── windows/              # Windows-specific
│   │   ├── setup.ps1
│   │   ├── env_report.py
│   │   ├── render_long.py
│   │   ├── mux.py
│   │   └── bench_render.py
│   └── setup.ps1             # PowerShell setup
│
├── 01-assets/                # Shared assets (UNCHANGED)
│
├── 02-videos/                # Video projects (UNCHANGED structure)
│   ├── _ledger.md
│   └── _example-falklands-1982/
│
├── 99-exports/               # Output (UNCHANGED)
│
├── docs/                     # Documentation
│   ├── AUDIT_REPORT.md
│   ├── DEPENDENCY_INVENTORY.md
│   ├── CLAUDE_COMPATIBILITY_AUDIT.md
│   ├── ARCHITECTURE_MAP.md (this file)
│   ├── MIGRATION_REPORT.md
│   ├── OPENCODE_INTEGRATION.md
│   ├── WINDOWS_SETUP.md
│   ├── WORKFLOW_GUIDE.md
│   ├── SKILL_REFERENCE.md
│   ├── ENGINE_GUIDE.md
│   ├── TEST_REPORT.md
│   ├── QC_REPORT.md
│   └── TROUBLESHOOTING.md
│
└── tests/                    # Test suite
    ├── unit/
    ├── integration/
    └── e2e/
```

### Key Architectural Principles for Migration

1. **Engine Preservation** - Zero changes to Remotion components
2. **Tool Preservation** - Zero logic changes to Python tools
3. **Data Format Preservation** - timeline.json, words.json, geo.json unchanged
4. **Workflow Formalization** - Implicit chat workflow → explicit state machine
5. **Capability Abstraction** - AI services behind interfaces
6. **Cross-Platform** - PowerShell + Python for Windows
7. **Model Independence** - No provider-specific code in core
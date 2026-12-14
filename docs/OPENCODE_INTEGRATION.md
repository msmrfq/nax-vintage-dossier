# Vintage Dossier PRO - OpenCode Integration Guide

> **CORRECTION (2026-12-12):** Verified against the published OpenCode V2 docs (opencode.ai/docs/skills).
> Earlier drafts of this document showed an invalid project config (`permissions.tools` object and
> `skills.project` array) and an agent definition with a hardcoded model — both are wrong for V2 and are not
> deployed. What IS deployed: a minimal `opencode.jsonc` (schema + V2 `skill` permission rules only), and
> skills relying on default discovery from `.opencode/skills/`. `metadata.json` is not used by OpenCode.
> Runtime evidence (discovery + loading) is in TEST_REPORT.md §2.

How the system integrates with OpenCode.

---

## Project Structure for OpenCode

```
VintageDossier-OpenCode/
├── AGENTS.md                 # ← OpenCode reads this first
├── MASTER-PROMPT.md          # Production orchestration
├── START-HERE.md             # Quick start
├── .opencode/
│   ├── skills/               # 7 production skills (auto-discovered)
│   │   ├── dossier-style/
│   │   ├── dossier-pipeline/
│   │   ├── dossier-voice/
│   │   ├── dossier-script/
│   │   ├── dossier-sound/
│   │   ├── dossier-illustration/
│   │   └── dossier-creative-toolkit/
│   ├── commands/             # Custom slash commands (planned)
│   └── agents/               # Agent definitions (planned)
├── system/                   # Internal system modules
│   ├── contracts/            # JSON schemas for stage I/O
│   ├── workflow/             # State machine
│   ├── state/                # STATUS.md utilities
│   ├── validation/           # QC gates
│   └── adapters/             # TTS/SFX/Research capability adapters
├── 00-setup/                 # Engine + tools (shared)
├── 01-assets/                # Geographic data
├── 02-videos/                # Projects + reference
├── 99-exports/               # Outputs
└── docs/                     # Documentation
```

---

## How OpenCode Discovers the Project

### 1. AGENTS.md (Entry Point)
When you open the folder in OpenCode, it reads `AGENTS.md` which explains:
- What the system is
- How the 9-stage workflow works
- Which skills are available
- How to start a documentary

### 2. Skill Discovery
OpenCode automatically discovers skills in `.opencode/skills/`:
- Each skill has `SKILL.md` + `metadata.json`
- `user-invocable: true` enables auto-discovery
- Skills appear in `/skill` command and agent context

### 3. Skill Invocation
Agent invokes skills based on workflow stage:
```
Stage 1-5 → dossier-script (auto)
Stage 6   → dossier-voice (auto)
Stage 8   → dossier-pipeline (auto)
Any time  → dossier-style, dossier-illustration, dossier-sound, dossier-creative-toolkit (manual)
```

---

## State Persistence Across Sessions

### STATUS.md (Human-Readable)
```
# Project Status: falklands-1982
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

## Approvals
| Stage | Decision | By | Timestamp | Notes |
|-------|----------|-----|-----------|-------|
| 1. Topics | APPROVE | User | 2026-12-11T10:05:00Z | Picked #3 |
| 2. Research | APPROVE | User | 2026-12-11T10:15:00Z | - |
```

### status.json (Machine-Readable)
```json
{
  "slug": "falklands-1982",
  "current_state": "STORYBOARD",
  "mode": "STEP",
  "created_at": "2026-12-11T10:00:00Z",
  "updated_at": "2026-12-11T10:30:00Z",
  "project_spec": { "duration_seconds": 30, "theme": "classicSepia", ... },
  "stage_history": [...],
  "approvals": [...],
  "render_status": "pending",
  "qc_status": "pending"
}
```

### Survival Across Sessions
- Files persisted to disk in `02-videos/<slug>/`
- Agent reads `STATUS.md` + `status.json` on startup
- Workflow resumes from `current_state`
- No chat history dependency

---

## Workflow State Machine

### States (Enforced Transitions)
```
INITIALIZED → TOPIC_SELECTION → RESEARCH → LENGTH_SPECIFICATION → SCRIPT
    → STORYBOARD → VOICEOVER → MATERIAL_CHECK → READY_FOR_PRODUCTION
    → PRODUCTION → QUALITY_CONTROL → DELIVERED → REVISION
```

### Approval Decisions
| Decision | Meaning | Valid States |
|----------|---------|--------------|
| `APPROVE` | Continue to next stage | All |
| `REJECT` | Re-do current stage | All |
| `REVISE` | Modify specific parts | All |
| `SKIP` | Skip optional material | MATERIAL_CHECK only |
| `AUTO` | Agent runs Stages 1-5 | INITIALIZED only |

### Modes
- **STEP** (default): One stage per interaction, explicit approval
- **AUTO**: Agent runs Stages 1-5 autonomously, then waits for voiceover

---

## Capability Abstraction

### TTS Providers (Optional)
System detects at runtime:
1. ElevenLabs API (if `ELEVENLABS_API_KEY` set)
2. OpenAI TTS (if `OPENAI_API_KEY` set)
3. System TTS (Windows SAPI, macOS `say`, Linux `espeak`)

**Fallback:** User records manually.

### SFX Generation (Optional)
- ElevenLabs Sound Effects (if API key)
- **Fallback:** Procedural `make_sfx_studio.py` (always works)

### Research (Optional)
- Browser MCP (if configured)
- Firecrawl MCP (if configured)
- **Fallback:** User provides research

### Detection
```python
from system.adapters.capabilities import registry
registry.print_status()

# Output:
# TTS:
#   ✅ elevenlabs: 3 voices
#   ✅ system: 3 voices
# SFX:
#   ❌ elevenlabs_sfx
# RESEARCH:
#   ✅ browser
#   ❌ firecrawl
```

---

## Custom Slash Commands (Planned)

```bash
/dossier:new <slug> [mode=STEP|AUTO]    # Initialize new project
/dossier:status <slug>                   # Show current STATUS.md
/dossier:render <slug>                   # Trigger Stage 8 pipeline
/dossier:qa <slug>                       # Generate contact sheets + QC
/dossier:revise <slug> <mm:ss> <change>  # Start revision workflow
```

---

## Agent Configuration (Planned)

```json
{
  "name": "VintageDossierProducer",
  "model": "opencode/deepseek-v4.1-flash-free",
  "skills": [
    "dossier-script",
    "dossier-voice",
    "dossier-pipeline",
    "dossier-style",
    "dossier-illustration",
    "dossier-sound",
    "dossier-creative-toolkit"
  ],
  "instructions": "Read AGENTS.md and MASTER-PROMPT.md. Follow 9-stage workflow with explicit approvals. Persist state in STATUS.md."
}
```

---

## Opening the Project in OpenCode

### Method 1: Open Folder
1. Open OpenCode
2. `File → Open Folder` → Select `VintageDossier-OpenCode`
3. OpenCode reads `AGENTS.md`, discovers skills
4. Type: `"Read AGENTS.md and MASTER-PROMPT.md and start."`

### Method 2: Command Line
```bash
cd VintageDossier-OpenCode
opencode .
# Then in OpenCode chat:
"Read AGENTS.md and MASTER-PROMPT.md and start."
```

### First-Time Setup
```bash
# Run setup (one-time)
.\00-setup\setup.ps1
# Wait for "SETUP OK"
```

---

## Project Initialization Flow

```
User: "Read AGENTS.md and MASTER-PROMPT.md and start."
    │
    ▼
Agent: Reads AGENTS.md + MASTER-PROMPT.md
    │
    ▼
Agent: Runs setup.ps1 (if first time) or checks SETUP-OK
    │
    ▼
Agent: Creates project slug, initializes STATUS.md
    │
    ▼
Agent: "Ready ✅ - 0.7s/frame, 10-min video ~ 419 min"
    │
    ▼
Agent: Stage 1 - Generates 10 topics with visual hooks
    │
    ▼
User: Picks topic (or provides own)
    │
    ▼
Agent: Records approval, transitions to RESEARCH
    │
    ▼
... continues through 9 stages ...
```

---

## File Access Patterns

### Agent Reads
- `AGENTS.md`, `MASTER-PROMPT.md` - Instructions
- `.opencode/skills/*/SKILL.md` - Skill instructions
- `02-videos/<slug>/STATUS.md` - Current state
- `02-videos/_ledger.md` - Anti-template history
- `02-videos/_example-falklands-1982/reference/` - Quality bar
- `system/contracts/*.schema.json` - Validation schemas

### Agent Writes
- `02-videos/<slug>/STATUS.md` - State updates
- `02-videos/<slug>/status.json` - Machine state
- `02-videos/<slug>/research/research.md` - Stage 2 output
- `02-videos/<slug>/script/script.md` - Stage 4 output
- `02-videos/<slug>/script/script_spoken.txt` - Stage 4 output
- `02-videos/<slug>/storyboard/storyboard.json` - Stage 5 output
- `02-videos/<slug>/voice/words.json` - Stage 6 output
- `02-videos/<slug>/material_checklist.json` - Stage 7 output
- `00-setup/engine/src/videos/<slug>/World.tsx` - Stage 8 code
- `00-setup/engine/src/videos/<slug>/timeline.json` - Stage 8 data
- `00-setup/engine/src/videos/<slug>/geo.json` - Stage 8 data
- `02-videos/<slug>/credits.txt` - Final credits
- `02-videos/_ledger.md` - Append after final

### Agent Executes
- `.\00-setup\setup.ps1` - Setup
- `npx tsc -p .` - TypeScript check
- `npx remotion still/render` - Rendering
- `python 00-setup/tools/*.py` - All Python tools
- `python 00-setup/windows/*.py` - Cross-platform tools

---

## Testing OpenCode Integration

### Manual Test Checklist
- [ ] Open project in OpenCode
- [ ] `AGENTS.md` loads automatically
- [ ] All 7 skills discoverable (`/skill` command)
- [ ] Skill descriptions accurate
- [ ] `STATUS.md` read/write works
- [ ] State machine transitions work
- [ ] Setup script runs from agent
- [ ] Render commands execute
- [ ] Python tools execute
- [ ] Output files created in correct locations

### Verification Commands
```bash
# Test skill discovery
opencode skill list

# Test state machine
python -c "
from system.workflow.state_machine import create_project, WorkflowState, WorkflowMode
import tempfile
with tempfile.TemporaryDirectory() as d:
    sm = create_project(d, 'test', WorkflowMode.STEP)
    sm.transition(WorkflowState.TOPIC_SELECTION, 'agent', ['topics.json'])
    print('State:', sm.status.current_state)
    sm.record_approval('TOPIC_SELECTION', 'APPROVE', 'user')
    print('Approved:', sm.is_stage_approved('TOPIC_SELECTION'))
"

# Test capability detection
python -c "from system.adapters.capabilities import registry; registry.print_status()"

# Test validation gates
python -c "from system.validation.gates import run_pre_render_gates; run_pre_render_gates('00-setup/engine', '02-videos/test')"
```

---

## Troubleshooting OpenCode Integration

| Issue | Solution |
|-------|----------|
| Skills not discovered | Check `.opencode/skills/*/metadata.json` exists with `user-invocable: true` |
| `AGENTS.md` not read | Ensure file is in project root, not subdirectory |
| State not persisting | Check `02-videos/<slug>/STATUS.md` write permissions |
| Commands not found | Verify `.opencode/commands/` structure (when implemented) |
| Agent ignores approval | Ensure `STATUS.md` has correct `current_state` and approvals recorded |

---

## Security Boundaries

```
Agent (OpenCode)
├── Reads: Project config, skills, reference docs
├── Writes: STATUS.md, scripts, storyboard, World.tsx
├── Executes: Python tools, npm scripts, ffmpeg
└── NO: Direct file system access outside project

Python Tools
├── Read: Input files (audio, json, geo)
├── Write: Output files (audio, json, images)
├── Execute: ffmpeg, rubberband (subprocess)
└── NO: Network access (except setup download)

Remotion Engine
├── Read: Source code, static assets
├── Write: Rendered frames, video output
├── Execute: Chromium headless (isolated)
└── NO: Network access during render
```
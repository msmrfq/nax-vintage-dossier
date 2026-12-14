# START HERE: Vintage Dossier PRO - OpenCode Edition

Dark archival desk, 3D-feeling camera, animated globes and charts, living 2D illustrations, split-flap dates, blueprints that draw themselves, and studio sound — all synced word-by-word to your voiceover. The agent makes every visual; the only material you ever provide = photos of the real people in the story (the agent tells you exactly which ones).

**True-story niches**: crime, incidents/disasters, British Raj/colonial history, the 70s-90s, how wars started, spies, heists, assassinations, coups, mysteries.

**Reference**: `02-videos/_example-falklands-1982/` (30s, approved quality bar). Its `reference/` folder holds the demo video, a 1080p clip of the living illustration, 16 full-HD section screenshots, and frame-by-frame study sheets.

---

## Quick Start (No Powerful PC Needed)

### 1. Open in OpenCode
Open this folder (`VintageDossier-OpenCode`) in OpenCode.

### 2. Run Setup (First Time Only)
```powershell
# Windows PowerShell
.\00-setup\setup.ps1
```
```bash
# Linux/macOS/Git Bash
bash 00-setup/setup.sh
```
This installs dependencies, generates textures/SFX, fetches map data, and runs a self-test (~1-3 min). You'll see "SETUP OK" when done.

### 3. Start a Documentary
Type in OpenCode:
- **STEP mode** (approve every stage): `"Read AGENTS.md and MASTER-PROMPT.md and start."`
- **AUTO mode** (agent does Stages 1-5): `"Read AGENTS.md and MASTER-PROMPT.md and start in AUTO mode."`

The agent will say "Ready ✅" and begin Stage 1.

---

## The 9-Stage Workflow

| Stage | What Happens | Your Input |
|-------|--------------|------------|
| **1. Topics** | Agent gives 10 ideas with visual hooks | Pick a number or type your own topic |
| **2. Research** | Agent researches (facts, timeline, sources, disputed points) | Approve or request changes |
| **3. Length** | Agent shows menu (30s–20min) + render estimate | Pick duration |
| **4. Script** | Agent writes narration (plain paragraphs, simple English) | Approve |
| **5. Storyboard** | Agent creates section plan + **voiceover recording instructions** | Approve |
| **6. Voiceover** | **You choose**: send your recording, OR say "you make it + voice name" | MP3/WAV file OR voice choice |
| **7. Material Check** | Agent lists real-people photos needed (exact filenames + search queries) | Download, rename, zip, send (or "skip") |
| **8. Build** | Agent builds entire video (visuals, animation, sound, render, mix) | Type **"start"** (AUTO does automatically) |
| **9. Revisions** | Agent makes changes | Give "mm:ss + what to change" |

---

## What You Provide (Only 3 Things)

1. **Topic choice** (Stage 1)
2. **Voiceover** (Stage 6) — your recording OR "you make it" with voice name
3. **Real-people photos** (Stage 7) — only identifiable people; everything else the agent builds

That's it. The agent makes: research, script, storyboard, every visual, every animation, every sound effect, the render, the mix, the final MP4.

---

## Good to Know

- **Script** comes in chat as plain paragraphs (simple English, no timestamps, strong ending)
- **Every video is unique**: new theme, new map style, new opener, new living illustrations (tracked in `_ledger.md`)
- **Sound** = only what moves on screen (typing, flaps, lines drawing, cards, stamps, vehicles, explosions). No background drones/beeps. Camera moves are silent.
- **You provide voiceover**: Agent gives `script_spoken.txt` + instructions; record with any tool, send MP3/WAV. Video syncs to every word.
- **AUTO mode** = agent does Topics → Storyboard in one message, then waits for your voiceover + photos
- **Render time** ≈ 20× video length on CPU (30s ~ 10 min, 10 min ~ 3 hours). Agent gives estimate at Stage 3.
- **Download the MP4 immediately** when delivered (environment is temporary)
- **Agent cannot hear audio**: You judge SFX/voice balance; say "louder/softer" and it adjusts by measured numbers
- **New topic?** Start a new OpenCode session with this project (the ledger remembers past topics)

---

## File Locations

| What | Where |
|------|-------|
| Project instructions | `AGENTS.md` |
| Production orchestration | `MASTER-PROMPT.md` |
| Skills (7) | `.opencode/skills/dossier-*` |
| Engine (Remotion) | `00-setup/engine/` |
| Tools (Python) | `00-setup/tools/` |
| Your projects | `02-videos/<slug>/` |
| Reference video | `02-videos/_example-falklands-1982/` |
| Final outputs | `99-exports/` |

---

## Need Help?

- Check `docs/WORKFLOW_GUIDE.md` for detailed stage walkthrough
- Check `docs/TROUBLESHOOTING.md` for common issues
- Check `docs/ENGINE_GUIDE.md` for Remotion component details
- Run `.\00-setup\tools\env_report.ps1` (Windows) or `bash 00-setup/tools/env_report.sh` to diagnose environment

**Ready? Type your start command in OpenCode.**
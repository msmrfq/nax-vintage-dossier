# Vintage Dossier PRO - Workflow Guide

Complete stage-by-stage walkthrough for producing a documentary.

---

## Overview

The production follows a strict 9-stage workflow with explicit approval gates. Each stage produces structured artifacts saved to disk - **never rely on chat history alone**.

### State Persistence
- Project state: `02-videos/<slug>/STATUS.md` (human) + `status.json` (machine)
- Anti-template ledger: `02-videos/_ledger.md`
- All artifacts versioned per project

### Modes
- **STEP** (default): One stage per interaction, wait for approval
- **AUTO**: Agent runs Stages 1-5 autonomously, then waits for voiceover

---

## Stage 1: Topics

**Agent delivers:** 10 documentary topic ideas with visual hooks  
**You provide:** Pick a number (1-10) or type your own topic

### Topic Format
```
N. Title (hook question) | era | why it hooks | signature visuals | map-friendly?
```

### Requirements
- Mix eras/regions
- ≥2 South Asia, ≥2 crime, ≥2 war-origin
- Favour: geography + vehicles + decisive second + number
- Check `_ledger.md` - never repeat a topic

### Approval
- `APPROVE` - Continue to Stage 2
- `REVISE` - Generate new topics with feedback
- `AUTO` - Agent picks (only if AUTO mode requested)

---

## Stage 2: Research

**Agent delivers:** Fact sheet with sourced timeline, numbers, disputed points  
**You provide:** Approve or request changes

### Research Output (`research.md`)
- 6-12 line summary
- **Timeline**: date | event | place | lon,lat
- Key people: name, role, side
- Places
- **Numbers with source each**
- **Disputed/uncertain points** (both versions)
- Sources (markdown links)

### Rules
- Never invent numbers; flag unconfirmed as "commonly cited"
- 4-8 web searches (encyclopaedias, museums, archives, universities, major newspapers)
- If search fails, mark facts "verify"

### Approval
- `APPROVE` - Continue to Stage 3
- `REVISE` - Re-research with feedback

---

## Stage 3: Length & Format

**Agent delivers:** Menu with render-time estimate  
**You provide:** Pick duration

### Menu Options
```
1) 30s teaser    2) 1min    3) 2min    4) 3min    5) 5min
6) 8min          7) 10min   8) 12min   9) 15min   10) 20min
```
(~150 words/min)

### Render Estimate
Based on `ENV-REPORT.md` `render_s_per_frame` × 2 × 30 × seconds (PRO scenes ~2× self-test)

### Approval
- `APPROVE` - Continue to Stage 4
- `REVISE` - Different length

---

## Stage 4: Script

**Agent delivers:** Narration as plain paragraphs in chat + saves files  
**You provide:** Approve

### Script Rules
- **Plain paragraphs only**: no timestamps, headings, labels, brackets, notes
- **Simple everyday English**: short sentences, human storyteller voice
- **Avoid AI phrasing**: "delve", "tapestry", "testament", "unravel", "shrouded in mystery", "little did they know", "in a world where", em-dash flourishes
- **Strong cold-open hook** in first 10s (date, place, decisive act)
- **Concrete nouns** every sentence: date (flap), place (globe/chart), number (counter/icon), object (blueprint), vehicle (living illustration)
- **Chapters** every 45-120s
- **Proper ending** that closes the story and leaves one thought
- **±5%** of word target (~150 wpm)
- `script_spoken.txt`: numbers spelled as spoken ("1982" → "nineteen eighty-two")

### Files Saved
- `02-videos/<slug>/script/script.md` - Full narration
- `02-videos/<slug>/script/script_spoken.txt` - For TTS/recording

### Approval
- `APPROVE` - Continue to Stage 5
- `REVISE` - Rewrite with feedback

---

## Stage 5: Storyboard + Voiceover Handoff

**Agent delivers:** Section-by-section production plan + recording instructions  
**You provide:** Approve

### Storyboard Structure (`storyboard.json`)
```json
{
  "theme": "navalNavy",
  "main_map_style": "ReliefChart",
  "opener": "typed telegram",
  "living_illustrations": [...],
  "sections": [
    {
      "index": 1,
      "time_start": 0,
      "time_end": 3.5,
      "words": "April the second nineteen eighty-two",
      "environment": "calendar",
      "editing_device": 1,
      "what_moves": "flaps spin, red dot lands",
      "camera_move": "rack focus, low angle tilt 28",
      "sound_cue": "flap, stamp+sub on year",
      "requires_photo": false
    }
  ]
}
```

### Rules (Enforced)
- **Living illustration** in every chapter (~20-25% runtime)
- **Map/globe** at least once per minute when geography matters
- **No two neighbouring sections** share environment + device
- Check `_ledger.md` - pick least-used devices
- **Asset policy**: Agent builds EVERYTHING (globes, charts, vehicles, cities, illustrations)
- Mark real people as `[PHOTO: full name]` → becomes Stage 7 list
- Photos shown as `PaperCard` prints, never flat full-screen

### Voiceover Recording Instructions (Always Provided)
> Read `script_spoken.txt` EXACTLY. Calm serious documentary narrator, steady pace ~150 wpm, short breath between sentences. No music/SFX/reverb. Quiet room. Export MP3/WAV (44.1/48 kHz). One file best; if split: `vo_01.mp3`, `vo_02.mp3`...

### Approval
- `APPROVE` - Continue to Stage 6
- `REVISE` - Modify storyboard with feedback

---

## Stage 6: Voiceover

**You provide:** Your recording OR "you make it + voice name"  
**Agent delivers:** Trimmed WAV + word timestamps (`words.json`)

### Option A: Your Recording
1. Record using `script_spoken.txt` and instructions
2. Send MP3/WAV (single file or `vo_01.mp3`, `vo_02.mp3`...)
3. Agent: trims pauses, aligns words, validates

### Option B: Agent Generates (TTS)
1. Say "you make it" + voice name (or pick from suggestions)
2. Agent generates via available TTS provider
3. You approve or request redo
4. Agent: trims, aligns, validates

### Voice Processing Pipeline
```
Raw recording → trim.py (natural pause shortening) 
  → voiceover-trimmed.wav + voiceover-trimmed.mp3 + cuts.json
  → align.py (pocketsphinx forced alignment)
  → words.json (word timestamps) + spoken.json overrides
```

### Validation
- Word count matches script
- Duration vs script: 120-190 wpm (video follows voice anyway)
- Unknown words → add to `spoken.json` (case-sensitive)
- Mismatches → edit `script_spoken.txt` to match actual speech, re-align

### Output
- `02-videos/<slug>/voice/voiceover-trimmed.wav` (for video)
- `02-videos/<slug>/voice/voiceover-trimmed.mp3` (for your music edit)
- `02-videos/<slug>/voice/words.json` (word timestamps)
- `02-videos/<slug>/voice/cuts.json` (trim log)

### Approval
- `APPROVE` - Continue to Stage 7
- `REVISE` - Re-record or re-generate

---

## Stage 7: Material Check (Real People Only)

**Agent delivers:** List of real-people photos needed  
**You provide:** Photos zip OR "skip" per photo

### Rules
- **Only** photos of real, identifiable people in the story
- Everything else (places, vehicles, maps, documents, crowds) = Agent builds
- Max ~1 photo per minute of video
- Minimum 1000px, no watermark, real photograph

### Checklist Format
```
01_churchill.jpg | Winston Churchill (PM) | Official portrait c.1940, head and shoulders | "Winston Churchill 1940 portrait" | Wikimedia Commons | mandatory
02_roosevelt.jpg | Franklin D. Roosevelt (President) | Seated portrait, 1943 | "FDR 1943 portrait" | Library of Congress | mandatory
```

### Process
1. Agent provides checklist with filenames, search queries, sources
2. You download, rename EXACTLY, zip, send
3. Agent validates: names, sizes (warn <800px)
4. Repeat until all mandatory ✅
5. "All material ready ✅ - type start"

### Special Cases
- **No real people**: Agent says "No material needed - everything ready. Type start when you want me to build."
- **Skip optional**: Type "skip" for any photo → shown as name card/silhouette

### Approval
- `APPROVE` (all mandatory received) → Stage 8
- `SKIP` (optional only) → Stage 8

---

## Stage 8: Build (After "start")

**You provide:** "start" (or automatic in AUTO mode)  
**Agent delivers:** Complete video in one go - no stops

### Pipeline (Automatic)
```
1. Validate project state (READY_FOR_PRODUCTION)
2. Write World.tsx + Diorama.tsx from storyboard
3. Register in Root.tsx
4. QA Stills (stills.mjs) - one per section + transitions
5. Visual verification vs reference screens
6. Render muted (remotion render) - chunked if long
7. Mix audio (mix_studio.py) - voice + SFX + loudnorm -14 LUFS
8. Mux (mux.py) - master MP4 + share MP4
9. Contact sheets (contact_sheets.py) - QC review
10. Deliver: master, share, voice MP3, stems, credits
```

### One-Line Milestones (During Build)
- "Writing World.tsx..."
- "QA stills generated, reviewing..."
- "Rendering (frame 450/900)..."
- "Mixing audio..."
- "Muxing final MP4..."
- "Contact sheets generated..."

### Output Delivered
- `99-exports/<slug>.mp4` - Master (H.264 CRF 17, AAC 320k, -14 LUFS)
- `99-exports/<slug>_share.mp4` - Compressed (CRF 22, grain tune)
- `02-videos/<slug>/voice/voiceover-trimmed.mp3` - For your music edit
- `02-videos/<slug>/mix/stems/` - voice.wav, sfx.wav, beds.wav
- `02-videos/<slug>/credits.txt` - Sources, Natural Earth, voice, research

### Approval
- Video delivered → "Any changes? Tell me mm:ss and what to change."
- `APPROVE` → Stage 9 (Revisions) or DONE
- `REVISE` → Stage 9 with changes

---

## Stage 9: Revisions

**You provide:** "mm:ss + change description"  
**Agent delivers:** Updated MP4

### Revision Types
| Type | Action | Re-render? |
|------|--------|------------|
| Audio level | `mix_studio.py` adjust `FX_UNDER_VOICE` ±2 | No (re-mix + mux) |
| Audio timing | `warp_to_timeline.py` re-voice | No (re-mix + mux) |
| Visual | Edit World.tsx/Diorama.tsx, stills, re-render | Yes (or chunks) |
| Camera | Edit CAM keys, stills, re-render | Yes |
| Text/label | Edit World.tsx, stills, re-render | Yes |

### Revision Tracking
- Saved in `02-videos/<slug>/revisions/`
- Each revision: timestamp, changes, output version
- `_ledger.md` updated when final

### Approval
- `APPROVE` → DONE, ledger updated
- `REVISE` → Another revision cycle

---

## Anti-Template Enforcement (Ledger)

### Before Every Video, Check `_ledger.md`
- **Theme**: Must differ from previous (8 options, avoid last 3)
- **Main Map Style**: Must differ from previous (globe max every 3rd)
- **Opener**: Must differ from previous
- **Living Illustrations**: New scenes, never repeat Falklands harbour
- **Editing Devices**: Prefer least-used in ledger

### Ledger Entry (After Final)
```
video | theme | main map style | opener | living illustrations
my-video | navalNavy | ReliefChart | radio dial | night convoy
```

---

## Quality Gates (Agent Enforces)

### Pre-Render
- [ ] TypeScript compiles
- [ ] Timeline validates
- [ ] Geo data has required countries
- [ ] Voice alignment exists
- [ ] All mandatory assets present
- [ ] Storyboard complete (living illustration quota)

### Post-Render
- [ ] Duration = voice + 1s tail
- [ ] 1920x1080, 30fps
- [ ] Master -14 LUFS, TP ≤ -1.5 dBTP
- [ ] FX ~12 LU under voice
- [ ] No black frames
- [ ] No static >1s
- [ ] Section variety OK
- [ ] Word sync ±2 frames (10 key words)
- [ ] Contact sheets reviewed
- [ ] Credits complete

---

## Common Commands

### Render Commands
Uses shared rendering configuration from `system/rendering/` (defaults: 720p, concurrency=1, CRF 20 master).

```bash
# Short video (muted) - uses shared config
npx remotion render <CompId> ../../99-exports/<slug>_muted.mp4 --muted

# Long video (chunked) - uses shared config automatically
python 00-setup/windows/render_long.py <CompId> ../../99-exports/<slug>_muted.mp4 <mix.wav>

# Override examples:
# python 00-setup/windows/render_long.py <CompId> out.mp4 mix.wav --profile local-1080p
# python 00-setup/windows/render_long.py <CompId> out.mp4 mix.wav --concurrency 2
# python 00-setup/windows/render_long.py <CompId> out.mp4 mix.wav --quality preview

# Mux
python 00-setup/windows/mux.py 99-exports/<slug>_muted.mp4 02-videos/<slug>/mix/mix.wav 99-exports/<slug>.mp4

# QA Stills
node 00-setup/tools/stills.mjs <CompId> /tmp/qa 0.5 2.5 5.0 ...

# Contact Sheets
python 00-setup/tools/contact_sheets.py 99-exports/<slug>.mp4 /tmp/cs --fps 0.5 --cols 5 --rows 3
```

### Voice Commands
```bash
# Trim
python 00-setup/tools/voice/trim.py voice/vo_full.wav voice/

# Align
python 00-setup/tools/voice/align.py voice/voiceover-trimmed.wav script_spoken.txt words.json

# Re-voice
python 00-setup/tools/voice/warp_to_timeline.py new.wav new_words.json old_words.json out.wav --anchors "word1,word2" --breaks "word1"
```

### Audio Commands
```bash
# Mix
python 00-setup/tools/mix_studio.py timeline.json voice.wav 00-setup/engine/public/sfx 02-videos/<slug>/mix

# Loudness check
python -c "
import soundfile as sf, numpy as np, pyloudnorm as pyln
d='02-videos/<slug>/mix/stems/'
v,sr=sf.read(d+'voice.wav')
fx=sf.read(d+'sfx.wav')[0]+sf.read(d+'beds.wav')[0]
m=pyln.Meter(sr,block_size=0.4)
L=lambda x,a: m.integrated_loudness(x[int(a*sr):int((a+1)*sr)])
print(' '.join(f'{t:.0f}s:{L(v,t)-L(fx,t):.0f}' for t in np.arange(0,len(v)/sr-1,1.0)))
"
```

---

## Troubleshooting Quick Reference

| Problem | Solution |
|---------|----------|
| "MISSING ffmpeg" | Install via winget/choco/scoop; restart shell |
| "Node >= 18 required" | Reinstall Node.js LTS |
| TypeScript errors | Run `npx tsc -p .` in engine dir; fix reported errors |
| 404 on textures | Run `make_textures.py` and `make_textures_pro.py` |
| Alignment fails | Add unknown words to `spoken.json` (case-sensitive) |
| Audio too loud/quiet | Adjust `FX_UNDER_VOICE` in `mix_studio.py` (±2), re-mix + mux |
| Render too slow | Use `render_long.py`, reduce concurrency, check `ENV-REPORT.md` |
| Globe fills sphere | Ring winding: always pass shapes through `fixWinding` |
| React error #310 | Hook after early `return null`; move hooks up |
| Container temporary | Download MP4 immediately when delivered |

---

## File Locations Quick Reference

| What | Where |
|------|-------|
| Project status | `02-videos/<slug>/STATUS.md` |
| Anti-template ledger | `02-videos/_ledger.md` |
| Reference quality | `02-videos/_example-falklands-1982/reference/` |
| Engine components | `00-setup/engine/src/styles/dossier/` |
| Python tools | `00-setup/tools/` (+ `windows/` for cross-platform) |
| Voice processing | `00-setup/tools/voice/` |
| Output videos | `99-exports/` |
| Documentation | `docs/` |
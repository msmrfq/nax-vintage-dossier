---
name: dossier-script
description: Stages 1-5 of Vintage Dossier PRO - topic ideas with visual hooks, web research with sourced numbers, length menu, documentary narration script + spoken version, and the section storyboard (environment, editing device, moving objects, sound cue). The agent builds all visuals; real photos only when irreplaceable.
user-invocable: true
---
# Vintage Dossier PRO Script & Storyboard (Stages 1-5)

## Stage 1 - Topics
Generate 10 documentary topic ideas. Format:
```
N. Title (hook question) | era | why it hooks | signature visuals (globe/chart/illustration) | map-friendly?
```

Requirements:
- Mix eras/regions
- ≥2 South Asia, ≥2 crime, ≥2 war-origin
- Favour stories with geography + vehicles + a decisive second + a number (become globe/chart/illustration/data moments)
- Check `_ledger.md` - never repeat a topic

## Stage 2 - Research (`research.md`)
- 4-8 web searches (encyclopaedias, museums, archives, universities, major newspapers)
- Output:
  - 6-12 line summary
  - **Timeline** (date | event | place | lon,lat)
  - Key people (name, role, side)
  - Places
  - **Numbers with a source each**
  - **Disputed/uncertain** points (present both versions)
  - Sources (markdown links)
- Never invent numbers; if unconfirmed, say "commonly cited" and flag it

## Stage 3 - Length
Menu (from MASTER-PROMPT):
```
1) 30s teaser  2) 1min  3) 2min  4) 3min  5) 5min
6) 8min  7) 10min  8) 12min  9) 15min  10) 20min
```
(~150 words/min)
- Give render-time estimate: `ENV-REPORT.md` `render_s_per_frame` × 2 × 30 × seconds (PRO scenes cost ~2× self-test)

## Stage 4 - Script (SHOW IN CHAT as plain paragraphs)
**Save**: `script.md` + `script_spoken.txt` (numbers spelled as spoken)

Rules:
- **Plain paragraphs only**: no timestamps, headings, labels, brackets, notes, or stage directions
- **Simple everyday English**, short sentences, human storyteller voice
- **Avoid AI phrasing**: "delve", "tapestry", "testament", "unravel", "shrouded in mystery", "little did they know", "in a world where", em-dash flourishes, rhetorical-question chains
- **Strong cold-open hook** in first 10s (date, place, decisive act)
- **Concrete nouns** every sentence: date (flap), place (globe/chart), number (counter/icon array), object (blueprint/document), vehicle (living illustration)
- **Chapters** every 45-120s
- **Proper ending** that closes the story and leaves one thought (not cliffhanger, not summary list)
- **±5%** of word target (~150 wpm)
- `script_spoken.txt`: numbers/symbols as spoken ("1982" → "nineteen eighty-two", "HMS" stays "HMS")

## Stage 5 - Storyboard (`storyboard.json`)

### Step 1: Choose Variety (MUST differ from previous video - check `_ledger.md`)
- **THEME** (from `variety.tsx` THEMES): classicSepia, noirSteel, rajTeak, coldWarGrey, navalNavy, desertKhaki, bloodLeather, ashDisaster
- **MAIN MAP STYLE**: engraved globe (max every 3rd), operational chart, SketchChart, ReliefChart, WarTable, pin-board, newspaper clipping, city street plan, railway map, nautical chart
- **OPENER**: flip calendar, typed telegram, newspaper headline, case-file stamp, film-reel countdown, radio dial, bomb clock, photo developing, map drawing itself
- **LIVING ILLUSTRATION SCENES**: new per story (see `dossier-illustration`)

### Step 2: Section Table
For each section, define:
```json
{
  "time": "start-end",
  "words": "word range from script",
  "environment": "desk object / globe / chart / living illustration / document / data card",
  "editing_device": "number from dossier-style bank (1-20)",
  "what_moves": "vehicles, crowds of objects, weather, smoke, flags...",
  "camera_move": "glide / whip / crash / crane / rack focus / follow / pull-back",
  "sound_cue": "animation it belongs to (typing/flap/pen/string/stamp/ink/vehicle/explosion...)"
}
```

### Rules (Enforced)
- **Living illustration** in every chapter (~20-25% runtime, see `dossier-illustration`)
- **Map/globe moment** at least once per minute when geography matters
- **No two neighbouring sections** share environment + device
- Check `_ledger.md` and pick least-used devices
- **Asset policy**: Agent builds EVERYTHING (globes, charts, documents, blueprints, vehicles, cities, data)
- Mark sections showing REAL PERSON as `[PHOTO: full name]` → becomes Stage 7 list
- **Never request other material** (places, vehicles, ships, weapons, buildings, maps, documents, crowds, scenery = agent builds)
- **Photos** (if any) shown as `PaperCard` prints with tapes/red pen, never flat full-screen

### Voiceover Handoff (Always, in User's Language)
End Stage 5 reply with:
> 👉 Next: voiceover - will you send your own recording, or should I make it with the voice feature? (If I make it, tell me the voice you want.)

Also provide:
- `script.md` (full narration)
- `script_spoken.txt` (numbers spelled out)
- Recording instructions (see `dossier-voice` Section 1)

## Output Files (Per Project)
```
02-videos/<slug>/
├── research/
│   ├── research.md
│   ├── sources.json
│   └── fact_check.md
├── script/
│   ├── script.md
│   └── script_spoken.txt
├── storyboard/
│   └── storyboard.json
├── voice/ (Stage 6)
├── STATUS.md
```

## Capability Abstraction
- **Web Research**: Check for available search/browse capabilities at runtime. If unavailable, ask user to provide research or mark facts as "verify".
- **No hardcoded provider assumptions** - research capability is optional.
# Vintage Dossier PRO - Skill Reference

Complete reference for all 7 production skills.

---

## Skill Architecture

All skills are in `.opencode/skills/` with structure:
```
skill-name/
├── SKILL.md          # Main skill instructions
└── metadata.json     # OpenCode metadata (id, name, type, version)
```

All skills have `user-invocable: true` for auto-discovery.

---

## 1. dossier-style

**Purpose:** The locked Vintage Dossier PRO visual language - camera, lighting, materials, motion numbers, editing-device bank, and bans.

**When to use:** Designing, coding, or reviewing ANY frame.

### Key Sections
- **World & Light**: Desk, lamp pools, blinds, props, screen layer order
- **Camera (Cam3D)**: Keys, easings, moves (crane, whip, crash, follow, rack), motion blur, shakes
- **Materials & Objects**: PaperCard, split-flap, Globe, Charts, Documents, Data, Typewriter
- **Editing-Device Bank**: 20 devices (rotate, never repeat neighbouring)
- **Motion Numbers**: Exact spring configs, timing values
- **Map Tints**: Aggressor/Defender/Ally/Neutral RGB
- **Variety**: 8 themes, map styles, openers, living illustrations (MUST differ from ledger)
- **Bans**: 15 prohibited patterns

### Reference Files
- `00-setup/engine/src/styles/dossier/tokens.ts`
- `00-setup/engine/src/styles/dossier/pro.tsx`
- `00-setup/engine/src/styles/dossier/variety.tsx`
- `02-videos/_example-falklands-1982/reference/`
- `02-videos/_ledger.md`

---

## 2. dossier-pipeline

**Purpose:** Stage 8-9 build pipeline - folders, geo, world plan, coding, QA stills, render, mix, mux, QC, delivery, revisions.

**When to use:** After Stage 7 complete + user says "start" (or AUTO mode).

### Pipeline Steps
1. **Folders**: Project structure in `02-videos/<slug>/`, `00-setup/engine/src/videos/<slug>/`, `00-setup/engine/public/<slug>/`
2. **Voiceover Ready**: Trimmed WAV + words.json from dossier-voice
3. **Geo Data**: `make_geo.py` + `fetch_geo.sh`/`fetch_basemap.sh`
4. **World Plan**: Write at top of World.tsx (positions, CAM keys, globe state, timeline.json)
5. **Code**: World.tsx + Diorama.tsx from reference structure (never copy layout)
6. **QA Stills**: `stills.mjs` - one per section + transitions, compare to reference
7. **Sound + Mix**: Add SFX to timeline.json → `mix_studio.py` → verify per-second levels
8. **Render + Mux**: `remotion render` (muted) → `render_long.py` if long → `mux.py`
9. **Final QC**: `contact_sheets.py` → deliver master + share + stems + credits
10. **Revisions**: Audio-only = re-mix + mux; Visual = edit + stills + re-render; Re-voice = dossier-voice §4

### Key Commands
Uses shared rendering configuration from `system/rendering/` (defaults: 720p, concurrency=1, CRF 20 master).

```bash
# Geo
python make_geo.py engine/src/videos/<slug>/geo.json --globe-borders "A,B" --detail "A" --box lon0,lat0,lon1,lat1

# Stills
node ../tools/stills.mjs <CompId> /tmp/qa <sec>...

# Mix
python mix_studio.py timeline.json voice.wav public/sfx 02-videos/<slug>/mix

# Render (short) - uses shared config
npx remotion render <CompId> ../../99-exports/<slug>_muted.mp4 --muted

# Render (long) - uses shared config automatically
python ../tools/render_long.py <CompId> ../../99-exports/<slug>_muted.mp4 <mix.wav>

# Override examples:
# python ../tools/render_long.py <CompId> out.mp4 mix.wav --profile local-1080p
# python ../tools/render_long.py <CompId> out.mp4 mix.wav --concurrency 2
# python ../tools/render_long.py <CompId> out.mp4 mix.wav --quality preview

# Mux
python ../tools/mux.py 99-exports/<slug>_muted.mp4 02-videos/<slug>/mix/mix.wav 99-exports/<slug>.mp4

# Contact sheets
python ../tools/contact_sheets.py 99-exports/<slug>.mp4 /tmp/cs --fps 0.5 --cols 5 --rows 3
```

### Reference
- `00-setup/engine/src/videos/_example-falklands-1982/World.tsx`
- `00-setup/engine/src/videos/_example-falklands-1982/timeline.json`

---

## 3. dossier-voice

**Purpose:** Voiceover pipeline - recording instructions, TTS generation, intake, trim, align, re-voice.

**When to use:** Stage 5 handoff → Stage 6 intake → Stage 8 re-voice.

### Sections
1. **Handoff** (Stage 5 end): Provide `script.md` + `script_spoken.txt` + recording instructions
2. **TTS Generation** (when user says "you make it"): Detect providers → generate → approve → trim + align
3. **Intake** (own recording): Save → convert/join → validate (loudness, clipping, noise) → trim + align
4. **Trim + Align**: `trim.py` (natural pause shortening) → `align.py` (pocketsphinx) → `words.json`
5. **Re-voice**: `warp_to_timeline.py` (anchors + breaks, rubberband) → re-mix + mux (no re-render)

### Key Files
- `script_spoken.txt` - Numbers as spoken ("1982" → "nineteen eighty-two")
- `spoken.json` - Case-sensitive overrides `{"Exocet":"exit set"}`
- `words.json` - Output: `[{word, start, end}]` seconds
- `voiceover-trimmed.wav/.mp3` - For video / your music edit

### Capability Abstraction
- Checks available TTS providers at runtime (ElevenLabs, OpenAI, System)
- Never assumes specific provider
- Fallback: User records manually

---

## 4. dossier-script

**Purpose:** Stages 1-5 - topics, research, length, script, storyboard.

**When to use:** Starting a new documentary (Stages 1-5).

### Stage 1 - Topics
- 10 ideas, format: `N. Title (hook) | era | why hooks | signature visuals | map-friendly?`
- Mix eras/regions; ≥2 South Asia, ≥2 crime, ≥2 war-origin
- Check `_ledger.md` for duplicates

### Stage 2 - Research (`research.md`)
- 4-8 web searches (encyclopaedias, museums, archives, universities, newspapers)
- Summary + timeline (date|event|place|lon,lat) + people + places
- **Numbers with source each**
- **Disputed/uncertain** with both versions
- Sources as markdown links
- Never invent numbers; flag unconfirmed

### Stage 3 - Length
- Menu: 30s to 20min (~150 wpm)
- Render estimate from `ENV-REPORT.md`

### Stage 4 - Script
- **Show in chat** as plain paragraphs (also save `script.md` + `script_spoken.txt`)
- Simple English, short sentences, human voice
- Avoid AI phrasing (delve, tapestry, testament, unravel, shrouded, little did they know, in a world where, em-dash)
- Strong cold-open (first 10s)
- Concrete nouns every sentence
- Proper ending (not cliffhanger, not summary)
- ±5% word target
- `script_spoken.txt`: numbers as spoken

### Stage 5 - Storyboard (`storyboard.json`)
- First: Pick THEME, MAIN MAP STYLE, OPENER, LIVING ILLUSTRATIONS (all differ from ledger)
- Then: Section table with time|words|environment|device|what moves|camera|sound
- **Living illustration** every chapter (~20-25% runtime)
- **Map moment** ≥1/min when geography matters
- No neighbouring sections with same environment/device
- Agent builds EVERYTHING; mark `[PHOTO: name]` for real people only

### Voiceover Handoff
Always end with: `👉 Next: voiceover - will you send your own recording, or should I make it with the voice feature? (If I make it, tell me the voice you want.)`

---

## 5. dossier-sound

**Purpose:** Sound rules - SFX library, animation-to-sound mapping, levels, ducking, mix.

**When to use:** Adding SFX to timeline, mixing, revising audio.

### Core Rule: Only Animations Make Sound
| On Screen | Sound |
|-----------|-------|
| Typing | `key0-3`, `carriage` (after long lines) |
| Split-flap | `flap0-2` |
| Red string | `string` |
| Line drawing | `pen` |
| Card landing | `paper` |
| Pin/marker | `pin` |
| Stamp | `stamp` (+ `sub` for verdict) |
| Ink highlight | `ink` |
| Counter/icon | `tick` |
| Clock/flip | `clock` |
| Jets/missiles/heli/ship/gulls | `jet`/`missile`/`rotor`/`horn`/`gull` (only while visible) |
| Explosion/hit | `impact`/`boom`/`burst` |

**NEVER:** Background drones, room tones, sea/rain beds, projector loops, beeps, music
**Camera moves SILENT:** No whoosh/whip/riser/flash
**Typing ≤ 11 keys/s** (auto-thinned)

### SFX Library (Setup)
1. `setup.ps1` builds studio-synth library (`public/sfx/`)
2. **Upgrade if platform can**: AI SFX generator (ElevenLabs) → generate from `sfx_prompts.json` → `import_sfx.py`
3. User may send SFX zip → `import_sfx.py`

### The Mix (`mix_studio.py`)
```bash
python mix_studio.py timeline.json voice.wav public/sfx output_dir
```
- Placement by LOUDNESS (per-name targets in `TARGET`)
- Voice chain: HPF 70, EQ 190Hz -1.5dB, de-ess, 2.2:1 comp, presence +1.2dB @3.6kHz
- SFX bus: +2.5dB @110Hz, -4dB @3.2kHz voice pocket, -3dB @6.5kHz, 8kHz LP, tape sat, glue comp
- Ducking: SFX -7dB, big hits -5dB
- **FX_UNDER_VOICE = 12 LU** (11=too loud, 17=too low)
- Master -14 LUFS, TP ≤ -1.5 dBTP
- Stems: voice.wav, sfx.wav, beds.wav

### Report (Never Claim to Have Listened)
- Master I/peak, FX LU under voice
- `placed:` / `silent:` lines
- Per-second table

---

## 6. dossier-illustration

**Purpose:** Living illustrations - mandatory animated 2D engraved scenes with parallax.

**When to use:** Stage 5 planning + Stage 8 building.

### Quotas (MANDATORY)
- ≥1 living illustration per chapter
- ~20-25% runtime (30s: 1 scene 2-3s; 10min: 8-12 scenes)
- Each scene 2-6s on screen
- Enter/exit: whip-pan / crane / zoom-through (camera SILENT)
- Never two back-to-back; alternate with globe/chart/document/data

### Anatomy (ALL Required)
1. **Plate**: `PaperCard` + `<svg>` + double ink frame + paper multiply overlay
2. **Sky**: `SkyEngraved` + `Moon`/`Sun` + `CloudPuff`s
3. **4+ Parallax Layers**: far→mid→hero→near (sells travel direction)
4. **Hero Moves**: bob/pitch, wheels, rotors, bow spray, wake, smoke, headlights, window flicker
5. **Life Details**: gulls, rain, searchlights, lamp flicker, flags, horizon objects rising
6. **One Typed Tape** (date+place) + ≤1 leader + ≤1 counter
7. **Freeze Time** when camera elsewhere: `const ss = live ? s : frozen`

### Scene Recipes by Niche
- **War at sea**: harbour, WaveRow×10, ShipPro escorts, carrier hero, Helo, Gull, convoy
- **Air war**: formation, CloudPuff, flak, searchlights, contrails
- **Land war**: Hills, trucks/tanks, dust, artillery flashes
- **Crime/noir**: night SkyEngraved, Moon, Skyline×2, Rain, StreetLamp, VintageCar, searchlights
- **Raj/colonial**: Hills, palms/temples, SteamTrain bridge, telegraph poles, monsoon Rain
- **Spies/Cold War**: checkpoint, searchlights, barbed wire, car waiting
- **Heists**: bank facade, guard lamp, getaway VintageCar, clock tower
- **Assassinations**: motorcade, flags, crowd as hat/umbrella silhouettes
- **Disasters**: smoke plume, alarm light
- **70s-90s**: lit billboards, TV antennas, jet, news chopper

### Build Checklist
- Start from `Diorama.tsx` structure (W/H/HZ, layers, `ss` frozen)
- Stills at 3 moments; hero reads in 1s; labels don't cover hero
- Sound only for visible movement; no background beds; no camera whoosh

### Reference
- `00-setup/engine/src/videos/_example-falklands-1982/Diorama.tsx`
- `02-videos/_example-falklands-1982/reference/clip_1080p_LIVING-ILLUSTRATION_10.6-13.5s.mp4`
- `reference/screens/05-06`, `reference/study/illustration_8fps_00.jpg`

---

## 7. dossier-creative-toolkit

**Purpose:** Component catalogue + story recipes.

**When to use:** Stage 5 planning + Stage 8 coding.

### Components by File

#### kit.tsx (Base)
```typescript
useSec() → {f,s,fps,fr}
clamp, ease, useProg(t,dur)
Desk, FilmLayer, Gate, Cam, Scene, BurnFlash, Shutter
Print, Pin, TypeLabel, Roll
PenPath, Arrow, StringLine, Stamp
WorldCam, WorldDesk, printBox, WPrint, pinAt
CountryFocus, CartoonUnit, CartoonShip
```

#### pro.tsx (Camera, Light, Materials, Maps, Icons)
```typescript
Cam3D, ProDesk, LampPools, Blinds, DustBeam, DepthOfField, LightGrade, Fade
PaperCard, flipSeq, FlapCell, flipTimes
fixWinding, geoDense, along, subPath, dOf, qPts
Globe, InkHighlight, SvgTape, Leader, Engrave
ShipPro, JetPro, MissilePro, Explosion, FirePro, RoutePro, PulsePro, PenArrow
```

#### anim.tsx (Moving Things)
```typescript
Flag, WakeTrail, Wisps, CloudShadows, SeaShimmer, ForeLayer
Letterbox, DayNight, SectionGrade, rackFocus
WaveRow, CloudPuff, Gull, Helo, DeckJet, Smokestack, BowWave, MonoText
```

#### env.tsx (Living Illustration Environments)
```typescript
SkyEngraved, Moon, Skyline, Rain, Searchlights
StreetLamp, VintageCar, SteamTrain, Hills
```

#### variety.tsx (Themes + Map Styles)
```typescript
THEMES (8), ThemeGrade, fitProj
SketchChart, ReliefChart, WarTable, WoodBlock, pick
```

### Story Recipes
- **War Origin**: flap → globe zoom → fleet/columns → living illustration mobilisation → burn → operational chart → document → time-lapse → stamp → casualty card → pull-back
- **Crime Case**: rack-focus case-file → night city living illustration → city chart → evidence card → timeline strip → verdict stamp
- **British Raj**: historical basemap → province ink-bleed → steam-train living illustration → telegram document → data card → stamp
- **Heist**: blueprint floor plan + dot + clock → night bank living illustration → route chart → money counter → stamp
- **Spies**: network board → checkpoint living illustration → cipher text typed/decoded → map dead-drop → stamp
- **Disaster**: big number card → chart pulse+fire → living illustration plume → time-lapse → strikethrough myth reveal

### Map Framing
- Story region in middle 50% of chart plate
- Globe for distance/scale
- Flat chart for action

---

## Skill Invocation Patterns

### Automatic (Agent-Driven)
- Stage 1-5: Agent invokes `dossier-script` automatically
- Stage 6: Agent invokes `dossier-voice` for intake/TTS/alignment
- Stage 8: Agent invokes `dossier-pipeline` for build

### Manual (User-Driven)
- "Check the style" → `dossier-style`
- "What illustration for this?" → `dossier-illustration`
- "What sound for this animation?" → `dossier-sound`
- "What components for this scene?" → `dossier-creative-toolkit`

### Cross-Skill References
- `dossier-style` VARIETY → `dossier-script` Stage 5 + `dossier-pipeline` ledger
- `dossier-script` storyboard → `dossier-pipeline` World.tsx coding
- `dossier-voice` words.json → `dossier-pipeline` timeline coding
- `dossier-illustration` quotas → `dossier-script` Stage 5 validation
- `dossier-sound` SFX mapping → `dossier-pipeline` timeline.json SFX list
- `dossier-creative-toolkit` components → `dossier-pipeline` coding reference
---
name: dossier-sound
description: Sound rules for Vintage Dossier videos - building a fresh premium SFX library at setup, which animation gets which sound, levels, ducking and the mix. Use whenever adding SFX to a timeline, mixing, or revising audio.
user-invocable: true
---
# Vintage Dossier PRO Sound Design

## Core Philosophy: Every Sound Belongs to a Visible Animation
**Viewer feedback history**: synth SFX were harsh → "sloppy" → camera whooshes overwhelming → muting animations = "no SFX at all" → continuous backgrounds ("tung tung" beeps, drones, beds) = annoying.

**Final Rule Set**:

### 1. Only Animations Make Sound - Nothing in Background
| On Screen | Sound |
|-----------|-------|
| Text typing on tape/label/document | Typewriter keys (`key0-3`), bell (`carriage`) only after long lines |
| Split-flap / flip calendar card | `flap0-2` |
| Red string drawn between pins | `string` |
| Any line drawing: pen circle, underline, arrow, route, border trace, blueprint line, sketch map | `pen` |
| Card/print/document landing on desk | `paper` |
| Pin pushed in / marker popping in | `pin` |
| Stamp | `stamp` (+ `sub` only for verdict stamp) |
| Ink highlight spreading | `ink` (soft) |
| Counter/number rolling, icon array filling | `tick` |
| Clock / time-lapse flipping | `clock` |
| Jets, missiles, helicopters, ship horn, gulls | `jet`, `missile`, `rotor`, `horn`, `gull` (only while visible) |
| Explosion / hit | `impact`, `boom`, `burst` |

**NEVER:**
- Background drones, room tones, sea/rain beds, projector loops, beeps/"tung" pings, music
- `mix_studio.py` MUTES: `drone`, `sea`, `projector`, `beep` (marked `MUTED`)
- **Camera moves are silent**: glides, whips, crash zooms, crane reveals, burns → no whoosh/whip/riser/flash (`CAMERA`)
- Every animation event gets its sound; one sound per event, max 2 layers on a beat
- Typing ≤ 11 keys/s (auto-thinned)
- Check mixer printout: `placed:` must list animation sounds; `silent (camera/muted):` only camera/background names

### 2. Fresh Premium SFX Library at Setup (Once Per Session)
1. `setup.sh` / `setup.ps1` builds studio-synth library into `00-setup/engine/public/sfx/` (always available fallback)
2. **Upgrade if platform can**: If AI sound-effect generator (e.g., ElevenLabs SFX) or real SFX library reachable:
   - Generate/download every sound in `00-setup/tools/sfx_prompts.json` (prompt + length given; make 2 versions of keys/flaps)
   - Save in one folder with names starting with sound name (`key0.mp3`, `paper.wav`, ...)
   - Run: `python 00-setup/tools/import_sfx.py <folder> 00-setup/engine/public/sfx`
   - Converts, trims, cleans, replaces synth versions
   - Tell user in one line which library is in use
3. User may also send SFX zip anytime → same `import_sfx.py`

### 3. The Mix (`mix_studio.py`)
```bash
python 00-setup/tools/mix_studio.py <timeline.json> <voice.wav> <sfx_dir> <out_dir>
```

**Placement by Loudness** (not peak):
- Per-name targets in `TARGET` (e.g., `key`: -36.5 LUFS, `impact`: -24 LUFS)
- Timeline `gain` = relative offsets (±6 dB) around each name's median

**Voice Chain:**
- HPF 70Hz
- -1.5 dB @190Hz (peaking EQ)
- De-esser
- 2.2:1 compression
- +1.2 dB @3.6 kHz (presence)

**SFX Bus (Warm):**
- +2.5 dB @110 Hz (body)
- -4 dB @3.2 kHz (voice pocket)
- -3 dB @6.5 kHz
- 8 kHz low-pass
- Tape saturation
- Glue compression

**Ducking from Voice:**
- SFX: -7 dB
- Big hits: -5 dB

**Target**: `FX_UNDER_VOICE = 12` LU (viewer-calibrated: 11 = too loud, 17 = too low)
**Master**: -14 LUFS, true peak ≤ -1.5 dBTP
**Stems Written**: `voice.wav`, `sfx.wav`, `beds.wav`

**"Louder/Softer" Feedback**: Change `FX_UNDER_VOICE` (±2) or one `TARGET`; re-mix + mux (`mux.py` on Windows / `mux.sh` on Unix, no re-render)

### 4. Report (Never Claim to Have Listened)
Report only measured values:
- Master integrated loudness / true peak
- FX LU under voice
- `placed:` / `silent:` lines
- Per-second table (from pipeline skill)

## SFX Prompts Reference
See `00-setup/tools/sfx_prompts.json` for AI generation prompts (30 sounds with durations and descriptions).

## Key Files
- Studio SFX generator: `00-setup/tools/make_sfx_studio.py`
- SFX importer: `00-setup/tools/import_sfx.py`
- Mixer: `00-setup/tools/mix_studio.py`
- Muxer: `00-setup/windows/mux.py` (Windows) / `00-setup/tools/mux.sh` (Unix)
- Prompts: `00-setup/tools/sfx_prompts.json`
- SFX library location: `00-setup/engine/public/sfx/`

## Capability Abstraction
- **AI SFX Generation**: Optional. Check at setup if platform has ElevenLabs SFX or similar. If not, use procedural `make_sfx_studio.py` (always works).
- **No hardcoded provider** - SFX generation is conditional on detected capability.
---
name: dossier-pipeline
description: Stage 8-9 build of a Vintage Dossier PRO video (only after the Stage 7 material check is complete) - folders, geo data, world/camera plan, coding from the kit, QA stills, muted render, studio mix, mux, contact-sheet QA, delivery, revisions. Use after the user says "start" (or in AUTO mode).
user-invocable: true
---
# Vintage Dossier PRO Build Pipeline

This skill covers the complete production pipeline from approved storyboard to final MP4 delivery. It is ONLY invoked after Stage 7 (material check) is complete and the user says "start" (or automatically in AUTO mode).

## Prerequisites (Must Be Complete)
- ✅ Stage 1-5: Topic, Research, Length, Script, Storyboard approved
- ✅ Stage 6: Voiceover ready (trimmed WAV + words.json)
- ✅ Stage 7: Material check complete (all real-people photos received or skipped)
- ✅ `02-videos/<slug>/STATUS.md` shows `READY_FOR_PRODUCTION`

## 0. Folder Structure
```
02-videos/<slug>/
├── research/, script/, storyboard/, voice/, qc/, revisions/
└── STATUS.md (updated throughout)

00-setup/engine/src/videos/<slug>/
├── World.tsx (main composition)
├── Diorama.tsx (living illustrations, if any)
├── timeline.json (events, flips, SFX)
└── geo.json (geographic data)

00-setup/engine/public/<slug>/
└── (assets, mix.wav after mix)

99-exports/
├── <slug>.mp4 (master)
├── <slug>_share.mp4 (compressed for sharing)
├── <slug>_muted.mp4 (muted render)
└── stems/ (voice.mp3, sfx.wav, beds.wav)
```

## 1. Voiceover Ready (from dossier-voice)
- Trimmed WAV at `02-videos/<slug>/voice/voiceover-trimmed.wav`
- Word timestamps at `02-videos/<slug>/voice/words.json`
- Duration = last word end + ~1s tail

## 2. Geographic Data
```bash
# Modern borders (Natural Earth)
python 00-setup/tools/make_geo.py 00-setup/engine/src/videos/<slug>/geo.json --globe-borders "CountryA,CountryB,CountryC" --detail "CountryA,CountryB" --box lon0,lat0,lon1,lat1 --maps 01-assets/maps

# Historical borders (if needed) - portable fetcher (also downloads Natural Earth if missing)
python 00-setup/windows/fetch_geo.py --maps 01-assets/maps --hist-year <year>
# Then add --hist 01-assets/maps/world_<year>.geojson to make_geo.py
```
(On Linux/macOS, `python3` works for every `python` command above; the `.sh` tools in `00-setup/tools/` are Unix equivalents.)

In code: ALWAYS pass every shape through `fixWinding`; globe land = `geo.land`; charts = `geoMercator().fitExtent([[70,70],[W-70,H-70]], box)`.

## 3. World Plan (Write at Top of World.tsx)
- Fixed world positions for every object (desk objects ≥600px apart so glides travel)
- One `CAM: CK[]` list keyed to word times
- Separate state keys for globe (lon/lat/k)
- `timeline.json` = labels (type/roll events), flips, SFX list
- Each section = one environment + one device from bank
- At least one living illustration per chapter

## 4. Code Implementation
- Start from reference structure (`_example-falklands-1982/World.tsx`, `Diorama.tsx`) - **never copy layout/content**
- Components from `dossier-creative-toolkit` skill
- Rules:
  - Only frame-driven animation (useCurrentFrame, interpolate, spring, noise2D)
  - Hooks before any early `return null`
  - Frozen time for scenes off camera (`const ss = live ? s : frozen`)
  - `npx tsc -p .` must pass (run in `00-setup/engine`)

## 5. QA Stills (MANDATORY - Look At Them)
```bash
cd 00-setup/engine
node ../tools/stills.mjs <CompId> ../../02-videos/<slug>/qc/stills <t1> <t2> ...
# One per section + transitions
```
- Tile into sheet (PIL) and LOOK next to `02-videos/_example-falklands-1982/reference/screens/`
- Check: composition, clipping, overlaps, readability, "does everything move" (compare t and t+0.5), section variety
- Fix, re-check until polish matches or beats reference

## 6. Sound + Mix (dossier-sound)
- Add sound for EVERY animation event to `timeline.json` `sfx` (typing/flaps/rolls automatic from `ev`/`flips`)
- Camera moves stay SILENT (mixer drops whoosh/whip/riser/flash)
- Run mix:
```bash
python 00-setup/tools/mix_studio.py <timeline.json> <voice.wav> 00-setup/engine/public/sfx 02-videos/<slug>/mix
```
- Verify per-second levels (FX ~12 LU under voice, no second where FX within 6 LU of voice except deliberate hits)

## 7. Render (Muted) + Mux
Uses shared rendering configuration from `system/rendering/` (defaults: 720p, concurrency=1, CRF 20 master).

```bash
# Short (< 2 min): use standard wrapper (loads config, validates job contract, validates output)
python 00-setup/windows/render_standard.py <CompId> ../../99-exports/<slug>_muted.mp4
# Unix equivalent: bash 00-setup/tools/render_standard.sh <CompId> ../../99-exports/<slug>_muted.mp4

# Short with overrides:
# python 00-setup/windows/render_standard.py <CompId> ../../99-exports/<slug>_muted.mp4 --profile local-1080p
# python 00-setup/windows/render_standard.py <CompId> ../../99-exports/<slug>_muted.mp4 --quality preview
# python 00-setup/windows/render_standard.py <CompId> ../../99-exports/<slug>_muted.mp4 --crf 24
# python 00-setup/windows/render_standard.py <CompId> ../../99-exports/<slug>_muted.mp4 --frames 0-59

# Long (chunked, resumable) - portable Python version (uses shared config automatically)
python 00-setup/windows/render_long.py <CompId> 99-exports/<slug>_muted.mp4 02-videos/<slug>/mix/mix.wav
# Unix equivalent: bash 00-setup/tools/render_long.sh <CompId> 99-exports/<slug>_muted.mp4 <mix.wav>

# Long with overrides:
# python 00-setup/windows/render_long.py <CompId> 99-exports/<slug>_muted.mp4 02-videos/<slug>/mix/mix.wav --profile local-1080p
# python 00-setup/windows/render_long.py <CompId> 99-exports/<slug>_muted.mp4 02-videos/<slug>/mix/mix.wav --concurrency 2
# python 00-setup/windows/render_long.py <CompId> 99-exports/<slug>_muted.mp4 02-videos/<slug>/mix/mix.wav --quality preview

# Mux (always) - portable Python version
python 00-setup/windows/mux.py 99-exports/<slug>_muted.mp4 02-videos/<slug>/mix/mix.wav 99-exports/<slug>.mp4
# Unix equivalent: bash 00-setup/tools/mux.sh 99-exports/<slug>_muted.mp4 02-videos/<slug>/mix/mix.wav 99-exports/<slug>.mp4
```
Produces: `<slug>.mp4` (master) + `<slug>_share.mp4` (smaller) + loudness readout (-14 LUFS, peak ≤ -1.5 dBTP)

## 8. Final QA + Delivery
```bash
python 00-setup/tools/contact_sheets.py 99-exports/<slug>.mp4 02-videos/<slug>/qc/sheets --fps 0.5 --cols 5 --rows 3
```
- LOOK at contact sheet (every 2s of final)
- Deliver: share MP4 (send file), master path, voice MP3 (stems/voice.wav → mp3), stems, credits (Natural Earth, voice source, research sources)
- One-line milestones while working
- Final message: what was made, measured audio levels, honest limitations, "changes? mm:ss + what"
- Update `_ledger.md` (one row per section: device, environment, camera, sounds)

## 9. Revisions
- **Audio-only changes**: re-mix + mux (NO re-render)
- **Visual changes**: edit, stills, re-render (or only affected chunks with `render_long.py`)
- **Re-voice**: use `dossier-voice` skill section 4 (`warp_to_timeline.py`)

## Key Files
- Mixer: `00-setup/tools/mix_studio.py`
- Muxer: `00-setup/windows/mux.py` (Windows) / `00-setup/tools/mux.sh` (Unix)
- Render (short): `00-setup/windows/render_standard.py` (Windows) / `00-setup/tools/render_standard.sh` (Unix)
- Render (long): `00-setup/windows/render_long.py` (Windows) / `00-setup/tools/render_long.sh` (Unix)
- Stills: `00-setup/tools/stills.mjs`
- Contact sheets: `00-setup/tools/contact_sheets.py`
- Geo: `00-setup/tools/make_geo.py`, `00-setup/windows/fetch_geo.py` (portable), `fetch_geo.sh`/`fetch_basemap.sh` (Unix)
- Reference: `00-setup/engine/src/videos/_example-falklands-1982/World.tsx`
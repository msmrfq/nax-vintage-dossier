# VintageDossier PRO Pack - Baseline Test Report

**Date:** 2026-12-11  
**Source:** `C:\Users\Masum Rafique\.config\opencode\skills\VintageDossier-PRO-Pack`  
**Environment:** Windows 11 (current), to be tested in target environment

---

## Test Environment Specification

### Current Machine
- **OS:** Windows 11
- **Shell:** PowerShell 5.1 / Git Bash available
- **Node.js:** To be verified
- **npm:** To be verified
- **Python:** To be verified
- **FFmpeg:** To be verified
- **rubberband-cli:** To be verified
- **pocketsphinx:** To be verified

---

## Baseline Tests (Pre-Migration)

### Test 1: Environment Detection
```bash
# Run from pack root
bash 00-setup/tools/env_report.sh ENV-REPORT.md
```
**Expected Output:** `ENV-REPORT.md` with system, GPU, tools, Python libs, network, audio tools, Chromium status

**Status:** ⏳ PENDING - Requires Git Bash on Windows

---

### Test 2: Setup Script (Linux/macOS only)
```bash
bash 00-setup/setup.sh
```
**Expected Steps:**
1. System tools check (ffmpeg, rubberband)
2. Python libs install (numpy, PIL, scipy, soundfile, pyloudnorm, pocketsphinx)
3. Engine npm install (Remotion 4.0.250)
4. Textures generation (desk, paper, mapplate, grain)
5. Pro textures (desk_big.jpg, paper_fiber.jpg)
6. Studio SFX pack (30+ files)
7. Natural Earth geo data download
8. Historical basemap download (1938)
9. Environment report
10. TypeScript check (`npx tsc -p .`)
11. Self-test still (`99-exports/selftest.jpg`)
12. Self-test render (2s, 60 frames)
13. Render speed calculation

**Expected Output:** "SETUP OK" + `00-setup/SETUP-OK` marker

**Status:** ⏳ PENDING - Bash-only, needs Windows equivalent

---

### Test 3: TypeScript Compilation
```bash
cd 00-setup/engine && npx tsc -p .
```
**Expected:** Zero errors, exits 0

**Status:** ⏳ PENDING

---

### Test 4: Self-Test Composition
Uses shared rendering configuration (720p, concurrency=1).
```bash
cd 00-setup/engine && npx remotion still SelfTest ../../99-exports/selftest.jpg --frame=100 --log=error
```
**Expected:** `99-exports/selftest.jpg` created (1920x1080)

```bash
cd 00-setup/engine && npx remotion render SelfTest ../../99-exports/selftest.mp4 --frames=0-59 --muted --log=error
```
**Expected:** `99-exports/selftest.mp4` (2s, 60 frames, 30fps, 720p)

**Status:** ⏳ PENDING

---

### Test 5: Falklands Reference Render
Uses shared rendering configuration. Override with --profile local-1080p for 1080p output.
```bash
cd 00-setup/engine && npx remotion render ExampleFalklands1982 ../../99-exports/falklands_muted.mp4 --muted --log=error
```
**Expected:** `99-exports/falklands_muted.mp4` (30s, muted, 720p)

For 1080p reference benchmark:
```bash
cd 00-setup/engine && npx remotion render ExampleFalklands1982 ../../99-exports/falklands_muted.mp4 --muted --concurrency=4 --crf=17 --log=error
```

```bash
bash 00-setup/tools/mux.sh 99-exports/falklands_muted.mp4 00-setup/engine/public/_example-falklands-1982/mix.mp3 99-exports/falklands_final.mp4
```
**Expected:** `99-exports/falklands_final.mp4` + `falklands_final_share.mp4` with audio

**Status:** ⏳ PENDING

---

### Test 6: QA Stills Generation
```bash
cd 00-setup/engine && node ../tools/stills.mjs ExampleFalklands1982 /tmp/qa 0.5 2.5 5.0 7.5 10.0 12.5 15.0 17.5 20.0 22.5 25.0 27.5
```
**Expected:** 12 still frames at `/tmp/qa/f_<sec>.jpg` (half-res)

**Status:** ⏳ PENDING

---

### Test 7: Contact Sheet Generation
```bash
python3 00-setup/tools/contact_sheets.py 99-exports/falklands_final.mp4 /tmp/cs --fps 0.5 --cols 5 --rows 3
```
**Expected:** Contact sheets in `/tmp/cs/sheet_*.jpg`

**Status:** ⏳ PENDING

---

### Test 8: Audio Mix Verification
```bash
python3 00-setup/tools/mix_studio.py \
  00-setup/engine/src/videos/_example-falklands-1982/timeline.json \
  00-setup/engine/public/_example-falklands-1982/mix.mp3 \
  00-setup/engine/public/sfx \
  /tmp/test_mix
```
**Expected:** 
- `/tmp/test_mix/mix.wav` (master)
- `/tmp/test_mix/stems/voice.wav`, `sfx.wav`, `beds.wav`
- Console output: `placed: {...} | silent (camera/muted): {...}`
- Loudness: voice ~-17 LUFS, FX ~12 LU under, master -14 LUFS

**Status:** ⏳ PENDING

---

### Test 9: Voice Alignment
```bash
# Using demo voice
python3 00-setup/tools/voice/align.py \
  00-setup/engine/public/_example-falklands-1982/mix.mp3 \
  02-videos/_example-falklands-1982/script_spoken.txt \
  /tmp/words.json
```
**Expected:** `/tmp/words.json` with word timestamps matching `words_demo_voice.json`

**Status:** ⏳ PENDING

---

### Test 10: Geo Data Generation
```bash
python3 00-setup/tools/make_geo.py \
  /tmp/test_geo.json \
  --globe-borders "Argentina,Chile,United Kingdom,France" \
  --detail "Argentina,Falkland Islands,Chile" \
  --box -70.5,-55.8,-55,-49.8
```
**Expected:** `/tmp/test_geo.json` with land, countries, detail

**Status:** ⏳ PENDING

---

## Test Results Template (To Be Filled)

### Environment Report
| Component | Version | Status |
|-----------|---------|--------|
| Node.js | | ⏳ |
| npm | | ⏳ |
| Python | | ⏳ |
| FFmpeg | | ⏳ |
| ffprobe | | ⏳ |
| rubberband-cli | | ⏳ |
| numpy | | ⏳ |
| PIL | | ⏳ |
| scipy | | ⏳ |
| soundfile | | ⏳ |
| pyloudnorm | | ⏳ |
| pocketsphinx | | ⏳ |

### Setup Execution
| Step | Command | Exit Code | Duration | Status |
|------|---------|-----------|----------|--------|
| 1. System tools | | | | ⏳ |
| 2. Python libs | | | | ⏳ |
| 3. Engine npm | | | | ⏳ |
| 4. Textures | | | | ⏳ |
| 5. Pro textures | | | | ⏳ |
| 6. SFX studio | | | | ⏳ |
| 7. Natural Earth | | | | ⏳ |
| 8. Historical basemap | | | | ⏳ |
| 9. Env report | | | | ⏳ |
| 10. TypeScript | | | | ⏳ |
| 11. Self-test still | | | | ⏳ |
| 12. Self-test render | | | | ⏳ |
| 13. Speed calc | | | | ⏳ |

### Render Benchmarks
| Composition | Frames | Scale | Concurrency | Time | s/frame | Status |
|-------------|--------|-------|-------------|------|---------|--------|
| SelfTest | 60 | 1.0 | auto | | | ⏳ |
| ExampleFalklands1982 | 900 | 1.0 | auto | | | ⏳ |

### Quality Verification
| Check | Expected | Actual | Status |
|-------|----------|--------|--------|
| SelfTest still exists | 99-exports/selftest.jpg | | ⏳ |
| SelfTest video duration | 2.0s | | ⏳ |
| Falklands muted duration | 30.0s | | ⏳ |
| Falklands final duration | 30.0s | | ⏳ |
| Master loudness | -14 LUFS | | ⏳ |
| True peak | ≤ -1.5 dBTP | | ⏳ |
| FX under voice | ~12 LU | | ⏳ |
| Contact sheets generated | > 0 files | | ⏳ |
| QA stills generated | 12 files | | ⏳ |

---

## Known Issues (Pre-Migration)

| Issue | Severity | Workaround |
|-------|----------|------------|
| `setup.sh` is Bash-only | High | Need `setup.ps1` for Windows |
| `fetch_geo.sh`/`fetch_basemap.sh` are Bash | Medium | Rewrite in Python |
| `render_long.sh` uses `nproc`, `bc` | Medium | Rewrite in Python |
| `mux.sh` is Bash | Low | Works in Git Bash |
| `bench_render.sh` uses `bc` | Low | Rewrite in Python |
| `env_report.sh` uses Linux commands | Medium | Rewrite in Python |
| `remotion.config.ts` hardcodes `/opt/pw-browsers` | Medium | Auto-detect or config |
| No `package-lock.json` | Medium | Run `npm install` and commit |
| No `requirements.txt` | Medium | Create with pinned versions |

---

## Acceptance Criteria for Migration

### Gate G1: Complete Source Audit ✅
- [x] Repository inventory documented
- [x] Dependency inventory documented  
- [x] Claude compatibility audit documented
- [x] Architecture map documented
- [x] Baseline test plan documented

### Gate G2: Architecture Documented (Next)
- [ ] OpenCode project structure defined
- [ ] Skill migration plan defined
- [ ] Contract schemas defined
- [ ] State machine specified

### Gate G3: Seven Skills Migrated
- [ ] dossier-style
- [ ] dossier-pipeline
- [ ] dossier-voice
- [ ] dossier-script
- [ ] dossier-sound
- [ ] dossier-illustration
- [ ] dossier-creative-toolkit

### Gate G4: Model-Independent Contracts
- [ ] JSON schemas for all stage I/O
- [ ] Capability abstraction interfaces
- [ ] No hardcoded provider assumptions

### Gate G5: Nine-Stage Workflow
- [ ] Stage 1: Topics
- [ ] Stage 2: Research
- [ ] Stage 3: Length Spec
- [ ] Stage 4: Script
- [ ] Stage 5: Storyboard
- [ ] Stage 6: Voiceover
- [ ] Stage 7: Material Check
- [ ] Stage 8: Production
- [ ] Stage 9: Revisions

### Gate G6: Persistent State + Approvals
- [ ] STATUS.md schema
- [ ] State machine implementation
- [ ] Approval gates (APPROVE/REJECT/REVISE/SKIP)
- [ ] STEP/AUTO modes

### Gate G7: Windows Setup
- [ ] setup.ps1 functional
- [ ] All Python tools work on Windows
- [ ] Cross-platform path handling
- [ ] FFmpeg/rubberband detection

### Gate G8: Remotion Engine Preserved
- [ ] Zero changes to component logic
- [ ] TypeScript compiles
- [ ] Self-test renders
- [ ] Falklands reference renders

### Gate G9: Sound/Voice Pipeline
- [ ] mix_studio.py works
- [ ] mux works
- [ ] trim/align/warp work
- [ ] SFX library generates

### Gate G10: OpenCode Discovery Verified
- [ ] AGENTS.md recognized
- [ ] All 7 skills discoverable
- [ ] Commands work
- [ ] State persists across sessions

### Gate G11: End-to-End Render Verified
- [ ] Falklands renders on Windows
- [ ] Audio mix correct
- [ ] Contact sheet passes
- [ ] Duration accurate

### Gate G12: Documentation Complete
- [ ] All docs in `/docs/` current
- [ ] README/START-HERE accurate
- [ ] Migration report written

---

## Next Steps

1. **Execute baseline tests** in target environment (Linux/macOS or Windows with Git Bash)
2. **Document actual results** in this report
3. **Proceed to Phase B** - OpenCode Architecture Design
4. **Begin implementation** following phased approach
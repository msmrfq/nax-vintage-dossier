# Vintage Dossier PRO - QC Report Template

Use this template for every video's quality control pass.

---

## Project Info
- **Slug:** `<slug>`
- **Title:** `<title>`
- **Duration:** `<seconds>s`
- **Date:** `<date>`
- **QC Engineer:** `<name/agent>`

---

## Pre-Render Gates

| Gate | Check | Result | Notes |
|------|-------|--------|-------|
| G1 | TypeScript compiles (`npx tsc -p .`) | ☐ PASS / ☐ FAIL | |
| G2 | Timeline.json validates | ☐ PASS / ☐ FAIL | |
| G3 | Geo.json has required countries | ☐ PASS / ☐ FAIL | |
| G4 | Voice alignment exists (words.json) | ☐ PASS / ☐ FAIL | |
| G5 | All mandatory assets present | ☐ PASS / ☐ FAIL | |
| G6 | Storyboard complete (living illustration quota) | ☐ PASS / ☐ FAIL | |

---

## Post-Render Gates (After Mux)

### Technical Verification
| Gate | Check | Target | Actual | Result |
|------|-------|--------|--------|--------|
| V1 | Video duration | Voice + 1s tail | | ☐ PASS / ☐ FAIL |
| V2 | Resolution | 1920×1080 | | ☐ PASS / ☐ FAIL |
| V3 | Frame rate | 30 fps | | ☐ PASS / ☐ FAIL |
| V4 | Codec | H.264 High Profile | | ☐ PASS / ☐ FAIL |
| V5 | Pixel format | yuv420p | | ☐ PASS / ☐ FAIL |

### Audio Verification
| Gate | Check | Target | Actual | Result |
|------|-------|--------|--------|--------|
| A1 | Master integrated loudness | -14 LUFS (±0.5) | | ☐ PASS / ☐ FAIL |
| A2 | True peak | ≤ -1.5 dBTP | | ☐ PASS / ☐ FAIL |
| A3 | FX under voice | ~12 LU (11-13) | | ☐ PASS / ☐ FAIL |
| A4 | Voice chain | HPF 70, de-ess, 2.2:1 comp | | ☐ PASS / ☐ FAIL |
| A5 | Stems exist | voice.wav, sfx.wav, beds.wav | | ☐ PASS / ☐ FAIL |

### Visual Verification
| Gate | Check | Result |
|------|-------|--------|
| Q1 | No black frames (sampled) | ☐ PASS / ☐ FAIL |
| Q2 | No static frames > 1s | ☐ PASS / ☐ FAIL |
| Q3 | Section variety (no adjacent same env/device) | ☐ PASS / ☐ FAIL |
| Q4 | Labels unclipped, no overlaps | ☐ PASS / ☐ FAIL |
| Q5 | Dates/numbers match research.md | ☐ PASS / ☐ FAIL |
| Q6 | Word sync (10 key words ±2 frames) | ☐ PASS / ☐ FAIL |
| Q7 | Living illustration quota met | ☐ PASS / ☐ FAIL |
| Q8 | Map moment ≥1/min when geography matters | ☐ PASS / ☐ FAIL |

### Contact Sheet Review
| Gate | Check | Result |
|------|-------|--------|
| C1 | Contact sheets generated (0.5 fps) | ☐ PASS / ☐ FAIL |
| C2 | Visual comparison to reference screens | ☐ PASS / ☐ FAIL |
| C3 | Frame-by-frame study for complex animations | ☐ PASS / ☐ FAIL |

### Credits & Compliance
| Gate | Check | Result |
|------|-------|--------|
| R1 | Credits.txt complete (Natural Earth, voice, research) | ☐ PASS / ☐ FAIL |
| R2 | No third-party footage/music/logos | ☐ PASS / ☐ FAIL |
| R3 | Real photos only public domain/archive | ☐ PASS / ☐ FAIL |
| R4 | Disputed facts marked in research.md | ☐ PASS / ☐ FAIL |

---

## Mixer Report (Paste Output)

```
placed: { ... }
silent (camera/muted): { ... }
voice XX.X LUFS | fx before trim XX.X -> trim X.X dB | fx sits XX.X LU under voice | master -> -14 LUFS
```

### Per-Second Loudness Table
```
0s:XX 1s:XX 2s:XX ... (FX LU under voice per second)
```
**No second where FX within 6 LU of voice except deliberate hits.**

---

## Issues Found

| ID | Timestamp | Description | Severity | Resolution |
|----|-----------|-------------|----------|------------|
|    |           |             |          |            |

---

## Sign-Off

- [ ] All gates PASS
- [ ] Issues resolved or documented
- [ ] Contact sheets reviewed
- [ ] Credits verified
- [ ] Master + share MP4 delivered
- [ ] Stems delivered
- [ ] `_ledger.md` updated

**QC Engineer:** _______________ **Date:** _______________

**Approved for Delivery:** ☐ YES / ☐ NO (revisions required)
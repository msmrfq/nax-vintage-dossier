# VintageDossier Rendering Pipeline - Final Entrypoint Matrix

## Overview

This document provides a complete inventory of all rendering entrypoints in the VintageDossier codebase, their classification, and enforcement status.

---

## Entrypoint Classification Matrix

| # | Entrypoint | Platform | Classification | Enforcement | Status |
|---|------------|----------|----------------|-------------|--------|
| 1 | `00-setup/windows/render_standard.py` | Windows | **Production** (Short) | Mandatory | ✅ Active |
| 2 | `00-setup/tools/render_standard.sh` | Unix | **Production** (Short) | Mandatory | ✅ Active |
| 3 | `00-setup/windows/render_long.py` | Windows | **Production** (Long) | Mandatory | ✅ Active |
| 4 | `00-setup/tools/render_long.sh` | Unix | **Production** (Long) | Mandatory | ✅ Active |
| 5 | `00-setup/windows/bench_render.py` | Windows | **Benchmarking** | Optional | ✅ Active |
| 6 | `00-setup/tools/bench_render.sh` | Unix | **Benchmarking** | Optional | ✅ Active |
| 7 | `00-setup/windows/mux.py` | Windows | **Production** (Mux) | Mandatory | ✅ Active |
| 8 | `00-setup/tools/mux.sh` | Unix | **Production** (Mux) | Mandatory | ✅ Active |
| 9 | `00-setup/setup.ps1` | Windows | **Diagnostic/Setup** | Allowed | ⚠️ Documented |
| 10 | `00-setup/setup.sh` | Unix | **Diagnostic/Setup** | Allowed | ⚠️ Documented |
| 11 | `00-setup/tools/render_long.sh` (internal) | Unix | **Long-render Orchestration** | Internal | ✅ Active |

---

## Detailed Classification

### Production Entrypoints (Mandatory)

These are the **only** approved paths for production rendering. Skills and documentation must reference these.

#### Short Render (< 2 minutes)
| Platform | Command | Purpose |
|----------|---------|---------|
| Windows | `python 00-setup/windows/render_standard.py <CompId> <out.mp4> [options]` | Production short render |
| Unix | `bash 00-setup/tools/render_standard.sh <CompId> <out.mp4> [options]` | Production short render |

**Features:**
- Loads shared config via `config_loader.py`
- Validates job contract against `render_job.schema.json`
- Generates remotion args via `get_remotion_render_args()`
- Validates output with ffprobe (resolution, FPS, duration ±1 frame)
- Cleans up partial output on failure
- Returns nonzero on any failure

#### Long Render (≥ 2 minutes, chunked)
| Platform | Command | Purpose |
|----------|---------|---------|
| Windows | `python 00-setup/windows/render_long.py <CompId> <out.mp4> <mix.wav> [options]` | Production long render |
| Unix | `bash 00-setup/tools/render_long.sh <CompId> <out.mp4> <mix.wav> [options]` | Production long render |

**Features:**
- Chunked rendering (configurable chunk duration)
- SHA-256 fingerprint-based chunk reuse
- Atomic manifest writes
- Corrupt/stale chunk detection and rerender
- Concatenation + mux with duration contract

#### Mux (Audio/Video Combination)
| Platform | Command | Purpose |
|----------|---------|---------|
| Windows | `python 00-setup/windows/mux.py <muted.mp4> <mix.wav> <out.mp4> [share_crf]` | Production mux |
| Unix | `bash 00-setup/tools/mux.sh <muted.mp4> <mix.wav> <out.mp4> [share_crf]` | Production mux |

**Features:**
- Strict duration contract (1 frame tolerance @ 30fps)
- Pre-mux validation (streams, resolution, FPS, sample rate)
- Atomic mux: temp → validate → atomic move
- No `-shortest` flag
- Share version generation
- EBU R128 loudness verification

---

## Benchmarking Entrypoints (Optional)

| Platform | Command | Purpose |
|----------|---------|---------|
| Windows | `python 00-setup/windows/bench_render.py <CompId> [options]` | Performance measurement |
| Unix | `bash 00-setup/tools/bench_render.sh <CompId> [options]` | Performance measurement |

**Features:**
- Uses shared `config_loader` and `get_remotion_render_args`
- Tests native scale + 0.5x + 1.0x (deduplicated)
- Records actual resolved settings per scale
- JSON output with timestamps, platform, PRO multiplier (labeled ESTIMATED)
- Nonzero exit on any scale failure

---

## Diagnostic/Setup Entrypoints (Allowed, Documented)

| Entrypoint | Platform | Purpose | Reason |
|------------|----------|---------|--------|
| `00-setup/setup.ps1` | Windows | Setup verification self-test | One-time setup validation |
| `00-setup/setup.sh` | Unix | Setup verification self-test | One-time setup validation |

**Note**: These use raw `npx remotion render` for a one-time SelfTest composition verification during initial setup. They are **not** used for production rendering.

---

## Documentation/Reference (Allowed, Documented)

The following contain raw `npx remotion render` calls for reference/documentation purposes only:

| File | Context |
|------|---------|
| `docs/*.md` | Reference documentation and examples |
| `02-videos/_example-falklands-1982/README.md` | Educational example |
| `docs/WORKFLOW_GUIDE.md` | Workflow documentation |
| `docs/TROUBLESHOOTING.md` | Troubleshooting examples |
| `docs/BASELINE_TEST_REPORT.md` | Historical test results |
| `docs/TEST_REPORT.md` | Test documentation |

---

## Skills Enforcement

Both active skills have been updated to use approved wrappers:

| Skill | Short Render | Long Render | Mux |
|-------|--------------|-------------|-----|
| `.opencode/skills/dossier-pipeline/SKILL.md` | `render_standard.py` | `render_long.py` | `mux.py` |
| `.claude/skills/dossier-pipeline/SKILL.md` | `render_standard.sh` | `render_long.sh` | `mux.sh` |

**Verification**: `tests/test_render_entrypoints.py` confirms no raw `npx remotion render` in production sections.

---

## Entrypoint Contracts

### render_standard.py / render_standard.sh

**Required Arguments:**
- `comp_id` - Composition ID
- `output_path` - Output video path (must end with `.mp4`)

**Optional Arguments:**
| Arg | Default | Description |
|-----|---------|-------------|
| `--profile` / `profile` | `local-standard` | Render profile |
| `--frames` / `frames` | Full composition | Frame range `start-end` |
| `--concurrency` / `concurrency` | From profile | Override concurrency (1-8) |
| `--crf` / `crf` | From quality tier | Override CRF (15-28) |
| `--scale` / `scale` | Calculated | Override scale (0.25-1.0) |
| `--quality` / `quality` | `master` | Quality tier |
| `--muted` / `muted` | `true` | Render muted |
| `--log-level` / `log_level` | `error` | Log level |
| `--skip-validation` / `--skip-validation` | `false` | Skip job contract validation |
| `--preflight` / `--preflight` | `false` | Print config and exit |

**Exit Codes (Windows):**
- `0` - Success
- `1` - General error
- `2` - Configuration error

**Exit Codes (Unix):**
- `0` - Success
- `1` - General error / Engine not found
- `2` - Configuration error
- `3` - Composition not found
- `4` - Render failed
- `5` - Output validation failed
- `6` - Job contract validation failed
- `7` - Invalid arguments

---

## Override Precedence (All Entrypoints)

1. **Explicit `--crf`** (highest)
2. **Explicit `--quality` tier**
3. **Profile default** (lowest)

---

## Validation Layers (All Production Entrypoints)

| Layer | Tool | Check |
|-------|------|-------|
| Config | `config_loader.py` | Schema validation, CRF bounds, profile existence |
| Job Contract | `render_job.schema.json` | jsonschema validation |
| Output | ffprobe | Resolution, FPS, duration (±1 frame), streams |
| Duration Contract | `mux_utils.py` | Frame-based tolerance (1 frame @ 30fps) |
| Atomicity | Temp files | Atomic moves, cleanup on failure |

---

## No Undocumented Bypasses

✅ **Verified**: All production rendering paths use approved wrappers
✅ **Verified**: Skills reference only approved wrappers
✅ **Verified**: Raw `npx remotion render` only in diagnostic/docs contexts
✅ **Verified**: No production code path bypasses validation layers

---

## Enforcement Mechanism

1. **Skills** - Updated to use wrapper commands exclusively
2. **Tests** - `test_render_entrypoints.py` verifies skills use approved wrappers
3. **Documentation** - All raw calls classified and documented
4. **Code Review** - Entrypoint audit in CI/CD (future)

---

## Cross-Platform Parity

| Feature | Windows | Unix | Status |
|---------|---------|------|--------|
| Config loading | `config_loader.py` | `config_loader.py` (via Python) | ✅ |
| Argument building | `get_remotion_render_args()` | `get_remotion_render_args()` | ✅ |
| Job validation | jsonschema (Python) | jsonschema (Python) | ✅ |
| Output validation | ffprobe (Python) | ffprobe (Python) | ✅ |
| Scale deduplication | Python `deduplicate_scales()` | Python `deduplicate_scales()` | ✅ |
| Override preservation | Dict copy/merge | Dict copy/merge | ✅ |
| Result schema | Identical JSON | Identical JSON | ✅ |
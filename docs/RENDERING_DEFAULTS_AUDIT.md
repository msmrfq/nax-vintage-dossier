# Rendering Defaults Audit Report

**Date:** 2026-12-12  
**Project:** VintageDossier-OpenCode  
**Target Environment:** Windows 11, Intel Core i7 12th-gen H, Iris Xe, 16 GB RAM

---

## Executive Summary

The repository already has a **canonical rendering configuration** in `system/rendering/` with correct defaults (720p, concurrency=1), but **active rendering entry points bypass it** and use hardcoded values or CPU-count fallbacks.

---

## Current Configuration State

### ✅ Already Correct (Canonical Config)
| File | Status |
|------|--------|
| `system/rendering/defaults.json` | 720p, concurrency=1, CRF 26/20/23 |
| `system/rendering/profiles.json` | local-standard (720p/1), local-1080p (1080p/1), ci-standard (720p/2) |
| `system/contracts/render_config.schema.json` | concurrency default=1, scale default=1.0 |

### ❌ Missing Implementation
| File | Issue |
|------|-------|
| `system/rendering/config_loader.py` | **Empty** - no loader implemented |
| `system/rendering/config_loader.py.template` | **Empty** |

---

## Active Rendering Entry Points with Issues

### Python Tools (Windows)
| File | Line | Issue |
|------|------|-------|
| `00-setup/windows/render_long.py` | 44-45 | `concurrency = os.cpu_count() or 2` |
| `00-setup/windows/bench_render.py` | 32 | `--concurrency={os.cpu_count() or 2}` |

### Python Tools (Unix)
| File | Line | Issue |
|------|------|-------|
| `00-setup/tools/render_long.sh` | 10 | `--concurrency=$(nproc)` |

### Setup Scripts
| File | Line | Issue |
|------|------|-------|
| `00-setup/setup.ps1` | 184 | `--concurrency=2` (hardcoded) |
| `00-setup/setup.sh` | 32 | `--concurrency=$(nproc 2>/dev/null \|\| echo 2)` |

### Documentation (Contradictory Active Defaults)
| File | Lines | Current Default |
|------|-------|-----------------|
| `docs/WORKFLOW_GUIDE.md` | 352 | `--concurrency=4` |
| `docs/WINDOWS_SETUP.md` | 105-106, 186 | `--concurrency=2`, `--concurrency=8` |
| `docs/ENGINE_GUIDE.md` | 290-291 | `--concurrency=4` |
| `docs/TROUBLESHOOTING.md` | 108, 114, 127, 262 | Various (4, 8, CPU cores) |
| `docs/SKILL_REFERENCE.md` | 75 | `--concurrency=4` |
| `docs/TEST_REPORT.md` | 130-131 | `--concurrency=4` |
| `docs/FINAL_REPORT.md` | 175-176 | concurrency=2 |
| `docs/BASELINE_TEST_REPORT.md` | 73-88 | `--concurrency=2` |

### Skills (Both OpenCode and Claude)
| File | Line | Issue |
|------|------|-------|
| `.opencode/skills/dossier-pipeline/SKILL.md` | 96 | `--concurrency=8` |
| `.claude/skills/dossier-pipeline/SKILL.md` | 41 | `--concurrency=$(nproc)` |

---

## Composition Dimensions

**Root.tsx** registers all compositions at **1920×1080** (correct - these are intrinsic dimensions).

**Required:** Use `--scale` for 720p output (1280/1920 = 0.6667), not changing composition dimensions.

---

## Configuration Precedence (Required)

1. Explicit CLI argument (`--concurrency`, `--scale`, `--crf`)
2. Explicit profile (`--profile local-1080p`)
3. Shared global profile (`local-standard` = 720p, concurrency=1)
4. Safe fallback only if config cannot load (error preferred over silent fallback)

---

## Required Changes Summary

| Phase | Action |
|-------|--------|
| **A** | Implement `config_loader.py` with profile loading, validation, and override precedence |
| **B** | Update `render_long.py`, `bench_render.py`, `render_long.sh` to use shared config |
| **C** | Update `setup.ps1`, `setup.sh` to use shared config |
| **D** | Update all documentation to use 720p + concurrency=1 as defaults |
| **E** | Update skills to reference shared config |
| **F** | Add preflight validation and output verification |
| **G** | Add automated tests |

---

## Acceptance Criteria

| ID | Criterion |
|-----|-----------|
| RENDER-001 | One canonical shared rendering configuration exists |
| RENDER-002 | Default output resolution is 1280 × 720 |
| RENDER-003 | Default concurrency is 1 |
| RENDER-004 | No active renderer falls back to CPU-core count |
| RENDER-005 | All active rendering entry points use shared defaults |
| RENDER-006 | Existing composition dimensions remain 1920×1080 |
| RENDER-007 | Explicit 1080p override works via `--profile local-1080p` |
| RENDER-008 | Explicit concurrency override works via `--concurrency N` |
| RENDER-009 | Chunked rendering inherits the same profile |
| RENDER-010 | Aspect-ratio validation works |
| RENDER-011 | Output metadata verified with FFprobe |
| RENDER-012 | Render configuration metadata recorded |
| RENDER-013 | Automated tests pass |
| RENDER-014 | Existing project tests remain green |
| RENDER-015 | Documentation has no contradictory active defaults |
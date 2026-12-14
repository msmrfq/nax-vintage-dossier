# Rendering Remediation Audit Report

**Project:** VintageDossier-OpenCode  
**Date:** 2026-12-12  
**Auditor:** Engineering Review  

---

## 1. All Rendering Entry Points Discovered

### Direct Remotion Invocations (Raw CLI)
| File/Location | Type | Uses Shared Config? |
|---------------|------|---------------------|
| `docs/WORKFLOW_GUIDE.md:354` | Documentation example | ❌ No (hardcoded `--concurrency=4`) |
| `docs/ENGINE_GUIDE.md:292` | Documentation example | ❌ No (hardcoded `--concurrency=4`) |
| `docs/BASELINE_TEST_REPORT.md:79` | Test command | ❌ No (hardcoded `--concurrency=2`) |
| `docs/BASELINE_TEST_REPORT.md:90` | Test command | ❌ No (hardcoded `--concurrency=4`) |
| `docs/WINDOWS_SETUP.md:109` | Setup verification | ❌ No (hardcoded `--concurrency=2`) |
| `docs/WINDOWS_SETUP.md:189` | Documentation example | ❌ No (recommends `--concurrency=8`) |
| `docs/TROUBLESHOOTING.md:110` | Troubleshooting example | ❌ No (hardcoded `--concurrency=2`) |
| `docs/TROUBLESHOOTING.md:116` | Troubleshooting example | ❌ No (hardcoded `--scale=0.5`) |
| `docs/SKILL_REFERENCE.md:77` | Skill documentation | ❌ No (hardcoded `--concurrency=4`) |
| `docs/TEST_REPORT.md:133` | Test report | ❌ No (hardcoded `--concurrency=4`) |
| `docs/TEST_REPORT.md:136` | Commented example | ❌ No (commented `--muted` only) |
| `docs/RENDERING_DEFAULTS_IMPLEMENTATION.md:108` | Implementation doc | ✅ Mentions shared config |
| `docs/RENDERING_DEFAULTS_IMPLEMENTATION.md:111` | Implementation doc | ❌ Hardcoded `--concurrency=4` |
| `.claude/skills/dossier-pipeline/SKILL.md:43` | Skill documentation | ❌ Hardcoded `--concurrency=$(nproc)` |
| `.opencode/skills/dossier-pipeline/SKILL.md:98` | Skill documentation | ❌ Hardcoded `--concurrency=8` |
| `02-videos/_example-falklands-1982/README.md:4` | Example project | ❌ No flags |
| `00-setup/tools/render_long.sh:33` | Unix chunked renderer | ❌ Uses `--concurrency=$(nproc)` |
| `00-setup/tools/bench_render.sh:3` | Unix benchmark | ❌ Direct remotion call |
| `00-setup/setup.sh:42` | Unix setup | ✅ Uses config_loader for concurrency |
| `00-setup/setup.ps1:189` | Windows setup | ✅ Uses config_loader for concurrency |
| `00-setup/windows/render_long.py:196` | Windows chunked renderer | ✅ Uses config_loader |
| `00-setup/windows/bench_render.py` | Windows benchmark | ✅ Uses config_loader |
| `00-setup/windows/mux.py` | Windows muxer | N/A (mux only) |
| `00-setup/tools/render_long.py` | Windows chunked renderer | ✅ Uses config_loader |
| `00-setup/windows/bench_render.py` | Windows benchmark | ✅ Uses config_loader |

### Python Wrapper Scripts (Using config_loader)
| Script | Uses config_loader? | Notes |
|--------|---------------------|-------|
| `00-setup/windows/render_long.py` | ✅ Yes | Uses `load_render_config`, `get_remotion_render_args` |
| `00-setup/windows/bench_render.py` | ✅ Yes | Uses `load_render_config`, `get_remotion_render_args` |
| `00-setup/windows/render_long.py` | ✅ Yes | New argparse interface with profile support |

### Shell Scripts (Partial config_loader usage)
| Script | Uses config_loader? | Issues |
|--------|---------------------|--------|
| `00-setup/tools/render_long.sh` | ⚠️ Partial | Loads config but **ignores CLI_OVERRIDES** (critical bug) |
| `00-setup/tools/bench_render.sh` | ❌ No | Direct remotion call, no config_loader |
| `00-setup/tools/bench_render.sh` | ❌ No | Direct remotion call with hardcoded scales |

### Setup Scripts
| Script | Uses config_loader? | Issues |
|--------|---------------------|--------|
| `00-setup/setup.ps1` | ✅ Yes | Gets concurrency from config_loader |
| `00-setup/setup.sh` | ✅ Yes | Gets concurrency from config_loader |

### Muxing Scripts
| Script | Uses config_loader? | Notes |
|--------|---------------------|-------|
| `00-setup/windows/mux.py` | N/A | Mux only, no render config needed |
| `00-setup/tools/mux.sh` | N/A | Unix equivalent |

---

## 2. Configuration Loading Analysis

### Current Implementation: `system/rendering/config_loader.py`

**Strengths:**
- Centralized configuration loading with profile support
- CLI override system with field mapping
- Profile resolution with fallback to `local-standard`
- Scale calculation from composition dimensions (1920x1080)
- JSON Schema validation (when jsonschema available)
- Preflight summary printing
- Remotion CLI argument generation

**Critical Defects Found:**

1. **Silent fallback to hardcoded defaults** (lines 149-163): When `defaults.json` or `profiles.json` missing, silently uses hardcoded defaults instead of failing with clear error.

2. **Silent profile fallback** (lines 84-86): Unknown profile names silently fall back to `local-standard` with only a WARNING to stderr.

3. **Silent schema validation skip** (lines 208-216): When required fields missing, validation is silently skipped instead of reporting missing fields.

4. **Missing required fields in profile configs**: Profiles don't include `composition_id`, `duration_frames` which are required by schema.

5. **Schema mismatch**: Schema expects flat `width`/`height` but config uses nested `resolution.width`/`resolution.height`.

5. **Quality tier resolution bug**: In `apply_cli_overrides` (line 123), `result["quality"]["crf"]` is set but `quality_tier` key doesn't exist in result - it modifies the quality dict but the tier name isn't stored.

6. **No validation of CLI override values**: Negative concurrency, invalid CRF ranges, etc. not checked.

7. **Hardcoded composition dimensions** (lines 185-186): Hardcoded 1920x1080 for scale calculation - should be configurable or derived from composition registry.

8. **Scale calculation uses hardcoded 1920x1080**: Assumes all compositions are 1920x1080 intrinsic.

---

## 3. Entry Points Using vs Bypassing Shared Loader

| Entry Point | Uses Shared Loader? | Bypass Method |
|-------------|---------------------|---------------|
| `00-setup/windows/render_long.py` | ✅ Yes | - |
| `00-setup/windows/bench_render.py` | ✅ Yes | - |
| `00-setup/windows/render_long.py` (new) | ✅ Yes | - |
| `00-setup/tools/render_long.sh` | ⚠️ Partial | CLI_OVERRIDES built but **not passed** to Python |
| `00-setup/tools/bench_render.sh` | ❌ No | Direct remotion call |
| `00-setup/tools/bench_render.sh` | ❌ No | Direct remotion call |
| `00-setup/setup.ps1` | ✅ Yes (concurrency only) | - |
| `00-setup/setup.sh` | ✅ Yes (concurrency only) | - |
| `00-setup/tools/render_long.py` | ✅ Yes | - |
| `00-setup/windows/bench_render.py` | ✅ Yes | - |
| Direct `npx remotion render` in docs | ❌ No | Hardcoded flags |
| Direct `npx remotion render` in skills | ❌ No | Hardcoded flags |
| Direct `npx remotion render` in setup scripts | ✅ Partial | Uses config_loader for concurrency only |

---

## 4. Configuration Precedence (Current Implementation)

**Intended (from code comments):**
1. CLI overrides (explicit arguments)
2. Explicit profile (`--profile`)
3. Global default profile (`local-standard`)
4. Hardcoded safe defaults (only if config files missing)

**Actual Behavior (Defects):**
1. CLI overrides applied correctly via `apply_cli_overrides`
2. Profile resolution works but **silently falls back** to `local-standard` for unknown profiles
3. Missing config files **silently fall back** to hardcoded defaults
4. Schema validation **silently skipped** when required fields missing
5. Quality tier resolution has a bug - `quality_tier` key not preserved
6. No validation of CLI override values (negative numbers, out-of-range)

---

## 5. Schema vs Configuration Structure Mismatch

### Schema (`render_config.schema.json`) - Flat Structure
```json
{
  "width": { "enum": [1280, 1920] },
  "height": { "enum": [720, 1080] },
  "fps": { "const": 30 },
  "concurrency": { "minimum": 1, "maximum": 8, "default": 1 }
}
```

### Actual Config Structure (Profiles/Defaults) - Nested Structure
```json
{
  "resolution": { "width": 1280, "height": 720 },
  "fps": 30,
  "concurrency": 1,
  "quality": { "preview_crf": 26, "master_crf": 20, "share_crf": 23 }
}
```

**Mismatch:** Schema expects flat `width`/`height` but config uses nested `resolution.width`/`resolution.height`. Validation will fail or pass incorrectly.

---

## 6. Windows vs Unix Implementation Differences

| Aspect | Windows (`render_long.py`) | Unix (`render_long.sh`) |
|--------|---------------------------|------------------------|
| Config loading | ✅ Full Python loader | ⚠️ Partial - CLI_OVERRIDES **ignored** |
| CLI parsing | ✅ argparse | ⚠️ Positional params only |
| Profile support | ✅ `--profile` arg | ✅ 5th positional param |
| Concurrency override | ✅ `--concurrency` | ✅ 6th positional |
| CRF override | ✅ `--crf` | ✅ 7th positional |
| Scale override | ✅ `--scale` | ✅ 8th positional |
| Quality override | ✅ `--quality` | ✅ 9th positional |
| Chunk seconds | ✅ `--chunk-seconds` | ✅ 4th positional |
| FPS | Hardcoded 30 | Hardcoded 30 |
| CLI overrides passed | ✅ Yes | ❌ **No - CLI_OVERRIDES ignored** |
| Chunk reuse validation | ❌ Size only | ❌ Size only |
| Mux command | `-shortest` (truncates) | `-shortest` (truncates) |
| Verification | ffprobe duration/size | ffprobe duration |

**Critical Unix Bug:** Line 24 in `render_long.sh` passes `cli_overrides={}` empty dict instead of `CLI_OVERRIDES` array.

---

## 7. Test Coverage Analysis

### Existing Tests (34 total passing)
| Test Suite | Tests | Coverage |
|------------|-------|----------|
| `test_contracts_and_gates.py` | 19 | Schema validation, gates, contracts |
| `test_state_machine.py` | 10 | Workflow state machine |
| `test_status_utils.py` | 5 | Status/ledger utilities |

### Missing Test Coverage (Critical Gaps)
| Area | Missing Tests |
|------|---------------|
| Config loader | Missing defaults, missing profiles, malformed JSON, unknown profile, invalid values, CLI override precedence, quality tier resolution, schema validation |
| Render entry points | Windows renderer config integration, Unix renderer config integration, chunk reuse validation, mux verification |
| Benchmark | Profile preservation, CLI override preservation, 720p default measurement |
| Chunk integrity | Stale chunk detection, missing chunk detection, config fingerprint mismatch |
| Muxing | Duration matching, short audio, long audio, missing audio, metadata verification |
| Precedence | Global default vs explicit profile vs CLI override combinations |

---

## 8. Exact Defects Identified

### Critical (Must Fix)
1. **Unix `render_long.sh` ignores CLI_OVERRIDES** - User overrides completely ignored
2. **Schema/Config structure mismatch** - Flat vs nested resolution
3. **Silent fallbacks** - Missing files, unknown profiles, missing required fields all silently fallback
4. **Quality tier resolution bug** - `quality_tier` not stored, CRF override precedence unclear
5. **Unix bench_render.sh doesn't use config_loader** - Direct remotion calls
6. **Chunk reuse validation missing** - Only checks file size, not render parameters
7. **Mux uses `-shortest`** - Can silently truncate video
8. **Documentation full of hardcoded concurrency=4/8 examples** - Contradicts new defaults

### High Priority
9. **Schema/config structure mismatch** - Flat vs nested resolution
9. **Quality tier resolution bug** - `quality_tier` not stored
10. **Hardcoded composition dimensions** (1920x1080) in scale calculation
11. **Missing chunk manifest/validation** - No fingerprint/reuse protection
11. **Missing FPS in config** - Hardcoded 30 in renderers
12. **Documentation contradictions** - Many examples use old defaults
13. **Bench render hardcodes `local-standard`** instead of using requested profile
14. **Setup scripts only get concurrency** - Don't use full config
15. **No chunk manifest/fingerprint** for stale chunk detection
16. **Mux `-shortest` truncates silently** - No duration verification

### Medium Priority
17. **Missing tests** for config loading, precedence, quality tiers, chunk integrity, mux verification
18. **bench_render.py hardcodes `local-standard`** in loop (line 113)
19. **No direct standard-render wrapper** - Users must invoke `npx remotion render` directly
19. **Scale calculation assumes 1920x1080** intrinsic dimensions
20. **No explicit duration contract** for audio/video muxing

---

## 9. Files Proposed for Modification

### Core Configuration (Phase B)
| File | Action |
|------|--------|
| `system/rendering/config_loader.py` | Fix silent fallbacks, add validation, fix quality tier, add CLI validation, fix schema validation |
| `system/rendering/defaults.json` | Verify completeness |
| `system/rendering/profiles.json` | Add missing required fields (composition_id, duration_frames) |
| `system/contracts/render_config.schema.json` | Fix to match nested resolution structure |

### Rendering Entry Points (Phase C)
| File | Action |
|------|--------|
| `00-setup/windows/render_long.py` | Use config FPS, chunk_seconds; add chunk manifest; improve verification |
| `00-setup/tools/render_long.sh` | **Fix CLI_OVERRIDES passing**; use Python loader for all config |
| `00-setup/windows/bench_render.py` | Fix hardcoded `local-standard` in loop; preserve profile |
| `00-setup/tools/bench_render.sh` | Rewrite to use config_loader |
| `00-setup/windows/render_long.py` (new argparse) | Add `--chunk-seconds` from config, verify output metadata |

### Chunk Integrity & Muxing (Phase D)
| File | Action |
|------|--------|
| `00-setup/windows/render_long.py` | Add chunk manifest with fingerprint; validate before reuse |
| `00-setup/tools/render_long.sh` | Same chunk manifest validation |
| `00-setup/windows/mux.py` | Remove `-shortest`; add duration verification; explicit policy |
| `00-setup/tools/mux.sh` | Same mux fixes |

### Benchmarking (Phase E)
| File | Action |
|------|--------|
| `00-setup/windows/bench_render.py` | Fix hardcoded profile; preserve CLI overrides; test requested profile |
| `00-setup/tools/bench_render.sh` | Rewrite to use config_loader |

### Setup & Tests (Phase F)
| File | Action |
|------|--------|
| `00-setup/setup.ps1` | Use full config for self-test (scale, CRF too) |
| `00-setup/setup.sh` | Use full config for self-test |
| `tests/` | Add unit tests for config_loader, precedence, quality, rendering, chunk integrity, muxing |
| `tests/` | Add integration test with synthetic composition |

### Documentation (Phase G)
| File | Action |
|------|--------|
| All docs in `docs/` | Update to 720p/concurrency=1 defaults |
| `.opencode/skills/dossier-pipeline/SKILL.md` | Update render commands |
| `.claude/skills/dossier-pipeline/SKILL.md` | Update render commands |
| `AGENTS.md`, `MASTER-PROMPT.md` | Review for consistency |

---

## 10. Summary

The configuration architecture exists but has **critical defects** that prevent the global rendering standard from being reliably enforced:

1. **Unix renderer completely ignores user overrides** (critical)
2. **Schema/config structure mismatch** prevents proper validation
3. **Silent fallbacks** mask configuration errors
4. **Quality tier resolution is broken**
5. **Chunk reuse has no integrity checking**
5. **Muxing can silently truncate** video
6. **Documentation contradicts** the new standard
7. **Test coverage has significant gaps**

The architecture is sound but the implementation has regressions that must be fixed before the global standard can be considered enforced.
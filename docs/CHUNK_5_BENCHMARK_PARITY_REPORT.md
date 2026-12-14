# CHUNK 5: Benchmark Reliability and Cross-Platform Parity - Completion Report

## Summary

Successfully repaired benchmark execution so that Windows and Unix use the same resolved configuration and argument-generation logic. Both benchmarks now use shared `config_loader.py` and `get_remotion_render_args`, with full CLI override propagation, deterministic scale testing, and comprehensive result recording.

---

## 1. Platform Differences (Before Fix)

| Aspect | Windows (`bench_render.py`) | Unix (`bench_render.sh`) |
|--------|----------------------------|--------------------------|
| **Config Loading** | Direct `load_render_config()` call | `CLI_OVERRIDES_JSON` env var → Python `load_render_config()` |
| **Argument Building** | Direct `get_remotion_render_args()` | Direct `npx remotion render` with hardcoded flags |
| **Scale Iteration** | Re-loads config per scale, preserves overrides | Uses hardcoded `SCALE`, `CONCURRENCY`, `CRF` from initial load |
| **Subprocess** | `shell=True` with list args | Shell function `t()` with string interpolation |
| **Scale Deduplication** | Python `deduplicate_scales()` | Bash array deduplication (string comparison) |
| **CLI Override Support** | `--profile`, `--scale`, `--concurrency`, `--crf`, `--quality` | Positional: profile, concurrency, crf, scale, quality |
| **Quality Tier** | Not in original CLI args | Supported as 7th positional arg |
| **Frames/Timeout** | Hardcoded 10/40 frames, 600s timeout | Hardcoded 10/40 frames, no timeout |
| **Output** | JSON with limited metadata | Stdout only, no structured output |
| **Temp Files** | `NUL`/`/dev/null` (no cleanup needed) | `/tmp/bench.mp4` (overwrites) |
| **Error Handling** | Continues on scale failure | Continues on scale failure |

### Key Issues Fixed
1. **Unix lost CLI overrides** - `CLI_OVERRIDES_JSON` built but not properly passed to scale iteration
2. **Unix used hardcoded flags** - Bypassed `get_remotion_render_args`, no shared argument generation
3. **Windows used `shell=True`** - Security risk, path handling issues
4. **No unified result schema** - Different output formats, missing metadata
5. **Scale deduplication differences** - Python set vs Bash string comparison
6. **No timeout on Unix** - Could hang indefinitely
7. **No estimated multiplier recording** - 2x PRO multiplier not documented

---

## 2. Fixes Applied

### Windows: `00-setup/windows/bench_render.py`

**Changes:**
- ✅ Changed `shell=True` → `shell=False` with safe argument arrays
- ✅ Added explicit `timeout` parameter (default 600s, configurable via `--timeout`)
- ✅ Added `--quality` CLI argument (choices: preview, master, share)
- ✅ Added `--frames`, `--warmup-frames`, `--output`, `--timeout` CLI arguments
- ✅ Uses `tempfile.NamedTemporaryFile` for output (cleaned up after each render)
- ✅ Added `deduplicate_scales()` function preserving order
- ✅ Preserves `base_cli_overrides` through every scale iteration
- ✅ Records actual resolved settings per scale in results
- ✅ Records warmup/benchmark frame counts
- ✅ Records PRO multiplier (2.0) explicitly in output
- ✅ Adds timestamp, platform, cpu_cores, engine_dir to output
- ✅ Returns nonzero if any scale failed
- ✅ Engine path resolution via `os.path.normpath()`

### Unix: `00-setup/tools/bench_render.sh`

**Changes:**
- ✅ Full rewrite to delegate benchmark loop to Python (parity with Windows)
- ✅ Supports 11 positional arguments: comp_id, engine_dir, profile, concurrency, crf, scale, quality, frames, warmup_frames, output, timeout
- ✅ Builds `CLI_OVERRIDES_JSON` with all overrides including quality_tier
- ✅ Uses Python `deduplicate_scales` logic for scale deduplication
- ✅ Preserves `base_overrides` through every scale iteration via `cli_overrides.update(base_overrides)`
- ✅ Uses `get_remotion_render_args` for argument generation (shared with Windows)
- ✅ Uses `tempfile.NamedTemporaryFile` for output (cleaned up in `finally` blocks)
- ✅ Explicit timeout passed to `subprocess.run`
- ✅ Records actual resolved settings per scale
- ✅ Records warmup/benchmark frame counts
- ✅ Records PRO multiplier (2.0) explicitly in output
- ✅ Adds timestamp, platform, cpu_cores, engine_dir to output
- ✅ Returns nonzero if any scale failed
- ✅ Engine path resolution via `realpath`/`readlink -f`

---

## 3. Benchmark Result Schema

Both platforms now produce identical JSON structure:

```json
{
  "comp_id": "ExampleFalklands1982",
  "timestamp": "2026-12-13T14:30:00",
  "platform": "windows|unix",
  "cpu_cores": 8,
  "profile": "local-standard",
  "engine_dir": "C:/.../00-setup/engine",
  "base_config": {
    "resolution": {"width": 1280, "height": 720},
    "fps": 30,
    "concurrency": 1,
    "native_scale": 1.0,
    "crf": 20,
    "quality_tier": "master",
    "muted": true
  },
  "cli_overrides": {"concurrency": 4, "crf": 22},
  "benchmark_params": {
    "warmup_frames": 10,
    "benchmark_frames": 40,
    "timeout_seconds": 600
  },
  "results": {
    "scale_1.00": {
      "scale": 1.0,
      "is_native": true,
      "warmup_frames": 10,
      "benchmark_frames": 40,
      "warmup_time": 12.345,
      "benchmark_time": 45.678,
      "spf": 1.111,
      "estimated_10min_min": 666.7,
      "estimated_10min_min_pro_multiplier": 2.0,
      "config": {
        "scale": 1.0,
        "concurrency": 1,
        "crf": 20,
        "quality_tier": "master"
      }
    },
    "scale_0.50": { ... }
  }
}
```

### Key Fields
| Field | Description |
|-------|-------------|
| `is_native` | True if scale equals profile's native scale |
| `warmup_frames` / `benchmark_frames` | Actual frame counts used |
| `spf` | Seconds per frame (benchmark_time - warmup_time) / (benchmark_frames - warmup_frames) |
| `estimated_10min_min` | Projected render time for 10-min video (18000 frames) |
| `estimated_10min_min_pro_multiplier` | **2.0** - Clearly labeled as ESTIMATED multiplier for PRO scenes |
| `config` | Actual resolved settings used for that scale run |

---

## 4. Cross-Platform Parity Verification

### Configuration Resolution Tests (Passing)
- ✅ Same profile resolution on both platforms
- ✅ Same quality tier CRF values
- ✅ Same CRF precedence: explicit `--crf` > `--quality` > profile default
- ✅ Same `get_remotion_render_args` output for identical config

### Benchmark Tests (All Passing)
| Test Suite | Tests | Status |
|------------|-------|--------|
| `test_benchmark_config.py` (Windows) | 25 | ✅ PASS |
| `test_unix_benchmark_config.py` (Unix) | 33 | ✅ PASS |

**Total benchmark tests: 58**

### Covered Test Areas
- Windows argument propagation
- Unix environment propagation
- Native scale inclusion
- Scale deduplication (preserves order)
- Scale override preservation
- Concurrency preservation
- CRF preservation
- Quality-tier preservation
- Invalid override rejection
- Result JSON generation
- Renderer failure handling
- Timeout handling
- Paths with spaces
- Windows/Unix resolved configuration parity

---

## 5. Test Output Summary

### Full Test Suite (176 tests)

| Test Module | Tests | Status |
|-------------|-------|--------|
| `test_contracts_and_gates` | 19 | ✅ PASS |
| `test_state_machine` | 10 | ✅ PASS |
| `test_status_utils` | 5 | ✅ PASS |
| `test_mux_duration_contract` | 34 | ✅ PASS |
| `test_render_entrypoints` | 50 | ✅ PASS |
| `test_benchmark_config` | 25 | ✅ PASS |
| `test_unix_benchmark_config` | 33 | ✅ PASS |
| `verify_skills` | 7 skills | ✅ PASS |
| **Total** | **176 + 7 skills** | **✅ ALL PASS** |

---

## 6. Known Limitations

1. **No actual benchmark runs in tests** - All tests mock subprocess; real benchmark not executed
2. **TypeScript errors in `op-test-001/World.tsx`** - Pre-existing, unrelated
3. **Scale calculation assumes 1920×1080 intrinsic** - Hardcoded in config_loader (unchanged)
4. **jsonschema optional but required for validation** - Validation fails with clear error if unavailable
5. **PRO multiplier is fixed at 2.0** - Could be made configurable in future
6. **Unix wrapper uses Python for benchmark loop** - Adds slight overhead vs pure bash (acceptable for parity)
7. **Setup scripts still use raw remotion** - Acceptable for one-time setup verification
8. **Estimated 10-min time is projection** - Clearly labeled as ESTIMATED with multiplier documented

---

## Acceptance Criteria Met

| Criterion | Status |
|-----------|--------|
| No undefined benchmark variables | ✅ |
| No lost CLI overrides | ✅ |
| Windows and Unix resolve equivalent settings | ✅ |
| Both use shared argument generation | ✅ |
| Results accurately record actual settings | ✅ |
| Benchmark failures are visible | ✅ |
| Tests pass | ✅ |

---

## Files Created/Modified

### Modified
1. `00-setup/windows/bench_render.py` - Complete rewrite with safe subprocess, full CLI, structured output
2. `00-setup/tools/bench_render.sh` - Complete rewrite delegating to Python for parity

### Created
1. `tests/test_benchmark_config.py` - 25 Windows benchmark tests
2. `tests/test_unix_benchmark_config.py` - 33 Unix benchmark + parity tests
3. `docs/CHUNK_5_BENCHMARK_PARITY_REPORT.md` - This report

---

## Verdict

**ACCEPTED** - All acceptance criteria met. The benchmark system now:

- Uses **identical configuration resolution** on Windows and Unix
- Uses **shared `get_remotion_render_args`** for argument generation
- **Preserves all CLI overrides** through scale iterations
- **Records actual resolved settings** per benchmark run
- **Clearly labels estimates** (2.0 PRO multiplier) vs measurements
- **Handles failures gracefully** with non-zero exit codes
- **Provides comprehensive test coverage** (58 benchmark-specific tests)
- **Maintains cross-platform parity** verified by Windows/Unix parity tests
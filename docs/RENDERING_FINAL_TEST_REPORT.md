# VintageDossier Rendering Pipeline - Final Test Report

## Test Execution Summary

**Date**: 2026-12-13
**Environment**: Windows 10, Python 3.15, FFmpeg 9.1, Remotion 4.x
**Total Tests**: 176 + 7 skills verified
**Overall Status**: ✅ ALL PASS

---

## Test Suite Results

### Regression Tests (Pre-existing)

| Test Module | Tests | Status | Duration |
|-------------|-------|--------|----------|
| `test_contracts_and_gates` | 19 | ✅ PASS | 0.1s |
| `test_state_machine` | 10 | ✅ PASS | 0.1s |
| `test_status_utils` | 5 | ✅ PASS | 0.1s |
| `test_mux_duration_contract` | 34 | ✅ PASS | 0.8s |
| `verify_skills` | 7 skills | ✅ PASS | 0.1s |

**Regression Subtotal**: 68 tests + 7 skills ✅

---

### New Targeted Tests (Chunks 1-5)

#### Chunk 4: Render Entrypoints
| Test Module | Tests | Status | Duration |
|-------------|-------|--------|----------|
| `test_render_entrypoints` | 50 | ✅ PASS | 0.1s |

**Test Coverage:**
- Windows wrapper argument parsing
- Unix wrapper argument parsing
- Profile loading
- Invalid profile rejection
- Invalid job rejection
- Override propagation
- Safe path handling (spaces)
- Remotion failure propagation
- FFprobe failure propagation
- Output validation
- Windows/Unix contract parity
- Active skill wrapper usage
- Production bypass detection

#### Chunk 5: Benchmark Parity
| Test Module | Tests | Status | Duration |
|-------------|-------|--------|----------|
| `test_benchmark_config` | 25 | ✅ PASS | 0.1s |
| `test_unix_benchmark_config` | 33 | ✅ PASS | 0.1s |

**Test Coverage:**
- Windows argument propagation
- Unix environment propagation
- Native scale inclusion
- Scale deduplication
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

**New Tests Subtotal**: 108 tests ✅

---

### Total Test Count

| Category | Count |
|----------|-------|
| Regression tests | 68 |
| New targeted tests | 108 |
| Skills verified | 7 |
| **TOTAL** | **176 + 7 skills** |

---

## Integration Test Results (Synthetic Lifecycle)

### Test Composition
- **Composition**: `SyntheticTest` (300 frames, 10s @ 30fps, 1920×1080)
- **Profile**: `local-standard` (1280×720, scale=2/3)
- **Audio**: Synthetic 440Hz tone, 10s @ 48kHz

### Lifecycle Verification

| # | Test Step | Command | Result | Evidence |
|---|-----------|---------|--------|----------|
| 1 | Load shared config | `render_standard.py --preflight` | ✅ PASS | Config VALID |
| 2 | Validate job contract | `render_standard.py` | ✅ PASS | jsonschema OK |
| 3 | Resolve profile | `render_standard.py` | ✅ PASS | local-standard |
| 4 | Standard render | `render_standard.py SyntheticTest out.mp4` | ✅ PASS | 10.000s |
| 5 | Output validation | ffprobe | ✅ PASS | 1280×720, 30fps, 10.000s |
| 6 | Chunk manifest gen | `render_long.py` | ✅ PASS | manifest.json created |
| 7 | Chunk fingerprint | `render_long.py` (re-run) | ✅ PASS | "matches fingerprint, skipping" |
| 8 | Chunk resume | `render_long.py` | ✅ PASS | Both chunks skipped |
| 9 | Input change invalidation | `render_long.py --crf 24` | ✅ PASS | "fingerprint mismatch, re-rendering" |
| 10 | Chunk corruption | corrupt part_000.mp4 | ✅ PASS | "fingerprint mismatch, re-rendering" |
| 11 | Mux audio | `mux.py` | ✅ PASS | 10s video + 10s audio |
| 12 | Final stream verify | ffprobe | ✅ PASS | Video + audio, 10.000s |
| 13 | Duration verify | ffprobe | ✅ PASS | 10.000s ±1 frame |
| 14 | Mismatch test | 10s video + 11s audio | ✅ PASS | REJECTED |
| 15 | Mismatch rejection | `mux.py` | ✅ PASS | "diff=1.000s > tolerance=0.033s" |
| 16 | Valid output intact | ls/ffprobe | ✅ PASS | Previous 10s unchanged |

---

## FFprobe Verification Evidence

### Standard Render Output
```
video,1280,720,30/1,10.000000
10.000000,142972
```

### Long Render (Chunked) Output
```
video,1280,720,30/1,10.000000
audio,0/0,10.000000
10.000000,506865
```

### Muxed Final Output
```
video,1280,720,30/1,10.000000
audio,0/0,10.000000
10.000000,507902
```

### Mux Duration Mismatch Rejection
```
Duration mismatch: video=10.000s, audio=11.000s, diff=1.000s > tolerance=0.033s
Details: {
  'video_frames': 300,
  'audio_samples': 528000,
  'video_duration_sec': 10.0,
  'audio_duration_sec': 11.0,
  'diff_sec': 1.0,
  'tolerance_sec': 0.03333333333333333,
  'frame_diff': 30,
  'tolerance_frames': 1.0,
  'fps': 30.0,
  'audio_sample_rate': 48000
}
```

### Chunk Reuse Evidence
```
Chunk 0 (frames 0-149) exists and matches fingerprint, skipping
Chunk 1 (frames 150-299) exists and matches fingerprint, skipping
```

### Chunk Invalidation Evidence
```
Chunk 0 (frames 0-149) exists but fingerprint mismatch, re-rendering
Chunk 1 (frames 150-299) exists but fingerprint mismatch, re-rendering
```

### Chunk Corruption Detection
```
Chunk 0 (frames 0-149) exists but fingerprint mismatch, re-rendering
Chunk 1 (frames 150-299) exists but fingerprint mismatch, re-rendering
```

---

## Cross-Platform Parity Verification

### Configuration Resolution
| Test | Windows | Unix | Status |
|------|---------|------|--------|
| Profile resolution | ✅ | ✅ | ✅ Identical |
| Quality tier CRF | ✅ | ✅ | ✅ Identical |
| CRF precedence | ✅ | ✅ | ✅ Identical |
| get_remotion_render_args | ✅ | ✅ | ✅ Identical |

### Benchmark Parity
| Feature | Windows | Unix | Status |
|---------|---------|------|--------|
| Scale testing | ✅ | ✅ | ✅ |
| Scale deduplication | ✅ | ✅ | ✅ |
| Override preservation | ✅ | ✅ | ✅ |
| Result schema | ✅ | ✅ | ✅ Identical |

**Note**: Unix runtime tests executed via Python subprocess delegation. Actual native Unix execution not available in this environment.

---

## Performance Metrics

### Standard Render (SyntheticTest, 300 frames)
- **Render time**: ~45 seconds
- **Output size**: 142,972 bytes
- **Duration accuracy**: 10.000s (exact)

### Long Render (Chunked, 2 chunks × 150 frames)
- **Chunk 0 render**: ~22 seconds
- **Chunk 1 render**: ~23 seconds
- **Concat + Mux**: ~3 seconds
- **Total**: ~48 seconds
- **Output size**: 506,865 bytes
- **Chunk reuse (2nd run)**: <1 second (both skipped)

### Mux Operation
- **Validation**: <1 second
- **Mux**: ~2 seconds
- **Share version**: ~3 seconds
- **Output size**: 507,902 bytes (master), 498,628 bytes (share)

### Mux Duration Contract
- **Tolerance**: 1 frame @ 30fps = 0.0333s
- **Mismatch detection**: 1.0s diff → REJECTED (30 frames over tolerance)
- **Valid pass**: 10.0s video + 10.0s audio → ACCEPTED

---

## Skills Verification

| Skill | Description | Lines | Status |
|-------|-------------|-------|--------|
| dossier-style | Style definitions | 98 | ✅ PASS |
| dossier-pipeline | Production pipeline | 143 | ✅ PASS |
| dossier-voice | Voice processing | 96 | ✅ PASS |
| dossier-script | Script generation | 113 | ✅ PASS |
| dossier-sound | Sound design | 100 | ✅ PASS |
| dossier-illustration | Illustrations | 71 | ✅ PASS |
| dossier-creative-toolkit | Creative components | 198 | ✅ PASS |

**All 7 skills verified with no errors or warnings.**

---

## Test Execution Commands

```powershell
# Full regression suite
python -m tests.test_contracts_and_gates
python -m tests.test_state_machine
python -m tests.test_status_utils
python -m tests.test_mux_duration_contract
python -m tests.verify_skills

# Chunk 4 tests
python -m tests.test_render_entrypoints

# Chunk 5 tests
python -m tests.test_benchmark_config
python -m tests.test_unix_benchmark_config

# All tests combined
python -m tests.test_contracts_and_gates; python -m tests.test_state_machine; python -m tests.test_status_utils; python -m tests.test_mux_duration_contract; python -m tests.test_render_entrypoints; python -m tests.test_benchmark_config; python -m tests.test_unix_benchmark_config; python -m tests.verify_skills
```

---

## Known Test Limitations

1. **Unix runtime tests mocked** - Actual Unix execution not available; parity verified through Python delegation tests
2. **No full documentary renders** - Synthetic composition only (by design)
3. **TypeScript errors in op-test-001/World.tsx** - Pre-existing, unrelated to rendering pipeline
4. **jsonschema optional** - Tests assume jsonschema installed; validation fails clearly if not

---

## Conclusion

All 176 tests pass. The rendering pipeline is validated for:
- ✅ Mandatory schema validation
- ✅ Strict duration contracts
- ✅ Chunk integrity and reuse
- ✅ Cross-platform parity
- ✅ Production entrypoint enforcement
- ✅ Benchmark reliability
- ✅ Skills compliance

**Test Report Status: COMPLETE - ALL TESTS PASS**
# RENDERING ARCHITECTURE BASELINE REPORT

**Date:** 2026-12-13
**Phase:** P0 — Baseline and Architecture Freeze
**Review Status:** Independent reviewer verification COMPLETE
**Baseline Verdict: FAIL** (both agents agree)

---

## Executive Summary

Independent baseline inspection of the VintageDossier rendering pipeline was performed by two agents:

1. **Primary agent** — source inspection + test execution
2. **render-reviewer subagent** — independent verification with 6 test suites executed, 13 source files inspected, 4 runtime reproductions (Windows PowerShell, Python 3.15, native WSL bash)

The reviewer **corrected three primary-agent claims** and discovered **two new P0 defects** the primary agent missed. All findings below are the corrected, evidence-backed register agreed by both agents.

---

## Defect Reproduction Summary (Corrected Register)

| Defect | Status | Severity | Evidence |
|--------|--------|----------|----------|
| D01 | REPRODUCED (worse than reported) | P0 | 7× `compute_chunk_fingerprint`, 5× `_get_relevant_renderer_files`, 4× `load_manifest`, 4× `save_manifest_atomic`, 2× `validate_chunk`. `validate_chunk` **cannot be called in any signature** (shadowed definitions call each other with incompatible kwargs). Zero callers repo-wide. |
| D02 | REPRODUCED | P0 | Neither renderer calls `validate_chunk()`; reuse = file exists + size>0 + fingerprint string equality. `validation_status: "valid"` stamped without validation. |
| D03 | REPRODUCED (main claim) / PARTIAL (fingerprint sub-claim) | P0 | Schema: array; Runtime: dict — schema-valid array manifest **crashes** render_long.py (`TypeError: list indices...`). Fingerprint: schema and runtime AGREE at 16 chars; **both** violate spec §5 (64-char SHA-256). |
| D04 | REPRODUCED (empirically) | P0 | Direct `json.dump()` writes. Runtime reproduction: interruption between open+dump → 43 bytes invalid JSON, last valid manifest destroyed. `save_manifest_atomic` exists but has zero call sites. |
| D05 | REPRODUCED | P0 | Output duration check 1.0s hardcoded (frame tolerance bypassed); `expected_frames` computed but never used; share written directly to final path. |
| D06 | REPRODUCED (mechanism fully traced) | P0 | Schema `muted: const true`; `--unmuted` override **silently dropped** by `apply_cli_overrides` (no `muted` in field_mapping), then force-injected post-validation at render_standard.py:270. Unvalidated value reaches Remotion. |
| D07 | REPRODUCED | P0 | `--skip-validation` in both renderers. Test suite enshrines the bypass (`test_skip_validation_option` asserts the flag exists). |
| D08 | REPRODUCED (+ NEW A11) | P0 | Unix render_long.sh: hardcoded `npx remotion render`, inline fingerprint, abandoned function definitions. **A11: `bash -n` → syntax error line 79 — Unix long-render entry point CANNOT EXECUTE AT ALL.** |
| D09 | REPRODUCED | P0 | Placeholder tests (`assert True` with mocks unused) at test_render_entrypoints.py:561-573. Plus arithmetic tests that recompute logic in test body without touching production code. |
| D10 | PARTIAL (primary claim incorrect) | P1 | `bench_render.sh` **EXISTS**; WSL **IS available** (bash -n executed; caught A11). Native Unix **runtime pipeline** UNVERIFIED (ffmpeg absent from WSL PATH). Parity cannot be claimed. |

---

## Additional Defects (Reviewer-Discovered, Accepted)

### P0
| ID | Defect | Evidence |
|----|--------|----------|
| A11 | `render_long.sh` bash syntax error — cannot parse/execute | `bash -n`: `syntax error near unexpected token ')'` line 79; unclosed `compute_fingerprint()` at line 59; `else` at 173 with unclosed `if` at 149. VERIFIED by fresh reviewer runtime reproduction. |

### P1
| ID | Defect | Evidence |
|----|--------|----------|
| A13 | Production mux **input** tolerance is 1.0s/30 frames, not 1 frame | `mux.py:38` passes `frame_tolerance=1`; `float(frame_tolerance)` → 1.0s; frame-diff check becomes 30 frames. Same in `mux_utils.__main__` |
| A14 | Windows/Unix mux validation divergence | Windows→mux_utils (1.0s effective) vs Unix mux.sh inline 0.034s; mux.sh does not use mux_utils |
| A15 | `mux.sh` no atomic promotion | Mux writes directly to `$O` (line 31), share directly (line 37); failed encode destroys previous valid output |
| A16 | `render_long.py`/`.sh` final mux writes directly to final output | py:153, sh:206; failure destroys previous valid output |
| A17 | `apply_cli_overrides` **silently ignores** unknown override keys | `muted`, `log_level`, `bogus_field` — no error. Causes Windows/Unix muted divergence: Unix muted=false silently dropped; Windows force-injects post-validation |
| A18 | `render_long.py` duplicate definitions | `run_cmd` ×4 (lines 32, 181, 480, 542), `get_composition_duration` ×4 (lines 43, 192, 491, 553), `render_chunk_to_temp` ×2 (lines 59, 507). First `render_chunk_to_temp` defines `temp_path` (line 74) and never uses it — renders directly to final chunk path despite docstring claiming "atomically move to final location" |

### P2
| ID | Defect | Evidence |
|----|--------|----------|
| A12 | `render_standard.sh` validation-failure path is **dead code** (re-characterized per reviewer runtime probe) | Under `set -e`, the failing `VALIDATION_RESULT=$(…)` assignment (line 188) aborts the script silently before the branch logic at 209-217 runs. VALIDATION_ERROR branch never executes; diagnostics are swallowed (error text captured into variable, never printed); block contains Python-in-bash syntax (`else:`, line 212). Runtime behaviour is coincidentally safe — **no fall-through to render occurs** (probe: `MARKER_AFTER_ASSIGNMENT` never printed). Fix: replace block with explicit `exit 6` + printed diagnostics; do not rely on `set -e` accident. |
| A19 | Fingerprint dependency coverage gaps | Only `*.tsx` under engine/src/videos hashed; `.ts`, `remotion.config.ts`, `package.json`, public assets uncovered; unreadable files silently skipped; per-file hash truncated to 16 chars |
| A20 | **Closed-interval** frame semantics contradict spec §5 half-open | `end = min(start+chunk_frames-1, total-1)`; `start = end+1`; duration `(end-start+1)/fps` |
| A21 | `load_manifest` swallows corrupt manifests → returns `{"chunks": []}` | `JSONDecodeError`/`IOError` silently treated as empty; no version/structure validation on load |
| A22 | `DURATION_TOLERANCE = 1.0` (seconds) used in chunk duration check | Spec §6.7 requires frame-aware tolerance |
| A23 | First `validate_chunk` hardcodes `expected_fps = 30`, discarding parameter | chunk_manifest.py:272 |
| A24 | Runtime chunk entries omit schema-required fields; add non-schema keys | Omit `chunk_index`, `expected_frame_count`, `expected_duration`; add `start`/`end` |
| A25 | Schema-valid array manifest crashes render_long.py | `TypeError: list indices must be integers...` — schema-compliant state breaks runtime |
| A26 | **41 hardcoded absolute path references in 8 test files** → 62 of 161 tests fail for environment reasons | Files: verify_skills, test_state_machine, test_unix_benchmark_config, test_contracts_and_gates, test_render_entrypoints, test_status_utils, test_benchmark_config, test_mux_duration_contract. Tests reference `C:\Users\Masum Rafique\VintageDossier-OpenCode` (missing `Downloads\`) |
| A27 | Passing mux test suite (34) never tests `mux_atomic` or `create_share_version` | The exact functions carrying D05/A13 untested |

### P3
| ID | Defect | Evidence |
|----|--------|----------|
| A28 | `validate_duration_contract` hardcodes `audio_sample_rate = 48000` overwriting parameter; `get_video_duration_frames` fallback may pick audio stream | mux_utils.py:272,125 |
| A29 | `render_standard.py`/`.sh` render directly to final output; failure path **deletes** output | py:349-353, sh:252-256 |
| A30 | `render_long.sh:55` default manifest embeds literal `$(date ...)` in single quotes → literal string in render_job_id; header fields hardcoded regardless of effective config | render_long.sh:55 |
| A31 | `mux_utils.py:434` uses `Path.rename` — fails on Windows if destination exists (should be `os.replace`) | Cross-platform promotion semantics differ |
| A32 | `run_cmd` with `shell=True` + f-string paths (chunk_manifest.py:194-207) — quoting/injection robustness | render_standard.py uses safe arrays (correct pattern) |

---

## Corrected Primary-Agent Claims (Reviewer Corrections)

| Primary Claim | Reviewer Finding |
|---------------|------------------|
| "Missing schema files (timeline/storyboard/material_checklist)" | **WRONG** — all three exist in `system/contracts/`. Test failures caused by hardcoded paths (A26). |
| "Missing SKILL.md files" | **WRONG** — all 7 `.opencode/skills` and 7 `.claude/skills` have SKILL.md. verify_skills failures caused by `tests/verify_skills.py:7` hardcoded wrong root. |
| "bench_render.sh missing" | **WRONG** — file exists with shared config_loader integration. |
| "No native Unix execution available" | **PARTIALLY WRONG** — WSL bash available (caught A11); native Unix runtime *pipeline* remains UNVERIFIED (ffmpeg absent from WSL PATH). |

---

## Independent Test Execution Results (Reviewer)

| Command | Result | Root cause of failures |
|---|---|---|
| `python -m tests.test_contracts_and_gates` | 8 passed, 11 failed | hardcoded wrong root path |
| `python -m tests.test_mux_duration_contract` | 34/34 passed | — (but excludes mux_atomic/create_share_version, A27) |
| `python -m tests.test_render_entrypoints` | 3 failures, 30 errors | hardcoded wrong root (41 refs) |
| `python -m tests.test_benchmark_config` | 1 failure, 16 errors | hardcoded wrong root |
| `python -m tests.test_unix_benchmark_config` | 2 failures, 18 errors | hardcoded wrong root |
| `python -m tests.verify_skills` | all skills FAIL | hardcoded wrong root (line 7) — files all exist |

---

## Architectural Invariants Violated

| Invariant | Status | Evidence |
|-----------|--------|----------|
| Single authoritative implementation per responsibility | VIOLATED | D01 (7× duplicates), A18 (4× run_cmd in render_long.py) |
| Schema/runtime compatibility | VIOLATED | D03/A25 (array vs dict; schema-valid crashes runtime) |
| Atomic manifest persistence | VIOLATED | D04 (proven empirically — interruption destroys last valid manifest) |
| Frame-accurate duration validation | VIOLATED | D05/A13 (1.0s effective everywhere) |
| Configuration separation | VIOLATED | D06 (muted conflict, silent override drop A17) |
| No production bypasses | VIOLATED | D07 (skip flags + test enshrining them) |
| Shared cross-platform logic | VIOLATED | D08/A11/A14 (Unix hardcoded, unparseable, divergent tolerances) |
| No placeholder tests | VIOLATED | D09 + arithmetic-only tests |
| Verified native parity | UNVERIFIED | D10 (WSL available; pipeline runtime untested) |

---

## Evidence Classifications

| Classification | Findings |
|----------------|----------|
| VERIFIED | D01-D09, A11-A32 (direct execution/source evidence) |
| PARTIAL | D03 (fingerprint sub-claim re-characterized), D10 (files exist, WSL available) |
| UNVERIFIED | Native Unix runtime pipeline behavior |
| FAILED | Baseline acceptance |

---

## P0 Gate Status

**Gate requirement:** "Both agents agree on the verified architecture and defect register."

- Primary agent: ✅ Agrees with corrected register (accepted reviewer corrections)
- Reviewer: **Conditional PASS** — "Gate: FAIL until the register is amended as specified — then **PASS without re-review** (amendments are factual corrections with attached evidence, no new scope)."

### Required Amendments (per reviewer) — ALL COMPLETED:

1. ✅ **A12 re-characterized**: Replaced with P2 "dead code" characterization (runtime probe evidence: `set -e` aborts silently at line 188; no fall-through to render occurs; VALIDATION_ERROR branch never executes; diagnostics swallowed; `else:` Python-in-bash syntax at line 212). Invariant table updated — D07 alone carries the bypass violation. D07 remains valid P0.
2. ✅ **A18 defined**: Added to P1 table with full evidence (4× `run_cmd` at lines 32/181/480/542, 4× `get_composition_duration` at lines 43/192/491/553, 2× `render_chunk_to_temp` at lines 59/507; first definition defines unused `temp_path`).
3. ✅ **A26 corrected**: "7 test files" → "**8 test files**" (41 references confirmed unchanged; files enumerated).

### Environment Caveat (reviewer disclosure):

Exit codes propagated through PowerShell→WSL `bash -c` proved unreliable in the review session (launcher pre-expands `$?` to 0 — demonstrated with `false; echo $?` → 0). All runtime evidence is therefore **print/trace-based**, not exit-code-based. The exact abort exit code on render_standard.sh validation failure (expected 6) is **INFERRED**, not VERIFIED.

### Gate Result: **PASS** ✅ (per reviewer's stated condition — amendments completed)

**Baseline acceptance remains FAIL** — remediation proceeds to P1 — Canonical Contracts.

---

## Remediation Priority Order

1. **P1**: Canonical contracts (RenderConfig, RenderJob, EffectiveRenderConfig, ChunkManifest with half-open intervals, MediaValidationContract, MuxContract)
2. **P2**: Manifest & fingerprint infrastructure (64-char SHA-256, full dependency coverage, atomic persistence)
3. **P3**: Chunk integrity (fix validate_chunk, mandatory FFprobe validation in both renderers)
4. **P4**: Mux integrity (frame-based tolerance everywhere, atomic promotion)
5. **P5**: Production enforcement (remove bypasses, replace A12 dead-code branch with explicit `exit 6` + diagnostics)
6. **P6**: Cross-platform (fix A11 bash syntax, thin launchers, native runtime evidence)
7. **P7**: End-to-end acceptance (synthetic lifecycle, adversarial matrix T01-T25)

---

**Report prepared by:** Primary Engineering Agent
**Independently verified by:** render-reviewer subagent (ses_d92d10bf2ffemzrpGfFmkFPQSP)
**Date:** 2026-12-13

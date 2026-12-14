# P3 FINAL CLOSURE PACKET — REVISION 3

**Delivery ID:** P3-FINAL-CLOSURE-2026-12-14-R3
**Objective:** Close P3 (Chunk Integrity and Resumability) with a single shared production lifecycle.
**Status:** R2 independent review verdict **PASS** (all 16 criteria VERIFIED). Post-verdict hygiene fixes N-1/N-2 applied per the reviewer's prescribed corrections, with regression tests; confirmation requested.
**Review history:** R1 verdict FAIL (F-1, F-2 blocking) → corrected → R2 verdict **PASS** (N-1, N-2 non-blocking) → N-1/N-2 hygiene fixes applied (this revision).

---

## 0. R1 FINDINGS — DISPOSITION

| Finding | Severity | Disposition in R2 |
|---|---|---|
| **F-1** Post-render fingerprint mismatch crashes lifecycle; incremental re-render (H1→H2) can never promote | P1 BLOCKING | **FIXED** — three coordinated corrections (§1). Regression tests G1–G4. |
| **F-2** `resume_interrupted_chunk` never invoked by any entrypoint; `--resume` after mid-render crash FATALs | P1 BLOCKING | **FIXED** — 'rendering'-state handling wired INTO `evaluate_chunk_for_reuse`, so both entrypoints (Windows `execute_chunk`, Bash `evaluate` CLI) are safe with no extra call. Regression tests H1–H4 + CLI tests. |
| **F-3** v1→v2 migration broken (None validated_at; marker fingerprints; interval-convention inconsistency) | P3 non-blocking | **TRACKED** — located in `chunk_manifest.py` (P2 authority). Out of P3 scope per directive §1 ("Do not modify P0–P2 contracts unless a demonstrable P3 integration defect requires correction"). Recorded for P2 maintainers. |
| **F-4** `chunk_manifest.py:543` raises never-imported `ValidationError` (latent NameError) | P3 non-blocking | **TRACKED** — P2 file; fixing requires import-graph design decision (circular-import risk with chunk_validator). Recorded for P2 maintainers. |
| **F-5** No standalone duration probe | P3 | **ADDRESSED** — duration-equivalence documented in the fps/frame-count section of `chunk_validator.py` (`_probe_media` docstring block): CFR frame-count ±1 at verified fps ≡ duration within one frame period. |
| **F-6** Mux-stage spec §7 violations (1.0s tolerance, no temp-path promotion, directory enumeration, Windows/Bash divergence) | P3 — mux phase | **TRACKED for P4** — reviewer explicitly scoped these to the mux/overall-acceptance phase. Not touched (P4 unauthorized). |
| **F-7** CLI exit-code deviations (traceback + exit 1 for malformed config/manifest) | P3 | **FIXED** — `_cli_load_inputs` wraps config/dependency JSON parsing; malformed inputs now emit error-JSON + exit 2. Test added. |
| **F-8** `_parse_fps` returns 30.0 on unparseable metadata (fail-open) | P3 | **FIXED** — returns `(None, None, None)`; `_probe_media` fails the fps check closed with a diagnostic when frame-rate metadata is unparseable. |
| **O-1** Bash re-expresses execute_chunk's render→validate→promote sequence | observation | **ELIMINATED** — Bash post-render now calls the new shared `post-render` CLI subcommand; the sequence lives ONLY in `chunk_execution.finalize_render()`, used by both platforms. |

---

## 1. F-1 CORRECTION DETAIL (post-render lifecycle)

Root cause was three coordinated gaps; all three fixed:

**(a) Fingerprint refresh at re-render promotion.**
`chunk_execution.refresh_stored_fingerprint()` (new public helper) recomputes the
canonical fingerprint for the CURRENT inputs and updates the chunk record in-memory
before post-render validation. A freshly rendered chunk's identity IS the current
inputs. Persisted together with the valid promotion (single atomic write).

**(b) Post-render classification constrained to legal states.**
`chunk_execution.legal_post_render_failure_state(classified)` (new public helper):
from state 'rendering' the only legal failure targets are `invalid`/`corrupt`
(P2 `LEGAL_TRANSITIONS`). A `stale` classification post-render maps to `invalid`
with the classification carried in `details["classified"]` — never applied as a
transition.

**(c) `ChunkExecutionError` contract enforced for all transitions.**
New `_transition_or_raise()` / `_set_validated_or_raise()` wrappers translate P2
`ManifestError` into `ChunkExecutionError` everywhere. No raw `ManifestError`
escapes the lifecycle anymore.

**Sequence authority unified (also resolves O-1):** new `finalize_render(request,
renderer_ok, renderer_exit_code, renderer_error)` is the SINGLE post-render
pipeline: reload manifest (must be 'rendering', persisted pre-render) → refresh
fingerprint → `validate_chunk_media` → promote via `set_chunk_validated` OR
constrained-failure persist. `execute_chunk` (Windows path) calls it; the new CLI
`post-render` subcommand (Bash path) calls the same function. Both platforms now
execute byte-identical post-render logic.

## 2. F-2 CORRECTION DETAIL (interruption wiring)

`evaluate_chunk_for_reuse` now treats state `'rendering'` as an INTERRUPTED
render: canonical reset `rendering → pending` (legal per P2 table), atomic
persist, `ChunkDecision(action=RENDER, reason_code="resume_interrupted_rendering")`.

Because BOTH entrypoints call this function — Windows via `execute_chunk`, Bash
via the `evaluate` CLI — resumption is wired without any additional call site.
The previous `ChunkExecutionError("illegal state 'rendering'")` raise is gone;
unknown/bogus states still raise explicitly.

`resume_interrupted_chunk` remains the explicit semantic API and now delegates to
`execute_chunk` (documented idempotence).

---

## 3. EXACT CHANGED FILES (R1 → R2)

| File | Change |
|---|---|
| `system/rendering/chunk_execution.py` | `finalize_render()` + `refresh_stored_fingerprint()` + `legal_post_render_failure_state()` added; `execute_chunk` refactored onto `finalize_render`; 'rendering'-state recovery in `evaluate_chunk_for_reuse`; `_transition_or_raise`/`_set_validated_or_raise` contract wrappers; CLI `post-render` subcommand; CLI malformed-JSON error contract (F-7) |
| `system/rendering/chunk_validator.py` | `_parse_fps` fail-closed (F-8); fps check fails with diagnostic on unparseable `r_frame_rate`; duration-equivalence documentation (F-5) |
| `00-setup/tools/render_long.sh` | render-failure + post-render sections replaced by the single `post-render` CLI call (O-1 eliminated; F-1 fixed for Bash) |
| `00-setup/windows/render_long.py` | unchanged in R2 (already delegates to `execute_chunk`, which now contains the fix) |
| `tests/test_chunk_execution_p3.py` | +8 tests: G1 (H1→H2 incremental re-render promotes with refreshed fingerprint), G2 (stale→legal mapping), G3/G4 (finalize_render failure/state contracts), H1–H4 (interrupted-rendering through production path) |
| `tests/test_p3_cli_integration.py` | +7 tests: malformed-config exit-2 contract (F-7); CLI rendering-state resume (F-2, Bash path); post-render CLI pipeline — promote+refresh, renderer-failure persists invalid, corrupt-output never promotes, unknown chunk exit 2 |

---

## 4. REVIEWER-REQUIRED VERIFICATION EVIDENCE (RUNTIME)

| Required by R1 | Test | Result |
|---|---|---|
| Execute-chunk-to-completion with changed dependency hashes (H1→H2) asserting `promoted_valid=True`, reloaded state `valid`, refreshed fingerprint `== compute(H2)` | `test_g1_dependency_change_h1_to_h2_rerenders_and_promotes` | **PASS** |
| Post-render mismatch persists a *legal* failure state | `test_g2_post_render_stale_classification_persists_legal_state` + `test_g3_finalize_render_renderer_failure_persists_invalid` | **PASS** |
| Wire rendering-state handling into both entrypoints with production-path test | Windows path: `test_h1_execute_chunk_resumes_rendering_state_chunk`; Bash path: `TestCliInterruptedRenderResume::test_cli_rendering_state_returns_render_and_resets_to_pending` | **PASS** |

Additional runtime evidence (real subprocess CLI, real ffprobe, real FFmpeg media):

- `test_cli_post_render_promotes_and_refreshes_fingerprint` — changed-deps via the exact Bash CLI invocation: promotes, fingerprint == compute(H2), state valid after reload.
- `test_cli_post_render_renderer_failure_persists_invalid` — exit 1, state `invalid` persisted.
- `test_cli_post_render_corrupt_output_never_promotes` — zero-byte renderer output → exit 1, never valid.
- `test_h3_resume_with_garbage_output_from_interrupted_render` — garbage file from interrupted render replaced by validated re-render.
- `test_h4_resume_idempotent_after_successful_promotion` — second run reuses; renderer never invoked.

---

## 5. TEST COMMANDS AND RESULTS (R2)

All run from repo root with Python 3.15.3.

| Command | Result |
|---|---|
| `python -m pytest -q tests/test_contracts_p1.py` | 64 passed |
| `python -m pytest -q tests/test_chunk_infrastructure_p2.py` | 51 passed |
| `python -m pytest -q tests/test_chunk_validator_p3.py` | 24 passed |
| `python -m pytest -q tests/test_chunk_execution_p3.py` | 42 passed |
| `python -m pytest -q tests/test_p3_adversarial_production.py` | 13 passed, 1 skipped |
| `python -m pytest -q tests/test_p3_cli_integration.py` | 12 passed |
| `python -m pytest -q` | **382 passed, 1 skipped, 91 warnings** |
| `python -m py_compile system\rendering\chunk_execution.py system\rendering\chunk_validator.py 00-setup\windows\render_long.py` | exit 0 |
| `bash -n 00-setup/tools/render_long.sh` | exit 0 |

Skipped (1): `test_bash_entrypoint_syntax_valid` — WSL Windows-path limitation (unchanged, honestly reported). Warnings (91): pre-existing `datetime.utcnow()` deprecations in P1/P2 modules, out of P3 scope.

---

## 6. PRODUCTION CALL GRAPH (R2 — post-render unified)

```
Windows render_long.py main()                 Bash render_long.sh
  └─ execute_chunk(request, renderer)           └─ chunk_execution.py evaluate ...
       ├─ load_manifest (from disk)                  ├─ JSON decision: reuse → skip
       ├─ evaluate_chunk_for_reuse                   ├─ render → persist 'rendering'
       │    ├─ validate_manifest (P2)                ├─ Remotion (explicit arg array)
       │    ├─ state 'rendering' → reset pending     └─ chunk_execution.py post-render ...
       │    │     + persist + RENDER  (F-2)               └─ finalize_render(...)  ← SAME
       │    ├─ pending/stale/invalid/corrupt → RENDER
       │    ├─ valid → file checks → fingerprint     finalize_render (shared sequence):
       │    │     recompute → mismatch → stale→pending    ├─ reload manifest ('rendering')
       │    ├─ current validate_chunk_media (P3)          ├─ refresh_stored_fingerprint (F-1a)
       │    └─ fail → classify → valid→stale→pending      ├─ validate_chunk_media (P3)
       │         + persist (atomic)                       ├─ fail → legal_post_render_failure_state
       ├─ persist 'rendering' BEFORE renderer             │        (invalid/corrupt only, F-1b)
       ├─ renderer callback → RendererOutcome             │        → transition + atomic persist
       └─ finalize_render(...)  ← SAME SEQUENCE           └─ pass → set_chunk_validated
              (see right)                                        + atomic persist (F-1a promoted)
```

All transitions wrapped: `ManifestError` → `ChunkExecutionError` (F-1c). CLI
contracts: `evaluate` exit 0/2, `post-render` exit 0/1/2, malformed inputs →
error-JSON (F-7).

---

## 7. P3 ACCEPTANCE MATRIX (R2)

| ID | Criterion | Evidence |
|---|---|---|
| P3-01 | Single shared lifecycle implementation exists | chunk_execution.py; both entrypoints delegate; O-1 sequence duplication eliminated |
| P3-02 | No test-only copied production algorithm remains | `_production_reuse_decision` deleted; tests import production APIs |
| P3-03 | Windows entry point invokes shared lifecycle | `execute_chunk` import + runtime import test |
| P3-04 | Bash entry point invokes shared lifecycle | `evaluate` + `post-render` CLI calls; real subprocess tests |
| P3-05 | Full media reuse predicate is mandatory | evaluate enforces all conditions; tests A1–A11 |
| P3-06 | Corrupt matching-fingerprint media rejected | module + CLI + production-entrypoint tests (real ffprobe) |
| P3-07 | Valid matching media reused | A1 + C1 (renderer never invoked) |
| P3-08 | Recovery follows P2 state machine | B1/B2 + G2 + F-1b constraint; `LEGAL_TRANSITIONS` regression green |
| P3-09 | Recovery persists atomically | reload-verified in every recovery test; persistence failure raises (B3); F-1c contract |
| P3-10 | Post-render validation blocks invalid promotion | C3–C6, G3, corrupt-output CLI tests |
| P3-11 | Interrupted execution resumes safely | H1–H4 module + CLI resume tests; F-2 wired into both entrypoints |
| P3-12 | FPS, frame count, duration, resolution correct | validator tests + A5/A6/A7 + fail-closed fps (F-8) + duration equivalence documented (F-5) |
| P3-13 | P1/P2 regression suite remains green | 64 + 51 passed; canonical modules untouched in R2 |
| P3-14 | Full suite passes without excluded tests | 382 passed, 1 skipped (environmental, reported) |
| P3-15 | Native platform evidence accurately reported | Windows verified; native Unix UNVERIFIED (WSL limitation); CLI contract verified via real subprocess |
| P3-16 | Independent reviewer returns PASS | **PENDING — re-review requested** |

---

## 8. R2 REVIEW VERDICT AND POST-VERDICT HYGIENE (N-1/N-2)

### R2 verdict: PASS (render-reviewer, independent — all 16 criteria VERIFIED)

The reviewer's R2 report verified: F-1 fixed (all three sub-fixes, runtime evidence), F-2 fixed (both entrypoints wired, garbage-never-promoted), O-1 eliminated, F-5/F-8 addressed, F-3/F-4/F-6 correctly tracked as unreachable through the P3 production path, full suite reproduced exactly (382/1/91 at R2), static checks clean.

Two new NON-BLOCKING findings were prescribed for correction; both applied in R3:

| Finding | Fix applied (R3) | Verification |
|---|---|---|
| **N-1** Raw `ManifestError` traceback + exit 1 (not error-JSON + exit 2) on corrupt manifest, both CLI subcommands and Windows in-process path | `_load_manifest_or_raise()` wraps every `load_manifest` call in the lifecycle (`execute_chunk`, `finalize_render`) and the CLI `evaluate` handler; `post-render` inherits via `finalize_render`. Corrupt manifest → `ChunkExecutionError` → error-JSON + exit 2 | `test_i1` (execute_chunk), `test_i2` (evaluate schema-invalid dict), `test_i3` (finalize_render), `test_cli_corrupt_manifest_returns_exit_2_error_json` (BOTH subcommands via real subprocess, asserts exit 2 + JSON error + no traceback) |
| **N-2** `render_long.sh` finalize-failure diagnostics dead under `set -e` (unguarded command substitution) | `‖ { … }` guard added to the `post-render` invocation (mirrors the guarded `evaluate` call), with an explanatory comment | `bash -n` exit 0; native execution remains UNVERIFIED (WSL limitation, unchanged) — recorded under the existing platform limitation |

Also applied: Bash header comment corrected to accurately describe the adapter boundary (reviewer observation).

### R3 test results

| Command | Result |
|---|---|
| `python -m pytest -q` | **386 passed, 1 skipped, 91 warnings, 2 subtests passed** |
| `python -m py_compile system\rendering\chunk_execution.py system\rendering\chunk_validator.py 00-setup\windows\render_long.py` | exit 0 |
| `bash -n 00-setup/tools/render_long.sh` | exit 0 |

## 9. REMAINING TRACKED ITEMS (non-blocking for P3 closure)

1. **F-3** — v1→v2 manifest migration defects (`chunk_manifest.py`, P2 authority): None `validated_at` crash, marker fingerprints, `end_exclusive` interval inconsistency. Reviewer confirmed NOT reachable through the P3 production path (migrated chunks forced stale → always re-render → canonical refresh). Owner: P2 maintainers.
2. **F-4** — `chunk_manifest.py` `mark_chunk_for_rerender` latent NameError (never-imported `ValidationError`). Reviewer confirmed zero production callers. Owner: P2 maintainers.
3. **F-6** — Mux-stage spec §7 compliance (1.0s tolerance, no atomic promotion, directory enumeration, Windows/Bash divergence). **Blocking for P4 / overall acceptance, not for P3.** P4 unauthorized.
4. Native Unix `render_long.sh` end-to-end execution — UNVERIFIED (WSL limitation); CLI contract verified via real subprocess; parity must not be declared.
5. 91 pre-existing `datetime.utcnow()` deprecation warnings (P1/P2 scope).

## 10. FINAL STATUS

**P3 CLOSED — independent reviewer verdict PASS (R2), re-confirmed PASS for the R3 state after post-verdict hygiene N-1/N-2.**

R3 scoped confirmation (render-reviewer, independent): both hygiene fixes "implemented exactly as prescribed and proven by discriminating evidence" — real-subprocess CLI tests asserting exit 2 + error-JSON + no traceback, independent repro of the eliminated raw failure mode, guarded substitution verified under `set -euo pipefail`, full suite exactly matching the claim (386/1/91 + 2 subtests) with zero regressions.

- P3-01 … P3-15: VERIFIED by independent review.
- P3-16: PASS returned and re-confirmed by the independent read-only reviewer.
- Residual observations (reviewer-classified non-blocking, recorded for a future hygiene pass):
  - R3-OBS-1: `render_long.py` `--resume` bootstrap calls `load_manifest` directly — corrupt manifest there aborts loudly (fail-closed) with a raw traceback; recommend clean message or "start fresh" disposition in a future pass.
  - R3-OBS-2: `render_long.sh` `CHUNK_IDS_JSON` substitution unguarded under `set -e` on an edge path (fails closed, no custom diagnostic).
- Scope caveat (reviewer's own): this PASS covers P3 chunk integrity/resumability only. Overall project acceptance still requires mux-phase compliance (F-6 → P4), native Unix parity evidence, and P2-tracked F-3/F-4 corrections.

**P4 remains unauthorized until the user explicitly authorizes it.**
# RENDERING IMPLEMENTATION LOG

## DELIVERY_ID: P2-MANIFEST-FINGERPRINT-INFRASTRUCTURE-R2 (supersedes P2 original)

> **2026-12-14 — CORRECTIONS RECORD (F-P2-1..F-P2-5 from reviewer verification).**
> F-P2-1 (P1): `'valid'` removed from `LEGAL_TRANSITIONS["rendering"]` and
> explicitly rejected in `transition_chunk` — only `set_chunk_validated`
> (evidence-bearing) can set it; schema now conditionally requires
> `validated_at`+`validation_details` for `state=="valid"` (draft-07 if/then).
> Scope Note 3 of the original delivery was FALSE and is superseded:
> `'valid'` WAS reachable via bare transition before this correction.
> F-P2-2 (P1): fingerprint dependency coverage now includes `src/**/*.json`
> (timeline.json / geo.json drive rendered output); invalidation test added.
> F-P2-3 (P3, fixed early): non-UTF-8 manifests raise ManifestError.
> F-P2-4 (P3): original ImportError characterization was INACCURATE — the
> actual failure for `render_long.py` is `ModuleNotFoundError:
> contract_registry` (render_long.py:20 adds only `system/rendering`, never
> `system/contracts` — latent path defect P3 must fix); with contracts on
> path, `ImportError: cannot import name 'compute_chunk_fingerprint'` fires
> before any `DURATION_TOLERANCE` lookup. The declared boundary itself
> (broken-from-start, P3 rewrite) stands. F-P2-5 (P3, fixed early):
> `create_chunk_manifest` missing-field cases now raise ManifestError,
> never bare KeyError. F-P2-6 (P3): residual duplicates in declared-broken
> entry points remain P3 scope; AST check coverage of `00-setup/` lands
> with the P3 rewrite.

## DELIVERY_ID: P2-MANIFEST-FINGERPRINT-INFRASTRUCTURE (original)

**Date:** 2026-12-14
**Phase:** P2 — Manifest and Fingerprint Infrastructure
**Objective:** Single authoritative manifest/fingerprint implementations; versioned schema-validated manifests; atomic persistence; deterministic dependency-aware full SHA-256 fingerprints; explicit chunk state transitions; v1→v2 migration.

---

## Files Delivered

### New files
| File | Purpose |
|------|---------|
| `system/rendering/chunk_fingerprint.py` | Dependency-aware fingerprinting: `collect_renderer_dependency_hashes()` (covers engine `src/**/*.ts`+`*.tsx`, `remotion.config.ts`, `package.json`, ALL of `public/**`; fail-closed on unreadable files — A19) and `compute_chunk_fingerprint()` (FULL 64-char SHA-256 over canonical JSON of config + half-open frame interval + dependency snapshot — D03/A19). |
| `system/rendering/chunk_planner.py` | Deterministic half-open chunk planning (`plan_chunks`): frame ranges `[start, end_exclusive)`, exact coverage (sum of frame_count == duration_frames), remainder chunk, stable `part_NNN` ids. |
| `tests/test_chunk_infrastructure_p2.py` | 44 tests (round trip, atomicity, load semantics, migration, fingerprints T11/T12/T13, state machine, AST duplicate check). |

### Rewritten files
| File | Change |
|------|--------|
| `system/rendering/chunk_manifest.py` | **Complete rewrite (D01 eliminated)** — ONE authoritative implementation per operation: `create_chunk_manifest` (v2, schema-validated), `validate_manifest` + `validate_manifest_semantics` (contiguity, frame_count/duration consistency, id/filename stems), `load_manifest` (A21: missing→None, corrupt/invalid→ManifestError, never silent-empty), `migrate_manifest_v1_to_v2` (D03/T04: dict AND array v1 forms; intervals → half-open; every migrated chunk **stale** — v1 'valid' stamps never trusted; fingerprints recomputed when context provided, else deterministic migration marker), `save_manifest_atomic` (D04: validate → temp file in same dir → fsync → `os.replace` → prior manifest preserved on ANY failure, temp cleaned), `transition_chunk`/`set_chunk_validated` (explicit state machine: pending/rendering/valid/invalid/corrupt/stale with enforced transition table; 'valid' only from 'rendering' with validation evidence). Removed: duplicate definitions, `DURATION_TOLERANCE` (seconds — A22, replaced by frame-based semantics in P3 validator), `run_cmd`/ffprobe probing (P3 `chunk_validator` responsibility). |

---

## Defects Addressed

| Defect | Fix |
|--------|-----|
| **D01** (duplicate implementations) | chunk_manifest.py rewritten single-source; **AST-based duplicate-definition test** added (`TestNoDuplicateDefinitions`) asserting no duplicate top-level defs in `system/rendering/*.py` and `system/contracts/*.py`. |
| **D03** (schema/runtime mismatch) | v2 schema ↔ v2 runtime alignment: dict chunks, 64-char fingerprints, half-open intervals, chunk states; versioning + explicit migration. |
| **D04** (non-atomic writes) | Atomic persist with same-dir temp + fsync + os.replace; runtime tests prove prior valid manifest survives injected write-failure AND replace-failure; temp files cleaned. |
| **A19** (fingerprint coverage) | Dependencies: src TS/TSX + remotion.config.ts + package.json + public assets (44.6 MB tree measured; collected once per run); unreadable file → FingerprintError (fail closed, tested). |
| **A21** (silent corrupt swallow) | load_manifest raises ManifestError on corrupt JSON / schema-invalid content; only missing file → None. |
| **A22** (seconds tolerance in manifest) | Constant removed from manifest module; frame-based semantics deferred to P3 chunk validator. |
| **A24** (missing chunk fields) | v2 records carry chunk_index/start_frame/end_frame_exclusive/frame_count/expected_duration_sec/output_filename/fingerprint/state(+validated_at/validation_details). |
| **A25** (schema-valid array crashes runtime) | v1 array manifests migrate cleanly (tested), never crash. |
| **A31** (Path.rename Windows semantics) | `os.replace` used (atomic and correct on both platforms). |

## Adversarial matrix coverage (P2 scope)

| ID | Test | Result |
|----|------|--------|
| T04 | Unsupported manifest version → explicit rejection | ✅ test_unsupported_version_raises |
| T05 | Schema/runtime mismatch → v1 array migrates, v2 schema-invalid rejected | ✅ test_v1_array_migrated, test_schema_invalid_raises |
| T06 | Duplicate definitions → AST check fails | ✅ TestNoDuplicateDefinitions |
| T11 | Changed renderer source → fingerprint invalidated | ✅ test_source_change_invalidates |
| T12 | Changed relevant asset → fingerprint invalidated | ✅ test_asset_change_invalidates |
| T13 | Changed config (fps/crf/muted) → fingerprint invalidated | ✅ test_config_change_invalidates, test_frame_range_change_invalidates |
| T15 | Interrupted manifest write → prior valid state preserved | ✅ test_prior_manifest_survives_write_failure / test_prior_manifest_survives_replace_failure |

---

## Test Results

| Suite | Result |
|-------|--------|
| test_chunk_infrastructure_p2 (NEW, R2) | 51 passed (44 original + 7 correction tests) |
| test_contracts_p1 | 62 passed |
| test_render_entrypoints | 50 passed |
| test_contracts_and_gates | 19 passed |
| test_state_machine | 10 passed |
| test_status_utils | 5 passed |
| test_mux_duration_contract | 34 passed |
| test_benchmark_config | 25 passed |
| test_unix_benchmark_config | 33 passed |
| verify_skills | 7/7 PASS |
| **Total** | **289 tests + 7 skills, ALL PASS** |

---

## Scope Notes (for reviewer)

1. **render_long.py / render_long.sh are declared broken-from-start (reviewer OBS-1)** and were NOT touched in P2. Import failure mechanism (CORRECTED per F-P2-4): `render_long.py:20` inserts only `system/rendering` on sys.path — never `system/contracts` — so `from chunk_manifest import ...` fails with `ModuleNotFoundError: contract_registry`; with contracts on path, `ImportError: cannot import name 'compute_chunk_fingerprint'` fires (the new module re-exports fingerprinting from `chunk_fingerprint`, and `DURATION_TOLERANCE` was removed per A22). This is the accepted P3 boundary: P3 rewrites both renderers onto the new manifest/planner/validator stack with mandatory chunk media validation (D02) and must add `system/contracts` to their sys.path.
2. **Migration never auto-persists**: `load_manifest` returns migrated v2 in memory; the caller (P3 renderer) decides to persist — no surprising disk writes on load.
3. **'valid' state is unreachable by transition alone** (CORRECTED per F-P2-1 — the original claim here was false): `transition_chunk` rejects `'valid'` unconditionally; only `set_chunk_validated` (from 'rendering', with validated_at + validation_details, schema-enforced via if/then) can set it.
4. **Protected scope**: `02-videos/op-test-001` untouched; no renders or benchmarks executed (fingerprint runtime tests use synthetic temp engine trees only).

## Acceptance Criteria (P2)

| Criterion | Status |
|-----------|--------|
| Single authoritative implementations | DONE (D01 + AST test) |
| Versioned manifest (v2) | DONE |
| Schema validation on create/load/persist | DONE (fail closed) |
| Atomic persistence | DONE (runtime failure-injection tests) |
| Deterministic dependency-aware SHA-256 fingerprints (64-char) | DONE (T11/T12/T13 tests) |
| Explicit chunk state transitions | DONE (enforced transition table) |
| Manifest round trips pass independently | DONE (create→validate→save→load→equal) |
| Fingerprint invalidation tests pass independently | DONE |

---

## DELIVERY_ID: P1-CANONICAL-CONTRACTS-R2 (supersedes P1-CANONICAL-CONTRACTS)

> **2026-12-14 — CORRECTIONS RECORD (F-01..F-05 from reviewer verification).**
> This entry amends the original P1 delivery per the reviewer's findings.
> Corrections: F-01 (P0) — both `render_standard` wrappers migrated to the
> shared canonical job builder `build_job_for_execution` (v2 contract);
> F-02 — `EffectiveRenderConfig` deep-frozen (nested mutation raises TypeError);
> F-03 — unknown keys rejected at defaults/profile/project_config layers
> (silent strip removed); F-04 — `validate_render_job` now enforces semantic
> frame/duration consistency for external job dicts; F-05 — test-count table
> corrected below (original log's per-class counts were inaccurate; totals
> were correct). New tests: 62 in test_contracts_p1 (was 47; +15 correction
> tests). Full suite: **238 tests + 7 skills, ALL PASS**. F-06 (loader/resolver
> duplication) remains declared P3/P5 migration debt. F-07 (Windows path
> literals in existing tests) remains P6 scope; new tests use OS-neutral
> `Path` joins.

## DELIVERY_ID: P1-CANONICAL-CONTRACTS (original)

**Date:** 2026-12-13
**Phase:** P1 — Canonical Contracts
**Objective:** Define canonical, versioned rendering contracts with fail-closed validation; separate RenderConfig / RenderJob / EffectiveRenderConfig; enforce strict override rejection; fix D06 (mute policy) and A17 (silent override dropping) at the contract level.

---

## Objective

Re-establish the rendering configuration chain on canonical, schema-validated contracts:

```
GLOBAL DEFAULTS -> PROFILE -> PROJECT CONFIG (optional) -> JOB OVERRIDES -> VALIDATION -> EFFECTIVE CONFIG
```

---

## Files Delivered

### New files
| File | Purpose |
|------|---------|
| `system/contracts/media_validation.schema.json` | MediaValidationContract: structured result of validating one media file (video/audio/container) with per-check evidence |
| `system/contracts/contract_registry.py` | Single authoritative access point for schemas: central loading (cached), fail-closed Draft-07 validation, contract version registry |
| `system/rendering/config_resolver.py` | Resolution chain -> immutable `EffectiveRenderConfig`; rejects unknown overrides (A17); exact-rational scale resolution; CRF precedence; shared `get_remotion_render_args` |
| `system/rendering/render_job.py` | RenderJob build + contract validation; half-open frame semantics |
| `tests/test_contracts_p1.py` | 47 conformance tests for all P1 contracts |

### Modified files
| File | Change |
|------|--------|
| `system/contracts/render_config.schema.json` | **v2**: `muted` no longer `const: true` (job/output policy, D06); added `log_level`, `quality_tier` (resolved tier label), `composition_width/height`; `additionalProperties: false` everywhere; removed job metadata from required set |
| `system/contracts/render_job.schema.json` | **v2**: `frame_range` half-open (`start_frame`, `end_frame_exclusive`); permitted `overrides` object (crf, quality_tier, concurrency, scale, muted, log_level, chunk_seconds) with `additionalProperties: false`; optional carried `effective_render_config`; legacy `render_config` key REMOVED |
| `system/contracts/chunk_manifest.schema.json` | **v2**: `chunks` is a DICTIONARY keyed by chunk_id; fingerprints are FULL 64-char SHA-256 (`^[a-f0-9]{64}$`); half-open intervals (`start_frame`, `end_frame_exclusive`, `frame_count`); chunk states (pending/rendering/valid/invalid/corrupt/stale); `fingerprint_inputs.renderer_files` with 64-char hashes; created_at/updated_at; explicit `validation_details` |
| `system/rendering/config_loader.py` | **A17 fix**: `apply_cli_overrides` now REJECTS unknown override keys (fail closed); added `muted`/`log_level` to permitted set; dead code removed |
| `tests/test_render_entrypoints.py` | A26 fix (dynamic project root, 29 refs) + v2 job fixtures (half-open frame_range, effective_render_config) |
| `tests/test_benchmark_config.py`, `tests/test_unix_benchmark_config.py`, `tests/test_contracts_and_gates.py`, `tests/test_state_machine.py`, `tests/test_status_utils.py`, `tests/test_mux_duration_contract.py`, `tests/verify_skills.py` | A26 fix: dynamic project root detection (41 hardcoded paths eliminated repo-wide) |

---

## Defects Addressed (from baseline register)

| Defect | Fix |
|--------|-----|
| **D06** (muted const vs --unmuted) | `muted` removed as const from both schemas; resolved as job/output policy: config default (true) -> job override. `muted: false` now flows through resolution and argument generation. |
| **A17** (silent override dropping) | Both `config_loader.apply_cli_overrides` and `config_resolver.resolve_effective_config` reject unknown keys with explicit error listing permitted keys. |
| **D03** (schema/runtime manifest mismatch) | Schema v2 rewritten to match dict-based runtime representation; fingerprint pattern upgraded to 64-char; half-open interval fields (`end_frame_exclusive`, `frame_count`); v1 array manifests now fail validation. Producer integration lands in P2/P3. |
| **A19 partial** (fingerprint coverage) | `fingerprint_inputs.renderer_files` structure defined in manifest schema with 64-char hashes (implementation in P2). |
| **A20** (closed intervals) | All new contracts use half-open `[start, end_exclusive)` semantics. |
| **A24** (missing chunk fields) | v2 chunk records require `chunk_index`, `start_frame`, `end_frame_exclusive`, `frame_count`, `expected_duration_sec`, `output_filename`, `fingerprint`, `state`. |
| **A26** (41 hardcoded paths) | All 8 test files now derive project root dynamically; 62 environment-broken tests restored. |

---

## Test Results

### New P1 suite: `tests/test_contracts_p1.py` — **62 tests, ALL PASS** (47 original + 15 correction tests)

| Class | Tests | Coverage |
|-------|-------|----------|
| TestContractRegistry | 6 | schema loading, versions, fail-closed on unknown/missing, error paths |
| TestRenderConfigProducersConform | 4 | config_loader + resolver outputs validate against render_config contract; no job metadata |
| TestMutePolicy | 5 | D06: muted not const in schemas; override false honoured (config_loader + resolver); default true |
| TestUnknownOverrideRejection | 5 | A17: unknown keys rejected by both producers; permitted set == schema set; invalid values rejected |
| TestEffectiveRenderConfig | 13 | immutability (incl. NESTED, F-02), to_dict isolation, project-config/defaults unknown-key rejection (F-03), CRF precedence (3 levels), exact-rational scale, aspect mismatch, unknown profile, required fields, argument builder |
| TestRenderJobContract | 10 | build+validate, half-open semantics, default end, boundary rejections, legacy field rejection, unknown-key rejection, carried effective config |
| TestChunkManifestSchemaV2 | 5 | v2 validates, v1 array rejected, 16-char fingerprint rejected, invalid state rejected, frame_count semantics |
| TestMediaValidationContract | 3 | valid/invalid results conform, missing fields rejected |
| TestEntrypointJobProducerConformance | 5 | F-01: shared builder output validates against v2; both wrappers delegate to it (string-conformance); out-of-bounds rejected |
| TestRenderJobSemanticValidation | 6 | F-04: validate_render_job enforces frame/duration consistency on external dicts |

### Regression suite — ALL PASS

| Suite | Result |
|-------|--------|
| test_contracts_and_gates | 19 passed |
| test_state_machine | 10 passed |
| test_status_utils | 5 passed |
| test_mux_duration_contract | 34 passed |
| test_render_entrypoints | 50 passed |
| test_benchmark_config | 25 passed |
| test_unix_benchmark_config | 33 passed |
| verify_skills | 7/7 PASS |
| **Total (incl. P1 suite)** | **238 tests + 7 skills, ALL PASS** |

---

## Scope Notes (for reviewer)

1. **Producer integration boundary**: The P1 gate is "runtime producers and consumers conform to the contracts." The config-path producers (config_loader, config_resolver) now conform and are tested against the schema. The chunk-manifest PRODUCER (render_long.py) still writes v1-shaped state; its migration to the v2 manifest contract is P2/P3 scope per the phase plan. The v2 schema is structurally verified by tests (create/validate/reject paths).
2. **Legacy renderer compatibility**: Renderers still call `load_render_config`, which now rejects unknown overrides (A17 behaviour change: fail closed instead of silent drop). All renderer override keys in current use (concurrency, crf, scale, quality_tier) are within the permitted set; `--unmuted` now raises a clear configuration error instead of being silently dropped (this is the D06-correct behaviour).
3. **`render_long.py`/`render_long.sh`** are untouched in P1 (their rewrite is P2/P3/P5).
4. **Protected scope**: `02-videos/op-test-001` untouched. No documentary renders executed.

---

## Acceptance Criteria (P1)

| Criterion | Status |
|-----------|--------|
| RenderConfig contract defined, schema-validated, no job metadata | DONE |
| RenderJob contract with half-open frame ranges + permitted overrides | DONE |
| EffectiveRenderConfig immutable resolved configuration | DONE |
| ChunkManifest v2 (dict chunks, 64-char fingerprints, half-open, states) | DONE (schema + structural tests; producer migration in P2/P3) |
| ChunkRecord state machine defined (pending/rendering/valid/invalid/corrupt/stale) | DONE |
| MediaValidationContract with per-check evidence | DONE |
| MuxContract (frame-based tolerances; atomic promotion) | Deferred to P4 per phase plan (mux contract implementation) |
| Unknown overrides rejected (A17) | DONE |
| Mute is job policy, not global invariant (D06) | DONE |
| A26 resolved (dynamic project root, 41 refs) | DONE |

**MuxContract note:** The mux contract *schema* work lands in P4 (frame-aware duration validation, atomic promotion) per the phase plan; P1 establishes the contract registry mechanism it will use.

---

## Known Limitations

1. render_long.py / render_long.sh still produce v1-shaped manifests (P2/P3 migrate them).
2. `--skip-validation` bypass flags still exist in render_standard.py/.sh (P5 removes them).
3. Native Unix runtime parity remains UNVERIFIED (P6).
4. config_loader.load_render_config and config_resolver.resolve_effective_config coexist; P3/P5 will migrate renderers to the resolver as the single entry, after which loader-internal resolution can be reduced to delegation.

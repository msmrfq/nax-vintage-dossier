# Rendering Infrastructure Remediation — Canonical Engineering Specification

**Status:** Active engineering baseline  
**Applies to:** Rendering infrastructure and its Windows/Unix entry points in VintageDossier-OpenCode  
**Purpose:** Define the intended system behaviour and acceptance criteria. This file is a requirement source; it is not evidence that the implementation already satisfies the requirements.

## 1. Objective

Build a reliable, deterministic, resumable rendering pipeline in which Windows and Unix entry points use the same validated contracts and orchestration rules. A rendered chunk or final output may be reused or promoted only after its identity, media integrity and expected timeline properties have been independently validated.

The system must remain model-independent. AI agents may orchestrate engineering work, but the rendering architecture must not depend on a specific model, provider or AI client.

## 2. Authority and Change Control

- This document defines the approved rendering-remediation intent and acceptance baseline.
- The primary engineering agent may propose changes, but may not silently weaken or redefine requirements.
- Any change to scope, architecture, constraints or acceptance criteria must be explicitly raised with rationale, impact and alternatives, then approved by the user before the canonical baseline is changed.
- Historical reports, comments, previous agent responses and passing test summaries do not amend this specification.
- The reviewer checks implementation against this baseline and the explicitly approved amendments.
- If repository evidence or the current user instruction conflicts with this document, report the conflict and request a decision where needed; do not silently resolve it.

## 3. Protected Scope and Execution Constraints

- Do not modify `02-videos/op-test-001`. It is a historical failed production project and must remain untouched during this remediation.
- Preserve existing documentary projects, exports, historical reports and user assets.
- Do not run a full documentary render as an engineering test.
- A short synthetic integration render of approximately 10–30 seconds is permitted where it materially verifies the pipeline.
- Do not run expensive render benchmarks unless explicitly authorized.
- Preserve composition dimensions and aspect ratio; scale uniformly without cropping or stretching.
- Do not introduce automatic concurrency selection based on CPU count.
- Default rendering standard: 1280×720, 30 FPS, Remotion concurrency 1; preview/master/share CRF 26/20/23; audio sample rate 48 kHz; default chunk duration 60 seconds. Explicit validated overrides are allowed.
- Remediation must not add provider/model-specific code.

## 4. Required Architecture and Contracts

Separate stable environment configuration, per-run request and resolved execution settings:

- **RenderConfig:** validated stable environment defaults and profiles.
- **RenderJob:** one render request, including composition, frame range, mute policy and explicitly permitted overrides.
- **EffectiveRenderConfig:** immutable, validated settings resolved for one execution.
- **ChunkManifest:** versioned record of source identity, render configuration, chunk plan and chunk results.
- **ChunkRecord:** a uniquely identified chunk with exact frame interval, expected output properties, fingerprint and media validation status.
- **MediaValidationContract:** shared expected video/audio stream and metadata requirements.
- **MuxContract:** inputs, expected output timeline, stream requirements and promotion rules.

Resolve settings deterministically using the approved precedence: global defaults → selected profile → supported project configuration → explicit job overrides → final validation. Reject unknown or invalid fields. Do not silently substitute defaults when required configuration is missing or malformed.

The shared Python orchestration layer owns business rules, configuration resolution, fingerprints, chunk planning, manifest operations, media validation and mux validation. Windows and Unix scripts should be thin process/platform adapters; they must not implement divergent business logic.

## 5. Manifest and Fingerprint Integrity

- Use one canonical, versioned manifest schema and one runtime representation.
- Runtime serialization must validate against the schema before persistence.
- Avoid duplicate authoritative implementations of manifest, fingerprint, persistence or validation functions.
- Fingerprints must use full SHA-256 digests (64 hexadecimal characters) and cover every dependency that can affect rendered output, including relevant source files/assets, composition, frame interval and effective render configuration.
- Define frame intervals consistently as half-open ranges: `[start_frame, end_frame_exclusive)`.
- Manifest writes must be atomic: validate the complete new content, write a temporary file in the same directory, flush/sync where supported, then atomically replace. A failure must not destroy the last valid manifest.
- Manifest loading must validate version, structure, field types, uniqueness and internal consistency. Invalid manifests must not be trusted for reuse.

## 6. Chunk Reuse and Validation

A chunk must never be reused merely because a file exists, is non-empty or has a matching fingerprint.

Mandatory reuse sequence:
1. Validate manifest schema and version.
2. Recompute and compare the chunk fingerprint using current inputs.
3. Confirm expected file exists and is non-empty.
4. Probe the actual media with FFprobe.
5. Verify the required video stream exists.
6. Verify resolution, frame rate and codec/container expectations from the effective contract.
7. Verify frame count and duration against the exact expected frame interval using frame-aware tolerance.
8. Verify audio presence/absence according to the chunk's declared mute policy.
9. Reuse only if every mandatory check passes; otherwise invalidate and re-render.

Corrupt, truncated, partial, mismatched or unverifiable media must be rejected. Interrupted renders must not be registered as completed chunks.

## 7. Muxing and Final Output Promotion

- Use one shared media-validation contract for Windows and Unix.
- Validate input streams and input timelines before muxing.
- Validate output video and audio streams independently after muxing.
- Check actual output frame count/duration against the expected timeline using frame-aware tolerance; do not use a loose one-second tolerance.
- Validate audio duration and expected stream policy.
- Do not use `-shortest` as a substitute for timeline validation.
- Write mux output to a temporary path. Probe and validate the temporary output; atomically promote it to the final path only when the complete contract passes.
- A failed mux or validation must leave any previously valid final output intact.
- Master/share outputs must each be validated against their own expected contract before delivery.

## 8. Production Enforcement

- Production rendering entry points must invoke mandatory contract, job and effective-config validation.
- Remove user-facing production switches that bypass mandatory validation (including `--skip-validation`, if present).
- Missing schemas, validation dependencies or required contracts must fail closed in production mode.
- Test-only diagnostic modes must be clearly separated and must never be reachable as a production bypass.
- Every active entry point must be audited: standard render, long/chunked render, mux, setup/self-test and platform equivalents.
- No active path may bypass canonical configuration or media validation.

## 9. Cross-Platform Behaviour

Windows and Unix implementations must share the same semantics for:
- Configuration and override resolution.
- Job validation.
- Frame planning and interval boundaries.
- Fingerprint generation.
- Manifest schema and atomic persistence.
- Chunk reuse decisions.
- FFprobe media validation.
- Mux contract and final promotion.
- Error handling and exit codes.

Unit tests and mocked subprocess tests are useful but do not establish native parity. Native runtime evidence is required before claiming Windows/Unix parity. If the current environment cannot execute one platform, mark that platform UNVERIFIED.

## 10. Test and Verification Requirements

Tests must verify behaviour, not merely importability, syntax, a test name or a constant assertion. Replace placeholder assertions (for example, unconditional `assert True`) with tests that exercise the claimed failure paths.

The adversarial test matrix must include, at minimum:

1. Missing, malformed and unsupported configuration/schema.
2. Invalid render jobs and unsupported overrides.
3. Malformed, stale, wrong-version and internally inconsistent manifests.
4. Duplicate chunk IDs and overlapping or missing frame intervals.
5. Missing, zero-byte, truncated and corrupt chunk media.
6. Matching fingerprint but corrupt media.
7. Changed source, asset, composition, FPS, resolution or job settings.
8. Interrupted render and interrupted manifest persistence.
9. Interrupted mux and failed final promotion.
10. Missing video/audio streams and unexpected streams.
11. Wrong resolution, FPS, frame count and duration.
12. Mute-policy mismatch.
13. Production validation bypass attempts.
14. Windows/Unix divergence in resolution, frame planning, fingerprints, manifest operations and validation.
15. Successful end-to-end synthetic render → chunk validation/reuse → mux → final output validation.

Classify evidence as:
- Unit test.
- Mocked integration test.
- Native runtime test.
- Synthetic end-to-end test.

Test counts alone are not acceptance evidence. The reviewer must inspect critical test assertions and independently reproduce material behaviour where practical.

## 11. Acceptance Gates

The remediation is accepted only when:
- Canonical contracts and runtime representations agree.
- Manifest creation, serialization, validation, loading and atomic persistence are proven.
- Fingerprints are deterministic and dependency-complete.
- Every reuse candidate passes actual media validation.
- Mux inputs and outputs pass frame-aware timeline and stream validation.
- Final output promotion is atomic and failure-safe.
- Mandatory production validation cannot be bypassed.
- All active rendering entry points consume canonical configuration and shared validation.
- Critical adversarial failure cases are tested with meaningful assertions.
- Windows/Unix parity is verified natively or explicitly remains unverified (in which case parity cannot be declared accepted).
- Protected-scope integrity is confirmed.
- No blocking P0/P1 findings remain.

Allowed final outcomes:
- **ACCEPTED:** all mandatory acceptance gates have verified evidence.
- **ACCEPTED WITH EXPLICIT LIMITATIONS:** only where the user expressly accepts identified non-blocking limitations; do not use this to waive mandatory integrity gates.
- **NOT ACCEPTED:** any mandatory gate fails or remains unverified.
- **NEEDS DECISION:** an unresolved requirement or architectural conflict requires user direction.

## 12. Required Engineering Delivery Report

Every implementation phase must report:
- Scope and phase.
- Requirement IDs addressed.
- Files changed.
- Design and implementation decisions.
- Tests executed, exact commands and results.
- Native versus mocked evidence classification.
- Known failures, limitations and unverified behaviours.
- Any proposed change to this specification requiring user approval.

Do not mark a requirement VERIFIED on the basis of documentation, a test count, a source-code change or another agent's statement alone.
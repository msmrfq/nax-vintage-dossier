#!/usr/bin/env python3
"""
Vintage Dossier PRO - Chunk Execution Lifecycle (P3)

Single authoritative implementation of the chunk production lifecycle.

This module is the SOLE authority for:
- Chunk reuse decisions (fingerprint + state + media validation).
- Failure classification and canonical recovery state transitions.
- Atomic persistence of recovery state.
- Render scheduling decisions.
- Post-render fingerprint refresh, validation and valid-state promotion.

Platform entry points (Windows render_long.py, Bash render_long.sh) MUST call
these functions rather than reimplementing lifecycle logic.

Design constraints (P3 directive §2):
- Delegates manifest structure/state transitions/atomic persistence to
  chunk_manifest (P2 authority).
- Delegates media-integrity evidence to chunk_validator (P3 authority).
- Delegates fingerprint computation to chunk_fingerprint (P2 authority).
- Contains NO platform-specific shell syntax and NEVER invokes Remotion
  directly — the renderer is an injected callback (in-process) or an
  already-executed external result (CLI `post-render`).
"""

import sys as _sys
from pathlib import Path as _Path

# Import-path bootstrap: when this module is executed directly as a script
# (the Bash CLI path), the sibling canonical modules live in this directory
# and the P1 contracts live in ../contracts. Adding both paths is idempotent
# and harmless when the module is imported normally (tests, Windows entry).
_here = _Path(__file__).resolve().parent
_contracts = _here.parent / "contracts"
for _p in (str(_here), str(_contracts)):
    if _p not in _sys.path:
        _sys.path.insert(0, _p)

import subprocess
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from chunk_fingerprint import compute_chunk_fingerprint, FingerprintError
from chunk_manifest import (
    CHUNK_STATES,
    ManifestError,
    load_manifest,
    save_manifest_atomic,
    set_chunk_validated,
    transition_chunk,
    validate_manifest,
)
from chunk_validator import (
    ValidationError,
    ValidationResult,
    classify_chunk_failure,
    validate_chunk_media,
)


# ---------------------------------------------------------------------------
# Decision / result contracts
# ---------------------------------------------------------------------------

class Action(str, Enum):
    """Explicit chunk lifecycle actions. Unknown values are rejected."""
    REUSE = "reuse"
    RENDER = "render"
    FAIL = "fail"


@dataclass
class ChunkDecision:
    """Structured result of evaluate_chunk_for_reuse()."""
    action: Action
    chunk_id: str
    reason_code: str
    validation_result: Optional[ValidationResult] = None
    failure_state: Optional[str] = None
    manifest_persisted: bool = False
    render_required: bool = False
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "action": self.action.value,
            "chunk_id": self.chunk_id,
            "reason_code": self.reason_code,
            "passed": self.validation_result.passed if self.validation_result else None,
            "checks": self.validation_result.checks if self.validation_result else None,
            "failure_state": self.failure_state,
            "manifest_persisted": self.manifest_persisted,
            "render_required": self.render_required,
            "details": self.details,
        }


@dataclass
class ChunkExecutionRequest:
    """Inputs for execute_chunk(). Platform entry points build this."""
    chunk_dir: Path
    manifest_path: Path
    chunk_id: str
    effective_config: Dict[str, Any]
    dependency_hashes: List[Dict[str, str]]
    composition_id: str


@dataclass
class ChunkExecutionResult:
    """Structured result of execute_chunk() / finalize_render()."""
    ok: bool
    chunk_id: str
    action: Action
    reason_code: str
    reused: bool = False
    rendered: bool = False
    promoted_valid: bool = False
    validation_result: Optional[ValidationResult] = None
    manifest_persisted: bool = False
    details: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ok": self.ok,
            "chunk_id": self.chunk_id,
            "action": self.action.value,
            "reason_code": self.reason_code,
            "reused": self.reused,
            "rendered": self.rendered,
            "promoted_valid": self.promoted_valid,
            "passed": self.validation_result.passed if self.validation_result else None,
            "checks": self.validation_result.checks if self.validation_result else None,
            "manifest_persisted": self.manifest_persisted,
            "details": self.details,
        }


class ChunkExecutionError(Exception):
    """Raised when the lifecycle cannot complete (persistence failure, illegal
    state, renderer contract violation, illegal transition). Platform entry
    points translate this into a non-zero exit."""


class RendererOutcome:
    """Explicit renderer result. Construction validates the contract:
    success requires ok=True AND an existing non-empty output file."""

    def __init__(self, ok: bool, output_path: Optional[Path] = None,
                 stdout: str = "", stderr: str = "", exit_code: int = 0):
        self.ok = bool(ok)
        self.output_path = Path(output_path) if output_path else None
        self.stdout = stdout or ""
        self.stderr = stderr or ""
        self.exit_code = int(exit_code)

    def validate(self, expected_path: Optional[Path] = None) -> Optional[str]:
        """Return an error string if the outcome violates the renderer
        contract, else None. Expected output path (when provided) must exist
        and be non-empty for ok=True."""
        if not self.ok:
            return f"renderer reported failure (exit {self.exit_code}): {self.stderr.strip()[:500]}"
        target = self.output_path or expected_path
        if target is None:
            return "renderer reported success but provided no output path"
        if not target.exists():
            return f"renderer reported success but output file missing: {target}"
        if target.stat().st_size == 0:
            return f"renderer reported success but output file is empty: {target}"
        return None


# Renderer callback contract: (request, chunk_record) -> RendererOutcome
RendererCallable = Callable[[ChunkExecutionRequest, Dict[str, Any]], RendererOutcome]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_manifest_or_raise(manifest_path: Path) -> Optional[Dict[str, Any]]:
    """Load the manifest through P2; translate a corrupt/unreadable manifest
    into the ChunkExecutionError contract (reviewer N-1) so no raw
    ManifestError ever escapes the lifecycle or the CLI (which would print a
    traceback + exit 1 instead of the documented error-JSON + exit 2)."""
    try:
        return load_manifest(manifest_path)
    except ManifestError as exc:
        raise ChunkExecutionError(
            f"manifest corrupt or unreadable: {manifest_path}: {exc}"
        ) from exc


def _persist_or_raise(manifest: Dict[str, Any], manifest_path: Path,
                      chunk_id: str, stage: str) -> None:
    """Persist manifest atomically; raise ChunkExecutionError on failure so the
    caller never believes recovery succeeded when it did not."""
    try:
        save_manifest_atomic(manifest_path, manifest)
    except (ManifestError, OSError, ValueError) as exc:
        raise ChunkExecutionError(
            f"manifest persistence failed for chunk '{chunk_id}' during {stage}: {exc}"
        ) from exc


def _transition_or_raise(manifest: Dict[str, Any], chunk_id: str,
                         new_state: str, stage: str) -> Dict[str, Any]:
    """Canonical state transition; translate P2 ManifestError into the
    ChunkExecutionError contract so no raw ManifestError ever escapes the
    lifecycle (reviewer F-1c)."""
    try:
        return transition_chunk(manifest, chunk_id, new_state)
    except ManifestError as exc:
        raise ChunkExecutionError(
            f"illegal state transition for chunk '{chunk_id}' to '{new_state}' "
            f"during {stage}: {exc}"
        ) from exc


def _set_validated_or_raise(manifest: Dict[str, Any], chunk_id: str,
                            validation_details: Dict[str, Any]) -> None:
    """Evidence-bearing valid promotion; translate ManifestError."""
    try:
        set_chunk_validated(manifest, chunk_id, validation_details)
    except ManifestError as exc:
        raise ChunkExecutionError(
            f"valid-state promotion failed for chunk '{chunk_id}': {exc}"
        ) from exc


def _validate_fingerprint(manifest: Dict[str, Any], chunk_id: str,
                          effective_config: Dict[str, Any],
                          dependency_hashes: List[Dict[str, str]]) -> Tuple[bool, Optional[str]]:
    """Recompute the canonical fingerprint and compare with the manifest.
    Returns (matches, error_description)."""
    rec = manifest["chunks"][chunk_id]
    start = rec.get("start_frame")
    end_exclusive = rec.get("end_frame_exclusive")
    if start is None or end_exclusive is None:
        return False, "chunk record missing frame bounds"
    try:
        computed = compute_chunk_fingerprint(
            effective_config,
            manifest.get("composition_id", ""),
            start,
            end_exclusive - 1,  # canonical fingerprint uses inclusive end
            dependency_hashes=dependency_hashes,
        )
    except FingerprintError as exc:
        return False, f"fingerprint computation failed: {exc}"
    stored = rec.get("fingerprint")
    if stored != computed:
        return False, f"fingerprint mismatch: manifest={stored} computed={computed}"
    return True, None


def refresh_stored_fingerprint(manifest: Dict[str, Any], chunk_id: str,
                               effective_config: Dict[str, Any],
                               dependency_hashes: List[Dict[str, str]]) -> Optional[str]:
    """
    Recompute the canonical fingerprint for the CURRENT inputs and update the
    stored chunk record in-memory. Returns an error description or None.

    Used at re-render promotion (reviewer F-1a): a freshly rendered chunk's
    identity IS the current inputs. Without this refresh, an incremental
    re-render after an input change (H1 -> H2) could never pass post-render
    validation against the stale H1 fingerprint.
    """
    rec = manifest["chunks"][chunk_id]
    start = rec.get("start_frame")
    end_exclusive = rec.get("end_frame_exclusive")
    if start is None or end_exclusive is None:
        return "chunk record missing frame bounds"
    try:
        rec["fingerprint"] = compute_chunk_fingerprint(
            effective_config,
            manifest.get("composition_id", ""),
            start,
            end_exclusive - 1,
            dependency_hashes=dependency_hashes,
        )
    except FingerprintError as exc:
        return f"fingerprint computation failed: {exc}"
    return None


def legal_post_render_failure_state(classified: str) -> str:
    """
    Map a classified failure to a state LEGAL from 'rendering' (reviewer F-1b).

    P2 LEGAL_TRANSITIONS from 'rendering': {invalid, corrupt, pending}.
    'stale' is illegal from 'rendering' — a freshly rendered chunk whose media
    does not match is invalid media; the 'stale' classification is carried in
    diagnostics by the caller instead of as a state.
    """
    if classified in ("invalid", "corrupt"):
        return classified
    return "invalid"  # covers 'stale' and any unexpected classification


def _run_media_validation(chunk_dir: Path, manifest: Dict[str, Any],
                          chunk_id: str, effective_config: Dict[str, Any],
                          dependency_hashes: List[Dict[str, str]],
                          composition_id: str) -> ValidationResult:
    """Invoke the canonical validator; convert raised ValidationError into a
    failed ValidationResult so the caller always gets a structured result."""
    try:
        return validate_chunk_media(
            chunk_dir=chunk_dir,
            manifest=manifest,
            chunk_id=chunk_id,
            effective_config=effective_config,
            dependency_hashes=dependency_hashes,
        )
    except ValidationError as exc:
        return ValidationResult(
            chunk_id=chunk_id,
            file_path=Path(chunk_dir),
            passed=False,
            checks=[{"check": "validation_error", "passed": False, "message": str(exc)}],
            probed_at="",
        )


# ---------------------------------------------------------------------------
# 4.1 - Existing chunk evaluation (the authoritative reuse predicate)
# ---------------------------------------------------------------------------

def evaluate_chunk_for_reuse(
    *,
    chunk_dir: Path,
    manifest: Dict[str, Any],
    manifest_path: Path,
    chunk_id: str,
    effective_config: Dict[str, Any],
    dependency_hashes: List[Dict[str, str]],
    composition_id: str,
) -> ChunkDecision:
    """
    Authoritative reuse decision for one existing chunk.

    REUSE requires ALL of:
      manifest state == valid
      AND canonical fingerprint recomputation matches
      AND output file exists and is non-empty
      AND current validate_chunk_media() passes (ffprobe, streams, resolution,
      fps, frame count, duration tolerance, audio when expected).

    Any failure schedules a re-render through canonical P2 state transitions
    and persists the recovery state atomically.

    A chunk found in state 'rendering' is an INTERRUPTED render (reviewer
    F-2): its output, if any, is unvalidated and never trusted. The canonical
    reset rendering -> pending is applied and persisted; a render decision is
    returned. This makes resumption safe through the same entry point both
    platform adapters call.

    Raises ChunkExecutionError for unknown chunk IDs, invalid manifests,
    illegal states, or persistence failures.
    """
    # 1. Validate manifest through P2 (fail closed on schema violations).
    try:
        validate_manifest(manifest)
    except ManifestError as exc:
        raise ChunkExecutionError(f"manifest invalid for chunk '{chunk_id}': {exc}") from exc

    # 2. Locate chunk; reject unknown IDs explicitly.
    chunks = manifest.get("chunks", {})
    if not isinstance(chunks, dict) or chunk_id not in chunks:
        raise ChunkExecutionError(f"unknown chunk_id '{chunk_id}' in manifest")
    rec = chunks[chunk_id]

    # 3. Non-valid states always require rendering (no media-trust shortcut).
    state = rec.get("state")
    if state == "rendering":
        # Interrupted mid-render: reset canonically and re-enter the pipeline.
        # The re-render path always validates output before promotion, so a
        # partially written file can never be promoted.
        _transition_or_raise(manifest, chunk_id, "pending", "interrupted-render-reset")
        _persist_or_raise(manifest, manifest_path, chunk_id, "interrupted-render-reset")
        return ChunkDecision(
            action=Action.RENDER,
            chunk_id=chunk_id,
            reason_code="resume_interrupted_rendering",
            render_required=True,
            manifest_persisted=True,
            details={"state_before": "rendering"},
        )
    if state in ("pending", "stale", "invalid", "corrupt"):
        return ChunkDecision(
            action=Action.RENDER,
            chunk_id=chunk_id,
            reason_code=f"state_{state}",
            render_required=True,
            details={"state": state},
        )

    if state != "valid":
        raise ChunkExecutionError(
            f"chunk '{chunk_id}' has illegal state '{state}' (legal: {CHUNK_STATES})"
        )

    # 4. File existence and non-emptiness (cheap pre-checks before ffprobe).
    file_path = Path(chunk_dir) / rec["output_filename"]
    if not file_path.exists():
        return _schedule_rerender(
            manifest=manifest, manifest_path=manifest_path, chunk_id=chunk_id,
            failure_state="corrupt",
            reason_code="file_missing",
            validation=None,
            details={"file": str(file_path)},
        )
    if file_path.stat().st_size == 0:
        return _schedule_rerender(
            manifest=manifest, manifest_path=manifest_path, chunk_id=chunk_id,
            failure_state="corrupt",
            reason_code="file_empty",
            validation=None,
            details={"file": str(file_path)},
        )

    # 5. Canonical fingerprint recomputation (P2 authority).
    fp_ok, fp_error = _validate_fingerprint(manifest, chunk_id, effective_config, dependency_hashes)
    if not fp_ok:
        return _schedule_rerender(
            manifest=manifest, manifest_path=manifest_path, chunk_id=chunk_id,
            failure_state="stale",
            reason_code="fingerprint_mismatch",
            validation=None,
            details={"fingerprint_error": fp_error},
        )

    # 6. Current media validation (P3 validator authority). Historical
    # validated_at / stored evidence is NEVER sufficient.
    validation = _run_media_validation(
        chunk_dir, manifest, chunk_id, effective_config, dependency_hashes, composition_id
    )
    if validation.passed:
        return ChunkDecision(
            action=Action.REUSE,
            chunk_id=chunk_id,
            reason_code="revalidated_ok",
            validation_result=validation,
            render_required=False,
            details={"state": "valid"},
        )

    # 7. Current validation failed -> classify and recover.
    failure_state = classify_chunk_failure(validation)
    return _schedule_rerender(
        manifest=manifest, manifest_path=manifest_path, chunk_id=chunk_id,
        failure_state=failure_state,
        reason_code="media_validation_failed",
        validation=validation,
        details={"state_before": "valid"},
    )


def _schedule_rerender(
    *,
    manifest: Dict[str, Any],
    manifest_path: Path,
    chunk_id: str,
    failure_state: str,
    reason_code: str,
    validation: Optional[ValidationResult],
    details: Dict[str, Any],
) -> ChunkDecision:
    """
    Canonical recovery from any state to a render-required decision.

    Permitted transition paths (P2 LEGAL_TRANSITIONS):
      valid    -> stale -> pending
      stale    -> pending
      invalid  -> pending
      corrupt  -> pending
      pending  -> (no transition needed)

    NOTE: the classified failure state is carried in the returned
    ChunkDecision (failure_state field) and NOT written into the manifest —
    the P2 chunk_manifest schema is the authority for chunk-record shape and
    adding undeclared properties would violate that contract.
    """
    current = manifest["chunks"][chunk_id].get("state")

    if current == "pending":
        pass  # already scheduled
    elif current == "stale":
        _transition_or_raise(manifest, chunk_id, "pending", f"recovery({reason_code})")
    elif current in ("invalid", "corrupt"):
        _transition_or_raise(manifest, chunk_id, "pending", f"recovery({reason_code})")
    elif current == "valid":
        _transition_or_raise(manifest, chunk_id, "stale", f"recovery({reason_code})")
        _transition_or_raise(manifest, chunk_id, "pending", f"recovery({reason_code})")
    elif current == "rendering":
        _transition_or_raise(manifest, chunk_id, "pending", f"recovery({reason_code})")
    else:
        raise ChunkExecutionError(
            f"illegal recovery start state '{current}' for chunk '{chunk_id}'"
        )

    # Persist atomically; failure here raises and the caller must not proceed.
    _persist_or_raise(manifest, manifest_path, chunk_id, f"recovery({reason_code})")

    return ChunkDecision(
        action=Action.RENDER,
        chunk_id=chunk_id,
        reason_code=reason_code,
        validation_result=validation,
        failure_state=failure_state,
        manifest_persisted=True,
        render_required=True,
        details=details,
    )


# ---------------------------------------------------------------------------
# 4.3 - Shared post-render pipeline (Windows in-process AND Bash CLI)
# ---------------------------------------------------------------------------

def finalize_render(
    *,
    request: ChunkExecutionRequest,
    renderer_ok: bool,
    renderer_exit_code: int = 0,
    renderer_error: str = "",
) -> ChunkExecutionResult:
    """
    Shared post-render pipeline (single sequence authority for BOTH platforms):

      reload manifest (state must be 'rendering', persisted pre-render)
      -> refresh stored fingerprint to current inputs (F-1a)
      -> validate_chunk_media (P3 validator authority)
      -> fail  -> classify -> constrain to state legal from 'rendering' (F-1b)
                -> atomic persist -> structured failure
      -> pass  -> set_chunk_validated (evidence-bearing) -> atomic persist

    Raises ChunkExecutionError on unknown chunk, wrong state, persistence
    failure, or illegal transition (translated from P2 ManifestError).
    """
    # Reload from disk: the 'rendering' state was persisted pre-render, so the
    # on-disk manifest is authoritative even after an in-process crash window.
    manifest = _load_manifest_or_raise(request.manifest_path)
    if manifest is None:
        raise ChunkExecutionError(
            f"manifest not found or invalid: {request.manifest_path}"
        )
    chunks = manifest.get("chunks", {})
    if request.chunk_id not in chunks:
        raise ChunkExecutionError(f"unknown chunk_id '{request.chunk_id}' in manifest")
    rec = chunks[request.chunk_id]
    if rec.get("state") != "rendering":
        raise ChunkExecutionError(
            f"finalize_render requires state 'rendering' for chunk "
            f"'{request.chunk_id}' (current: {rec.get('state')!r})"
        )

    # Renderer failure: persist invalid, never promote.
    if not renderer_ok:
        _transition_or_raise(manifest, request.chunk_id, "invalid", "render-failure")
        _persist_or_raise(manifest, request.manifest_path, request.chunk_id, "render-failure")
        return ChunkExecutionResult(
            ok=False,
            chunk_id=request.chunk_id,
            action=Action.RENDER,
            reason_code="renderer_failed",
            rendered=True,
            manifest_persisted=True,
            details={"renderer_error": renderer_error,
                     "exit_code": renderer_exit_code},
        )

    # Fingerprint refresh (F-1a): the fresh chunk's identity IS the current
    # inputs. Persisted together with the promotion below.
    fp_error = refresh_stored_fingerprint(
        manifest, request.chunk_id, request.effective_config, request.dependency_hashes
    )
    if fp_error is not None:
        _transition_or_raise(manifest, request.chunk_id, "invalid", "fingerprint-refresh")
        _persist_or_raise(manifest, request.manifest_path, request.chunk_id, "fingerprint-refresh")
        return ChunkExecutionResult(
            ok=False,
            chunk_id=request.chunk_id,
            action=Action.RENDER,
            reason_code="fingerprint_refresh_failed",
            rendered=True,
            manifest_persisted=True,
            details={"fingerprint_error": fp_error},
        )

    # Post-render media validation (P3 validator authority).
    validation = _run_media_validation(
        request.chunk_dir, manifest, request.chunk_id,
        request.effective_config, request.dependency_hashes, request.composition_id,
    )
    if not validation.passed:
        classified = classify_chunk_failure(validation)
        transition_state = legal_post_render_failure_state(classified)
        _transition_or_raise(manifest, request.chunk_id, transition_state, "post-render-validation")
        _persist_or_raise(manifest, request.manifest_path, request.chunk_id, "post-render-validation")
        return ChunkExecutionResult(
            ok=False,
            chunk_id=request.chunk_id,
            action=Action.RENDER,
            reason_code="post_render_validation_failed",
            rendered=True,
            validation_result=validation,
            manifest_persisted=True,
            details={"failure_state": transition_state, "classified": classified},
        )

    # Promote to valid ONLY through set_chunk_validated (evidence-bearing).
    _set_validated_or_raise(manifest, request.chunk_id, {"checks": validation.checks})
    _persist_or_raise(manifest, request.manifest_path, request.chunk_id, "valid-promotion")

    return ChunkExecutionResult(
        ok=True,
        chunk_id=request.chunk_id,
        action=Action.RENDER,
        reason_code="rendered_and_validated",
        rendered=True,
        promoted_valid=True,
        validation_result=validation,
        manifest_persisted=True,
        details={},
    )


# ---------------------------------------------------------------------------
# 4.3 - Rendering execution with injected renderer callback
# ---------------------------------------------------------------------------

def execute_chunk(
    *,
    request: ChunkExecutionRequest,
    renderer: RendererCallable,
) -> ChunkExecutionResult:
    """
    Execute the full lifecycle for one chunk:

      evaluate -> (reuse | render) -> [persist rendering] -> [renderer]
               -> finalize_render (refresh fingerprint, validate, promote)

    The renderer callback MUST return a RendererOutcome. Success requires
    ok=True AND an existing non-empty output file.

    Reloads the manifest from disk first so interrupted runs never trust
    stale in-memory state (P3 directive §4.4). A chunk found in 'rendering'
    state is treated as an interrupted render and safely re-enters the
    pipeline (reviewer F-2).
    """
    # Always reload from disk: interrupted executions must not reuse memory.
    manifest = _load_manifest_or_raise(request.manifest_path)
    if manifest is None:
        raise ChunkExecutionError(
            f"manifest not found or invalid: {request.manifest_path}"
        )

    decision = evaluate_chunk_for_reuse(
        chunk_dir=request.chunk_dir,
        manifest=manifest,
        manifest_path=request.manifest_path,
        chunk_id=request.chunk_id,
        effective_config=request.effective_config,
        dependency_hashes=request.dependency_hashes,
        composition_id=request.composition_id,
    )

    if decision.action == Action.REUSE:
        return ChunkExecutionResult(
            ok=True,
            chunk_id=request.chunk_id,
            action=Action.REUSE,
            reason_code=decision.reason_code,
            reused=True,
            validation_result=decision.validation_result,
            manifest_persisted=decision.manifest_persisted,
            details=decision.details,
        )

    if decision.action == Action.FAIL:
        return ChunkExecutionResult(
            ok=False,
            chunk_id=request.chunk_id,
            action=Action.FAIL,
            reason_code=decision.reason_code,
            validation_result=decision.validation_result,
            manifest_persisted=decision.manifest_persisted,
            details=decision.details,
        )

    # action == RENDER: re-read the chunk record (recovery may have mutated it).
    rec = manifest["chunks"][request.chunk_id]

    # 1. Persist 'rendering' BEFORE invoking the renderer (crash safety).
    _transition_or_raise(manifest, request.chunk_id, "rendering", "pre-render")
    _persist_or_raise(manifest, request.manifest_path, request.chunk_id, "pre-render")

    # 2. Invoke the injected renderer (platform boundary).
    try:
        outcome = renderer(request, rec)
    except Exception as exc:  # renderer crash -> canonical failure state
        outcome = RendererOutcome(ok=False, exit_code=-1, stderr=f"renderer raised: {exc!r}")

    if not isinstance(outcome, RendererOutcome):
        raise ChunkExecutionError(
            f"renderer callback for chunk '{request.chunk_id}' returned "
            f"{type(outcome).__name__}; RendererOutcome required"
        )

    expected_output = request.chunk_dir / rec["output_filename"]
    contract_error = outcome.validate(expected_output)

    # 3. Shared post-render pipeline (same sequence as the Bash CLI path).
    return finalize_render(
        request=request,
        renderer_ok=(contract_error is None),
        renderer_exit_code=outcome.exit_code,
        renderer_error=contract_error or "",
    )


# ---------------------------------------------------------------------------
# 4.4 - Interrupted execution resumption
# ---------------------------------------------------------------------------

def resume_interrupted_chunk(
    *,
    request: ChunkExecutionRequest,
    renderer: RendererCallable,
) -> ChunkExecutionResult:
    """
    Safe resumption after interruption at any lifecycle point.

    execute_chunk's evaluation now treats a chunk found in 'rendering' state
    as an interrupted render (canonical reset rendering -> pending, persisted,
    then a fresh validated re-render), so resumption is idempotent through the
    same entry point the platform adapters already call. This function remains
    the explicit semantic API for resumption flows.

    Never trusts in-memory state, historical validated_at, or prior evidence.
    """
    return execute_chunk(request=request, renderer=renderer)


# ---------------------------------------------------------------------------
# CLI entry points (used by Bash; Windows imports functions directly)
# ---------------------------------------------------------------------------

def _cli_load_inputs(args: List[str]) -> Tuple[Path, Path, str, Dict[str, Any], List[Dict[str, str]], str]:
    """Parse common CLI inputs. Raises ChunkExecutionError on malformed input
    so the CLI always emits the documented error-JSON + exit-2 contract."""
    import json

    manifest_path = Path(args[0])
    chunk_dir = Path(args[1])
    chunk_id = args[2]
    config_path = Path(args[3])
    deps_path = Path(args[4])
    composition_id = args[5]

    try:
        effective_config = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ChunkExecutionError(f"malformed config JSON ({config_path}): {exc}") from exc
    try:
        dependency_hashes = (
            json.loads(deps_path.read_text(encoding="utf-8")) if deps_path.exists() else []
        )
    except (OSError, ValueError) as exc:
        raise ChunkExecutionError(f"malformed dependency JSON ({deps_path}): {exc}") from exc
    return manifest_path, chunk_dir, chunk_id, effective_config, dependency_hashes, composition_id


def _cli_evaluate(args: List[str]) -> int:
    """CLI: evaluate one chunk and print the decision as JSON.
    args (after 'evaluate'): <manifest_path> <chunk_dir> <chunk_id>
      <config_json_path> <deps_json_path> <composition_id>
    Exit 0 on successful evaluation; decision JSON on stdout.
    Exit 2 on execution error (unknown chunk, persistence failure)."""
    import json
    import sys

    if len(args) != 6:
        print("usage: chunk_execution.py evaluate <manifest> <chunk_dir> <chunk_id> "
              "<config_json> <deps_json> <composition_id>", file=sys.stderr)
        return 2

    try:
        manifest_path, chunk_dir, chunk_id, effective_config, dependency_hashes, composition_id = \
            _cli_load_inputs(args)
        # Corrupt/unreadable manifest -> error-JSON + exit 2 (reviewer N-1),
        # never a raw traceback + exit 1.
        manifest = _load_manifest_or_raise(manifest_path)
        if manifest is None:
            print(json.dumps({"error": f"manifest not found: {manifest_path}"}))
            return 2
    except ChunkExecutionError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2

    try:
        decision = evaluate_chunk_for_reuse(
            chunk_dir=chunk_dir,
            manifest=manifest,
            manifest_path=manifest_path,
            chunk_id=chunk_id,
            effective_config=effective_config,
            dependency_hashes=dependency_hashes,
            composition_id=composition_id,
        )
    except ChunkExecutionError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2

    print(json.dumps(decision.to_dict()))
    return 0


def _cli_post_render(args: List[str]) -> int:
    """CLI: run the shared post-render pipeline for one chunk whose 'rendering'
    state was persisted by the caller (Bash) before it executed the renderer.
    args (after 'post-render'): <manifest_path> <chunk_dir> <chunk_id>
      <config_json_path> <deps_json_path> <composition_id> <renderer_ok:true|false>
      [renderer_error]
    Exit 0 when the chunk is reused/promoted OK; exit 1 on lifecycle failure;
    exit 2 on contract/usage errors."""
    import json
    import sys

    if len(args) not in (7, 8):
        print("usage: chunk_execution.py post-render <manifest> <chunk_dir> <chunk_id> "
              "<config_json> <deps_json> <composition_id> <renderer_ok> [renderer_error]",
              file=sys.stderr)
        return 2

    try:
        manifest_path, chunk_dir, chunk_id, effective_config, dependency_hashes, composition_id = \
            _cli_load_inputs(args)
    except ChunkExecutionError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2

    renderer_ok = str(args[6]).strip().lower() == "true"
    renderer_error = args[7] if len(args) == 8 else ""

    request = ChunkExecutionRequest(
        chunk_dir=chunk_dir,
        manifest_path=manifest_path,
        chunk_id=chunk_id,
        effective_config=effective_config,
        dependency_hashes=dependency_hashes,
        composition_id=composition_id,
    )
    try:
        result = finalize_render(
            request=request,
            renderer_ok=renderer_ok,
            renderer_exit_code=(0 if renderer_ok else 1),
            renderer_error=renderer_error,
        )
    except ChunkExecutionError as exc:
        print(json.dumps({"error": str(exc)}))
        return 2

    print(json.dumps(result.to_dict()))
    return 0 if result.ok else 1


def main(argv: Optional[List[str]] = None) -> int:
    import sys
    argv = list(sys.argv if argv is None else argv)
    if len(argv) >= 2 and argv[1] == "evaluate":
        return _cli_evaluate(argv[2:])
    if len(argv) >= 2 and argv[1] == "post-render":
        return _cli_post_render(argv[2:])
    print("usage: chunk_execution.py evaluate|post-render ...", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())

__all__ = [
    "Action",
    "ChunkDecision",
    "ChunkExecutionRequest",
    "ChunkExecutionResult",
    "ChunkExecutionError",
    "RendererOutcome",
    "evaluate_chunk_for_reuse",
    "execute_chunk",
    "resume_interrupted_chunk",
    "finalize_render",
    "refresh_stored_fingerprint",
    "legal_post_render_failure_state",
]
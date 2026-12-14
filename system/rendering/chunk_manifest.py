#!/usr/bin/env python3
"""
Vintage Dossier PRO - Chunk Manifest (v2)

Single authoritative implementation of chunk-manifest operations
(eliminates baseline defect D01 - previously 7x compute_chunk_fingerprint,
5x _get_relevant_renderer_files, 4x load_manifest, 4x save_manifest_atomic,
3x create_chunk_manifest, 2x validate_chunk).

Responsibilities (spec §5):
- Create canonical v2 manifests (dict chunks, 64-char SHA-256 fingerprints,
  half-open frame intervals, explicit chunk states).
- Schema-validate on every create and every persistence (fail closed).
- Atomic persistence: serialize -> validate -> temp file in the same
  directory -> flush + fsync -> os.replace. A failed write NEVER destroys
  the previous valid manifest (D04).
- Load with validation: corrupt / schema-invalid manifests raise
  ManifestError; missing manifests return None; v1 manifests are explicitly
  migrated (A21: no silent swallow; D03: versioning + migration).
- Explicit chunk state transitions with an enforced transition table.

Fingerprinting and media probing live in chunk_fingerprint.py and (P3)
chunk_validator.py respectively - this module owns manifest structure and
persistence only.
"""

import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from contract_registry import validate_or_collect

# Canonical manifest version produced and enforced by this module.
MANIFEST_SCHEMA_VERSION = 2

# Manifest v1 header/version accepted by the explicit migration path.
_V1_SCHEMA_VERSION = 1

# Chunk lifecycle states (chunk_manifest.schema.json enum).
CHUNK_STATES = ("pending", "rendering", "valid", "invalid", "corrupt", "stale")

# Legal state transitions. Anything not listed is rejected.
# pending   : planned, nothing rendered yet
# rendering : a render attempt is in flight
# valid     : rendered AND media validation passed - REACHABLE ONLY via
#             set_chunk_validated (evidence-bearing); deliberately NOT a
#             legal transition target (F-P2-1: trust stamping forbidden)
# invalid   : file readable but fails validation (wrong fps/resolution/duration)
# corrupt   : file unreadable / zero bytes / ffprobe failure
# stale     : inputs changed since the chunk was produced (fingerprint mismatch)
LEGAL_TRANSITIONS = {
    "pending": {"rendering", "stale"},
    "rendering": {"invalid", "corrupt", "pending"},
    "valid": {"stale", "pending"},
    "invalid": {"rendering", "pending"},
    "corrupt": {"rendering", "pending"},
    "stale": {"rendering", "pending"},
}


class ManifestError(Exception):
    """Raised when a manifest cannot be created, loaded, validated, persisted,
    or a chunk state transition is illegal."""


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ------------------------------------------------------------------ create

def create_chunk_manifest(
    render_job: Dict[str, Any],
    effective_render_config: Dict[str, Any],
    dependency_hashes: List[Dict[str, str]],
    chunk_plans: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Create a canonical v2 manifest from a RenderJob, the resolved
    EffectiveRenderConfig, the dependency snapshot, and the chunk plans.

    The result is schema-validated before being returned (fail closed).
    """
    if not isinstance(render_job, dict):
        raise ManifestError("render_job must be a dict")
    if not isinstance(effective_render_config, dict):
        raise ManifestError("effective_render_config must be a dict")
    if not isinstance(dependency_hashes, list):
        raise ManifestError("dependency_hashes must be a list of {path, hash} records")
    if not isinstance(chunk_plans, list) or not chunk_plans:
        raise ManifestError("chunk_plans must be a non-empty list")

    # F-P2-5: missing required fields raise ManifestError, never bare KeyError.
    def _require(source: Dict[str, Any], key: str, what: str) -> Any:
        if key not in source:
            raise ManifestError(f"{what} is missing required field '{key}'")
        return source[key]

    quality = effective_render_config.get("quality", {})
    fps = effective_render_config.get("fps")
    _require(render_job, "job_id", "render_job")
    _require(render_job, "composition_id", "render_job")
    for key in ("profile", "resolution", "scale", "concurrency", "muted", "chunk_seconds"):
        _require(effective_render_config, key, "effective_render_config")

    chunks: Dict[str, Any] = {}
    for plan in chunk_plans:
        for key in ("chunk_id", "chunk_index", "start_frame", "end_frame_exclusive",
                    "frame_count", "output_filename", "fingerprint"):
            _require(plan, key, "chunk plan")
        chunk_id = plan["chunk_id"]
        if chunk_id in chunks:
            raise ManifestError(f"Duplicate chunk_id in plan: {chunk_id}")
        expected = plan["frame_count"] / fps if fps else None
        chunks[chunk_id] = {
            "chunk_index": plan["chunk_index"],
            "start_frame": plan["start_frame"],
            "end_frame_exclusive": plan["end_frame_exclusive"],
            "frame_count": plan["frame_count"],
            "expected_duration_sec": round(expected, 6) if expected else plan.get("expected_duration_sec"),
            "output_filename": plan["output_filename"],
            "fingerprint": plan["fingerprint"],
            "state": "pending",
        }

    manifest = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "render_job_id": render_job["job_id"],
        "composition_id": render_job["composition_id"],
        "profile": effective_render_config["profile"],
        "fps": effective_render_config["fps"],
        "resolution": dict(effective_render_config["resolution"]),
        "scale": effective_render_config["scale"],
        "concurrency": effective_render_config["concurrency"],
        "crf": quality.get("crf"),
        "quality_tier": effective_render_config.get("quality_tier", "master"),
        "muted": effective_render_config["muted"],
        "chunk_seconds": effective_render_config["chunk_seconds"],
        "created_at": _utc_now_iso(),
        "updated_at": _utc_now_iso(),
        "fingerprint_inputs": {"renderer_files": list(dependency_hashes)},
        "chunks": chunks,
    }

    errors = _manifest_errors(manifest)
    if errors:
        raise ManifestError(f"Created manifest fails chunk_manifest contract: {errors[0]}")
    return manifest


# ------------------------------------------------------------- validation

def _manifest_errors(manifest: Any) -> List[str]:
    """Contract errors for a manifest dict (empty list = valid)."""
    _, errors = validate_or_collect(manifest, "chunk_manifest")
    return errors


def validate_manifest(manifest: Dict[str, Any]) -> None:
    """Validate a manifest against the canonical contract. Fail closed."""
    errors = _manifest_errors(manifest)
    if errors:
        raise ManifestError(f"Manifest failed chunk_manifest contract: {errors[0]}")


def validate_manifest_semantics(manifest: Dict[str, Any]) -> None:
    """
    Semantic (non-schema) manifest consistency checks:
    - chunk_id keys match output_filename stems
    - frame_count == end_frame_exclusive - start_frame
    - expected_duration_sec == frame_count / fps (within float epsilon)
    - chunk_index values are unique
    - chunks are contiguous from frame 0 and cover the whole interval
    """
    fps = manifest.get("fps")
    chunks = manifest.get("chunks", {})
    indexes = set()
    expected_start = 0
    for chunk_id, rec in chunks.items():
        stem = chunk_id.rsplit(".", 1)[0] if "." in chunk_id else chunk_id
        out_stem = rec["output_filename"].rsplit(".", 1)[0]
        if stem != out_stem:
            raise ManifestError(
                f"chunk_id '{chunk_id}' does not match output_filename stem '{out_stem}'"
            )
        span = rec["end_frame_exclusive"] - rec["start_frame"]
        if rec["frame_count"] != span:
            raise ManifestError(
                f"chunk '{chunk_id}': frame_count {rec['frame_count']} != "
                f"end_frame_exclusive - start_frame ({span})"
            )
        if fps and rec["expected_duration_sec"] is not None:
            want = round(rec["frame_count"] / fps, 6)
            if abs(rec["expected_duration_sec"] - want) > 1e-6:
                raise ManifestError(
                    f"chunk '{chunk_id}': expected_duration_sec "
                    f"{rec['expected_duration_sec']} != frame_count/fps ({want})"
                )
        if rec["chunk_index"] in indexes:
            raise ManifestError(f"duplicate chunk_index {rec['chunk_index']}")
        indexes.add(rec["chunk_index"])
        if rec["start_frame"] != expected_start:
            raise ManifestError(
                f"chunk '{chunk_id}' starts at {rec['start_frame']}, "
                f"expected contiguous start {expected_start}"
            )
        expected_start = rec["end_frame_exclusive"]


# ------------------------------------------------------------------- load

def load_manifest(
    path: Path,
    *,
    migrate_v1: bool = True,
    migration_context: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Load a manifest from disk.

    Returns:
        - None if the file does not exist (normal fresh-start state).
        - A validated v2 manifest dict otherwise.

    Behaviour:
        - v1 manifest + migrate_v1=True -> explicitly migrated to v2
          (all chunks marked 'stale'; see migrate_manifest_v1_to_v2).
          The migrated manifest is NOT auto-persisted; the caller decides.
        - v1 manifest + migrate_v1=False -> ManifestError.
        - Unsupported version -> ManifestError.
        - Corrupt JSON or schema-invalid content -> ManifestError.
          (A21 fix: corrupt state is never silently treated as empty.)
    """
    path = Path(path)
    if not path.exists():
        return None

    try:
        with open(path, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except json.JSONDecodeError as e:
        raise ManifestError(f"Corrupt manifest (invalid JSON) at {path}: {e}") from e
    except UnicodeDecodeError as e:
        raise ManifestError(f"Corrupt manifest (not valid UTF-8) at {path}: {e}") from e
    except OSError as e:
        raise ManifestError(f"Cannot read manifest at {path}: {e}") from e

    if not isinstance(raw, dict):
        raise ManifestError(f"Manifest at {path} is not a JSON object")

    version = raw.get("schema_version")
    if version == MANIFEST_SCHEMA_VERSION:
        errors = _manifest_errors(raw)
        if errors:
            raise ManifestError(f"Manifest at {path} fails contract: {errors[0]}")
        return raw
    if version == _V1_SCHEMA_VERSION:
        if not migrate_v1:
            raise ManifestError(
                f"Manifest at {path} has unsupported schema_version {version} "
                f"(migration disabled)"
            )
        return migrate_manifest_v1_to_v2(raw, context=migration_context)
    raise ManifestError(
        f"Manifest at {path} has unsupported schema_version {version!r} "
        f"(supported: {_V1_SCHEMA_VERSION}, {MANIFEST_SCHEMA_VERSION})"
    )


# --------------------------------------------------------------- migration

def migrate_manifest_v1_to_v2(
    old: Dict[str, Any],
    *,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Explicit v1 -> v2 migration (D03).

    v1 manifests record 16-char truncated fingerprints and closed frame
    intervals and stamp 'valid' without media validation; the original
    64-char digest is unrecoverable. Migration therefore:

    - converts intervals to half-open (end_frame_exclusive = v1 end + 1),
    - derives a deterministic 64-char migration fingerprint from the v1
      record (NOT the original digest - the chunk can never be authorized
      for reuse by fingerprint match alone),
    - marks EVERY migrated chunk 'stale' so the P3 reuse decision forces
      re-rendering or at minimum full media re-validation.

    context (optional):
        render_config: resolved config dict
        dependency_hashes: dependency snapshot
        engine_dir: engine root
    If both render_config and dependency_hashes are provided, migrated
    fingerprints are RECOMPUTED from current inputs (still marked stale).
    """
    context = context or {}
    chunks_v1 = old.get("chunks", {})

    if isinstance(chunks_v1, list):
        # v1 array form (schema-only artifact that runtime never wrote) -
        # key records by their output filename stem, honouring chunk_index.
        converted: Dict[str, Any] = {}
        for rec in chunks_v1:
            if not isinstance(rec, dict):
                raise ManifestError("v1 manifest chunks array contains non-object entries")
            fname = rec.get("output_filename")
            if not fname:
                raise ManifestError("v1 manifest chunk record missing output_filename")
            converted[fname.rsplit(".", 1)[0]] = rec
        chunks_v1 = converted
    if not isinstance(chunks_v1, dict):
        raise ManifestError("v1 manifest 'chunks' is neither object nor array")

    fps = old.get("fps", 30)
    render_config = context.get("render_config")
    dependency_hashes = context.get("dependency_hashes")
    engine_dir = context.get("engine_dir")
    can_recompute = render_config is not None and dependency_hashes is not None

    # Import here to avoid a circular import at module load time.
    from chunk_fingerprint import compute_chunk_fingerprint

    comp_id = old.get("composition_id", "unknown")
    chunks_v2: Dict[str, Any] = {}
    for chunk_id, rec in chunks_v1.items():
        if not isinstance(rec, dict):
            raise ManifestError(f"v1 chunk '{chunk_id}' is not an object")
        start = rec.get("start_frame", rec.get("start", 0))
        end_inclusive = rec.get("end_frame", rec.get("end", 0))
        try:
            start = int(start)
            end_inclusive = int(end_inclusive)
        except (TypeError, ValueError) as e:
            raise ManifestError(f"v1 chunk '{chunk_id}' has non-integer frame bounds") from e
        end_exclusive = end_inclusive + 1
        frame_count = end_exclusive - start
        if frame_count < 1:
            raise ManifestError(f"v1 chunk '{chunk_id}' has empty frame range")

        old_fp = rec.get("fingerprint", "")
        if can_recompute:
            new_fp = compute_chunk_fingerprint(
                render_config, comp_id, start, end_exclusive,
                dependency_hashes=dependency_hashes, engine_dir=engine_dir,
            )
        else:
            # Deterministic migration marker; never equal to a live fingerprint
            # computed from real inputs, so fingerprint-match reuse cannot fire.
            marker = json.dumps(
                {"migrated_v1_fingerprint": old_fp, "chunk_id": chunk_id},
                sort_keys=True, separators=(",", ":"),
            )
            import hashlib
            new_fp = hashlib.sha256(marker.encode("utf-8")).hexdigest()

        filename = rec.get("output_filename", f"{chunk_id}.mp4")
        chunks_v2[chunk_id] = {
            "chunk_index": rec.get("chunk_index", _index_from_id(chunk_id)),
            "start_frame": start,
            "end_frame_exclusive": end_exclusive,
            "frame_count": frame_count,
            "expected_duration_sec": round(frame_count / fps, 6),
            "output_filename": filename,
            "fingerprint": new_fp,
            "state": "stale",
            "validated_at": rec.get("validation_timestamp"),
        }

    manifest = {
        "schema_version": MANIFEST_SCHEMA_VERSION,
        "render_job_id": old.get("render_job_id", "migrated_v1"),
        "composition_id": comp_id,
        "profile": old.get("profile", "local-standard"),
        "fps": fps,
        "resolution": dict(old.get("resolution", {"width": 1280, "height": 720})),
        "scale": old.get("scale", 1.0),
        "concurrency": old.get("concurrency", 1),
        "crf": old.get("crf", 20),
        "quality_tier": old.get("quality_tier", "master"),
        "muted": bool(old.get("muted", True)),
        "chunk_seconds": old.get("chunk_seconds", 60),
        "created_at": old.get("created_at", _utc_now_iso()),
        "updated_at": _utc_now_iso(),
        "fingerprint_inputs": {"renderer_files": list(dependency_hashes or [])},
        "chunks": chunks_v2,
    }

    errors = _manifest_errors(manifest)
    if errors:
        raise ManifestError(f"v1->v2 migration produced an invalid manifest: {errors[0]}")
    return manifest


def _index_from_id(chunk_id: str) -> int:
    digits = "".join(ch for ch in chunk_id if ch.isdigit())
    return int(digits) if digits else 0


# ------------------------------------------------------------------- save

def save_manifest_atomic(path: Path, manifest: Dict[str, Any]) -> None:
    """
    Persist a manifest atomically (D04):

        1. validate against the canonical contract (fail BEFORE touching disk)
        2. serialize the complete state (canonical, stable output)
        3. write a temp file in the SAME directory
        4. flush + fsync the file
        5. os.replace() onto the destination (atomic on Windows and POSIX)
        6. on ANY failure: remove the temp file and re-raise -
           the previous valid manifest is never destroyed

    Raises ManifestError on validation failure or I/O failure.
    """
    path = Path(path)
    errors = _manifest_errors(manifest)
    if errors:
        raise ManifestError(f"Refusing to persist invalid manifest: {errors[0]}")

    directory = path.parent
    directory.mkdir(parents=True, exist_ok=True)
    tmp_path: Optional[Path] = None
    try:
        payload = json.dumps(manifest, indent=2, sort_keys=True, ensure_ascii=True) + "\n"
        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".tmp", dir=str(directory)
        )
        tmp_path = Path(tmp_name)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, path)  # atomic destination swap
        tmp_path = None
    except OSError as e:
        raise ManifestError(f"Atomic manifest persist failed for {path}: {e}") from e
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


# ---------------------------------------------------------- state machine

def transition_chunk(manifest: Dict[str, Any], chunk_id: str, new_state: str) -> Dict[str, Any]:
    """
    Apply an explicit chunk state transition with table enforcement.

    Returns the manifest (mutated in place) for chaining. Raises
    ManifestError for unknown chunks, unknown states, or illegal
    transitions.

    'valid' is NEVER a legal transition target (F-P2-1): it is reachable
    only through set_chunk_validated(), which requires media-validation
    evidence. This guard stands even if the transition table is edited.
    """
    if new_state not in CHUNK_STATES:
        raise ManifestError(
            f"Unknown chunk state '{new_state}' (legal: {CHUNK_STATES})"
        )
    if new_state == "valid":
        raise ManifestError(
            "'valid' cannot be set via transition_chunk - use "
            "set_chunk_validated() with media-validation evidence"
        )
    chunks = manifest.get("chunks")
    if not isinstance(chunks, dict) or chunk_id not in chunks:
        raise ManifestError(f"Unknown chunk_id '{chunk_id}' in manifest")

    rec = chunks[chunk_id]
    current = rec.get("state")
    allowed = LEGAL_TRANSITIONS.get(current, set())
    if new_state not in allowed:
        raise ManifestError(
            f"Illegal chunk state transition for '{chunk_id}': "
            f"{current!r} -> {new_state!r} (legal from {current!r}: {sorted(allowed)})"
        )

    rec["state"] = new_state
    if new_state == "rendering":
        rec.pop("validated_at", None)
        rec.pop("validation_details", None)
    manifest["updated_at"] = _utc_now_iso()
    return manifest


def set_chunk_validated(
    manifest: Dict[str, Any],
    chunk_id: str,
    validation_details: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Mark a chunk 'valid' from 'rendering' with its media-validation
    evidence attached (P3 calls this after ffprobe validation passes).
    """
    rec = manifest.get("chunks", {}).get(chunk_id)
    if rec is None:
        raise ManifestError(f"Unknown chunk_id '{chunk_id}' in manifest")
    if rec.get("state") != "rendering":
        raise ManifestError(
            f"chunk '{chunk_id}' must be 'rendering' to become 'valid' "
            f"(current: {rec.get('state')!r})"
        )
    rec["state"] = "valid"
    rec["validated_at"] = _utc_now_iso()
    rec["validation_details"] = dict(validation_details)
    manifest["updated_at"] = _utc_now_iso()
    return manifest


def find_resumable_chunks(manifest: Dict[str, Any]) -> List[str]:
    """
    Return list of chunk_ids that can be resumed:
    - 'pending' (never rendered)
    - 'stale' (fingerprint mismatch, needs re-render)
    - 'invalid' / 'corrupt' (previous failure, needs re-render)
    """
    resumable = []
    for cid, rec in manifest.get("chunks", {}).items():
        state = rec.get("state")
        if state in ("pending", "stale", "invalid", "corrupt"):
            resumable.append(cid)
    return sorted(resumable)


def mark_chunk_for_rerender(manifest: Dict[str, Any], chunk_id: str) -> Dict[str, Any]:
    """
    Mark a chunk for re-render by transitioning to 'pending'.
    Clears any validation evidence.
    """
    rec = manifest.get("chunks", {}).get(chunk_id)
    if rec is None:
        raise ManifestError(f"Unknown chunk_id '{chunk_id}' in manifest")
    state = rec.get("state")
    if state == "valid":
        raise ValidationError(f"Cannot re-render valid chunk '{chunk_id}' without forcing stale first")
    # Invalid/corrupt/stale/pending -> pending is always legal
    transition_chunk(manifest, chunk_id, "pending")
    return manifest


__all__ = [
    "MANIFEST_SCHEMA_VERSION",
    "CHUNK_STATES",
    "LEGAL_TRANSITIONS",
    "ManifestError",
    "create_chunk_manifest",
    "validate_manifest",
    "validate_manifest_semantics",
    "load_manifest",
    "migrate_manifest_v1_to_v2",
    "save_manifest_atomic",
    "transition_chunk",
    "set_chunk_validated",
    "find_resumable_chunks",
    "mark_chunk_for_rerender",
]

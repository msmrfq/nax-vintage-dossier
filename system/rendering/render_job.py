#!/usr/bin/env python3
"""
Vintage Dossier PRO - Render Job Contract

Builds and validates canonical RenderJob structures (render_job.schema.json).

A RenderJob is ONE execution request: what to render and which overrides are
permitted. Frame ranges use HALF-OPEN intervals:
    [start_frame, end_frame_exclusive)
    frame_count = end_frame_exclusive - start_frame
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from contract_registry import validate, validate_or_collect, ContractError

try:
    from config_resolver import EffectiveRenderConfig  # noqa: F401
except ImportError:  # pragma: no cover
    EffectiveRenderConfig = None  # type: ignore


class RenderJobError(Exception):
    """Raised when a render job cannot be built or fails contract validation."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def build_render_job(
    composition_id: str,
    output_path: str,
    duration_frames: int,
    start_frame: int = 0,
    end_frame_exclusive: Optional[int] = None,
    job_id: Optional[str] = None,
    profile: Optional[str] = None,
    overrides: Optional[Dict[str, Any]] = None,
    effective_render_config: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Build a canonical RenderJob dict.

    end_frame_exclusive defaults to duration_frames (full composition).
    Half-open semantics: frame_count = end_frame_exclusive - start_frame.

    Raises RenderJobError on structural violations (the contract validator
    provides the authoritative schema check; this adds semantic checks).
    """
    if not composition_id or not isinstance(composition_id, str):
        raise RenderJobError("composition_id must be a non-empty string")
    if not output_path or not isinstance(output_path, str):
        raise RenderJobError("output_path must be a non-empty string")
    if not isinstance(duration_frames, int) or duration_frames < 1:
        raise RenderJobError(f"duration_frames must be a positive integer, got {duration_frames!r}")
    if not isinstance(start_frame, int) or start_frame < 0:
        raise RenderJobError(f"start_frame must be a non-negative integer, got {start_frame!r}")
    if end_frame_exclusive is None:
        end_frame_exclusive = duration_frames
    if not isinstance(end_frame_exclusive, int) or end_frame_exclusive < 1:
        raise RenderJobError(
            f"end_frame_exclusive must be a positive integer, got {end_frame_exclusive!r}"
        )
    if end_frame_exclusive > duration_frames:
        raise RenderJobError(
            f"end_frame_exclusive ({end_frame_exclusive}) exceeds duration_frames ({duration_frames})"
        )
    if start_frame >= end_frame_exclusive:
        raise RenderJobError(
            f"Empty frame range: start_frame ({start_frame}) >= end_frame_exclusive ({end_frame_exclusive})"
        )

    if job_id is None:
        stem = Path(output_path).stem or "render"
        job_id = f"{composition_id}_{stem}"

    job: Dict[str, Any] = {
        "job_id": job_id,
        "composition_id": composition_id,
        "output_path": output_path,
        "duration_frames": duration_frames,
        "frame_range": {
            "start_frame": start_frame,
            "end_frame_exclusive": end_frame_exclusive,
        },
    }
    if profile is not None:
        job["profile"] = profile
    if overrides:
        job["overrides"] = dict(overrides)
    if effective_render_config is not None:
        job["effective_render_config"] = dict(effective_render_config)
    return job


def frame_count(job: Dict[str, Any]) -> int:
    """frame_count from a canonical RenderJob (half-open)."""
    fr = job["frame_range"]
    return fr["end_frame_exclusive"] - fr["start_frame"]


def validate_render_job(job: Dict[str, Any]) -> None:
    """
    Validate a RenderJob against the canonical contract AND semantic
    frame/duration consistency. Fail-closed.

    Semantic checks (F-04): the validation gate for external/untrusted job
    dicts enforces the same frame-boundary rules as build_render_job.
    """
    try:
        validate(job, "render_job")
    except ContractError as e:
        raise RenderJobError(f"RenderJob contract validation failed: {e}")

    # --- semantic frame/duration consistency (schema cannot express these) ---
    duration_frames = job.get("duration_frames")
    if not isinstance(duration_frames, int) or duration_frames < 1:
        raise RenderJobError(f"duration_frames must be a positive integer, got {duration_frames!r}")

    frame_range = job.get("frame_range") or {}
    start = frame_range.get("start_frame")
    end_exclusive = frame_range.get("end_frame_exclusive")
    if not isinstance(start, int) or start < 0:
        raise RenderJobError(f"start_frame must be a non-negative integer, got {start!r}")
    if not isinstance(end_exclusive, int) or end_exclusive < 1:
        raise RenderJobError(
            f"end_frame_exclusive must be a positive integer, got {end_exclusive!r}"
        )
    if end_exclusive > duration_frames:
        raise RenderJobError(
            f"end_frame_exclusive ({end_exclusive}) exceeds duration_frames ({duration_frames})"
        )
    if start >= end_exclusive:
        raise RenderJobError(
            f"Empty frame range: start_frame ({start}) >= end_frame_exclusive ({end_exclusive})"
        )

    for key in ("job_id", "composition_id", "output_path"):
        value = job.get(key)
        if not isinstance(value, str) or not value.strip():
            raise RenderJobError(f"{key} must be a non-empty string, got {value!r}")


def build_job_for_execution(
    composition_id: str,
    output_path: str,
    effective_render_config: Dict[str, Any],
    total_frames: int,
    start_frame: int = 0,
    end_frame_exclusive: Optional[int] = None,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Canonical producer of the execution RenderJob used by production
    entrypoints (render_standard.py and render_standard.sh both call this).

    Builds a v2 RenderJob (half-open frame_range) embedding the resolved
    EffectiveRenderConfig, then validates it against the render_job
    contract before returning. Fail-closed.
    """
    job = build_render_job(
        composition_id=composition_id,
        output_path=output_path,
        duration_frames=total_frames,
        start_frame=start_frame,
        end_frame_exclusive=end_frame_exclusive,
        job_id=job_id,
        effective_render_config=dict(effective_render_config),
    )
    validate_render_job(job)
    return job


def render_job_errors(job: Dict[str, Any]):
    """Return (valid, formatted_errors) for a RenderJob."""
    return validate_or_collect(job, "render_job")


__all__ = [
    "build_render_job",
    "build_job_for_execution",
    "frame_count",
    "validate_render_job",
    "render_job_errors",
    "RenderJobError",
    "utc_now_iso",
]

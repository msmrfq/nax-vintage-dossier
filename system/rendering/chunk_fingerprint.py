#!/usr/bin/env python3
"""
Vintage Dossier PRO - Chunk Fingerprinting

Single authoritative implementation of deterministic, dependency-aware
chunk fingerprints (spec §5):

- FULL 64-character lowercase SHA-256 hex digests (16-char truncation is
  a defect and is not produced here).
- Dependency-aware: every input that can affect the rendered bytes of a
  chunk is hashed into the fingerprint - render configuration, the chunk's
  half-open frame interval, AND a snapshot of renderer dependency files.
- Dependency collection covers renderer sources (.ts/.tsx), Remotion
  configuration, the engine package manifest, and ALL public assets.
- Unreadable dependency files FAIL CLOSED (never silently skipped).

The canonical payload is stable JSON (sorted keys, compact separators) so
the same logical inputs always produce the same digest on any platform.
"""

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

# Files/directories hashed as render dependencies (relative to engine root).
# src/**/*.json is REQUIRED coverage (F-P2-2): timeline.json / geo.json are
# imported by compositions and directly drive rendered output.
_DEPENDENCY_GLOBS = ["src/**/*.ts", "src/**/*.tsx", "src/**/*.json"]
_DEPENDENCY_FILES = ["remotion.config.ts", "package.json"]
_PUBLIC_DIR = "public"

_FINGERPRINT_DOMAIN = "vintage-dossier/chunk-fingerprint"
_FINGERPRINT_VERSION = 2


class FingerprintError(Exception):
    """Raised when dependency collection or fingerprint computation fails."""


def default_engine_dir() -> Path:
    """Canonical engine directory derived from this file's location."""
    return Path(__file__).resolve().parent.parent.parent / "00-setup" / "engine"


def _sha256_file(path: Path) -> str:
    """Full SHA-256 hex digest of a file's bytes. Fails closed on I/O errors."""
    digest = hashlib.sha256()
    try:
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1024 * 1024), b""):
                digest.update(block)
    except OSError as e:
        raise FingerprintError(f"Cannot read dependency file {path}: {e}") from e
    return digest.hexdigest()


def collect_renderer_dependency_hashes(engine_dir: Optional[Path] = None) -> List[Dict[str, str]]:
    """
    Snapshot every render dependency as {"path": <engine-relative path>,
    "hash": <full 64-char sha256>}, sorted by path for determinism.

    Coverage:
      - engine/src/**/*.ts and *.tsx
      - engine/remotion.config.ts
      - engine/package.json
      - engine/public/**/* (all asset files)

    Raises FingerprintError if the engine directory is missing or any
    covered file cannot be read (fail closed - never silently skipped).
    """
    engine = Path(engine_dir) if engine_dir else default_engine_dir()
    if not engine.is_dir():
        raise FingerprintError(f"Engine directory not found: {engine}")

    engine = engine.resolve()
    candidates: List[Path] = []

    for pattern in _DEPENDENCY_GLOBS:
        candidates.extend(engine.glob(pattern))
    for rel in _DEPENDENCY_FILES:
        p = engine / rel
        if p.is_file():
            candidates.append(p)
    public_dir = engine / _PUBLIC_DIR
    if public_dir.is_dir():
        candidates.extend(public_dir.rglob("*"))

    records: List[Dict[str, str]] = []
    seen = set()
    for p in sorted(candidates):
        if not p.is_file():
            continue
        rp = p.resolve()
        if rp in seen:
            continue
        seen.add(rp)
        rel_path = p.relative_to(engine).as_posix()
        # Fail closed (A19): a dependency read failure is never silently
        # skipped - it aborts dependency collection with FingerprintError.
        try:
            file_hash = _sha256_file(p)
        except FingerprintError:
            raise
        except Exception as e:
            raise FingerprintError(
                f"Dependency hashing failed for {p}: {e}"
            ) from e
        records.append({"path": rel_path, "hash": file_hash})

    records.sort(key=lambda r: r["path"])
    return records


def compute_chunk_fingerprint(
    render_config: Dict[str, Any],
    comp_id: str,
    start_frame: int,
    end_frame_exclusive: int,
    dependency_hashes: Optional[List[Dict[str, str]]] = None,
    engine_dir: Optional[Path] = None,
) -> str:
    """
    Deterministic full SHA-256 fingerprint for one chunk.

    Args:
        render_config: resolved render configuration (EffectiveRenderConfig
            dict or equivalent) - the canonical rendering inputs.
        comp_id: composition ID.
        start_frame: first frame of the chunk (inclusive, half-open start).
        end_frame_exclusive: one past the last frame.
        dependency_hashes: pre-collected dependency snapshot; if None the
            snapshot is collected now (collect once per render run and pass
            it in for performance).
        engine_dir: engine root for dependency collection (default canonical).

    Returns:
        64-character lowercase hex SHA-256 digest.
    """
    if dependency_hashes is None:
        dependency_hashes = collect_renderer_dependency_hashes(engine_dir)

    quality = render_config.get("quality", {})
    payload = {
        "schema": _FINGERPRINT_DOMAIN,
        "version": _FINGERPRINT_VERSION,
        "composition_id": str(comp_id),
        "start_frame": int(start_frame),
        "end_frame_exclusive": int(end_frame_exclusive),
        "config": {
            "profile": render_config.get("profile"),
            "resolution": render_config.get("resolution"),
            "fps": render_config.get("fps"),
            "concurrency": render_config.get("concurrency"),
            "crf": quality.get("crf") if isinstance(quality, dict) else None,
            "quality_tier": render_config.get("quality_tier"),
            "scale": render_config.get("scale"),
            "muted": render_config.get("muted"),
            "chunk_seconds": render_config.get("chunk_seconds"),
            "audio_sample_rate": render_config.get("audio_sample_rate"),
        },
        "dependencies": dependency_hashes,
    }

    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


__all__ = [
    "FingerprintError",
    "collect_renderer_dependency_hashes",
    "compute_chunk_fingerprint",
    "default_engine_dir",
]

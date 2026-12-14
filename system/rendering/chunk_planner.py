#!/usr/bin/env python3
"""
Vintage Dossier PRO - Chunk Planning

Single authoritative chunk planner. Produces deterministic chunk plans with
HALF-OPEN frame intervals:

    [start_frame, end_frame_exclusive)
    frame_count = end_frame_exclusive - start_frame

The last chunk carries the remainder so chunk frame counts always sum to
exactly duration_frames.
"""

from typing import Any, Dict, List

DEFAULT_FPS = 30


class ChunkPlanError(Exception):
    """Raised when a chunk plan cannot be produced."""


def plan_chunks(
    duration_frames: int,
    chunk_seconds: int,
    fps: int = DEFAULT_FPS,
    output_pattern: str = "part_{index:03d}.mp4",
) -> List[Dict[str, Any]]:
    """
    Deterministically split [0, duration_frames) into chunks.

    Args:
        duration_frames: total frames to render (positive).
        chunk_seconds: target chunk duration in seconds (positive).
        fps: frames per second (positive).
        output_pattern: filename pattern with {index} slot.

    Returns:
        List of chunk plan dicts:
            chunk_index, chunk_id, start_frame, end_frame_exclusive,
            frame_count, expected_duration_sec, output_filename

    Raises:
        ChunkPlanError on invalid inputs.
    """
    if not isinstance(duration_frames, int) or duration_frames < 1:
        raise ChunkPlanError(f"duration_frames must be a positive integer, got {duration_frames!r}")
    if not isinstance(chunk_seconds, int) or chunk_seconds < 1:
        raise ChunkPlanError(f"chunk_seconds must be a positive integer, got {chunk_seconds!r}")
    if not isinstance(fps, int) or fps < 1:
        raise ChunkPlanError(f"fps must be a positive integer, got {fps!r}")

    chunk_frames = chunk_seconds * fps
    plans: List[Dict[str, Any]] = []
    index = 0
    start = 0
    while start < duration_frames:
        end_exclusive = min(start + chunk_frames, duration_frames)
        frame_count = end_exclusive - start
        filename = output_pattern.format(index=index)
        plans.append({
            "chunk_index": index,
            "chunk_id": chunk_id_from_filename(filename),
            "start_frame": start,
            "end_frame_exclusive": end_exclusive,
            "frame_count": frame_count,
            "expected_duration_sec": round(frame_count / fps, 6),
            "output_filename": filename,
        })
        start = end_exclusive
        index += 1
    return plans


def chunk_id_from_filename(filename: str) -> str:
    """chunk_id is the output filename stem (e.g. 'part_000' for 'part_000.mp4')."""
    return filename.rsplit(".", 1)[0] if "." in filename else filename


def total_planned_frames(plans: List[Dict[str, Any]]) -> int:
    """Sum of frame_count across plans (must equal duration_frames)."""
    return sum(p["frame_count"] for p in plans)


__all__ = [
    "ChunkPlanError",
    "plan_chunks",
    "total_planned_frames",
    "chunk_id_from_filename",
]

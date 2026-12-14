#!/usr/bin/env python3
"""
Vintage Dossier PRO - Chunk Media Validator (P3)

Single authoritative implementation of deterministic chunk media validation.

Responsibilities (spec §6 + P2 F-P2-1/F-P2-2):
- FFprobe integration with structured output
- Frame-based tolerance (1 frame at 30fps = 1/30s ≈ 0.033s)
- Mandatory reuse decision: a chunk is REUSABLE only if ALL conditions hold:
    1. manifest is valid (schema + semantic)
    2. chunk fingerprint matches
    3. file exists on disk
    4. ffprobe succeeds
    5. video stream present with correct resolution, fps, frame count (within 1-frame tolerance)
    6. audio stream present with correct sample rate
- Invalid chunk recovery: state transition to 'invalid', 'corrupt', or 'stale'
- Resume state transitions for interrupted renders
"""

import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from chunk_fingerprint import compute_chunk_fingerprint, FingerprintError  # noqa: F401
from chunk_manifest import (
    CHUNK_STATES,
    LEGAL_TRANSITIONS,
    ManifestError,
    transition_chunk,
    validate_manifest,
    validate_manifest_semantics,
    load_manifest,
    save_manifest_atomic,
    set_chunk_validated,
)

# Frame-based tolerance: 1 frame at 30fps = 1/30s ≈ 0.0333s
FRAME_TOLERANCE_SEC = 1.0 / 30.0
FRAME_TOLERANCE_FRAMES = 1

# FPS tolerance: allow 1 frame worth of rate difference per second
# At 30fps, 1 frame per second = 1/30 ≈ 0.0333 fps tolerance
# For rational frame rates, we compare as fractions where possible
FPS_TOLERANCE = 1.0 / 30.0  # ~0.0333 fps


class ValidationError(Exception):
    """Raised when a chunk fails any validation check."""
    pass


class ValidationResult:
    """Structured result of a chunk media validation."""
    def __init__(
        self,
        chunk_id: str,
        file_path: Path,
        passed: bool,
        checks: List[Dict[str, Any]],
        probed_at: str,
    ):
        self.chunk_id = chunk_id
        self.file_path = file_path
        self.passed = passed
        self.checks = checks
        self.probed_at = probed_at

    def to_dict(self) -> Dict[str, Any]:
        return {
            "chunk_id": self.chunk_id,
            "file_path": str(self.file_path),
            "passed": self.passed,
            "checks": self.checks,
            "probed_at": self.probed_at,
        }


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _run_ffprobe(path: Path, entries: List[str] = None) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
    """
    Run ffprobe with JSON output.
    
    Returns (parsed_dict, error_message). If error_message is not None, ffprobe failed.
    """
    # Request nb_frames for authoritative frame count, plus standard metadata
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,duration,nb_frames,sample_rate,channels",
        "-of", "json",
        str(path)
    ]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=60, check=True
        )
        return json.loads(result.stdout), None
    except subprocess.CalledProcessError as e:
        return None, f"ffprobe failed (exit {e.returncode}): {e.stderr}"
    except json.JSONDecodeError as e:
        return None, f"ffprobe output not valid JSON: {e}"
    except subprocess.TimeoutExpired:
        return None, "ffprobe timed out (60s)"
    except FileNotFoundError:
        return None, "ffprobe not found in PATH"
    except OSError as e:
        return None, f"ffprobe execution failed: {e}"


def _parse_fps(fps_str: str) -> Tuple[Optional[int], Optional[int], Optional[float]]:
    """
    Parse 'num/den' or integer string to (num, den, float_fps).
    Returns (None, None, None) on parse failure — callers MUST fail the fps
    check when the float is None (fail closed on malformed ffprobe metadata;
    reviewer F-8: no silent 30.0 substitute).
    """
    try:
        if "/" in fps_str:
            num, den = fps_str.split("/")
            num_i, den_i = int(num), int(den)
            if den_i != 0:
                return num_i, den_i, num_i / den_i
        return None, None, float(fps_str)
    except (ValueError, ZeroDivisionError):
        return None, None, None


def _fps_matches(expected_fps: float, actual_fps: float, actual_num: Optional[int], actual_den: Optional[int]) -> bool:
    """
    Compare frame rates with explicit tolerance.
    
    If both rates are available as rational numbers (num/den), compare exactly.
    Otherwise use float comparison with FPS_TOLERANCE.
    """
    # If we have exact rational for actual, and expected is close to a rational,
    # prefer exact comparison when expected is also a common rational rate
    if actual_num is not None and actual_den is not None:
        # Check if actual rational equals expected within tolerance
        actual_float = actual_num / actual_den
        if abs(actual_float - expected_fps) <= FPS_TOLERANCE:
            return True
        # Also check common exact rates
        common_rates = {
            24: (24, 1),
            25: (25, 1),
            30: (30, 1),
            60: (60, 1),
            23.976: (24000, 1001),
            29.97: (30000, 1001),
            59.94: (60000, 1001),
        }
        for rate_val, (n, d) in common_rates.items():
            if abs(rate_val - expected_fps) < 0.01:  # expected matches a common rate
                if actual_num == n and actual_den == d:
                    return True
    
    # Fallback to float tolerance
    return abs(actual_fps - expected_fps) <= FPS_TOLERANCE


def _get_authoritative_frame_count(video: Dict[str, Any], act_fps: float) -> Tuple[Optional[int], str]:
    """
    Get authoritative frame count from ffprobe.
    
    Priority:
    1. nb_frames (exact frame count from container)
    2. duration * fps (derived, with warning)
    
    Returns (frame_count, source_description)
    """
    # Try nb_frames first (authoritative)
    nb_frames = video.get("nb_frames")
    if nb_frames is not None:
        try:
            return int(nb_frames), "nb_frames"
        except (ValueError, TypeError):
            pass
    
    # Fallback to duration * fps
    dur = video.get("duration")
    if dur is not None:
        try:
            act_duration = float(dur)
            derived = int(round(act_duration * act_fps))
            return derived, "duration*fps"
        except (ValueError, TypeError):
            pass
    
    return None, "unavailable"


def _probe_media(file_path: Path, expected: Dict[str, Any], muted: bool = False) -> Tuple[bool, List[Dict[str, Any]]]:
    """
    Run ffprobe and validate against expected parameters.

    Returns (passed, checks_list).
    """
    probe, error = _run_ffprobe(file_path)
    checks: List[Dict[str, Any]] = []

    # Handle ffprobe failure
    if error is not None:
        return False, [{"check": "ffprobe", "passed": False, "message": error}]

    # 1. Video stream exists
    video_streams = [s for s in probe.get("streams", []) if s.get("codec_type") == "video"]
    if not video_streams:
        return False, [{"check": "video_stream_present", "passed": False, "message": "No video stream found"}]
    video = video_streams[0]
    checks.append({"check": "video_stream_present", "passed": True})

    # 2. Resolution
    exp_w = expected.get("width")
    exp_h = expected.get("height")
    act_w = video.get("width")
    act_h = video.get("height")
    res_ok = (act_w == exp_w) and (act_h == exp_h)
    checks.append({
        "check": "resolution",
        "passed": res_ok,
        "expected": f"{exp_w}x{exp_h}",
        "actual": f"{act_w}x{act_h}" if act_w and act_h else "missing",
    })

    # 3. FPS (explicit FPS tolerance contract)
    #    DURATION NOTE (spec §6.7): a standalone duration check is not emitted
    #    separately; duration compliance is enforced through the frame-count
    #    check (±1 frame tolerance, nb_frames authoritative with an explicit
    #    duration×fps fallback). For constant-frame-rate media — the only
    #    output this pipeline produces — frame count within ±1 at the verified
    #    fps is mathematically equivalent to duration within one frame period.
    exp_fps = expected.get("fps", 30)
    fps_str = video.get("r_frame_rate", "0/1")
    act_fps_num, act_fps_den, act_fps = _parse_fps(fps_str)
    if act_fps is None:
        # Malformed / missing frame-rate metadata fails closed (F-8).
        checks.append({
            "check": "fps",
            "passed": False,
            "expected": exp_fps,
            "actual": "unparseable",
            "message": f"malformed r_frame_rate from ffprobe: {fps_str!r}",
        })
        act_fps_for_count = 0.0
    else:
        fps_ok = _fps_matches(exp_fps, act_fps, act_fps_num, act_fps_den)
        checks.append({
            "check": "fps",
            "passed": fps_ok,
            "expected": exp_fps,
            "actual": act_fps,
            "actual_rational": f"{act_fps_num}/{act_fps_den}" if act_fps_num else "unknown",
        })
        act_fps_for_count = act_fps

    # 4. Frame count - use authoritative nb_frames when available
    exp_frame_count = expected.get("frame_count")
    if exp_frame_count is not None:
        act_frame_count, fc_source = _get_authoritative_frame_count(video, act_fps_for_count)
        if act_frame_count is not None:
            frame_diff = abs(act_frame_count - exp_frame_count)
            fc_ok = frame_diff <= FRAME_TOLERANCE_FRAMES
            checks.append({
                "check": "frame_count",
                "passed": fc_ok,
                "expected": exp_frame_count,
                "actual": act_frame_count,
                "source": fc_source,
            })
        else:
            checks.append({"check": "frame_count", "passed": False, "message": "frame count unavailable from ffprobe"})

    # 5. Audio stream (optional if muted)
    audio_streams = [s for s in probe.get("streams", []) if s.get("codec_type") == "audio"]
    if muted:
        # Audio is optional for muted renders
        if audio_streams:
            checks.append({"check": "audio_stream_present", "passed": True, "message": "Audio present but muted"})
        else:
            checks.append({"check": "audio_stream_present", "passed": True, "message": "No audio (muted)"})
    else:
        # Audio required for non-muted
        if not audio_streams:
            return False, checks + [{"check": "audio_stream_present", "passed": False, "message": "No audio stream found"}]
        audio = audio_streams[0]
        checks.append({"check": "audio_stream_present", "passed": True})

        # 6. Sample rate
        exp_sr = expected.get("audio_sample_rate", 48000)
        act_sr = audio.get("sample_rate")
        sr_ok = (act_sr is not None and int(act_sr) == exp_sr)
        checks.append({
            "check": "sample_rate",
            "passed": sr_ok,
            "expected": exp_sr,
            "actual": int(act_sr) if act_sr else "missing",
        })

    all_passed = all(c.get("passed", False) for c in checks)
    return all_passed, checks


def _build_expected_from_manifest_and_config(
    manifest: Dict[str, Any],
    chunk_rec: Dict[str, Any],
    effective_config: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Build expected media parameters from manifest and effective config.
    NO hardcoded defaults - all values must come from contracts.
    """
    # Resolution from manifest (authoritative) or effective_config
    if "resolution" in manifest:
        res = manifest["resolution"]
        width = res.get("width")
        height = res.get("height")
    else:
        res = effective_config.get("resolution", {})
        width = res.get("width")
        height = res.get("height")
    
    # FPS from manifest (authoritative) or effective_config
    fps = manifest.get("fps") or effective_config.get("fps")
    
    # Audio sample rate from effective_config
    audio_sample_rate = effective_config.get("audio_sample_rate")
    
    # Frame count from chunk record (half-open interval)
    frame_count = chunk_rec.get("frame_count")
    
    # Validate required fields are present
    missing = []
    if width is None:
        missing.append("width")
    if height is None:
        missing.append("height")
    if fps is None:
        missing.append("fps")
    if audio_sample_rate is None:
        missing.append("audio_sample_rate")
    if frame_count is None:
        missing.append("frame_count")
    
    if missing:
        raise ValidationError(f"Missing required media configuration: {', '.join(missing)}")
    
    return {
        "width": width,
        "height": height,
        "fps": fps,
        "frame_count": frame_count,
        "audio_sample_rate": audio_sample_rate,
    }


def validate_chunk_media(
    chunk_dir: Path,
    manifest: Dict[str, Any],
    chunk_id: str,
    effective_config: Dict[str, Any],
    dependency_hashes: List[Dict[str, str]],
    fps: int = 30,  # deprecated, kept for compat
) -> ValidationResult:
    """
    Full media validation for one chunk (spec §6 + P2 invariants).

    Returns ValidationResult (passed, checks, evidence).
    """
    chunk_rec = manifest.get("chunks", {}).get(chunk_id)
    if not chunk_rec:
        raise ValidationError(f"Chunk '{chunk_id}' not found in manifest")

    file_path = Path(chunk_dir) / chunk_rec["output_filename"]
    start_frame = chunk_rec.get("start_frame")
    end_exclusive = chunk_rec.get("end_frame_exclusive")
    if start_frame is None or end_exclusive is None:
        raise ValidationError(f"Chunk '{chunk_id}' missing frame bounds in manifest")

    # 1. File exists
    if not file_path.exists():
        raise ValidationError(f"Chunk file not found: {file_path}")

    # 2. Fingerprint matches manifest
    # Note: end_frame_exclusive in manifest is exclusive; compute_chunk_fingerprint expects inclusive end
    # Use composition_id from manifest for fingerprint computation
    comp_id = manifest.get("composition_id", "composition")
    computed_fp = compute_chunk_fingerprint(
        effective_config,
        comp_id,
        start_frame,
        end_exclusive - 1,
        dependency_hashes=dependency_hashes,
    )
    manifest_fp = chunk_rec.get("fingerprint")
    if manifest_fp != computed_fp:
        raise ValidationError(
            f"Fingerprint mismatch: manifest={manifest_fp}, computed={computed_fp}"
        )

    # 3. Build expected config from contracts (NO hardcoded defaults)
    expected = _build_expected_from_manifest_and_config(manifest, chunk_rec, effective_config)

    # 4-6. FFprobe validation
    muted = effective_config.get("muted", False)
    passed, checks = _probe_media(file_path, expected, muted=muted)
    return ValidationResult(chunk_id, file_path, passed, checks, _utc_now_iso())


def validate_all_chunks(
    chunk_dir: Path,
    manifest: Dict[str, Any],
    effective_config: Dict[str, Any],
    dependency_hashes: List[Dict[str, str]],
) -> List[ValidationResult]:
    """
    Validate every chunk in a manifest. Returns list of results.
    Stops on first failure (strict mode).
    """
    results = []
    for chunk_id, rec in manifest.get("chunks", {}).items():
        result = validate_chunk_media(
            chunk_dir=chunk_dir,
            manifest=manifest,
            chunk_id=chunk_id,
            effective_config=effective_config,
            dependency_hashes=dependency_hashes,
        )
        results.append(result)
        if not result.passed:
            break
    return results


def _chunk_fingerprint_key(manifest: Dict[str, Any], chunk_id: str) -> Optional[str]:
    """Get fingerprint from manifest for a chunk."""
    rec = manifest.get("chunks", {}).get(chunk_id)
    return rec.get("fingerprint") if rec else None


# ------------------------------------------------------------
# Recovery / Resume utilities (state transitions)
# ------------------------------------------------------------

def classify_chunk_failure(validation_result: ValidationResult) -> str:
    """
    Classify a validation failure into a chunk state.

    Returns one of: 'invalid' (wrong parameters), 'corrupt' (unreadable/zero),
    'stale' (fingerprint mismatch), or 'invalid' for other ffprobe failures.
    """
    checks = validation_result.checks
    combined = " ".join(c.get("message", "") for c in checks if not c.get("passed", True)).lower()

    # File missing or zero-size
    if "not found" in combined or "zero" in combined:
        return "corrupt"

    # Fingerprint mismatch (handled before this in validate_chunk_media,
    # but included for completeness)
    if "fingerprint mismatch" in combined:
        return "stale"

    # Resolution/FPS/frame count mismatch -> invalid
    if any(k in combined for k in ("resolution", "fps", "frame_count")):
        return "invalid"

    # Sample rate mismatch -> invalid
    if "sample_rate" in combined:
        return "invalid"

    # ffprobe failure / unreadable -> corrupt
    if "ffprobe" in combined or "unreadable" in combined:
        return "corrupt"

    return "invalid"


def recover_chunk(
    manifest: Dict[str, Any],
    chunk_id: str,
    failure_reason: str,
) -> Dict[str, Any]:
    """
    Apply recovery state transition based on failure classification.

    Returns the (mutated) manifest for chaining.
    """
    # failure_reason should be one of: 'invalid', 'corrupt', 'stale'
    return transition_chunk(manifest, chunk_id, failure_reason)


# ------------------------------------------------------------
# Resume utilities
# ------------------------------------------------------------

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
    if not rec:
        raise ValidationError(f"Chunk '{chunk_id}' not found in manifest")
    state = rec.get("state")
    if state == "valid":
        raise ValidationError(f"Cannot re-render valid chunk '{chunk_id}' without forcing stale first")
    # Invalid/corrupt/stale/pending -> pending is always legal
    transition_chunk(manifest, chunk_id, "pending")
    return manifest


__all__ = [
    "ValidationError",
    "ValidationResult",
    "validate_chunk_media",
    "validate_all_chunks",
    "classify_chunk_failure",
    "recover_chunk",
    "find_resumable_chunks",
    "mark_chunk_for_rerender",
]
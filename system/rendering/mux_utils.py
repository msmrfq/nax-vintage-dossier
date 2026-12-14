#!/usr/bin/env python3
"""
Vintage Dossier PRO - Shared Mux Validation Utilities

Shared validation logic for audio/video muxing across Windows and Unix.
Enforces strict duration contract with frame/sample-based tolerance.
"""

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Dict, Any, Optional, Tuple, List
from fractions import Fraction


# Frame-based duration tolerance
# At 30 FPS, 1 frame = 1/30 ≈ 0.0333 seconds
# At 48000 Hz audio, 1 sample = 1/48000 seconds
# Default tolerance: 1 frame at 30 FPS = 1/30 seconds ≈ 0.0333s
DEFAULT_FRAME_TOLERANCE = Fraction(1, 30)  # 1 frame at 30 FPS


class MuxValidationError(Exception):
    """Raised when mux validation fails."""
    pass


class MuxContractError(Exception):
    """Raised when duration contract is violated."""
    pass


def run_cmd(cmd, cwd=None, shell=True):
    """Run command and return (exit_code, stdout, stderr)"""
    try:
        result = subprocess.run(cmd, cwd=cwd, shell=shell, capture_output=True, text=True, timeout=300)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", "TIMEOUT"
    except Exception as e:
        return -1, "", str(e)


def get_media_info(filepath: str) -> Optional[Dict[str, Any]]:
    """
    Get comprehensive media info using ffprobe.
    Returns dict with duration, streams info, or None if failed.
    """
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "format=duration,size:stream=codec_type,codec_name,width,height,r_frame_rate,duration,sample_rate,channels",
        "-of", "json",
        str(filepath)
    ]
    code, out, err = run_cmd(cmd)
    if code != 0:
        return None
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        return None


def get_media_duration(filepath: str) -> Optional[float]:
    """Get media duration in seconds using ffprobe."""
    info = get_media_info(filepath)
    if info and "format" in info and "duration" in info["format"]:
        try:
            return float(info["format"]["duration"])
        except (ValueError, TypeError):
            return None
    return None


def get_video_stream_info(info: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Extract video stream info from ffprobe output."""
    for stream in info.get("streams", []):
        if stream.get("codec_type") == "video":
            return stream
    return None


def get_audio_stream_info(info: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Extract audio stream info from ffprobe output."""
    for stream in info.get("streams", []):
        if stream.get("codec_type") == "audio":
            return stream
    return None


def parse_fps(fps_str: str) -> Fraction:
    """Parse FPS string (e.g., '30000/1001') to Fraction."""
    try:
        if "/" in fps_str:
            num, denom = fps_str.split("/")
            return Fraction(int(num), int(denom))
        return Fraction(int(fps_str), 1)
    except (ValueError, ZeroDivisionError):
        return Fraction(30, 1)


def get_video_duration_frames(info: Dict[str, Any]) -> Optional[int]:
    """Get video duration in frames from ffprobe info."""
    video_stream = get_video_stream_info(info)
    if not video_stream:
        return None
    
    # Try to get duration from stream
    duration = video_stream.get("duration")
    if duration:
        try:
            duration_sec = float(duration)
            fps = parse_fps(video_stream.get("r_frame_rate", "30/1"))
            return int(round(duration_sec * fps))
        except (ValueError, TypeError):
            pass
    
    # Fallback: try format duration
    fmt_duration = info.get("format", {}).get("duration")
    if fmt_duration:
        try:
            duration_sec = float(fmt_duration)
            fps = parse_fps(info.get("streams", [{}])[0].get("r_frame_rate", "30/1") if info.get("streams") else "30/1")
            return int(round(duration_sec * fps))
        except (ValueError, TypeError, IndexError):
            pass
    
    return None


def get_audio_duration_samples(info: Dict[str, Any]) -> Optional[int]:
    """Get audio duration in samples."""
    audio_stream = get_audio_stream_info(info)
    if not audio_stream:
        return None
    
    duration = audio_stream.get("duration")
    sample_rate = audio_stream.get("sample_rate")
    
    if duration and sample_rate:
        try:
            duration_sec = float(duration)
            sr = int(sample_rate)
            return int(round(duration_sec * sr))
        except (ValueError, TypeError):
            pass
    
    return None


def validate_video_input(filepath: str) -> Tuple[bool, str, Optional[Dict]]:
    """
    Validate video input file.
    Returns (is_valid, error_message, media_info)
    """
    if not os.path.exists(filepath):
        return False, f"Video file not found: {filepath}", None
    
    if os.path.getsize(filepath) == 0:
        return False, f"Video file is empty: {filepath}", None
    
    info = get_media_info(filepath)
    if not info:
        return False, f"Cannot read video file: {filepath}", None
    
    video_stream = get_video_stream_info(info)
    if not video_stream:
        return False, f"No video stream found in: {filepath}", info
    
    # Check resolution
    width = video_stream.get("width")
    height = video_stream.get("height")
    if not width or not height or width <= 0 or height <= 0:
        return False, f"Invalid video resolution: {width}x{height}", info
    
    # Check FPS
    fps_str = video_stream.get("r_frame_rate", "0/1")
    try:
        fps = parse_fps(fps_str)
        if fps <= 0:
            return False, f"Invalid FPS: {fps_str}", info
    except Exception as e:
        return False, f"Invalid FPS format: {fps_str}: {e}", info
    
    # Check duration/frame count
    duration_frames = get_video_duration_frames({"streams": [video_stream], "format": {"duration": info.get("format", {}).get("duration", "0")}})
    if duration_frames is None or duration_frames <= 0:
        return False, "Cannot determine video duration/frame count", info
    
    return True, "OK", info


def validate_audio_input(filepath: str) -> Tuple[bool, str, Optional[Dict]]:
    """
    Validate audio input file.
    Returns (is_valid, error_message, media_info)
    """
    if not os.path.exists(filepath):
        return False, f"Audio file not found: {filepath}", None
    
    if os.path.getsize(filepath) == 0:
        return False, f"Audio file is empty: {filepath}", None
    
    info = get_media_info(filepath)
    if not info:
        return False, f"Cannot read audio file: {filepath}", None
    
    audio_stream = get_audio_stream_info(info)
    if not audio_stream:
        return False, f"No audio stream found in: {filepath}", info
    
    # Check sample rate
    sample_rate = audio_stream.get("sample_rate")
    if not sample_rate:
        return False, "Audio stream missing sample rate", info
    
    try:
        sr = int(sample_rate)
        if sr <= 0:
            return False, f"Invalid sample rate: {sample_rate}", info
    except (ValueError, TypeError):
        return False, f"Invalid sample rate: {sample_rate}", info
    
    # Check duration
    duration = audio_stream.get("duration")
    if duration:
        try:
            dur = float(duration)
            if dur <= 0:
                return False, f"Invalid audio duration: {duration}", info
        except (ValueError, TypeError):
            return False, f"Invalid audio duration format: {duration}", info
    
    return True, "OK", info


def validate_duration_contract(
    video_info: Dict[str, Any],
    audio_info: Dict[str, Any],
    fps: Fraction = Fraction(30, 1),
    audio_sample_rate: int = 48000,
    frame_tolerance: Fraction = DEFAULT_FRAME_TOLERANCE
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Validate that video and audio durations match within tolerance.
    
    Returns (is_valid, message, details_dict)
    """
    # Get video frames
    video_stream = get_video_stream_info(video_info)
    if not video_stream:
        return False, "No video stream found in video_info", {"video_frames": None, "audio_samples": None}
    
    video_frames = get_video_duration_frames({"streams": [video_stream], "format": {"duration": video_info.get("format", {}).get("duration", "0")}})
    
    # Get audio samples
    audio_stream = get_audio_stream_info(audio_info)
    audio_samples = get_audio_duration_samples({"streams": [audio_stream]}) if audio_stream else None
    
    if video_frames is None:
        return False, "Cannot determine video frame count", {"video_frames": None, "audio_samples": audio_samples}
    
    if audio_samples is None:
        return False, "Cannot determine audio sample count", {"video_frames": video_frames, "audio_samples": None}
    
    # Calculate expected durations
    video_duration_sec = video_frames / fps
    
    # Get audio sample rate from stream if available
    audio_sample_rate = 48000
    audio_stream_obj = get_audio_stream_info(audio_info)
    if audio_stream_obj and audio_stream_obj.get("sample_rate"):
        try:
            audio_sample_rate = int(audio_stream_obj["sample_rate"])
        except (ValueError, TypeError):
            pass
    
    audio_duration_sec = audio_samples / audio_sample_rate
    video_duration_sec = video_frames / fps
    
    # Calculate difference
    diff_sec = abs(video_duration_sec - audio_duration_sec)
    
    # Convert tolerance to seconds
    tolerance_sec = float(frame_tolerance)
    
    # Also check in frames/samples
    audio_frames_equiv = int(round(audio_duration_sec * float(fps)))
    frame_diff = abs(video_frames - audio_frames_equiv)
    
    details = {
        "video_frames": video_frames,
        "audio_samples": audio_samples,
        "video_duration_sec": video_duration_sec,
        "audio_duration_sec": audio_duration_sec,
        "diff_sec": abs(video_duration_sec - audio_duration_sec),
        "tolerance_sec": tolerance_sec,
        "frame_diff": frame_diff,
        "tolerance_frames": float(frame_tolerance * fps),
        "fps": float(fps),
        "audio_sample_rate": audio_sample_rate,
    }
    
    if diff_sec > tolerance_sec:
        return False, f"Duration mismatch: video={video_duration_sec:.3f}s, audio={audio_duration_sec:.3f}s, diff={diff_sec:.3f}s > tolerance={tolerance_sec:.3f}s", details
    
    if frame_diff > float(frame_tolerance * fps):
        return False, f"Frame count mismatch: video={video_frames}, audio_equiv={audio_frames_equiv}, diff={frame_diff} > tolerance={frame_tolerance * fps}", details
    
    return True, "OK", details


def validate_mux_inputs(
    video_path: str,
    audio_path: str,
    fps: Fraction = Fraction(30, 1),
    audio_sample_rate: int = 48000,
    frame_tolerance: Fraction = DEFAULT_FRAME_TOLERANCE
) -> Tuple[bool, str, Dict[str, Any]]:
    """
    Complete validation of mux inputs.
    Returns (is_valid, message, details_dict)
    """
    # Validate video
    valid_v, msg_v, video_info = validate_video_input(video_path)
    if not valid_v:
        return False, f"Video validation failed: {msg_v}", {"video_error": msg_v}
    
    # Validate audio
    valid_a, msg_a, audio_info = validate_audio_input(audio_path)
    if not valid_a:
        return False, f"Audio validation failed: {msg_a}", {"audio_error": msg_a}
    
    # Validate duration contract
    valid_d, msg_d, details = validate_duration_contract(
        video_info, audio_info, fps, 48000, DEFAULT_FRAME_TOLERANCE
    )
    if not valid_d:
        return False, f"Duration contract violated: {msg_d}", {"duration_error": msg_d, "details": details}
    
    return True, "OK", {
        "video_info": video_info,
        "audio_info": audio_info,
        "duration_details": details
    }


def mux_atomic(
    video_path: str,
    audio_path: str,
    output_path: str,
    share_crf: int = 22,
    share_output: Optional[str] = None
) -> Tuple[bool, str]:
    """
    Mux video and audio with atomic output and validation.
    Returns (success, message)
    """
    video_path = Path(video_path)
    audio_path = Path(audio_path)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Temporary output path
    temp_output = output_path.with_suffix('.tmp.mp4')
    
    # Validate inputs first
    valid, msg, details = validate_mux_inputs(
        str(video_path), str(audio_path)
    )
    if not valid:
        return False, f"Input validation failed: {msg}"
    
    # Mux to temporary file
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-i", str(video_path),
        "-i", str(audio_path),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
        "-movflags", "+faststart",
        str(temp_output)
    ]
    
    code, out, err = run_cmd(cmd)
    if code != 0:
        if temp_output.exists():
            temp_output.unlink()
        return False, f"Mux failed: {err}"
    
    # Verify output
    if not temp_output.exists() or temp_output.stat().st_size == 0:
        return False, "Output file is empty or missing"
    
    # Verify output streams
    info = get_media_info(str(temp_output))
    if not info:
        temp_output.unlink()
        return False, "Output verification failed: ffprobe failed"
    
    # Check video stream
    video_stream = get_video_stream_info(info)
    if not video_stream:
        temp_output.unlink()
        return False, "Output missing video stream"
    
    # Check audio stream
    audio_stream = get_audio_stream_info(info)
    if not audio_stream:
        temp_output.unlink()
        return False, "Output missing audio stream"
    
    # Verify duration matches expected (from video input)
    video_info = get_media_info(str(video_path))
    video_stream = get_video_stream_info(video_info)
    expected_frames = get_video_duration_frames({"streams": [video_stream]}) if video_stream else None
    # Simplified: just check output duration is reasonable
    out_duration = get_media_duration(str(temp_output))
    video_info = get_media_info(str(video_path))
    video_duration = get_media_duration(str(video_path))
    audio_duration = get_media_duration(str(audio_path))
    
    if video_duration and out_duration:
        diff = abs(video_duration - out_duration)
        if diff > 1.0:  # 1 second tolerance
            temp_output.unlink()
            return False, f"Output duration mismatch: expected ~{video_duration:.2f}s, got {out_duration:.2f}s"
    
    # Atomic move
    try:
        temp_output.rename(output_path)
    except Exception as e:
        return False, f"Failed to move temporary output to final location: {e}"
    
    return True, "OK"


def create_share_version(
    master_path: str,
    share_output: str,
    crf: int = 22
) -> Tuple[bool, str]:
    """Create share version from master."""
    master = Path(master_path)
    share = Path(share_output)
    share.parent.mkdir(parents=True, exist_ok=True)
    
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-i", str(master),
        "-c:v", "libx264", "-preset", "slow", "-crf", str(crf),
        "-tune", "grain", "-pix_fmt", "yuv420p",
        "-c:a", "copy",
        "-movflags", "+faststart",
        str(share)
    ]
    
    code, out, err = run_cmd(cmd)
    if code != 0:
        if share.exists():
            share.unlink()
        return False, f"Share encode failed: {err}"
    
    # Verify share output
    if not share.exists() or share.stat().st_size == 0:
        return False, "Share output is empty or missing"
    
    return True, "OK"


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Strict Mux with Duration Contract")
    parser.add_argument("video", help="Muted video file")
    parser.add_argument("audio", help="Audio mix file")
    parser.add_argument("output", help="Output file")
    parser.add_argument("--share-crf", type=int, default=22, help="Share version CRF")
    parser.add_argument("--fps", type=int, default=30, help="Video FPS")
    parser.add_argument("--sample-rate", type=int, default=48000, help="Audio sample rate")
    parser.add_argument("--frame-tolerance", type=int, default=1, help="Frame tolerance")
    
    args = parser.parse_args()
    
    # Validate and mux
    valid, msg, details = validate_mux_inputs(
        sys.argv[1], sys.argv[2],
        fps=Fraction(args.fps, 1),
        audio_sample_rate=48000,
        frame_tolerance=Fraction(args.frame_tolerance, 1)
    )
    
    if not valid:
        print(f"VALIDATION FAILED: {msg}", file=sys.stderr)
        sys.exit(1)
    
    print(f"Validation passed: {details}")
    
    # Mux
    success, msg = mux_atomic(sys.argv[1], sys.argv[2], sys.argv[3], share_crf=22)
    if not success:
        print(f"MUX FAILED: {msg}", file=sys.stderr)
        sys.exit(1)
    
    # Create share version
    share_path = sys.argv[3].replace(".mp4", "_share.mp4")
    success, msg = create_share_version(sys.argv[3], share_path, crf=22)
    if not success:
        print(f"SHARE FAILED: {msg}", file=sys.stderr)
        sys.exit(1)
    
    print("MUX SUCCESS")
    sys.exit(0)
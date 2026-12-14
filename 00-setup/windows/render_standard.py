#!/usr/bin/env python3
"""
Vintage Dossier PRO - Standard Render Wrapper (Windows)

Production entrypoint for short renders (< 2 minutes).
Uses shared rendering configuration from system/rendering/config_loader.py
Validates against render_job.schema.json contract.
"""

import sys
import os
import subprocess
import json
import argparse
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple

# Add system/rendering to path for config_loader and the canonical job builder
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "system", "rendering"))
from config_loader import load_render_config, get_remotion_render_args, RenderConfigError, validate_against_schema
from render_job import build_job_for_execution, RenderJobError

# Import jsonschema for job validation
try:
    import jsonschema
    HAS_JSONSCHEMA = True
except ImportError:
    HAS_JSONSCHEMA = False


# Contract paths
PROJECT_ROOT = Path(__file__).parent.parent.parent
CONTRACTS_DIR = PROJECT_ROOT / "system" / "contracts"
RENDER_JOB_SCHEMA_PATH = CONTRACTS_DIR / "render_job.schema.json"


class RenderStandardError(Exception):
    """Raised when standard render fails."""
    pass


def run_cmd(cmd: List[str], cwd: Optional[str] = None, env: Optional[Dict] = None) -> Tuple[int, str, str]:
    """Run command and return (exit_code, stdout, stderr) using safe subprocess arrays."""
    try:
        result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=3600)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", "TIMEOUT"
    except Exception as e:
        return -1, "", str(e)


def get_composition_duration(engine_dir: str, comp_id: str) -> Optional[int]:
    """Get total frames for a composition."""
    # Use npx.cmd on Windows, npx on Unix
    npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
    code, out, err = run_cmd([npx_cmd, "remotion", "compositions"], cwd=engine_dir)
    if code != 0:
        return None
    
    for line in out.split('\n'):
        parts = line.split()
        if len(parts) >= 4 and parts[0] == comp_id:
            try:
                return int(parts[3])
            except:
                pass
    return None


def validate_output(output_path: Path, expected_duration: float, expected_fps: int = 30, 
                    expected_resolution: Optional[Dict[str, int]] = None) -> Tuple[bool, str]:
    """Validate rendered output with ffprobe."""
    if not output_path.exists():
        return False, f"Output file does not exist: {output_path}"
    
    if output_path.stat().st_size == 0:
        return False, f"Output file is empty: {output_path}"
    
    # ffprobe validation
    cmd = [
        "ffprobe", "-v", "error",
        "-show_entries", "stream=codec_type,width,height,r_frame_rate,duration",
        "-show_entries", "format=duration,size",
        "-of", "json",
        str(output_path)
    ]
    code, out, err = run_cmd(cmd)
    if code != 0:
        return False, f"FFprobe failed: {err}"
    
    try:
        probe_data = json.loads(out)
    except json.JSONDecodeError:
        return False, "FFprobe output not valid JSON"
    
    # Check video stream
    video_streams = [s for s in probe_data.get("streams", []) if s.get("codec_type") == "video"]
    if not video_streams:
        return False, "No video stream found in output"
    
    stream = video_streams[0]
    
    # Check resolution
    if expected_resolution:
        width = stream.get("width")
        height = stream.get("height")
        if width != expected_resolution.get("width") or height != expected_resolution.get("height"):
            return False, f"Resolution mismatch: expected {expected_resolution['width']}x{expected_resolution['height']}, got {width}x{height}"
    
    # Check FPS
    fps_str = stream.get("r_frame_rate", "0/1")
    try:
        num, denom = map(int, fps_str.split("/"))
        actual_fps = num / denom if denom != 0 else 0
    except:
        actual_fps = 0
    
    if abs(actual_fps - expected_fps) > 0.1:
        return False, f"FPS mismatch: expected {expected_fps}, got {actual_fps}"
    
    # Check duration (1 frame tolerance at 30fps = 1/30s ≈ 0.033s)
    duration = float(stream.get("duration", 0))
    if abs(duration - expected_duration) > 1.0 / expected_fps + 0.01:
        return False, f"Duration mismatch: expected {expected_duration:.3f}s, got {duration:.3f}s"
    
    return True, "OK"


def load_job_schema() -> Dict[str, Any]:
    """Load render job schema."""
    if not RENDER_JOB_SCHEMA_PATH.exists():
        raise RenderStandardError(f"Render job schema not found: {RENDER_JOB_SCHEMA_PATH}")
    
    try:
        with open(RENDER_JOB_SCHEMA_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except json.JSONDecodeError as e:
        raise RenderStandardError(f"Invalid JSON in render job schema: {e}")


def validate_job_contract(job_config: Dict[str, Any]) -> None:
    """Validate render job against schema."""
    if not HAS_JSONSCHEMA:
        raise RenderStandardError("jsonschema package not installed - job validation is mandatory. Install with: pip install jsonschema")
    
    schema = load_job_schema()
    try:
        jsonschema.validate(instance=job_config, schema=schema)
    except jsonschema.ValidationError as e:
        raise RenderStandardError(f"Job contract validation failed: {e.message}")


def build_job_config(
    comp_id: str,
    output_path: Path,
    render_config: Dict[str, Any],
    total_frames: int,
    start_frame: int = 0,
    end_frame: Optional[int] = None
) -> Dict[str, Any]:
    """
    Build the canonical v2 RenderJob for this execution.

    Delegates to the shared builder (render_job.build_job_for_execution) so
    Windows and Unix entrypoints emit byte-identical contract-conformant
    jobs (F-01 fix). Remotion frame ranges are inclusive internally; the
    job contract carries the half-open equivalent:
        end_frame_exclusive = inclusive_end + 1
    """
    if end_frame is None:
        end_frame = total_frames - 1  # inclusive Remotion convention
    return build_job_for_execution(
        composition_id=comp_id,
        output_path=str(output_path),
        effective_render_config=dict(render_config),
        total_frames=total_frames,
        start_frame=start_frame,
        end_frame_exclusive=end_frame + 1,
    )


def parse_args() -> argparse.Namespace:
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Vintage Dossier PRO - Standard Render (short videos)",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Standard render
  python render_standard.py ExampleFalklands1982 ../../99-exports/falklands_muted.mp4
  
  # With profile override
  python render_standard.py ExampleFalklands1982 ../../99-exports/falklands_muted.mp4 --profile local-1080p
  
  # With quality override
  python render_standard.py ExampleFalklands1982 ../../99-exports/falklands_muted.mp4 --quality preview
  
  # With explicit CRF
  python render_standard.py ExampleFalklands1982 ../../99-exports/falklands_muted.mp4 --crf 24
  
  # With frame range (for partial renders)
  python render_standard.py ExampleFalklands1982 ../../99-exports/falklands_muted.mp4 --frames 0-59
"""
    )
    parser.add_argument("comp_id", help="Composition ID")
    parser.add_argument("output_path", help="Output video path (must end with .mp4)")
    parser.add_argument("--profile", default="local-standard", 
                        choices=["local-standard", "local-1080p", "ci-standard"],
                        help="Render profile (default: local-standard)")
    parser.add_argument("--frames", help="Frame range (e.g., '0-59' or '100-199')")
    parser.add_argument("--concurrency", type=int, help="Override concurrency (1-8)")
    parser.add_argument("--crf", type=int, help="Override CRF (15-28)")
    parser.add_argument("--scale", type=float, help="Override scale factor (0.25-1.0)")
    parser.add_argument("--quality", choices=["preview", "master", "share"], help="Quality tier")
    parser.add_argument("--muted", action="store_true", default=True, help="Render muted (default: True)")
    parser.add_argument("--unmuted", action="store_false", dest="muted", help="Render with audio")
    parser.add_argument("--log-level", default="error", choices=["verbose", "info", "warn", "error"], 
                        help="Log level (default: error)")
    parser.add_argument("--skip-validation", action="store_true", help="Skip job contract validation (not recommended)")
    parser.add_argument("--preflight", action="store_true", help="Print preflight config and exit")
    
    return parser.parse_args()


def main():
    args = parse_args()
    
    comp_id = args.comp_id
    output_path = Path(args.output_path).resolve()
    
    # Validate output path
    if not str(output_path).endswith(".mp4"):
        print(f"ERROR: Output path must end with .mp4: {output_path}", file=sys.stderr)
        sys.exit(1)
    
    # Ensure output directory exists
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Build CLI overrides
    cli_overrides = {}
    if args.concurrency is not None:
        cli_overrides["concurrency"] = args.concurrency
    if args.crf is not None:
        cli_overrides["crf"] = args.crf
    if args.scale is not None:
        cli_overrides["scale"] = args.scale
    if args.quality is not None:
        cli_overrides["quality_tier"] = args.quality
    if not args.muted:
        cli_overrides["muted"] = False
    if args.log_level:
        cli_overrides["log_level"] = args.log_level
    
    # Load render configuration
    try:
        render_config = load_render_config(profile=args.profile, cli_overrides=cli_overrides)
    except RenderConfigError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Force muted for standard short renders (can be overridden with --unmuted)
    render_config["muted"] = args.muted
    
    # Preflight check
    if args.preflight:
        from config_loader import print_config_summary
        print_config_summary(render_config)
        return 0
    
    # Find engine directory
    engine_dir = (Path(__file__).parent / ".." / "engine").resolve()
    
    if not (engine_dir / "package.json").exists():
        print(f"ERROR: Engine directory not found: {engine_dir}", file=sys.stderr)
        sys.exit(1)
    
    # Get total frames for composition
    total_frames = get_composition_duration(str(engine_dir), comp_id)
    if total_frames is None:
        print(f"ERROR: Composition '{comp_id}' not found", file=sys.stderr)
        sys.exit(1)
    
    # Parse frame range
    start_frame = 0
    end_frame = total_frames - 1
    if args.frames:
        try:
            parts = args.frames.split("-")
            if len(parts) == 2:
                start_frame = int(parts[0])
                end_frame = int(parts[1])
            else:
                raise ValueError
        except:
            print(f"ERROR: Invalid frame range format: {args.frames}. Use 'start-end' (e.g., '0-59')", file=sys.stderr)
            sys.exit(1)
        
        if start_frame < 0 or end_frame >= total_frames or start_frame > end_frame:
            print(f"ERROR: Frame range {start_frame}-{end_frame} out of bounds (0-{total_frames-1})", file=sys.stderr)
            sys.exit(1)
    
    frames_to_render = end_frame - start_frame + 1
    expected_duration = frames_to_render / render_config["fps"]
    
    # Build job configuration for validation (canonical shared builder;
    # fail-closed: builder validates against the v2 contract before returning)
    try:
        job_config = build_job_config(
            comp_id=comp_id,
            output_path=output_path,
            render_config=render_config,
            total_frames=total_frames,
            start_frame=start_frame,
            end_frame=end_frame
        )
    except RenderJobError as e:
        print(f"ERROR: Job contract violation: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Validate job contract
    if not args.skip_validation:
        try:
            validate_job_contract(job_config)
        except RenderStandardError as e:
            print(f"ERROR: Job validation failed: {e}", file=sys.stderr)
            sys.exit(1)
    
    # Generate remotion CLI arguments
    frames_str = f"{start_frame}-{end_frame}" if (start_frame > 0 or end_frame < total_frames - 1) else None
    remotion_args = get_remotion_render_args(
        render_config,
        comp_id=comp_id,
        output_path=str(output_path),
        frames=frames_str
    )
    
    # Execute remotion render
    print(f"Rendering {comp_id} frames {start_frame}-{end_frame} ({frames_to_render} frames) -> {output_path}")
    print(f"Expected duration: {expected_duration:.3f}s at {render_config['fps']}fps")
    
    code, out, err = run_cmd(remotion_args, cwd=str(engine_dir))
    
    if code != 0:
        print(f"RENDER FAILED (exit code {code}): {err}", file=sys.stderr)
        # Clean up partial output
        if output_path.exists():
            try:
                output_path.unlink()
            except:
                pass
        sys.exit(code)
    
    # Validate output
    expected_resolution = render_config["resolution"]
    valid, msg = validate_output(
        output_path,
        expected_duration=expected_duration,
        expected_fps=render_config["fps"],
        expected_resolution=expected_resolution
    )
    
    if not valid:
        print(f"OUTPUT VALIDATION FAILED: {msg}", file=sys.stderr)
        # Clean up invalid output
        if output_path.exists():
            try:
                output_path.unlink()
            except:
                pass
        sys.exit(1)
    
    # Get final file info
    final_size = output_path.stat().st_size
    print(f"DONE -> {output_path} ({final_size:,} bytes, {expected_duration:.3f}s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
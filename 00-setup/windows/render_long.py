#!/usr/bin/env python3
"""
Vintage Dossier PRO - Chunked Long Render (Windows)

Platform adapter for the canonical P3 chunk lifecycle.

This script is a THIN platform adapter:
- Argument parsing, configuration loading, dependency collection.
- Invokes the shared lifecycle module (system/rendering/chunk_execution.py)
  for ALL chunk reuse / recovery / validation / promotion decisions.
- The only platform-specific logic is the Remotion renderer callback.

NO chunk lifecycle logic lives here. The lifecycle lives in
chunk_execution.py so Windows, Bash and tests share one implementation.
"""

import sys
import os
import subprocess
from pathlib import Path
from typing import Dict, Any, Tuple

# Canonical import surface: repo root + system/rendering + system/contracts.
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
for _p in (_REPO_ROOT / "system" / "rendering", _REPO_ROOT / "system" / "contracts"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from config_loader import load_render_config, get_remotion_render_args, print_config_summary  # noqa: E402
from chunk_planner import plan_chunks  # noqa: E402
from chunk_fingerprint import compute_chunk_fingerprint, collect_renderer_dependency_hashes  # noqa: E402
from chunk_manifest import create_chunk_manifest, load_manifest, save_manifest_atomic  # noqa: E402
from chunk_execution import (  # noqa: E402
    ChunkExecutionRequest,
    ChunkExecutionError,
    RendererOutcome,
    execute_chunk,
)
from render_job import build_job_for_execution  # noqa: E402


def run_cmd(cmd, cwd=None, env=None, shell=True):
    """Run command and return (exit_code, stdout, stderr)"""
    try:
        result = subprocess.run(cmd, cwd=cwd, env=env, shell=shell, capture_output=True, text=True, timeout=3600)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", "TIMEOUT"
    except Exception as e:
        return -1, "", str(e)


def get_composition_duration(engine_dir, comp_id):
    """Get total frames for a composition"""
    npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
    code, out, err = run_cmd([npx_cmd, "remotion", "compositions"], cwd=engine_dir)
    if code != 0:
        return None

    for line in out.split('\n'):
        parts = line.split()
        if len(parts) >= 4 and parts[0] == comp_id:
            try:
                return int(parts[3])
            except Exception:
                pass
    return None


def make_remotion_renderer(engine_dir: str, comp_id: str, render_config: Dict[str, Any]):
    """
    Platform renderer callback for chunk_execution.execute_chunk().

    Contract: builds Remotion args via the canonical config utility, invokes
    the process with an explicit argument array (no shell interpolation),
    and returns a RendererOutcome. Success requires exit code 0 AND an
    existing non-empty output file.
    """
    def renderer(request, chunk_record) -> RendererOutcome:
        output_path = Path(request.chunk_dir) / chunk_record["output_filename"]
        start = chunk_record["start_frame"]
        end_exclusive = chunk_record["end_frame_exclusive"]
        frames_str = f"{start}-{end_exclusive - 1}"  # Remotion inclusive end

        args = get_remotion_render_args(
            render_config,
            comp_id=comp_id,
            output_path=str(output_path),
            frames=frames_str,
        )

        print(f"  Rendering frames {frames_str} -> {output_path}")
        code, out, err = run_cmd(args, cwd=engine_dir, shell=False)
        return RendererOutcome(ok=(code == 0), output_path=output_path,
                               stdout=out, stderr=err, exit_code=code)

    return renderer


def concat_and_mux(
    chunk_dir: Path,
    output_path: Path,
    mix_wav_path: Path,
    expected_duration: float = None
) -> Tuple[bool, str]:
    """Concatenate chunks and mux with audio"""
    list_path = chunk_dir / "list.txt"
    chunks = sorted([f for f in chunk_dir.iterdir() if f.name.startswith("part_") and f.suffix == ".mp4"])

    if not chunks:
        return False, "No chunks found to concatenate"

    with open(list_path, 'w') as f:
        for chunk in chunks:
            f.write(f"file '{chunk}'\n")

    concat_video = chunk_dir / "concatenated.mp4"
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "concat", "-safe", "0", "-i", str(list_path),
        "-c:v", "copy",
        str(concat_video)
    ]
    code, out, err = run_cmd(cmd)
    if code != 0:
        return False, f"Concat failed: {err}"

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-i", str(concat_video),
        "-i", str(mix_wav_path),
        "-map", "0:v", "-map", "1:a",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
        "-movflags", "+faststart",
        str(output_path)
    ]
    code, out, err = run_cmd(cmd)
    if code != 0:
        return False, f"Mux failed: {err}"

    cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration,size", "-of", "csv=p=0", str(output_path)]
    code, out, err = run_cmd(cmd)
    if code != 0:
        return False, f"Output verification failed: {err}"

    output_duration = float(out.strip().split(',')[0])
    if expected_duration and abs(output_duration - expected_duration) > 1.0:
        return False, f"Duration mismatch: expected ~{expected_duration:.1f}s, got {output_duration:.1f}s"

    return True, f"OK (duration: {output_duration:.1f}s)"


def parse_args():
    """Parse command line arguments"""
    import argparse
    parser = argparse.ArgumentParser(description="Vintage Dossier PRO - Chunked Long Render")
    parser.add_argument("comp_id", help="Composition ID")
    parser.add_argument("output_path", help="Output video path")
    parser.add_argument("mix_wav", help="Mix WAV audio file")
    parser.add_argument("--profile", default="local-standard", help="Render profile")
    parser.add_argument("--chunk-seconds", type=int, help="Chunk duration in seconds")
    parser.add_argument("--concurrency", type=int, help="Override concurrency")
    parser.add_argument("--crf", type=int, help="Override CRF")
    parser.add_argument("--scale", type=float, help="Override scale factor")
    parser.add_argument("--quality", choices=["preview", "master", "share"], help="Quality tier")
    parser.add_argument("--skip-preflight", action="store_true", help="Skip preflight checks")
    parser.add_argument("--resume", action="store_true", help="Resume from existing manifest")
    parser.add_argument("--force-rerender", nargs="*", help="Force re-render specific chunks")
    return parser.parse_args()


def main():
    args = parse_args()

    comp_id = args.comp_id
    output_path = Path(args.output_path).resolve()
    mix_wav = Path(args.mix_wav).resolve()

    if not output_path.parent.exists():
        print(f"Output directory does not exist: {output_path.parent}")
        sys.exit(1)

    if not mix_wav.exists():
        print(f"Mix WAV file not found: {mix_wav}")
        sys.exit(1)

    # Load render configuration (canonical)
    cli_overrides = {}
    if args.concurrency is not None:
        cli_overrides["concurrency"] = args.concurrency
    if args.crf is not None:
        cli_overrides["crf"] = args.crf
    if args.scale is not None:
        cli_overrides["scale"] = args.scale
    if args.quality is not None:
        cli_overrides["quality_tier"] = args.quality

    try:
        render_config = load_render_config(profile=args.profile, cli_overrides=cli_overrides)
    except Exception as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        sys.exit(1)

    if args.chunk_seconds is not None:
        render_config = dict(render_config)
        render_config["chunk_seconds"] = args.chunk_seconds

    if not args.skip_preflight:
        print_config_summary(render_config)
        print()

    # Find engine directory
    engine_dir = (_REPO_ROOT / "00-setup" / "engine").resolve()
    if not (engine_dir / "package.json").exists():
        print(f"Engine directory not found: {engine_dir}")
        sys.exit(1)

    # Get total frames
    total_frames = get_composition_duration(str(engine_dir), comp_id)
    if total_frames is None:
        print(f"Composition '{comp_id}' not found")
        sys.exit(1)

    fps = render_config.get("fps", 30)
    print(f"Total frames: {total_frames} ({total_frames/fps:.1f}s at {fps}fps)")

    chunk_seconds = render_config.get("chunk_seconds", 60)
    print(f"Chunk duration: {chunk_seconds}s ({chunk_seconds * fps} frames)")

    output_dir = output_path.parent
    output_dir.mkdir(parents=True, exist_ok=True)

    # Chunk directory with manifest
    chunk_dir = output_dir / f".chunks_{comp_id}"
    chunk_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = chunk_dir / "manifest.json"

    # Load or create manifest
    manifest = None
    if args.resume and manifest_path.exists():
        print("Resuming from existing manifest...")
        manifest = load_manifest(manifest_path)
        if manifest is None:
            print("Manifest not found or invalid, starting fresh")

    force_rerender = set(args.force_rerender) if args.force_rerender else set()

    # Dependency hashes for fingerprinting
    dependency_hashes = collect_renderer_dependency_hashes()
    print(f"Collected {len(dependency_hashes)} dependency hashes")

    if manifest is None:
        print("Creating new manifest...")
        plans = plan_chunks(total_frames, render_config.get("chunk_seconds", 60), render_config.get("fps", 30))

        for plan in plans:
            plan["fingerprint"] = compute_chunk_fingerprint(
                render_config, comp_id, plan["start_frame"], plan["end_frame_exclusive"] - 1,
                dependency_hashes=dependency_hashes,
            )

        job = build_job_for_execution(
            comp_id=comp_id,
            output_path=str(output_path),
            effective_render_config=render_config,
            total_frames=total_frames,
            start_frame=0,
            end_frame_exclusive=total_frames,
        )

        manifest = create_chunk_manifest(job, render_config, dependency_hashes, plans)
        save_manifest_atomic(manifest_path, manifest)
        print(f"Manifest created with {len(manifest.get('chunks', {}))} chunks")
    else:
        print(f"Loaded manifest with {len(manifest.get('chunks', {}))} chunks")

    # Force re-render: mark requested chunks pending through the canonical path
    if force_rerender:
        from chunk_validator import mark_chunk_for_rerender
        from chunk_manifest import transition_chunk
        for chunk_id in force_rerender:
            if chunk_id in manifest.get("chunks", {}):
                state = manifest["chunks"][chunk_id].get("state")
                if state == "valid":
                    transition_chunk(manifest, chunk_id, "stale")
                mark_chunk_for_rerender(manifest, chunk_id)
                save_manifest_atomic(manifest_path, manifest)

    # ---- Process each chunk through the SHARED lifecycle (P3 authority) ----
    renderer = make_remotion_renderer(str(engine_dir), comp_id, render_config)

    chunk_ids = sorted(manifest.get("chunks", {}).keys(),
                       key=lambda x: manifest["chunks"][x]["chunk_index"])

    for chunk_id in chunk_ids:
        request = ChunkExecutionRequest(
            chunk_dir=chunk_dir,
            manifest_path=manifest_path,
            chunk_id=chunk_id,
            effective_config=render_config,
            dependency_hashes=dependency_hashes,
            composition_id=comp_id,
        )
        try:
            result = execute_chunk(request=request, renderer=renderer)
        except ChunkExecutionError as exc:
            print(f"FATAL: chunk lifecycle error for {chunk_id}: {exc}", file=sys.stderr)
            sys.exit(1)

        if result.action.value == "reuse":
            print(f"  Chunk {chunk_id} reused (validated OK)")
            continue
        if not result.ok:
            print(f"  Chunk {chunk_id} FAILED: {result.reason_code}", file=sys.stderr)
            print(f"  Details: {result.details}", file=sys.stderr)
            sys.exit(1)
        if result.promoted_valid:
            print(f"  Chunk {chunk_id} rendered + validated + promoted to valid")
        elif result.reused:
            print(f"  Chunk {chunk_id} reused")

    # All chunks valid - concatenate and mux
    print("Concatenating chunks and muxing audio...")
    success, msg = concat_and_mux(
        chunk_dir=chunk_dir,
        output_path=output_path,
        mix_wav_path=mix_wav,
        expected_duration=total_frames / render_config.get("fps", 30)
    )
    if not success:
        print(f"Failed: {msg}")
        sys.exit(1)

    print(f"DONE -> {output_path} ({msg})")


if __name__ == "__main__":
    main()
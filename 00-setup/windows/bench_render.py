#!/usr/bin/env python3
"""
Vintage Dossier PRO - Render Benchmark (Cross-platform Python version)
Replaces bench_render.sh for Windows compatibility.
Uses shared rendering configuration from system/rendering/config_loader.py
"""

import sys
import os
import subprocess
import time
import json
import argparse
import tempfile
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple

# Add system/rendering to path for config_loader
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "system", "rendering"))
from config_loader import load_render_config, get_remotion_render_args, RenderConfigError


def run_cmd(cmd: List[str], cwd: Optional[str] = None, timeout: int = 600) -> Tuple[int, str, str]:
    """Run command with safe argument arrays (shell=False) and return (exit_code, stdout, stderr)"""
    try:
        result = subprocess.run(cmd, cwd=cwd, shell=False, capture_output=True, text=True, timeout=timeout)
        return result.returncode, result.stdout.strip(), result.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, "", "TIMEOUT"
    except Exception as e:
        return -1, "", str(e)


def benchmark_render(engine_dir: str, comp_id: str, frames: int, render_config: Dict[str, Any],
                     output_path: Optional[str] = None) -> Tuple[Optional[float], Optional[str]]:
    """
    Render a specific frame range and return elapsed time using shared config.
    
    Args:
        engine_dir: Path to Remotion engine directory
        comp_id: Composition ID
        frames: Number of frames to render (0 to frames-1)
        render_config: Resolved render configuration
        output_path: Output path (uses temp file if None)
    
    Returns:
        (elapsed_seconds, error_message_or_None)
    """
    if output_path is None:
        # Use a temporary file that will be cleaned up
        with tempfile.NamedTemporaryFile(suffix=".mp4", delete=False) as tmp:
            output_path = tmp.name
    
    frames_str = f"0-{frames-1}"
    args = get_remotion_render_args(
        render_config,
        comp_id=comp_id,
        output_path=output_path,
        frames=frames_str
    )
    
    start = time.time()
    code, out, err = run_cmd(args, cwd=engine_dir)
    elapsed = time.time() - start
    
    # Clean up temp output if we created it
    if output_path and os.path.exists(output_path):
        try:
            os.unlink(output_path)
        except:
            pass
    
    if code != 0:
        return None, f"Render failed (exit {code}): {err}"
    
    return elapsed, None


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Vintage Dossier PRO - Render Benchmark",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Basic benchmark
  python bench_render.py ExampleFalklands1982
  
  # With profile and overrides
  python bench_render.py ExampleFalklands1982 --profile local-1080p --concurrency 4 --crf 22
  
  # With quality tier
  python bench_render.py ExampleFalklands1982 --quality preview
"""
    )
    parser.add_argument("comp_id", help="Composition ID")
    parser.add_argument("--engine-dir", default="../engine", help="Engine directory (relative to script)")
    parser.add_argument("--profile", default="local-standard", 
                        choices=["local-standard", "local-1080p", "ci-standard"],
                        help="Render profile (default: local-standard)")
    parser.add_argument("--scale", type=float, help="Override scale factor (0.25-1.0)")
    parser.add_argument("--concurrency", type=int, help="Override concurrency (1-8)")
    parser.add_argument("--crf", type=int, help="Override CRF (15-28)")
    parser.add_argument("--quality", choices=["preview", "master", "share"], 
                        help="Quality tier override")
    parser.add_argument("--frames", type=int, default=40, 
                        help="Frames for benchmark run (default: 40)")
    parser.add_argument("--warmup-frames", type=int, default=10,
                        help="Frames for warm-up run (default: 10)")
    parser.add_argument("--output", help="Output JSON file (default: BENCHMARK_RESULTS.json)")
    parser.add_argument("--timeout", type=int, default=600,
                        help="Render timeout in seconds (default: 600)")
    
    return parser.parse_args()


def deduplicate_scales(scales: List[float]) -> List[float]:
    """Deduplicate scales while preserving order."""
    seen = set()
    result = []
    for s in scales:
        if s not in seen:
            seen.add(s)
            result.append(s)
    return result


def main() -> int:
    args = parse_args()
    
    comp_id = args.comp_id
    engine_dir = args.engine_dir
    if not os.path.isabs(engine_dir):
        engine_dir = os.path.join(os.path.dirname(__file__), "..", "engine")
    engine_dir = os.path.normpath(engine_dir)
    
    if not os.path.exists(os.path.join(engine_dir, "package.json")):
        print(f"ERROR: Engine directory not found: {engine_dir}", file=sys.stderr)
        return 1
    
    # Build base CLI overrides
    base_cli_overrides: Dict[str, Any] = {}
    if args.concurrency is not None:
        base_cli_overrides["concurrency"] = args.concurrency
    if args.crf is not None:
        base_cli_overrides["crf"] = args.crf
    if args.scale is not None:
        base_cli_overrides["scale"] = args.scale
    if args.quality is not None:
        base_cli_overrides["quality_tier"] = args.quality
    
    # Load base render configuration
    try:
        base_render_config = load_render_config(profile=args.profile, cli_overrides=base_cli_overrides)
    except RenderConfigError as e:
        print(f"ERROR: Configuration error: {e}", file=sys.stderr)
        return 1
    
    native_scale = base_render_config['scale']
    
    # Determine scales to test: native, 0.5, 1.0 (deduplicated)
    test_scales = [native_scale, 0.5, 1.0]
    test_scales = deduplicate_scales(test_scales)
    
    print(f"Benchmarking {comp_id} in {engine_dir}")
    print(f"Profile: {base_render_config.get('profile', 'unknown')}")
    print(f"Resolution: {base_render_config['resolution']['width']}x{base_render_config['resolution']['height']}")
    print(f"FPS: {base_render_config['fps']}")
    print(f"Concurrency: {base_render_config['concurrency']}")
    print(f"Native Scale: {native_scale}")
    print(f"CRF: {base_render_config['quality']['crf']}")
    print(f"Quality Tier: {base_render_config.get('quality_tier', 'master')}")
    print(f"Test Scales: {test_scales}")
    print()
    
    results = {}
    platform = "windows" if os.name == "nt" else "unix"
    
    for scale_override in test_scales:
        # Create config with scale override if specified, preserving other CLI overrides
        cli_overrides = dict(base_cli_overrides)
        if scale_override != native_scale:
            cli_overrides["scale"] = scale_override
        
        try:
            test_config = load_render_config(profile=args.profile, cli_overrides=cli_overrides)
        except RenderConfigError as e:
            print(f"ERROR: Configuration error for scale {scale_override}: {e}", file=sys.stderr)
            return 1
        
        scale_label = f"{scale_override:.2f}" if scale_override != native_scale else f"{scale_override:.2f} (native)"
        is_native = (scale_override == native_scale)
        
        print(f"=== Scale {scale_label} ===")
        print(f"  Config: scale={test_config['scale']:.4f}, concurrency={test_config['concurrency']}, "
              f"CRF={test_config['quality']['crf']}, quality={test_config.get('quality_tier', 'master')}")
        
        # Warm-up render
        warmup_frames = args.warmup_frames
        print(f"  Warm-up ({warmup_frames} frames)...")
        t1, err = benchmark_render(engine_dir, comp_id, warmup_frames, test_config, timeout=args.timeout)
        if t1 is None:
            print(f"  Warm-up failed: {err}")
            results[f"scale_{scale_override:.2f}"] = {
                "scale": scale_override,
                "is_native": is_native,
                "error": err,
                "warmup_time": None,
                "benchmark_time": None,
                "spf": None,
                "estimated_10min_min": None,
                "config": {
                    "scale": test_config['scale'],
                    "concurrency": test_config['concurrency'],
                    "crf": test_config['quality']['crf'],
                    "quality_tier": test_config.get('quality_tier', 'master')
                }
            }
            continue
        
        # Benchmark render
        bench_frames = args.frames
        print(f"  Benchmark ({bench_frames} frames)...")
        t2, err = benchmark_render(engine_dir, comp_id, bench_frames, test_config, timeout=args.timeout)
        if t2 is None:
            print(f"  Benchmark failed: {err}")
            results[f"scale_{scale_override:.2f}"] = {
                "scale": scale_override,
                "is_native": is_native,
                "error": err,
                "warmup_time": round(t1, 3),
                "benchmark_time": None,
                "spf": None,
                "estimated_10min_min": None,
                "config": {
                    "scale": test_config['scale'],
                    "concurrency": test_config['concurrency'],
                    "crf": test_config['quality']['crf'],
                    "quality_tier": test_config.get('quality_tier', 'master')
                }
            }
            continue
        
        # Calculate per-frame time (excluding warm-up overhead)
        # t1 = time for warmup_frames, t2 = time for bench_frames
        # SPF = (t2 - t1) / (bench_frames - warmup_frames)
        frame_diff = bench_frames - warmup_frames
        spf = (t2 - t1) / frame_diff if frame_diff > 0 else 0
        
        # Estimated time for 10-minute video at 30fps = 18000 frames
        # Scale by 2.0 for PRO scenes (estimated multiplier, clearly labeled)
        estimated_frames = 18000
        pro_multiplier = 2.0
        estimated_seconds = spf * estimated_frames * pro_multiplier
        estimated_minutes = round(estimated_seconds / 60, 1)
        
        result = {
            "scale": scale_override,
            "is_native": is_native,
            "warmup_frames": warmup_frames,
            "benchmark_frames": bench_frames,
            "warmup_time": round(t1, 3),
            "benchmark_time": round(t2, 3),
            "spf": round(spf, 3),
            "estimated_10min_min": estimated_minutes,
            "estimated_10min_min_pro_multiplier": pro_multiplier,
            "config": {
                "scale": test_config['scale'],
                "concurrency": test_config['concurrency'],
                "crf": test_config['quality']['crf'],
                "quality_tier": test_config.get('quality_tier', 'master')
            }
        }
        results[f"scale_{scale_override:.2f}"] = result
        
        print(f"  Scale {scale_label}: {spf:.3f}s/frame -> 10-min video ~ {estimated_minutes} min "
              f"(PRO scenes ~{pro_multiplier}x ESTIMATED)")
    
    # Build output
    output = {
        "comp_id": args.comp_id,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "platform": platform,
        "cpu_cores": os.cpu_count(),
        "profile": args.profile,
        "engine_dir": engine_dir,
        "base_config": {
            "resolution": base_render_config['resolution'],
            "fps": base_render_config['fps'],
            "concurrency": base_render_config['concurrency'],
            "native_scale": native_scale,
            "crf": base_render_config['quality']['crf'],
            "quality_tier": base_render_config.get('quality_tier', 'master'),
            "muted": base_render_config.get('muted', True)
        },
        "cli_overrides": base_cli_overrides,
        "benchmark_params": {
            "warmup_frames": args.warmup_frames,
            "benchmark_frames": args.frames,
            "timeout_seconds": args.timeout
        },
        "results": results
    }
    
    # Save results
    output_file = args.output or "BENCHMARK_RESULTS.json"
    with open(output_file, "w") as f:
        json.dump(output, f, indent=2)
    
    print(f"\nResults saved to {output_file}")
    print("\n=== SUMMARY ===")
    for scale_key, data in results.items():
        if data.get("spf") is not None:
            print(f"Scale {data['scale']:.2f} ({'native' if data['is_native'] else 'override'}): "
                  f"{data['spf']:.3f}s/frame (10-min ~ {data['estimated_10min_min']} min ESTIMATED)")
        else:
            print(f"Scale {data['scale']:.2f}: FAILED - {data.get('error', 'unknown')}")
    
    # Return non-zero if any benchmark failed
    any_failed = any(r.get("spf") is None for r in results.values())
    return 1 if any_failed else 0


if __name__ == "__main__":
    sys.exit(main())
#!/usr/bin/env python3
"""
Vintage Dossier PRO - Mux Video + Audio (Cross-platform Python version)
Replaces mux.sh for Windows compatibility.
Uses shared mux validation from system/rendering/mux_utils.py
"""

import sys
import os
import subprocess
from pathlib import Path

# Add system/rendering to path for mux_utils
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "system", "rendering"))
from mux_utils import (
    run_cmd, validate_mux_inputs, mux_atomic, create_share_version,
    MuxValidationError, MuxContractError
)


def main():
    if len(sys.argv) < 4:
        print("Usage: mux.py <muted_video.mp4> <mix.wav> <output.mp4> [share_crf=22]")
        sys.exit(1)
    
    muted_video = Path(sys.argv[1]).resolve()
    mix_wav = Path(sys.argv[2]).resolve()
    output_path = Path(sys.argv[3]).resolve()
    share_crf = int(sys.argv[4]) if len(sys.argv) > 4 else 22
    
    try:
        # Validate and mux with strict duration contract
        print(f"Muxing master: {output_path}")
        valid, msg, details = validate_mux_inputs(
            str(muted_video), str(mix_wav),
            fps=30,  # Default FPS, will be detected from video
            audio_sample_rate=48000,
            frame_tolerance=1  # 1 frame tolerance at 30fps = 1/30s
        )
        
        if not valid:
            print(f"VALIDATION FAILED: {msg}", file=sys.stderr)
            if 'details' in locals():
                print(f"Details: {details}", file=sys.stderr)
            sys.exit(1)
        
        print(f"Validation passed: {msg}")
        
        # Mux to atomic output
        success, msg = mux_atomic(
            muted_video, mix_wav, output_path,
            share_crf=22  # Default share CRF
        )
        
        if not success:
            print(f"MUX FAILED: {msg}", file=sys.stderr)
            sys.exit(1)
        
        print(f"Master created: {output_path}")
        
        # Create share version
        share_path = output_path.with_name(output_path.stem + "_share.mp4")
        success, msg = create_share_version(str(output_path), str(output_path.with_stem(output_path.stem + "_share")), crf=22)
        
        if not success:
            print(f"SHARE FAILED: {msg}", file=sys.stderr)
            sys.exit(1)
        
        print(f"Share version created: {share_path}")
        
        # Verify and report
        for f in [Path(sys.argv[3]), Path(sys.argv[3]).with_stem(Path(sys.argv[3]).stem + "_share")]:
            if f.exists():
                code, out, err = run_cmd(f"ffprobe -v error -show_entries format=duration,size -of csv=p=0 {f}")
                if code == 0:
                    print(f"{f} {out}")
                else:
                    print(f"{f} (probe failed)")
        
        # Loudness verification
        print("\nLoudness verification (EBU R128):")
        code, out, err = run_cmd(f"ffmpeg -hide_banner -i {sys.argv[3]} -af ebur128=peak=true -f null - 2>&1")
        for line in err.split('\n'):
            if line.strip().startswith(("I:", "Peak:")):
                print(f"  {line.strip()}")
        
        print("MUX SUCCESS")
        
    except MuxValidationError as e:
        print(f"VALIDATION FAILED: {e}", file=sys.stderr)
        sys.exit(1)
    except MuxContractError as e:
        print(f"CONTRACT VIOLATION: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"UNEXPECTED ERROR: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
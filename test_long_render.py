#!/usr/bin/env python3
"""
Integration test for render_long.py - tests the concat_and_mux function.
This test requires a pre-existing chunk directory with valid chunks and a mix WAV.
Run manually when those artifacts exist.
"""
import sys
from pathlib import Path

# Add the render_long module path
REPO_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO_ROOT / "00-setup" / "windows"))

from render_long import concat_and_mux, run_cmd

# These paths must exist for the test to run
chunk_dir = REPO_ROOT / "99-exports" / ".chunks_SyntheticTest"
output_path = REPO_ROOT / "99-exports" / "synthetic_test_long_muted.mp4"
mix_wav_path = REPO_ROOT / "00-setup" / "engine" / "public" / "synthetic_test.wav"

if __name__ == "__main__":
    if not chunk_dir.exists():
        print(f"SKIP: Chunk directory not found: {chunk_dir}")
        sys.exit(0)
    if not mix_wav_path.exists():
        print(f"SKIP: Mix WAV not found: {mix_wav_path}")
        sys.exit(0)
    
    # Debug wrapper for run_cmd
    import render_long
    original_run_cmd = render_long.run_cmd
    
    def debug_run_cmd(cmd, cwd=None, env=None, shell=True):
        print("DEBUG run_cmd:", cmd, "cwd=", cwd, "shell=", shell)
        return original_run_cmd(cmd, cwd, env, shell)
    
    render_long.run_cmd = debug_run_cmd
    
    success, msg = concat_and_mux(chunk_dir, output_path, mix_wav_path, expected_duration=10.0)
    print("Success:", success)
    print("Msg:", msg)
    sys.exit(0 if success else 1)
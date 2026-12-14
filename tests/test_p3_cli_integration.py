#!/usr/bin/env python3
"""
P3 CLI Integration Tests — the supported lifecycle interface used by Bash.

These tests exercise `system/rendering/chunk_execution.py` through its CLI
(`evaluate` subcommand) exactly the way the Bash entry point invokes it.
They verify JSON output shape, exit codes, manifest persistence, and the
corrupt-media rejection path end-to-end through the real CLI process.

Native Bash execution of render_long.sh itself is environment-limited
(WSL unavailable on this host); the CLI contract these tests prove is the
same contract the Bash script depends on. That limitation is reported in
the P3 closure packet.
"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "system" / "rendering"))
sys.path.insert(0, str(REPO_ROOT / "system" / "contracts"))

CLI = REPO_ROOT / "system" / "rendering" / "chunk_execution.py"


def _effective_config():
    return {
        "profile": "local-standard",
        "resolution": {"width": 1280, "height": 720},
        "fps": 30,
        "concurrency": 1,
        "quality": {"crf": 20},
        "muted": True,
        "chunk_seconds": 60,
        "audio_sample_rate": 48000,
        "scale": 0.6666666666666666,
        "quality_tier": "master",
    }


def _dep_hashes():
    return [
        {"path": "src/videos/TestComp/World.tsx", "hash": "a" * 64},
        {"path": "package.json", "hash": "b" * 64},
    ]


def _synthetic_video(tmp: Path, name: str, duration_sec: float = 1.0) -> Path:
    out = tmp / name
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi", "-i",
        f"color=c=black:size=1280x720:rate=30:duration={duration_sec}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-an", str(out)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr[:400]}")
    return out


def _run_cli(manifest_path: Path, chunk_dir: Path, chunk_id: str,
             config: dict, deps: list, composition_id: str):
    """Invoke the CLI exactly as Bash does: explicit argument list."""
    with tempfile.TemporaryDirectory() as aux:
        aux = Path(aux)
        config_file = aux / "config.json"
        deps_file = aux / "deps.json"
        config_file.write_text(json.dumps(config), encoding="utf-8")
        deps_file.write_text(json.dumps(deps), encoding="utf-8")

        proc = subprocess.run(
            [sys.executable, str(CLI), "evaluate",
             str(manifest_path), str(chunk_dir), chunk_id,
             str(config_file), str(deps_file), composition_id],
            capture_output=True, text=True, timeout=120,
        )
        return proc


def _run_cli_post_render(manifest_path: Path, chunk_dir: Path, chunk_id: str,
                         config: dict, deps: list, composition_id: str,
                         renderer_ok: bool, renderer_error: str = ""):
    """Invoke the post-render CLI subcommand exactly as Bash does."""
    with tempfile.TemporaryDirectory() as aux:
        aux = Path(aux)
        config_file = aux / "config.json"
        deps_file = aux / "deps.json"
        config_file.write_text(json.dumps(config), encoding="utf-8")
        deps_file.write_text(json.dumps(deps), encoding="utf-8")

        proc = subprocess.run(
            [sys.executable, str(CLI), "post-render",
             str(manifest_path), str(chunk_dir), chunk_id,
             str(config_file), str(deps_file), composition_id,
             "true" if renderer_ok else "false", renderer_error],
            capture_output=True, text=True, timeout=120,
        )
        return proc


class TestCliEvaluateContract(unittest.TestCase):

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.eff = _effective_config()
        self.deps = _dep_hashes()

        # Build a canonical manifest via the shared modules
        sys.path.insert(0, str(REPO_ROOT / "system" / "rendering"))
        from chunk_manifest import create_chunk_manifest, save_manifest_atomic, transition_chunk, set_chunk_validated
        from chunk_planner import plan_chunks
        from chunk_fingerprint import compute_chunk_fingerprint

        plans = plan_chunks(30, 1, 30)
        for plan in plans:
            plan["fingerprint"] = compute_chunk_fingerprint(
                self.eff, "TestComp", plan["start_frame"], plan["end_frame_exclusive"] - 1,
                dependency_hashes=self.deps,
            )
        job = {
            "job_id": "TestComp_test",
            "composition_id": "TestComp",
            "output_path": "99-exports/test.mp4",
            "duration_frames": 30,
            "frame_range": {"start_frame": 0, "end_frame_exclusive": 30},
        }
        self.manifest = create_chunk_manifest(job, self.eff, self.deps, plans)
        self.manifest_path = self.tmp / "manifest.json"
        save_manifest_atomic(self.manifest_path, self.manifest)

        # Promote part_000 to valid with real media
        src = self.tmp / "src"
        src.mkdir(exist_ok=True)
        media = _synthetic_video(src, "chunk.mp4", 1.0)
        (self.tmp / "part_000.mp4").write_bytes(media.read_bytes())
        transition_chunk(self.manifest, "part_000", "rendering")
        set_chunk_validated(self.manifest, "part_000", {"checks": [{"check": "evidence", "passed": True}]})
        save_manifest_atomic(self.manifest_path, self.manifest)

    def test_cli_valid_media_returns_reuse_with_exit_0(self):
        proc = _run_cli(self.manifest_path, self.tmp, "part_000", self.eff, self.deps, "TestComp")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        decision = json.loads(proc.stdout)
        self.assertEqual(decision["action"], "reuse")
        self.assertFalse(decision["render_required"])
        self.assertIs(decision["passed"], True)

    def test_cli_corrupt_media_returns_render_and_persists_recovery(self):
        (self.tmp / "part_000.mp4").write_bytes(b"")  # corrupt
        proc = _run_cli(self.manifest_path, self.tmp, "part_000", self.eff, self.deps, "TestComp")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        decision = json.loads(proc.stdout)
        self.assertEqual(decision["action"], "render")
        self.assertTrue(decision["render_required"])
        self.assertEqual(decision["failure_state"], "corrupt")
        self.assertTrue(decision["manifest_persisted"])

        # Recovery survived the process boundary: state on disk is pending
        from chunk_manifest import load_manifest
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"]["part_000"]["state"], "pending")

    def test_cli_missing_media_returns_render(self):
        (self.tmp / "part_000.mp4").unlink()
        proc = _run_cli(self.manifest_path, self.tmp, "part_000", self.eff, self.deps, "TestComp")
        self.assertEqual(proc.returncode, 0)
        decision = json.loads(proc.stdout)
        self.assertEqual(decision["action"], "render")
        self.assertEqual(decision["reason_code"], "file_missing")

    def test_cli_unknown_chunk_returns_exit_2_with_error_json(self):
        proc = _run_cli(self.manifest_path, self.tmp, "no_such_chunk", self.eff, self.deps, "TestComp")
        self.assertEqual(proc.returncode, 2)
        payload = json.loads(proc.stdout)
        self.assertIn("unknown chunk_id", payload["error"])

    def test_cli_missing_manifest_returns_exit_2(self):
        proc = _run_cli(self.tmp / "nope.json", self.tmp, "part_000", self.eff, self.deps, "TestComp")
        self.assertEqual(proc.returncode, 2)
        payload = json.loads(proc.stdout)
        self.assertIn("manifest not found", payload["error"])

    def test_cli_no_args_returns_exit_2(self):
        proc = subprocess.run([sys.executable, str(CLI)], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)

    def test_cli_malformed_config_json_returns_exit_2_error_json(self):
        """Reviewer F-7: malformed config must emit error JSON + exit 2, never
        an uncaught traceback."""
        with tempfile.TemporaryDirectory() as aux:
            aux = Path(aux)
            bad_cfg = aux / "config.json"
            bad_cfg.write_text("{not valid json", encoding="utf-8")
            deps_file = aux / "deps.json"
            deps_file.write_text(json.dumps(self.deps), encoding="utf-8")
            proc = subprocess.run(
                [sys.executable, str(CLI), "evaluate",
                 str(self.manifest_path), str(self.tmp), "part_000",
                 str(bad_cfg), str(deps_file), "TestComp"],
                capture_output=True, text=True, timeout=120,
            )
            self.assertEqual(proc.returncode, 2)
            payload = json.loads(proc.stdout)
            self.assertIn("malformed config JSON", payload["error"])

    def test_cli_corrupt_manifest_returns_exit_2_error_json(self):
        """Reviewer N-1: a corrupt/unreadable manifest must emit error JSON +
        exit 2 on BOTH subcommands — never a raw traceback + exit 1."""
        corrupt_path = self.tmp / "corrupt_manifest.json"
        corrupt_path.write_text("{ this is not json", encoding="utf-8")

        for subcommand in ("evaluate", "post-render"):
            with self.subTest(subcommand=subcommand):
                args = [sys.executable, str(CLI), subcommand,
                        str(corrupt_path), str(self.tmp), "part_000"]
                if subcommand == "post-render":
                    # extra args: config, deps, comp, renderer_ok, error
                    cfg_file = self.tmp / "cfg.json"
                    cfg_file.write_text(json.dumps(self.eff), encoding="utf-8")
                    deps_file = self.tmp / "deps.json"
                    deps_file.write_text(json.dumps(self.deps), encoding="utf-8")
                    args += [str(cfg_file), str(deps_file), "TestComp", "true", ""]
                else:
                    cfg_file = self.tmp / "cfg.json"
                    cfg_file.write_text(json.dumps(self.eff), encoding="utf-8")
                    deps_file = self.tmp / "deps.json"
                    deps_file.write_text(json.dumps(self.deps), encoding="utf-8")
                    args += [str(cfg_file), str(deps_file), "TestComp"]
                proc = subprocess.run(args, capture_output=True, text=True, timeout=120)
                self.assertEqual(proc.returncode, 2, f"{subcommand}: {proc.stderr}")
                payload = json.loads(proc.stdout)
                self.assertIn("corrupt or unreadable", payload["error"])
                self.assertNotIn("Traceback", proc.stderr)


class TestCliInterruptedRenderResume(unittest.TestCase):
    """Reviewer F-2: the CLI contract Bash uses must resume an interrupted
    'rendering'-state chunk safely (exit 0, render decision, pending reset)."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.eff = _effective_config()
        self.deps = _dep_hashes()

        sys.path.insert(0, str(REPO_ROOT / "system" / "rendering"))
        from chunk_manifest import create_chunk_manifest, save_manifest_atomic, transition_chunk
        from chunk_planner import plan_chunks
        from chunk_fingerprint import compute_chunk_fingerprint

        plans = plan_chunks(30, 1, 30)
        for plan in plans:
            plan["fingerprint"] = compute_chunk_fingerprint(
                self.eff, "TestComp", plan["start_frame"], plan["end_frame_exclusive"] - 1,
                dependency_hashes=self.deps,
            )
        job = {
            "job_id": "TestComp_test",
            "composition_id": "TestComp",
            "output_path": "99-exports/test.mp4",
            "duration_frames": 30,
            "frame_range": {"start_frame": 0, "end_frame_exclusive": 30},
        }
        self.manifest = create_chunk_manifest(job, self.eff, self.deps, plans)
        self.manifest_path = self.tmp / "manifest.json"
        save_manifest_atomic(self.manifest_path, self.manifest)
        # Simulate a mid-render crash: chunk stuck in 'rendering'
        transition_chunk(self.manifest, "part_000", "rendering")
        save_manifest_atomic(self.manifest_path, self.manifest)

    def test_cli_rendering_state_returns_render_and_resets_to_pending(self):
        proc = _run_cli(self.manifest_path, self.tmp, "part_000", self.eff, self.deps, "TestComp")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        decision = json.loads(proc.stdout)
        self.assertEqual(decision["action"], "render")
        self.assertEqual(decision["reason_code"], "resume_interrupted_rendering")

        # Reset persisted across the process boundary
        from chunk_manifest import load_manifest
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"]["part_000"]["state"], "pending")


class TestCliPostRenderPipeline(unittest.TestCase):
    """Reviewer F-1: the shared post-render CLI (used by Bash) must refresh
    the fingerprint, validate, and promote — or persist a legal failure state."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.eff = _effective_config()
        self.deps = _dep_hashes()

        sys.path.insert(0, str(REPO_ROOT / "system" / "rendering"))
        from chunk_manifest import create_chunk_manifest, save_manifest_atomic, transition_chunk
        from chunk_planner import plan_chunks
        from chunk_fingerprint import compute_chunk_fingerprint

        plans = plan_chunks(30, 1, 30)
        for plan in plans:
            plan["fingerprint"] = compute_chunk_fingerprint(
                self.eff, "TestComp", plan["start_frame"], plan["end_frame_exclusive"] - 1,
                dependency_hashes=self.deps,
            )
        job = {
            "job_id": "TestComp_test",
            "composition_id": "TestComp",
            "output_path": "99-exports/test.mp4",
            "duration_frames": 30,
            "frame_range": {"start_frame": 0, "end_frame_exclusive": 30},
        }
        self.manifest = create_chunk_manifest(job, self.eff, self.deps, plans)
        self.manifest_path = self.tmp / "manifest.json"
        save_manifest_atomic(self.manifest_path, self.manifest)
        transition_chunk(self.manifest, "part_000", "rendering")
        save_manifest_atomic(self.manifest_path, self.manifest)

    def _valid_media(self):
        src = self.tmp / "src"
        src.mkdir(exist_ok=True)
        media = _synthetic_video(src, "chunk.mp4", 1.0)
        (self.tmp / "part_000.mp4").write_bytes(media.read_bytes())

    def test_cli_post_render_promotes_and_refreshes_fingerprint(self):
        """Changed-deps scenario via CLI: renderer produces valid media under
        NEW dependency hashes; post-render must refresh the fingerprint and
        promote (never crash with illegal rendering->stale)."""
        h2 = [{"path": "src/videos/TestComp/World.tsx", "hash": "c" * 64},
              {"path": "package.json", "hash": "b" * 64}]
        self._valid_media()

        proc = _run_cli_post_render(self.manifest_path, self.tmp, "part_000",
                                    self.eff, h2, "TestComp", renderer_ok=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertTrue(result["ok"])
        self.assertTrue(result["promoted_valid"])

        from chunk_manifest import load_manifest
        from chunk_fingerprint import compute_chunk_fingerprint
        reloaded = load_manifest(self.manifest_path)
        rec = reloaded["chunks"]["part_000"]
        self.assertEqual(rec["state"], "valid")
        expected_fp = compute_chunk_fingerprint(self.eff, "TestComp", 0, 29, dependency_hashes=h2)
        self.assertEqual(rec["fingerprint"], expected_fp)

    def test_cli_post_render_renderer_failure_persists_invalid(self):
        proc = _run_cli_post_render(self.manifest_path, self.tmp, "part_000",
                                    self.eff, self.deps, "TestComp",
                                    renderer_ok=False, renderer_error="remotion died")
        self.assertEqual(proc.returncode, 1)
        result = json.loads(proc.stdout)
        self.assertFalse(result["ok"])
        self.assertEqual(result["reason_code"], "renderer_failed")

        from chunk_manifest import load_manifest
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"]["part_000"]["state"], "invalid")

    def test_cli_post_render_corrupt_output_never_promotes(self):
        (self.tmp / "part_000.mp4").write_bytes(b"")  # renderer "succeeded" with junk
        proc = _run_cli_post_render(self.manifest_path, self.tmp, "part_000",
                                    self.eff, self.deps, "TestComp", renderer_ok=True)
        self.assertEqual(proc.returncode, 1)
        result = json.loads(proc.stdout)
        self.assertFalse(result["ok"])

        from chunk_manifest import load_manifest
        reloaded = load_manifest(self.manifest_path)
        self.assertIn(reloaded["chunks"]["part_000"]["state"], ("invalid", "corrupt"))

    def test_cli_post_render_unknown_chunk_exit_2(self):
        proc = _run_cli_post_render(self.manifest_path, self.tmp, "no_such_chunk",
                                    self.eff, self.deps, "TestComp", renderer_ok=True)
        self.assertEqual(proc.returncode, 2)
        payload = json.loads(proc.stdout)
        self.assertIn("unknown chunk_id", payload["error"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
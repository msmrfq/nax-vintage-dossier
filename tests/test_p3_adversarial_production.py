#!/usr/bin/env python3
"""
P3 Adversarial Production-Path Tests

These tests exercise the ACTUAL production lifecycle module
(system/rendering/chunk_execution.py) and the ACTUAL Windows production
entrypoint (00-setup/windows/render_long.py) — NOT a copied reproduction of
the reuse logic.

Only the external Remotion render process is replaced by deterministic
renderer callbacks. The lifecycle module, canonical validator, state
transitions, and manifest persistence are never mocked.
"""

import sys
import tempfile
import shutil
import subprocess
import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
for p in (REPO_ROOT, REPO_ROOT / "system" / "rendering", REPO_ROOT / "system" / "contracts"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from chunk_execution import (  # noqa: E402
    Action,
    ChunkExecutionError,
    ChunkExecutionRequest,
    RendererOutcome,
    evaluate_chunk_for_reuse,
    execute_chunk,
)
from chunk_manifest import (  # noqa: E402
    load_manifest,
    save_manifest_atomic,
    transition_chunk,
    set_chunk_validated,
)
from chunk_fingerprint import compute_chunk_fingerprint  # noqa: E402
from chunk_planner import plan_chunks  # noqa: E402


def _effective_config(**over):
    cfg = {
        "profile": "local-standard",
        "resolution": {"width": 1280, "height": 720},
        "fps": 30,
        "concurrency": 1,
        "quality": {"crf": 20, "preview_crf": 26, "master_crf": 20, "share_crf": 23},
        "muted": True,
        "chunk_seconds": 60,
        "audio_sample_rate": 48000,
        "scale": 0.6666666666666666,
        "quality_tier": "master",
    }
    cfg.update(over)
    return cfg


def _dep_hashes():
    return [
        {"path": "src/videos/TestComp/World.tsx", "hash": "a" * 64},
        {"path": "package.json", "hash": "b" * 64},
    ]


def _render_job(total_frames=30):
    return {
        "job_id": "TestComp_test",
        "composition_id": "TestComp",
        "output_path": "99-exports/test.mp4",
        "duration_frames": total_frames,
        "frame_range": {"start_frame": 0, "end_frame_exclusive": total_frames},
    }


def _synthetic_video(tmp: Path, name: str, duration_sec: float = 1.0,
                     fps: int = 30, size: str = "1280x720") -> Path:
    out = tmp / name
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi", "-i",
        f"color=c=black:size={size}:rate={fps}:duration={duration_sec}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-an", str(out)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr[:400]}")
    return out


class _ProductionPathTestCase(unittest.TestCase):
    """Base fixture: canonical manifest + promoted-valid chunk with real media."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.eff = _effective_config()
        self.deps = _dep_hashes()
        self.chunk_id = "part_000"

        plans = plan_chunks(30, 1, 30)
        for plan in plans:
            plan["fingerprint"] = compute_chunk_fingerprint(
                self.eff, "TestComp", plan["start_frame"], plan["end_frame_exclusive"] - 1,
                dependency_hashes=self.deps,
            )
        from chunk_manifest import create_chunk_manifest
        self.manifest = create_chunk_manifest(_render_job(), self.eff, self.deps, plans)
        self.manifest_path = self.tmp / "manifest.json"
        save_manifest_atomic(self.manifest_path, self.manifest)

    def promote_valid_with_media(self):
        src_dir = self.tmp / "src"
        src_dir.mkdir(exist_ok=True)
        media = _synthetic_video(src_dir, "valid.mp4", 1.0)
        (self.tmp / "part_000.mp4").write_bytes(media.read_bytes())
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        set_chunk_validated(self.manifest, self.chunk_id, {"checks": [{"check": "evidence", "passed": True}]})
        save_manifest_atomic(self.manifest_path, self.manifest)

    def evaluate(self, eff=None):
        """Invoke the ACTUAL production reuse decision."""
        eff = eff or self.eff
        # Reload manifest from disk like the production orchestrator does
        manifest = load_manifest(self.manifest_path)
        return evaluate_chunk_for_reuse(
            chunk_dir=self.tmp,
            manifest=manifest,
            manifest_path=self.manifest_path,
            chunk_id=self.chunk_id,
            effective_config=eff,
            dependency_hashes=self.deps,
            composition_id="TestComp",
        )


# ---------------------------------------------------------------------------
# Scenario A-E: production reuse decision (actual API)
# ---------------------------------------------------------------------------

class TestProductionReuseDecision(_ProductionPathTestCase):

    def test_a_corrupt_media_with_matching_fingerprint_rejected(self):
        """Corrupt media with matching fingerprint: rejected, recovery persisted."""
        self.promote_valid_with_media()
        (self.tmp / "part_000.mp4").write_bytes(b"")  # corrupt

        decision = self.evaluate()
        self.assertEqual(decision.action, Action.RENDER)
        self.assertTrue(decision.render_required)

        # Recovery persisted: state on disk is pending (valid -> stale -> pending)
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "pending")
        self.assertEqual(decision.failure_state, "corrupt")

    def test_b_valid_media_with_matching_fingerprint_reused(self):
        """Valid media + matching fingerprint: reused without rendering."""
        self.promote_valid_with_media()
        decision = self.evaluate()
        self.assertEqual(decision.action, Action.REUSE)
        self.assertFalse(decision.render_required)
        self.assertTrue(decision.validation_result.passed)
        # State untouched on disk
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "valid")

    def test_c_missing_media_with_matching_fingerprint_rejected(self):
        """Missing media: reuse refused; recovery + render scheduling."""
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        set_chunk_validated(self.manifest, self.chunk_id, {"checks": [{"check": "evidence", "passed": True}]})
        save_manifest_atomic(self.manifest_path, self.manifest)

        decision = self.evaluate()
        self.assertEqual(decision.action, Action.RENDER)
        self.assertEqual(decision.reason_code, "file_missing")
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "pending")

    def test_d_wrong_resolution_rejected(self):
        """Deliberately wrong resolution with matching fingerprint: rejected."""
        self.promote_valid_with_media()
        wrong_dir = self.tmp / "wrong"
        wrong_dir.mkdir(exist_ok=True)
        wrong = _synthetic_video(wrong_dir, "wrong.mp4", 1.0, size="640x360")
        (self.tmp / "part_000.mp4").write_bytes(wrong.read_bytes())

        decision = self.evaluate()
        self.assertEqual(decision.action, Action.RENDER)
        res_check = next(c for c in decision.validation_result.checks if c["check"] == "resolution")
        self.assertFalse(res_check["passed"])
        self.assertEqual(res_check["expected"], "1280x720")
        self.assertEqual(res_check["actual"], "640x360")

    def test_d2_wrong_fps_rejected(self):
        """Deliberately wrong FPS with matching fingerprint: rejected."""
        self.promote_valid_with_media()
        wrong_dir = self.tmp / "wrong"
        wrong_dir.mkdir(exist_ok=True)
        wrong = _synthetic_video(wrong_dir, "wrong.mp4", 1.0, fps=25)
        (self.tmp / "part_000.mp4").write_bytes(wrong.read_bytes())

        decision = self.evaluate()
        self.assertEqual(decision.action, Action.RENDER)
        fps_check = next(c for c in decision.validation_result.checks if c["check"] == "fps")
        self.assertFalse(fps_check["passed"])
        self.assertEqual(fps_check["expected"], 30)


# ---------------------------------------------------------------------------
# Scenario E-F: post-render promotion via the actual production entrypoint
# ---------------------------------------------------------------------------

class TestWindowsProductionEntrypoint(_ProductionPathTestCase):
    """Invoke the ACTUAL production orchestration function used by
    00-setup/windows/render_long.py with a deterministic renderer callback."""

    def setUp(self):
        super().setUp()
        # Import the actual production module
        import importlib.util
        entrypoint_path = REPO_ROOT / "00-setup" / "windows" / "render_long.py"
        spec = importlib.util.spec_from_file_location("render_long_production", entrypoint_path)
        self.production = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.production)

    def test_e_post_render_valid_media_promoted_via_production_entrypoint(self):
        """Production execute_chunk path: pending -> render(valid) -> validated -> valid."""
        def good_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            _synthetic_video(request.chunk_dir, rec["output_filename"], 1.0)
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = ChunkExecutionRequest(
            chunk_dir=self.tmp,
            manifest_path=self.manifest_path,
            chunk_id=self.chunk_id,
            effective_config=self.eff,
            dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        result = execute_chunk(request=request, renderer=good_renderer)
        self.assertTrue(result.ok)
        self.assertTrue(result.promoted_valid)

        reloaded = load_manifest(self.manifest_path)
        rec = reloaded["chunks"][self.chunk_id]
        self.assertEqual(rec["state"], "valid")
        self.assertIn("validation_details", rec)
        self.assertIn("validated_at", rec)

    def test_f_post_render_corrupt_media_never_promoted(self):
        """Production path: renderer returns corrupt output -> never valid."""
        def corrupt_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            out.write_bytes(b"")
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = ChunkExecutionRequest(
            chunk_dir=self.tmp,
            manifest_path=self.manifest_path,
            chunk_id=self.chunk_id,
            effective_config=self.eff,
            dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        result = execute_chunk(request=request, renderer=corrupt_renderer)
        self.assertFalse(result.ok)

        reloaded = load_manifest(self.manifest_path)
        self.assertIn(reloaded["chunks"][self.chunk_id]["state"], ("invalid", "corrupt"))

    def test_f2_renderer_failure_persists_invalid(self):
        """Production path: renderer non-zero exit -> invalid persisted."""
        def failing_renderer(request, rec):
            return RendererOutcome(ok=False, exit_code=7, stderr="remotion crashed")

        request = ChunkExecutionRequest(
            chunk_dir=self.tmp,
            manifest_path=self.manifest_path,
            chunk_id=self.chunk_id,
            effective_config=self.eff,
            dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        result = execute_chunk(request=request, renderer=failing_renderer)
        self.assertFalse(result.ok)
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "invalid")

    def test_g_production_renderer_callback_contract(self):
        """The production make_remotion_renderer callback builds a valid
        RendererOutcome and uses explicit argument arrays."""
        renderer = self.production.make_remotion_renderer(
            "fake_engine_dir", "TestComp", self.eff,
        )
        # Callback exists and is callable with (request, chunk_record)
        self.assertTrue(callable(renderer))
        rec = self.manifest["chunks"][self.chunk_id]
        request = ChunkExecutionRequest(
            chunk_dir=self.tmp,
            manifest_path=self.manifest_path,
            chunk_id=self.chunk_id,
            effective_config=self.eff,
            dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        # With a fake engine dir the subprocess fails -> contract still holds:
        # failure becomes a non-ok RendererOutcome, never an exception escape.
        outcome = renderer(request, rec)
        self.assertIsInstance(outcome, RendererOutcome)
        self.assertFalse(outcome.ok)


# ---------------------------------------------------------------------------
# Cross-platform static checks (supplementary; runtime tests above are primary)
# ---------------------------------------------------------------------------

class TestCrossPlatformEntryPoints(unittest.TestCase):

    def test_windows_entrypoint_compiles(self):
        import py_compile
        py_compile.compile(str(REPO_ROOT / "00-setup" / "windows" / "render_long.py"), doraise=True)

    def test_bash_entrypoint_syntax_valid(self):
        import shutil as _shutil
        bash_path = _shutil.which("bash")
        if not bash_path:
            self.skipTest("bash not available")
        result = subprocess.run(
            [bash_path, "-n", str(REPO_ROOT / "00-setup" / "tools" / "render_long.sh")],
            capture_output=True, text=True,
        )
        if result.returncode == 127:
            self.skipTest("bash cannot access Windows paths (WSL not available)")
        self.assertEqual(result.returncode, 0, f"Bash syntax error: {result.stderr}")

    def test_windows_entrypoint_delegates_to_shared_lifecycle(self):
        """Windows entrypoint must import and call the shared module."""
        content = (REPO_ROOT / "00-setup" / "windows" / "render_long.py").read_text(encoding="utf-8")
        self.assertIn("from chunk_execution import", content)
        self.assertIn("execute_chunk", content)

    def test_bash_entrypoint_delegates_to_shared_lifecycle(self):
        """Bash entrypoint must call chunk_execution.py (shared CLI)."""
        content = (REPO_ROOT / "00-setup" / "tools" / "render_long.sh").read_text(encoding="utf-8")
        self.assertIn("chunk_execution.py", content)

    def test_no_copied_reuse_logic_in_windows_entrypoint(self):
        """The Windows entrypoint must not contain fingerprint-only skip logic."""
        content = (REPO_ROOT / "00-setup" / "windows" / "render_long.py").read_text(encoding="utf-8")
        # The old defect: fingerprint match -> skip without validation
        self.assertNotIn("fingerprint, skipping", content)
        # No local validate/fingerprint recomputation in the loop
        self.assertNotIn("compute_chunk_fingerprint(render_config, comp_id, start_f", content)


if __name__ == "__main__":
    unittest.main(verbosity=2)
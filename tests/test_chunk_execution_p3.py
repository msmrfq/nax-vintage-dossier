#!/usr/bin/env python3
"""
P3 Chunk Execution Lifecycle — conformance tests.

These tests exercise the ACTUAL production lifecycle module
(system/rendering/chunk_execution.py) with real FFprobe validation and the
canonical P2 manifest/state/persistence implementations.

Only external Remotion rendering is mocked (deterministic renderer callbacks).
The lifecycle module, canonical validator, state transitions and manifest
persistence are NEVER mocked.

Covers:
- Full reuse predicate (fingerprint + state + media validation)
- Corrupt/missing/mismatched media rejection with recovery
- Canonical state transitions and atomic persistence
- Post-render validation and valid-state promotion
- Renderer failure and exception handling
- Interrupted execution and safe resumption
- Explicit failures for unknown chunks / persistence errors
"""

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
for p in (PROJECT_ROOT, PROJECT_ROOT / "system" / "rendering", PROJECT_ROOT / "system" / "contracts"):
    if str(p) not in __import__("sys").path:
        __import__("sys").path.insert(0, str(p))

from chunk_execution import (  # noqa: E402
    Action,
    ChunkDecision,
    ChunkExecutionError,
    ChunkExecutionRequest,
    ChunkExecutionResult,
    RendererOutcome,
    evaluate_chunk_for_reuse,
    execute_chunk,
    resume_interrupted_chunk,
)
from chunk_manifest import (  # noqa: E402
    create_chunk_manifest,
    load_manifest,
    save_manifest_atomic,
    transition_chunk,
    set_chunk_validated,
)
from chunk_fingerprint import compute_chunk_fingerprint  # noqa: E402
from chunk_planner import plan_chunks  # noqa: E402


# ------------------------------------------------------------ fixtures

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
    """Create a minimal valid MP4 via FFmpeg (real media fixture)."""
    out = tmp / name
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi", "-i",
        f"color=c=black:size={size}:rate={fps}:duration={duration_sec}",
        "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
        "-an", str(out)
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
    if result.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {result.stderr[:500]}")
    return out


def _make_valid_manifest(tmp: Path, eff=None, deps=None, total_frames=30,
                         chunk_seconds=1, fps=30, mark_valid=True):
    """Create a canonical manifest (via P2 create) with correct fingerprints."""
    eff = eff or _effective_config()
    deps = deps if deps is not None else _dep_hashes()
    plans = plan_chunks(total_frames, chunk_seconds, fps)
    for plan in plans:
        plan["fingerprint"] = compute_chunk_fingerprint(
            eff, "TestComp", plan["start_frame"], plan["end_frame_exclusive"] - 1,
            dependency_hashes=deps,
        )
    manifest = create_chunk_manifest(_render_job(total_frames), eff, deps, plans)
    manifest_path = tmp / "manifest.json"
    save_manifest_atomic(manifest_path, manifest)
    return manifest_path, manifest


def _make_request(tmp: Path, manifest_path: Path, chunk_id: str, eff=None, deps=None):
    eff = eff or _effective_config()
    deps = deps if deps is not None else _dep_hashes()
    return ChunkExecutionRequest(
        chunk_dir=tmp,
        manifest_path=manifest_path,
        chunk_id=chunk_id,
        effective_config=eff,
        dependency_hashes=deps,
        composition_id="TestComp",
    )


def _ok_renderer(media_factory=None):
    """Deterministic renderer callback that produces valid media."""
    def renderer(request, chunk_record) -> RendererOutcome:
        out = request.chunk_dir / chunk_record["output_filename"]
        if media_factory is not None:
            media_factory(out)
        return RendererOutcome(ok=True, output_path=out, exit_code=0)
    return renderer


def _fail_renderer(exit_code=1, stderr="simulated remotion failure"):
    def renderer(request, chunk_record) -> RendererOutcome:
        out = request.chunk_dir / chunk_record["output_filename"]
        return RendererOutcome(ok=False, output_path=out, exit_code=exit_code, stderr=stderr)
    return renderer


def _crash_renderer():
    def renderer(request, chunk_record):
        raise RuntimeError("renderer exploded")
    return renderer


def _make_media(out_path: Path):
    """Create valid media at out_path via FFmpeg."""
    _synthetic_video(out_path.parent, out_path.name, 1.0)


class _LifecycleTestCase(unittest.TestCase):
    """Base: isolated temp dir, fresh manifest, standard deps."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.eff = _effective_config()
        self.deps = _dep_hashes()
        self.manifest_path, self.manifest = _make_valid_manifest(
            self.tmp, self.eff, self.deps, total_frames=30, chunk_seconds=1, fps=30,
            mark_valid=False,
        )
        self.chunk_id = "part_000"


# ---------------------------------------------------------------------------
# A. Reuse authorization (the full predicate)
# ---------------------------------------------------------------------------

class TestReusePredicate(_LifecycleTestCase):

    def _promote_valid_with_media(self):
        """Create valid media and promote the chunk to valid state."""
        src_dir = self.tmp / "src"
        src_dir.mkdir(exist_ok=True)
        media = _synthetic_video(src_dir, "chunk.mp4", 1.0)
        (self.tmp / "part_000.mp4").write_bytes(media.read_bytes())
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        set_chunk_validated(self.manifest, self.chunk_id, {"checks": [{"check": "evidence", "passed": True}]})
        save_manifest_atomic(self.manifest_path, self.manifest)

    def test_a1_valid_media_matching_fingerprint_reused(self):
        """Valid media + matching fingerprint + valid state => reuse."""
        self._promote_valid_with_media()
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.REUSE)
        self.assertFalse(decision.render_required)
        self.assertIsNotNone(decision.validation_result)
        self.assertTrue(decision.validation_result.passed)

    def test_a2_corrupt_media_matching_fingerprint_rejected(self):
        """Zero-byte media + matching fingerprint + valid state => reject + rerender."""
        self._promote_valid_with_media()
        (self.tmp / "part_000.mp4").write_bytes(b"")  # corrupt the media
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        self.assertTrue(decision.render_required)
        # Recovery must follow valid -> stale -> pending
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "pending")
        self.assertTrue(decision.manifest_persisted)

    def test_a3_missing_media_matching_fingerprint_rejected(self):
        """Missing media + valid state => reject + rerender (corrupt)."""
        self._promote_valid_with_media()
        (self.tmp / "part_000.mp4").unlink()  # remove the media
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        self.assertEqual(decision.reason_code, "file_missing")
        self.assertEqual(decision.failure_state, "corrupt")
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "pending")

    def test_a4_empty_dir_missing_media_rejected(self):
        """Valid state but never-created media file => reject + rerender."""
        # Mark valid without any media on disk (simulates lost evidence)
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        set_chunk_validated(self.manifest, self.chunk_id, {"checks": [{"check": "evidence", "passed": True}]})
        save_manifest_atomic(self.manifest_path, self.manifest)
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        self.assertEqual(decision.reason_code, "file_missing")

    def test_a5_wrong_resolution_matching_fingerprint_rejected(self):
        """640x360 media vs expected 1280x720 => reject + rerender."""
        self._promote_valid_with_media()
        # Replace with wrong-resolution media
        wrong = _synthetic_video(self.tmp / "src", "wrong.mp4", 1.0, size="640x360")
        (self.tmp / "part_000.mp4").write_bytes(wrong.read_bytes())
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        res_check = next(c for c in decision.validation_result.checks if c["check"] == "resolution")
        self.assertFalse(res_check["passed"])

    def test_a6_wrong_fps_matching_fingerprint_rejected(self):
        """25fps media vs expected 30fps => reject + rerender."""
        self._promote_valid_with_media()
        wrong = _synthetic_video(self.tmp / "src", "wrong.mp4", 1.0, fps=25)
        (self.tmp / "part_000.mp4").write_bytes(wrong.read_bytes())
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        fps_check = next(c for c in decision.validation_result.checks if c["check"] == "fps")
        self.assertFalse(fps_check["passed"])

    def test_a7_wrong_frame_count_rejected(self):
        """Media with wrong frame count (0.5s vs expected 1.0s / 30 frames) => reject."""
        self._promote_valid_with_media()
        wrong = _synthetic_video(self.tmp / "src", "wrong.mp4", 0.5)  # ~15 frames vs 30
        (self.tmp / "part_000.mp4").write_bytes(wrong.read_bytes())
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        fc_check = next(c for c in decision.validation_result.checks if c["check"] == "frame_count")
        self.assertFalse(fc_check["passed"])

    def test_a8_fingerprint_mismatch_schedules_rerender(self):
        """Changed config -> fingerprint mismatch => stale + pending."""
        self._promote_valid_with_media()
        # Recompute with a DIFFERENT config (simulates dependency/config change)
        changed_eff = _effective_config(crf=21)
        changed_eff["quality"] = {"crf": 21}
        fp_ok, fp_err = True, None
        from chunk_execution import _validate_fingerprint
        fp_ok, fp_err = _validate_fingerprint(self.manifest, self.chunk_id, changed_eff, self.deps)
        self.assertFalse(fp_ok)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, changed_eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=changed_eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        self.assertEqual(decision.reason_code, "fingerprint_mismatch")
        self.assertEqual(decision.failure_state, "stale")

    def test_a9_stale_state_always_rerenders(self):
        """Stale state never reuses, regardless of media."""
        transition_chunk(self.manifest, self.chunk_id, "stale")
        save_manifest_atomic(self.manifest_path, self.manifest)
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        self.assertEqual(decision.reason_code, "state_stale")

    def test_a10_pending_state_rerenders(self):
        """Pending state always renders."""
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        self.assertEqual(decision.reason_code, "state_pending")

    def test_a11_legacy_validated_at_requires_current_validation(self):
        """A chunk with historical validated_at but corrupt media must NOT reuse."""
        self._promote_valid_with_media()
        (self.tmp / "part_000.mp4").write_bytes(b"")
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        # Historical evidence ignored; corrupt media rejected.
        self.assertEqual(decision.action, Action.RENDER)


# ---------------------------------------------------------------------------
# B. Recovery / state machine compliance
# ---------------------------------------------------------------------------

class TestRecovery(_LifecycleTestCase):

    def _promote_valid(self):
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        set_chunk_validated(self.manifest, self.chunk_id, {"checks": [{"check": "evidence", "passed": True}]})
        save_manifest_atomic(self.manifest_path, self.manifest)

    def test_b1_recovery_from_valid_uses_stale_then_pending(self):
        """valid -> stale -> pending is the ONLY legal recovery path."""
        self._promote_valid()
        (self.tmp / "part_000.mp4").write_bytes(b"")
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "pending")
        # Classified failure state carried in the decision, not the manifest
        self.assertEqual(decision.failure_state, "corrupt")

    def test_b2_recovery_from_invalid_goes_directly_pending(self):
        """invalid -> pending is legal (canonical table)."""
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        transition_chunk(self.manifest, self.chunk_id, "invalid")
        save_manifest_atomic(self.manifest_path, self.manifest)
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=request.chunk_dir, manifest=self.manifest,
            manifest_path=request.manifest_path, chunk_id=self.chunk_id,
            effective_config=self.eff, dependency_hashes=self.deps,
            composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        self.assertEqual(decision.reason_code, "state_invalid")

    def test_b3_persistence_failure_raises_explicitly(self):
        """A persistence failure must raise, never silently 'succeed'."""
        self._promote_valid()
        (self.tmp / "part_000.mp4").write_bytes(b"")
        # Make persistence fail: replace manifest.json with a directory
        self.manifest_path.unlink()
        self.manifest_path.mkdir()
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        with self.assertRaises(ChunkExecutionError) as cm:
            evaluate_chunk_for_reuse(
                chunk_dir=request.chunk_dir, manifest=self.manifest,
                manifest_path=request.manifest_path, chunk_id=self.chunk_id,
                effective_config=self.eff, dependency_hashes=self.deps,
                composition_id="TestComp",
            )
        self.assertIn("persistence failed", str(cm.exception))

    def test_b4_unknown_chunk_id_raises_explicitly(self):
        request = _make_request(self.tmp, self.manifest_path, "no_such_chunk", self.eff, self.deps)
        with self.assertRaises(ChunkExecutionError) as cm:
            evaluate_chunk_for_reuse(
                chunk_dir=request.chunk_dir, manifest=self.manifest,
                manifest_path=request.manifest_path, chunk_id="no_such_chunk",
                effective_config=self.eff, dependency_hashes=self.deps,
                composition_id="TestComp",
            )
        self.assertIn("unknown chunk_id", str(cm.exception))

    def test_b5_illegal_state_raises_explicitly(self):
        self.manifest["chunks"][self.chunk_id]["state"] = "bogus_state"
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        with self.assertRaises(ChunkExecutionError):
            evaluate_chunk_for_reuse(
                chunk_dir=request.chunk_dir, manifest=self.manifest,
                manifest_path=request.manifest_path, chunk_id=self.chunk_id,
                effective_config=self.eff, dependency_hashes=self.deps,
                composition_id="TestComp",
            )


# ---------------------------------------------------------------------------
# C. Full execution: rendering + post-render validation + promotion
# ---------------------------------------------------------------------------

class TestExecuteChunk(_LifecycleTestCase):

    def test_c1_valid_media_matching_fingerprint_reuses_without_render(self):
        """execute_chunk with valid matching media reuses; renderer NOT called."""
        src_dir = self.tmp / "src"
        src_dir.mkdir(exist_ok=True)
        media = _synthetic_video(src_dir, "chunk.mp4", 1.0)
        (self.tmp / "part_000.mp4").write_bytes(media.read_bytes())
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        set_chunk_validated(self.manifest, self.chunk_id, {"checks": [{"check": "evidence", "passed": True}]})
        save_manifest_atomic(self.manifest_path, self.manifest)

        renderer_calls = []
        def counting_renderer(request, rec):
            renderer_calls.append(1)
            return RendererOutcome(ok=True, output_path=request.chunk_dir / rec["output_filename"])

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = execute_chunk(request=request, renderer=counting_renderer)
        self.assertTrue(result.ok)
        self.assertTrue(result.reused)
        self.assertFalse(result.rendered)
        self.assertEqual(len(renderer_calls), 0)  # renderer never invoked

    def test_c2_pending_chunk_renders_and_promotes_with_evidence(self):
        """pending -> render -> validate -> set_chunk_validated -> persisted."""
        def good_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            _make_media(out)
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = execute_chunk(request=request, renderer=good_renderer)
        self.assertTrue(result.ok)
        self.assertTrue(result.rendered)
        self.assertTrue(result.promoted_valid)
        self.assertTrue(result.validation_result.passed)

        reloaded = load_manifest(self.manifest_path)
        rec = reloaded["chunks"][self.chunk_id]
        self.assertEqual(rec["state"], "valid")
        self.assertIn("validation_details", rec)
        self.assertIn("validated_at", rec)

    def test_c3_corrupt_media_after_render_never_promotes(self):
        """Renderer produces corrupt media -> chunk NOT valid; failure persisted."""
        def bad_media_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            out.write_bytes(b"")  # corrupt output
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = execute_chunk(request=request, renderer=bad_media_renderer)
        self.assertFalse(result.ok)
        self.assertFalse(result.promoted_valid)
        reloaded = load_manifest(self.manifest_path)
        self.assertIn(reloaded["chunks"][self.chunk_id]["state"], ("invalid", "corrupt"))

    def test_c4_renderer_nonzero_exit_persists_invalid(self):
        """Renderer exit != 0 -> invalid state persisted; never valid."""
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = execute_chunk(request=request, renderer=_fail_renderer(exit_code=3))
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, "renderer_failed")
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "invalid")

    def test_c5_renderer_missing_output_persists_invalid(self):
        """Renderer claims success but no output file -> invalid (contract)."""
        def lying_renderer(request, rec):
            return RendererOutcome(ok=True, output_path=None, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = execute_chunk(request=request, renderer=lying_renderer)
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, "renderer_failed")
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "invalid")

    def test_c6_renderer_exception_persists_invalid(self):
        """Renderer raising an exception -> invalid state persisted."""
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = execute_chunk(request=request, renderer=_crash_renderer())
        self.assertFalse(result.ok)
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "invalid")
        self.assertIn("renderer raised", json.dumps(result.details))

    def test_c7_renderer_contract_violation_raises(self):
        """Renderer returning arbitrary truthy object is rejected."""
        def bad_contract_renderer(request, rec):
            return "I promise it worked"  # not a RendererOutcome

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        with self.assertRaises(ChunkExecutionError):
            execute_chunk(request=request, renderer=bad_contract_renderer)


# ---------------------------------------------------------------------------
# D. Interruption and resumption
# ---------------------------------------------------------------------------

class TestInterruptionResume(_LifecycleTestCase):

    def test_d1_resume_after_rendering_state_with_no_output(self):
        """Interrupted after 'rendering' persisted, before output: resume renders."""
        # Simulate interruption: chunk stuck in rendering, no output file.
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        save_manifest_atomic(self.manifest_path, self.manifest)

        def good_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            _make_media(out)
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = resume_interrupted_chunk(request=request, renderer=good_renderer)
        self.assertTrue(result.ok)
        self.assertTrue(result.promoted_valid)
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "valid")

    def test_d2_resume_after_output_but_before_validation(self):
        """Interrupted after media creation but before valid promotion: current
        validation decides; corrupt media cannot sneak through."""
        # Chunk stuck in rendering WITH corrupt output on disk.
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        save_manifest_atomic(self.manifest_path, self.manifest)
        (self.tmp / "part_000.mp4").write_bytes(b"")

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = resume_interrupted_chunk(request=request, renderer=_fail_renderer())
        self.assertFalse(result.ok)
        reloaded = load_manifest(self.manifest_path)
        self.assertIn(reloaded["chunks"][self.chunk_id]["state"], ("invalid", "corrupt"))

    def test_d3_resume_with_partial_garbage_output_never_promotes(self):
        """A truncated/garbage output file left by an interrupted render is
        revalidated and rejected."""
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        save_manifest_atomic(self.manifest_path, self.manifest)
        (self.tmp / "part_000.mp4").write_bytes(b"NOT_A_VIDEO" * 100)

        def good_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            _make_media(out)  # re-render produces valid media
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = resume_interrupted_chunk(request=request, renderer=good_renderer)
        self.assertTrue(result.ok)  # re-render replaced the garbage
        self.assertTrue(result.promoted_valid)

    def test_d4_resume_from_valid_state_with_valid_media_reuses(self):
        """Interrupted after valid promotion: resume reuses (idempotent)."""
        src_dir = self.tmp / "src"
        src_dir.mkdir(exist_ok=True)
        media = _synthetic_video(src_dir, "chunk.mp4", 1.0)
        (self.tmp / "part_000.mp4").write_bytes(media.read_bytes())
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        set_chunk_validated(self.manifest, self.chunk_id, {"checks": [{"check": "evidence", "passed": True}]})
        save_manifest_atomic(self.manifest_path, self.manifest)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = resume_interrupted_chunk(request=request, renderer=_fail_renderer())
        self.assertTrue(result.ok)
        self.assertTrue(result.reused)


# ---------------------------------------------------------------------------
# E. RendererOutcome contract
# ---------------------------------------------------------------------------

class TestRendererOutcome(unittest.TestCase):

    def test_e1_ok_without_output_path_is_invalid(self):
        outcome = RendererOutcome(ok=True)
        self.assertIsNotNone(outcome.validate())

    def test_e2_ok_with_missing_file_is_invalid(self):
        with tempfile.TemporaryDirectory() as td:
            missing = Path(td) / "missing.mp4"
            outcome = RendererOutcome(ok=True, output_path=missing)
            self.assertIsNotNone(outcome.validate())

    def test_e3_ok_with_empty_file_is_invalid(self):
        with tempfile.TemporaryDirectory() as td:
            empty = Path(td) / "empty.mp4"
            empty.write_bytes(b"")
            outcome = RendererOutcome(ok=True, output_path=empty)
            self.assertIsNotNone(outcome.validate())

    def test_e4_ok_with_real_file_is_valid(self):
        with tempfile.TemporaryDirectory() as td:
            real = _synthetic_video(Path(td), "real.mp4", 0.5)
            outcome = RendererOutcome(ok=True, output_path=real)
            self.assertIsNone(outcome.validate())

    def test_e5_not_ok_is_always_invalid(self):
        outcome = RendererOutcome(ok=False, exit_code=9, stderr="boom")
        err = outcome.validate()
        self.assertIn("renderer reported failure", err)


# ---------------------------------------------------------------------------
# F. Unknown actions / states are rejected
# ---------------------------------------------------------------------------

class TestActionValidation(unittest.TestCase):

    def test_f1_action_enum_rejects_unknown(self):
        with self.assertRaises(ValueError):
            Action("destroy_everything")

    def test_f2_action_enum_values(self):
        self.assertEqual({a.value for a in Action}, {"reuse", "render", "fail"})


# ---------------------------------------------------------------------------
# G. Reviewer F-1 regression: incremental re-render after input change
# ---------------------------------------------------------------------------

class TestIncrementalRerenderAfterInputChange(_LifecycleTestCase):
    """Reviewer F-1: an input change (H1 -> H2) must re-render, refresh the
    stored fingerprint to the current inputs, and promote — never crash with
    an illegal 'rendering -> stale' transition."""

    def _promote_valid_under(self, deps):
        """Plan, render, validate, promote with the given dependency hashes."""
        plans = plan_chunks(30, 1, 30)
        for plan in plans:
            plan["fingerprint"] = compute_chunk_fingerprint(
                self.eff, "TestComp", plan["start_frame"], plan["end_frame_exclusive"] - 1,
                dependency_hashes=deps,
            )
        from chunk_manifest import create_chunk_manifest
        manifest = create_chunk_manifest(_render_job(30), self.eff, deps, plans)
        save_manifest_atomic(self.manifest_path, manifest)

        # Render valid media and promote through the production lifecycle
        def good_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            _make_media(out)
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, deps)
        result = execute_chunk(request=request, renderer=good_renderer)
        self.assertTrue(result.ok, f"initial render under H1 failed: {result.to_dict()}")
        self.assertTrue(result.promoted_valid)
        return result

    def test_g1_dependency_change_h1_to_h2_rerenders_and_promotes(self):
        """Changed dependency hashes: re-render -> fingerprint refresh -> valid."""
        h1 = _dep_hashes()  # 'a'*64 world hash
        self._promote_valid_under(h1)

        h2 = [{"path": "src/videos/TestComp/World.tsx", "hash": "c" * 64},
              {"path": "package.json", "hash": "b" * 64}]

        def good_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            _make_media(out)
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, h2)
        result = execute_chunk(request=request, renderer=good_renderer)

        self.assertTrue(result.ok, f"re-render under H2 failed: {result.to_dict()}")
        self.assertTrue(result.promoted_valid)

        reloaded = load_manifest(self.manifest_path)
        rec = reloaded["chunks"][self.chunk_id]
        self.assertEqual(rec["state"], "valid")
        # Stored fingerprint must be refreshed to the CURRENT inputs (H2)
        expected_fp = compute_chunk_fingerprint(
            self.eff, "TestComp", 0, 29, dependency_hashes=h2)
        self.assertEqual(rec["fingerprint"], expected_fp)

        # And the promoted chunk is reusable under H2 (idempotent next run)
        decision = evaluate_chunk_for_reuse(
            chunk_dir=self.tmp, manifest=reloaded, manifest_path=self.manifest_path,
            chunk_id=self.chunk_id, effective_config=self.eff,
            dependency_hashes=h2, composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.REUSE)

    def test_g2_post_render_stale_classification_persists_legal_state(self):
        """'stale' classification post-render maps to the LEGAL 'invalid' state;
        'stale' is carried in diagnostics, never applied as a transition."""
        from chunk_execution import legal_post_render_failure_state
        self.assertEqual(legal_post_render_failure_state("stale"), "invalid")
        self.assertEqual(legal_post_render_failure_state("corrupt"), "corrupt")
        self.assertEqual(legal_post_render_failure_state("invalid"), "invalid")
        # Any unexpected classification fails safe to a legal state
        self.assertEqual(legal_post_render_failure_state("bogus"), "invalid")

    def test_g3_finalize_render_renderer_failure_persists_invalid(self):
        """finalize_render with renderer_ok=False persists a legal failure state."""
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        save_manifest_atomic(self.manifest_path, self.manifest)

        from chunk_execution import finalize_render
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = finalize_render(request=request, renderer_ok=False,
                                 renderer_exit_code=5, renderer_error="boom")
        self.assertFalse(result.ok)
        self.assertEqual(result.reason_code, "renderer_failed")
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "invalid")

    def test_g4_finalize_render_requires_rendering_state(self):
        """finalize_render refuses chunks not in 'rendering' state."""
        from chunk_execution import finalize_render
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        with self.assertRaises(ChunkExecutionError):
            finalize_render(request=request, renderer_ok=True)  # state is pending


# ---------------------------------------------------------------------------
# H. Reviewer F-2 regression: interrupted 'rendering' state through the
#    production entry points
# ---------------------------------------------------------------------------

class TestInterruptedRenderingThroughProductionPath(_LifecycleTestCase):
    """A chunk stuck in 'rendering' (mid-render crash) must resume safely
    through the SAME entry points the platform adapters call."""

    def _crash_mid_render(self):
        transition_chunk(self.manifest, self.chunk_id, "rendering")
        save_manifest_atomic(self.manifest_path, self.manifest)

    def test_h1_execute_chunk_resumes_rendering_state_chunk(self):
        """execute_chunk (what Windows main() calls) resumes an interrupted render."""
        self._crash_mid_render()
        # No output file on disk at all
        def good_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            _make_media(out)
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = execute_chunk(request=request, renderer=good_renderer)
        self.assertTrue(result.ok, f"resume failed: {result.to_dict()}")
        self.assertTrue(result.promoted_valid)
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "valid")

    def test_h2_evaluate_resumes_rendering_state_and_persists_pending(self):
        """evaluate_chunk_for_reuse (what the Bash CLI calls) resets rendering
        to pending, persists, and schedules a render — never raises."""
        self._crash_mid_render()
        decision = evaluate_chunk_for_reuse(
            chunk_dir=self.tmp, manifest=self.manifest, manifest_path=self.manifest_path,
            chunk_id=self.chunk_id, effective_config=self.eff,
            dependency_hashes=self.deps, composition_id="TestComp",
        )
        self.assertEqual(decision.action, Action.RENDER)
        self.assertEqual(decision.reason_code, "resume_interrupted_rendering")
        self.assertTrue(decision.manifest_persisted)
        reloaded = load_manifest(self.manifest_path)
        self.assertEqual(reloaded["chunks"][self.chunk_id]["state"], "pending")

    def test_h3_resume_with_garbage_output_from_interrupted_render(self):
        """Interrupted render left a garbage file: never promoted; re-render wins."""
        self._crash_mid_render()
        (self.tmp / "part_000.mp4").write_bytes(b"GARBAGE" * 500)

        def good_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            _make_media(out)
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        result = execute_chunk(request=request, renderer=good_renderer)
        self.assertTrue(result.ok)
        self.assertTrue(result.promoted_valid)

    def test_h4_resume_idempotent_after_successful_promotion(self):
        """Re-running execute_chunk after a completed promotion reuses."""
        self._crash_mid_render()
        def good_renderer(request, rec):
            out = request.chunk_dir / rec["output_filename"]
            _make_media(out)
            return RendererOutcome(ok=True, output_path=out, exit_code=0)

        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        first = execute_chunk(request=request, renderer=good_renderer)
        self.assertTrue(first.ok)

        second = execute_chunk(request=request, renderer=_fail_renderer())
        self.assertTrue(second.ok)
        self.assertTrue(second.reused)
        self.assertFalse(second.rendered)


# ---------------------------------------------------------------------------
# I. Reviewer N-1 regression: corrupt manifest -> ChunkExecutionError contract
# ---------------------------------------------------------------------------

class TestCorruptManifestContract(_LifecycleTestCase):
    """A corrupt/unreadable manifest must raise the documented
    ChunkExecutionError — never a raw P2 ManifestError traceback."""

    def _corrupt_manifest_file(self):
        self.manifest_path.write_text("{ this is not json", encoding="utf-8")

    def test_i1_execute_chunk_raises_chunk_execution_error_on_corrupt_manifest(self):
        self._corrupt_manifest_file()
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        with self.assertRaises(ChunkExecutionError) as cm:
            execute_chunk(request=request, renderer=_fail_renderer())
        self.assertIn("corrupt or unreadable", str(cm.exception))

    def test_i2_evaluate_raises_chunk_execution_error_on_invalid_manifest(self):
        """evaluate_chunk_for_reuse receives the manifest dict; a schema-invalid
        manifest must raise the documented ChunkExecutionError — never a raw
        P2 ManifestError."""
        with self.assertRaises(ChunkExecutionError) as cm:
            evaluate_chunk_for_reuse(
                chunk_dir=self.tmp, manifest={}, manifest_path=self.manifest_path,
                chunk_id=self.chunk_id, effective_config=self.eff,
                dependency_hashes=self.deps, composition_id="TestComp",
            )
        self.assertIn("manifest invalid", str(cm.exception))

    def test_i3_finalize_render_raises_chunk_execution_error_on_corrupt_manifest(self):
        from chunk_execution import finalize_render
        self._corrupt_manifest_file()
        request = _make_request(self.tmp, self.manifest_path, self.chunk_id, self.eff, self.deps)
        with self.assertRaises(ChunkExecutionError) as cm:
            finalize_render(request=request, renderer_ok=True)
        self.assertIn("corrupt or unreadable", str(cm.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
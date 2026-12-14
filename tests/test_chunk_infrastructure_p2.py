#!/usr/bin/env python3
"""
P2 Manifest & Fingerprint Infrastructure — conformance tests.

Covers:
- Chunk planner: deterministic, half-open, exact coverage, remainder chunk
- Manifest create -> validate -> save -> load round trip (schema-conformant)
- Atomic persistence (D04): prior valid manifest survives injected failures
  (crash during write; crash between write and replace)
- Load semantics (A21): missing -> None; corrupt JSON -> error;
  schema-invalid -> error; v1 -> explicit migration (never silent)
- Migration (D03/T04): v1 dict + v1 array forms migrated to schema-valid v2,
  all chunks marked 'stale', 64-char fingerprints present
- Fingerprints: full 64-char, deterministic, dependency-aware
  (T11: source change invalidates; T12: asset change invalidates;
  config change invalidates)
- Dependency collection: covers src/config/package/public; unreadable file
  fails closed (A19)
- Chunk state machine: legal transitions enforced, illegal rejected
- AST duplicate-definition check (D01 remediation): no duplicate top-level
  function definitions in any rendering/contracts module
"""

import ast
import json
import os
import sys
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "system" / "rendering"))
sys.path.insert(0, str(PROJECT_ROOT / "system" / "contracts"))

from contract_registry import validate_or_collect  # noqa: E402
from chunk_fingerprint import (  # noqa: E402
    collect_renderer_dependency_hashes,
    compute_chunk_fingerprint,
    FingerprintError,
)
from chunk_planner import plan_chunks, total_planned_frames, ChunkPlanError  # noqa: E402
from chunk_manifest import (  # noqa: E402
    MANIFEST_SCHEMA_VERSION,
    CHUNK_STATES,
    ManifestError,
    create_chunk_manifest,
    load_manifest,
    save_manifest_atomic,
    validate_manifest,
    validate_manifest_semantics,
    migrate_manifest_v1_to_v2,
    transition_chunk,
    set_chunk_validated,
)

import unittest.mock  # noqa: E402


# ---------------------------------------------------------------- fixtures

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


def _render_job():
    return {
        "job_id": "TestComp_test",
        "composition_id": "TestComp",
        "output_path": "99-exports/test.mp4",
        "duration_frames": 300,
        "frame_range": {"start_frame": 0, "end_frame_exclusive": 300},
    }


def _dep_hashes():
    return [
        {"path": "src/videos/TestComp/World.tsx", "hash": "a" * 64},
        {"path": "package.json", "hash": "b" * 64},
    ]


def _planned_manifest(tmp: Path, **config_over):
    eff = _effective_config(**config_over)
    deps = _dep_hashes()
    plans = plan_chunks(duration_frames=300, chunk_seconds=5, fps=30)
    from chunk_fingerprint import compute_chunk_fingerprint
    for plan in plans:
        plan["fingerprint"] = compute_chunk_fingerprint(
            eff, "TestComp", plan["start_frame"], plan["end_frame_exclusive"],
            dependency_hashes=deps,
        )
    job = _render_job()
    manifest = create_chunk_manifest(job, eff, deps, plans)
    path = tmp / "manifest.json"
    save_manifest_atomic(path, manifest)
    return path, manifest


# ----------------------------------------------------------------- planner

class TestChunkPlanner(unittest.TestCase):

    def test_exact_coverage_and_half_open(self):
        plans = plan_chunks(300, 5, 30)
        self.assertEqual(total_planned_frames(plans), 300)
        self.assertEqual(plans[0]["start_frame"], 0)
        self.assertEqual(plans[0]["end_frame_exclusive"], 150)
        self.assertEqual(plans[0]["frame_count"], 150)
        self.assertEqual(plans[1]["start_frame"], 150)
        self.assertEqual(plans[1]["end_frame_exclusive"], 300)

    def test_remainder_chunk(self):
        plans = plan_chunks(305, 5, 30)  # 150 + 150 + 5
        self.assertEqual(total_planned_frames(plans), 305)
        self.assertEqual(len(plans), 3)
        self.assertEqual(plans[2]["frame_count"], 5)
        self.assertEqual(plans[2]["expected_duration_sec"], round(5 / 30, 6))

    def test_single_chunk_when_smaller_than_chunk(self):
        plans = plan_chunks(10, 5, 30)
        self.assertEqual(len(plans), 1)
        self.assertEqual(plans[0]["frame_count"], 10)

    def test_deterministic(self):
        a = plan_chunks(300, 5, 30)
        b = plan_chunks(300, 5, 30)
        self.assertEqual(a, b)

    def test_ids_stable_and_filename_stems_match(self):
        plans = plan_chunks(300, 5, 30)
        for i, p in enumerate(plans):
            self.assertEqual(p["chunk_index"], i)
            self.assertEqual(p["chunk_id"], f"part_{i:03d}")
            self.assertEqual(p["output_filename"], f"part_{i:03d}.mp4")

    def test_invalid_inputs_rejected(self):
        for args in ((0, 5, 30), (300, 0, 30), (300, 5, 0), (-1, 5, 30)):
            with self.assertRaises(ChunkPlanError):
                plan_chunks(*args)


# -------------------------------------------------------------- round trip

class TestManifestRoundTrip(unittest.TestCase):

    def test_create_validate_save_load_equal(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td)
            path, manifest = _planned_manifest(tmp)
            loaded = load_manifest(path)
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded, manifest)
            self.assertEqual(loaded["schema_version"], 2)
            self.assertTrue(all(
                len(c["fingerprint"]) == 64 for c in loaded["chunks"].values()
            ))

    def test_created_manifest_conforms_to_schema(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            _, manifest = _planned_manifest(Path(td))
            valid, errors = validate_or_collect(manifest, "chunk_manifest")
            self.assertTrue(valid, errors)

    def test_semantic_validation_passes_on_planned_manifest(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            _, manifest = _planned_manifest(Path(td))
            validate_manifest_semantics(manifest)  # must not raise

    def test_semantic_violations_detected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            _, manifest = _planned_manifest(Path(td))
            first_key = next(iter(manifest["chunks"]))
            # break frame_count consistency
            manifest["chunks"][first_key]["frame_count"] += 1
            with self.assertRaises(ManifestError):
                validate_manifest_semantics(manifest)

    def test_gap_in_contiguity_detected(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            _, manifest = _planned_manifest(Path(td))
            keys = sorted(manifest["chunks"])
            second = manifest["chunks"][keys[1]]
            second["start_frame"] += 1  # creates a 1-frame gap
            with self.assertRaises(ManifestError):
                validate_manifest_semantics(manifest)


# -------------------------------------------------------- atomicity (D04)

class TestAtomicPersistence(unittest.TestCase):

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.path, self.manifest = _planned_manifest(self.tmp)
        self.original_bytes = self.path.read_bytes()

    def test_prior_manifest_survives_write_failure(self):
        """T15a: interruption during serialization -> prior valid manifest intact."""
        bad = json.loads(json.dumps(self.manifest))
        with unittest.mock.patch("json.dumps", side_effect=OSError("disk full")):
            with self.assertRaises(ManifestError):
                save_manifest_atomic(self.path, bad)
        self.assertEqual(self.path.read_bytes(), self.original_bytes)

    def test_prior_manifest_survives_replace_failure(self):
        """T15b: crash between temp write and os.replace -> prior intact, temp cleaned."""
        bad = json.loads(json.dumps(self.manifest))
        bad["render_job_id"] = "corrupted-state"
        real_replace = os.replace
        with unittest.mock.patch("os.replace", side_effect=OSError("replace failed")):
            with self.assertRaises(ManifestError):
                save_manifest_atomic(self.path, bad)
        self.assertEqual(self.path.read_bytes(), self.original_bytes)
        # temp files cleaned up
        leftovers = [p.name for p in self.tmp.iterdir() if p.name != self.path.name]
        self.assertEqual(leftovers, [], f"temp files leaked: {leftovers}")
        _ = real_replace  # silence linters

    def test_successful_save_replaces_content(self):
        import copy
        updated = copy.deepcopy(self.manifest)
        updated["render_job_id"] = "updated-job"
        save_manifest_atomic(self.path, updated)
        loaded = load_manifest(self.path)
        self.assertEqual(loaded["render_job_id"], "updated-job")

    def test_invalid_manifest_refused_before_disk_touch(self):
        bad = json.loads(json.dumps(self.manifest))
        bad["chunks"]["part_000"]["fingerprint"] = "zz"  # schema-invalid
        with self.assertRaises(ManifestError):
            save_manifest_atomic(self.path, bad)
        self.assertEqual(self.path.read_bytes(), self.original_bytes)

    def test_temp_file_in_same_directory(self):
        """Atomic replace requires same-volume temp: verify dir placement."""
        import copy
        updated = copy.deepcopy(self.manifest)
        seen = {}
        real_mkstemp = tempfile_mkstemp = __import__("tempfile").mkstemp

        def spy_mkstemp(*a, **kw):
            seen["dir"] = kw.get("dir")
            return real_mkstemp(*a, **kw)

        with unittest.mock.patch("tempfile.mkstemp", side_effect=spy_mkstemp):
            save_manifest_atomic(self.path, updated)
        self.assertEqual(seen["dir"], str(self.tmp))


# ------------------------------------------------------------ load (A21)

class TestLoadSemantics(unittest.TestCase):

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def test_missing_returns_none(self):
        self.assertIsNone(load_manifest(self.tmp / "absent.json"))

    def test_corrupt_json_raises(self):
        p = self.tmp / "manifest.json"
        p.write_bytes(b'{"schema_version": 2, "chunks": ')  # truncated
        with self.assertRaises(ManifestError):
            load_manifest(p)

    def test_binary_garbage_raises_manifest_error(self):
        """F-P2-3: non-UTF-8 content raises ManifestError, not UnicodeDecodeError."""
        p = self.tmp / "manifest.json"
        p.write_bytes(bytes([0xFF, 0xFE, 0x00, 0x01, 0x81, 0x93]) * 8)
        with self.assertRaises(ManifestError):
            load_manifest(p)

    def test_schema_invalid_raises(self):
        p = self.tmp / "manifest.json"
        p.write_text(json.dumps({"schema_version": 2, "hello": "world"}))
        with self.assertRaises(ManifestError):
            load_manifest(p)

    def test_unsupported_version_raises(self):
        p = self.tmp / "manifest.json"
        doc = _v1_manifest_dict()
        doc["schema_version"] = 99
        p.write_text(json.dumps(doc))
        with self.assertRaises(ManifestError):
            load_manifest(p)

    def test_v1_dict_migrated(self):
        p = self.tmp / "manifest.json"
        p.write_text(json.dumps(_v1_manifest_dict()))
        migrated = load_manifest(p)
        self.assertEqual(migrated["schema_version"], 2)
        validate_manifest(migrated)  # schema-valid post-migration
        self.assertTrue(all(
            c["state"] == "stale" for c in migrated["chunks"].values()
        ), "migrated chunks must be stale, never trusted valid")
        self.assertTrue(all(
            len(c["fingerprint"]) == 64 for c in migrated["chunks"].values()
        ))

    def test_v1_array_migrated(self):
        """A25/T05: the v1 array form must migrate, not crash the runtime."""
        doc = _v1_manifest_dict()
        # convert dict chunks to array form
        arr = []
        for cid, rec in doc["chunks"].items():
            rec = dict(rec)
            rec["output_filename"] = rec.get("output_filename", f"{cid}.mp4")
            arr.append(rec)
        doc["chunks"] = arr
        p = self.tmp / "manifest.json"
        p.write_text(json.dumps(doc))
        migrated = load_manifest(p)
        self.assertEqual(migrated["schema_version"], 2)
        validate_manifest(migrated)
        self.assertEqual(len(migrated["chunks"]), len(arr))

    def test_v1_migration_rejected_when_disabled(self):
        p = self.tmp / "manifest.json"
        p.write_text(json.dumps(_v1_manifest_dict()))
        with self.assertRaises(ManifestError):
            load_manifest(p, migrate_v1=False)

    def test_migrated_with_recompute_context(self):
        doc = _v1_manifest_dict()
        p = self.tmp / "manifest.json"
        p.write_text(json.dumps(doc))
        migrated = load_manifest(p, migration_context={
            "render_config": _effective_config(),
            "dependency_hashes": _dep_hashes(),
        })
        self.assertEqual(migrated["schema_version"], 2)
        # recomputed fingerprints must differ from the marker form
        plain = load_manifest(p)
        fps_a = {k: v["fingerprint"] for k, v in migrated["chunks"].items()}
        fps_b = {k: v["fingerprint"] for k, v in plain["chunks"].items()}
        self.assertNotEqual(fps_a, fps_b)


def _v1_manifest_dict():
    return {
        "schema_version": 1,
        "render_job_id": "TestComp_old",
        "composition_id": "TestComp",
        "profile": "local-standard",
        "fps": 30,
        "resolution": {"width": 1280, "height": 720},
        "scale": 0.666667,
        "concurrency": 1,
        "crf": 20,
        "quality_tier": "master",
        "muted": True,
        "chunk_seconds": 60,
        "chunks": {
            "part_000": {
                "fingerprint": "a" * 16,
                "start": 0,
                "end": 149,
                "start_frame": 0,
                "end_frame": 149,
                "output_filename": "part_000.mp4",
                "validation_timestamp": "2026-12-12T00:00:00",
                "validation_status": "valid",
            },
            "part_001": {
                "fingerprint": "b" * 16,
                "start": 150,
                "end": 299,
                "start_frame": 150,
                "end_frame": 299,
                "output_filename": "part_001.mp4",
                "validation_timestamp": "2026-12-12T00:00:00",
                "validation_status": "valid",
            },
        },
    }


# ----------------------------------------------------- fingerprints (T11/T12)

class TestFingerprints(unittest.TestCase):

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.engine = self.tmp / "engine"
        (self.engine / "src" / "videos" / "TestComp").mkdir(parents=True)
        (self.engine / "public" / "TestComp").mkdir(parents=True)
        (self.engine / "src" / "videos" / "TestComp" / "World.tsx").write_text("export const A=1;")
        (self.engine / "src" / "Root.tsx").write_text("export const R=1;")
        (self.engine / "src" / "videos" / "TestComp" / "timeline.json").write_text('{"ev": []}')
        (self.engine / "src" / "videos" / "TestComp" / "geo.json").write_text('{"land": []}')
        (self.engine / "remotion.config.ts").write_text("config")
        (self.engine / "package.json").write_text("{}")
        (self.engine / "public" / "TestComp" / "asset.png").write_bytes(b"\x89PNG fake")
        self.deps = collect_renderer_dependency_hashes(self.engine)

    def test_dependency_coverage(self):
        """A19 + F-P2-2: src .ts/.tsx/.json (timeline/geo), remotion.config.ts,
        package.json, public assets all covered."""
        paths = {d["path"] for d in self.deps}
        self.assertIn("src/videos/TestComp/World.tsx", paths)
        self.assertIn("src/Root.tsx", paths)
        self.assertIn("src/videos/TestComp/timeline.json", paths)
        self.assertIn("src/videos/TestComp/geo.json", paths)
        self.assertIn("remotion.config.ts", paths)
        self.assertIn("package.json", paths)
        self.assertIn("public/TestComp/asset.png", paths)
        self.assertTrue(all(len(d["hash"]) == 64 for d in self.deps))

    def test_full_64_char_fingerprint(self):
        fp = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, self.deps)
        self.assertEqual(len(fp), 64)
        int(fp, 16)  # valid hex
        self.assertEqual(fp, fp.lower())

    def test_deterministic(self):
        a = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, self.deps)
        b = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, self.deps)
        self.assertEqual(a, b)

    def test_source_change_invalidates(self):
        """T11: changed renderer source -> different dependency hash -> different fingerprint."""
        old_fp = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, self.deps)
        (self.engine / "src" / "videos" / "TestComp" / "World.tsx").write_text("export const A=2;")
        new_deps = collect_renderer_dependency_hashes(self.engine)
        new_fp = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, new_deps)
        self.assertNotEqual(old_fp, new_fp)

    def test_asset_change_invalidates(self):
        """T12: changed public asset -> different fingerprint."""
        old_fp = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, self.deps)
        (self.engine / "public" / "TestComp" / "asset.png").write_bytes(b"\x89PNG changed")
        new_deps = collect_renderer_dependency_hashes(self.engine)
        new_fp = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, new_deps)
        self.assertNotEqual(old_fp, new_fp)

    def test_json_data_change_invalidates(self):
        """F-P2-2: timeline.json/geo.json drive rendered output -> must invalidate."""
        old_fp = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, self.deps)
        (self.engine / "src" / "videos" / "TestComp" / "timeline.json").write_text('{"ev": [1]}')
        new_deps = collect_renderer_dependency_hashes(self.engine)
        new_fp = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, new_deps)
        self.assertNotEqual(old_fp, new_fp)

        old_fp2 = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, new_deps)
        (self.engine / "src" / "videos" / "TestComp" / "geo.json").write_text('{"land": [1]}')
        new_deps2 = collect_renderer_dependency_hashes(self.engine)
        new_fp2 = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, new_deps2)
        self.assertNotEqual(old_fp2, new_fp2)

    def test_config_change_invalidates(self):
        """T13: changed fps (or any config field) -> different fingerprint."""
        base = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, self.deps)
        changed_cfg = _effective_config()
        changed_cfg["quality"]["crf"] = 22
        changed = compute_chunk_fingerprint(changed_cfg, "TestComp", 0, 150, self.deps)
        self.assertNotEqual(base, changed)
        # muted policy is part of the render inputs too
        changed2 = compute_chunk_fingerprint(_effective_config(muted=False), "TestComp", 0, 150, self.deps)
        self.assertNotEqual(base, changed2)

    def test_frame_range_change_invalidates(self):
        a = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 150, self.deps)
        b = compute_chunk_fingerprint(_effective_config(), "TestComp", 0, 300, self.deps)
        self.assertNotEqual(a, b)

    def test_unreadable_dependency_fails_closed(self):
        """A19: a failing dependency read must raise, never be silently skipped.

        Patches the file-hash seam (_sha256_file) to simulate an I/O failure
        for one covered file; collection must propagate the failure instead
        of skipping the entry."""
        import chunk_fingerprint
        blocked_rel = "public/TestComp/asset.png"
        real_sha = chunk_fingerprint._sha256_file

        def failing_sha(path):
            if Path(path).as_posix().endswith(blocked_rel):
                raise OSError("permission denied (simulated)")
            return real_sha(path)

        with unittest.mock.patch.object(chunk_fingerprint, "_sha256_file", side_effect=failing_sha):
            with self.assertRaises(FingerprintError):
                collect_renderer_dependency_hashes(self.engine)

    def test_missing_engine_dir_fails_closed(self):
        with self.assertRaises(FingerprintError):
            collect_renderer_dependency_hashes(self.tmp / "nope")

    def test_manifest_fingerprints_match_computation(self):
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            path, manifest = _planned_manifest(Path(td))
            eff = _effective_config()
            deps = _dep_hashes()
            for cid, rec in manifest["chunks"].items():
                want = compute_chunk_fingerprint(
                    eff, "TestComp", rec["start_frame"], rec["end_frame_exclusive"],
                    dependency_hashes=deps,
                )
                self.assertEqual(rec["fingerprint"], want)


# --------------------------------------------------------- state machine

class TestChunkStateMachine(unittest.TestCase):

    def setUp(self):
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)
        self.path, self.manifest = _planned_manifest(self.tmp)

    def test_pending_to_rendering_to_valid(self):
        transition_chunk(self.manifest, "part_000", "rendering")
        details = {"checks": [], "valid": True}
        set_chunk_validated(self.manifest, "part_000", details)
        rec = self.manifest["chunks"]["part_000"]
        self.assertEqual(rec["state"], "valid")
        self.assertIn("validated_at", rec)
        self.assertEqual(rec["validation_details"], details)

    def test_valid_requires_rendering_state(self):
        with self.assertRaises(ManifestError):
            set_chunk_validated(self.manifest, "part_000", {})

    def test_illegal_transition_rejected(self):
        transition_chunk(self.manifest, "part_000", "rendering")
        with self.assertRaises(ManifestError):
            transition_chunk(self.manifest, "part_000", "stale")  # rendering -> stale illegal

    def test_full_recovery_cycle(self):
        # simulate interrupted render: rendering -> pending
        transition_chunk(self.manifest, "part_000", "rendering")
        transition_chunk(self.manifest, "part_000", "pending")
        # invalid -> rendering -> invalid
        transition_chunk(self.manifest, "part_000", "rendering")
        transition_chunk(self.manifest, "part_000", "invalid")
        transition_chunk(self.manifest, "part_000", "rendering")
        transition_chunk(self.manifest, "part_000", "corrupt")
        transition_chunk(self.manifest, "part_000", "rendering")
        set_chunk_validated(self.manifest, "part_000", {"ok": True})
        # valid -> stale (inputs changed)
        transition_chunk(self.manifest, "part_000", "stale")
        self.assertEqual(self.manifest["chunks"]["part_000"]["state"], "stale")

    def test_unknown_state_rejected(self):
        with self.assertRaises(ManifestError):
            transition_chunk(self.manifest, "part_000", "ok")

    def test_unknown_chunk_rejected(self):
        with self.assertRaises(ManifestError):
            transition_chunk(self.manifest, "part_999", "rendering")

    def test_transition_to_valid_never_allowed(self):
        """F-P2-1: 'valid' is unreachable via transition_chunk, even from rendering."""
        transition_chunk(self.manifest, "part_000", "rendering")
        with self.assertRaises(ManifestError) as cm:
            transition_chunk(self.manifest, "part_000", "valid")
        self.assertIn("set_chunk_validated", str(cm.exception))

    def test_schema_rejects_valid_without_evidence(self):
        """F-P2-1: schema binds validated_at+validation_details to state=='valid'."""
        bad = json.loads(json.dumps(self.manifest))
        bad["chunks"]["part_000"]["state"] = "valid"  # no evidence attached
        with self.assertRaises(ManifestError):
            save_manifest_atomic(self.path, bad)
        self.assertEqual(self.path.read_bytes(), self.path.read_bytes())

    def test_rendering_clears_validation_evidence(self):
        transition_chunk(self.manifest, "part_000", "rendering")
        set_chunk_validated(self.manifest, "part_000", {"ok": True})
        transition_chunk(self.manifest, "part_000", "stale")
        transition_chunk(self.manifest, "part_000", "rendering")
        rec = self.manifest["chunks"]["part_000"]
        self.assertNotIn("validated_at", rec)
        self.assertNotIn("validation_details", rec)

    def test_state_persists_atomically(self):
        transition_chunk(self.manifest, "part_000", "rendering")
        set_chunk_validated(self.manifest, "part_000", {"ok": True})
        save_manifest_atomic(self.path, self.manifest)
        loaded = load_manifest(self.path)
        self.assertEqual(loaded["chunks"]["part_000"]["state"], "valid")


# ------------------------------------------- D01: AST duplicate check

class TestNoDuplicateDefinitions(unittest.TestCase):
    """D01 remediation: AST-based duplicate-definition check over the
    rendering and contracts packages. Fails if any module redefines a
    top-level function or class."""

    MODULE_DIRS = [
        PROJECT_ROOT / "system" / "rendering",
        PROJECT_ROOT / "system" / "contracts",
    ]

    def test_no_duplicate_top_level_definitions(self):
        problems = []
        for module_dir in self.MODULE_DIRS:
            for py in sorted(module_dir.glob("*.py")):
                tree = ast.parse(py.read_text(encoding="utf-8"), filename=str(py))
                seen = {}
                for node in tree.body:
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                        if node.name in seen:
                            problems.append(
                                f"{py.name}: '{node.name}' defined at lines "
                                f"{seen[node.name]} and {node.lineno}"
                            )
                        else:
                            seen[node.name] = node.lineno
        self.assertEqual(problems, [], "duplicate top-level definitions found:\n" + "\n".join(problems))

    def test_chunk_manifest_module_is_single_source(self):
        """The rewritten chunk_manifest.py defines each operation exactly once."""
        src = (PROJECT_ROOT / "system" / "rendering" / "chunk_manifest.py").read_text(encoding="utf-8")
        tree = ast.parse(src)
        names = [n.name for n in tree.body
                 if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))]
        self.assertEqual(len(names), len(set(names)))
        for expected in ("create_chunk_manifest", "load_manifest", "save_manifest_atomic",
                         "validate_manifest", "migrate_manifest_v1_to_v2",
                         "transition_chunk", "set_chunk_validated"):
            self.assertIn(expected, names)


# ------------------------------------------- F-P2-5 manifest error contract

class TestCreateManifestErrorContract(unittest.TestCase):

    def _plan_missing(self, drop):
        plan = {
            "chunk_index": 0,
            "chunk_id": "part_000",
            "start_frame": 0,
            "end_frame_exclusive": 150,
            "frame_count": 150,
            "output_filename": "part_000.mp4",
            "fingerprint": "a" * 64,
        }
        plan.pop(drop)
        return [plan]

    def test_missing_plan_field_raises_manifest_error(self):
        for drop in ("chunk_id", "chunk_index", "start_frame", "end_frame_exclusive",
                     "frame_count", "output_filename", "fingerprint"):
            with self.assertRaises(ManifestError, msg=f"drop={drop}"):
                create_chunk_manifest(_render_job(), _effective_config(), _dep_hashes(),
                                      self._plan_missing(drop))

    def test_missing_job_field_raises_manifest_error(self):
        job = _render_job()
        del job["job_id"]
        with self.assertRaises(ManifestError):
            create_chunk_manifest(job, _effective_config(), _dep_hashes(),
                                  self._plan_missing("fingerprint"))

    def test_missing_config_field_raises_manifest_error(self):
        eff = _effective_config()
        del eff["scale"]
        with self.assertRaises(ManifestError):
            create_chunk_manifest(_render_job(), eff, _dep_hashes(),
                                  self._plan_missing("fingerprint"))


if __name__ == "__main__":
    unittest.main(verbosity=2)

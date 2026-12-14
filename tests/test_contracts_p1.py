#!/usr/bin/env python3
"""
P1 Canonical Contracts — conformance tests.

Covers:
- Contract registry: schema loading, fail-closed validation, versions
- RenderConfig contract: producers conform (config_loader + config_resolver)
- RenderJob contract: build + validate + half-open frame semantics
- EffectiveRenderConfig: immutability, precedence, CRF precedence
- A17 fix: unknown override keys rejected (config_loader + config_resolver)
- D06 fix: muted is job/output policy (no const true), overrides honoured
- chunk_manifest.schema.json v2: dict chunks, 64-char fingerprints,
  half-open intervals validated structurally (schema-level)
"""

import json
import os
import sys
import unittest
import unittest.mock
from pathlib import Path

# Dynamic project root: tests/ lives directly under the repository root.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
sys.path.insert(0, str(PROJECT_ROOT / "system" / "rendering"))
sys.path.insert(0, str(PROJECT_ROOT / "system" / "contracts"))

from contract_registry import (  # noqa: E402
    load_schema,
    validate,
    validate_or_collect,
    contract_version,
    ContractError,
    CONTRACT_VERSIONS,
)
from config_loader import load_render_config, RenderConfigError  # noqa: E402
from config_resolver import (  # noqa: E402
    resolve_effective_config,
    EffectiveRenderConfig,
    get_remotion_render_args,
    PERMITTED_OVERRIDES,
)
from render_job import (  # noqa: E402
    build_render_job,
    build_job_for_execution,
    frame_count,
    validate_render_job,
    render_job_errors,
    RenderJobError,
)


# ------------------------------------------------------------------ registry

class TestContractRegistry(unittest.TestCase):
    """Contract registry loading and fail-closed validation."""

    def test_all_registered_schemas_load(self):
        for name in CONTRACT_VERSIONS:
            schema = load_schema(name)
            self.assertIsInstance(schema, dict)
            self.assertTrue(str(schema.get("$schema", "")).startswith("http"))
            self.assertIn("properties", schema)

    def test_contract_versions_declared(self):
        self.assertEqual(contract_version("render_config"), 2)
        self.assertEqual(contract_version("render_job"), 2)
        self.assertEqual(contract_version("chunk_manifest"), 2)
        self.assertEqual(contract_version("media_validation"), 1)

    def test_unknown_contract_rejected(self):
        with self.assertRaises(ContractError):
            contract_version("nonexistent")
        with self.assertRaises(ContractError):
            load_schema("nonexistent")

    def test_validate_rejects_invalid_instance(self):
        with self.assertRaises(ContractError):
            validate({"not": "a config"}, "render_config")

    def test_validate_error_message_has_path(self):
        bad = {"profile": "local-standard"}  # missing most required fields
        valid, errors = validate_or_collect(bad, "render_config")
        self.assertFalse(valid)
        self.assertTrue(any("profile" in e or "resolution" in e for e in errors))

    def test_missing_schema_file_fails_closed(self):
        with self.assertRaises(ContractError):
            load_schema("does_not_exist")


# ------------------------------------------------------- render_config prod

class TestRenderConfigProducersConform(unittest.TestCase):
    """Runtime producers of RenderConfig must conform to the contract."""

    def _assert_conforms(self, cfg):
        valid, errors = validate_or_collect(cfg, "render_config")
        self.assertTrue(valid, f"Config does not conform: {errors}")
        return cfg

    def test_config_loader_output_conforms(self):
        for profile in ("local-standard", "local-1080p", "ci-standard"):
            cfg = load_render_config(profile=profile)
            self._assert_conforms(cfg)
            self.assertEqual(cfg["profile"], profile)

    def test_resolver_output_conforms(self):
        eff = resolve_effective_config(profile="local-standard")
        self._assert_conforms(eff.to_dict())

    def test_resolver_output_with_overrides_conforms(self):
        eff = resolve_effective_config(
            profile="local-standard",
            job_overrides={"concurrency": 4, "crf": 24, "muted": False, "log_level": "info"},
        )
        self._assert_conforms(eff.to_dict())
        self.assertEqual(eff["concurrency"], 4)
        self.assertEqual(eff["quality"]["crf"], 24)
        self.assertEqual(eff["muted"], False)
        self.assertEqual(eff["log_level"], "info")

    def test_config_has_no_job_metadata(self):
        """RenderConfig must not carry job metadata (job_id, output_path, etc.)."""
        cfg = load_render_config(profile="local-standard")
        for banned in ("job_id", "composition_id", "output_path", "frame_range"):
            self.assertNotIn(banned, cfg, f"RenderConfig must not contain job metadata '{banned}'")


# ------------------------------------------------------------- muted policy

class TestMutePolicy(unittest.TestCase):
    """D06: mute belongs to job/output policy; schema must not hardcode const true."""

    def test_render_config_schema_muted_not_const(self):
        schema = load_schema("render_config")
        muted_spec = schema["properties"].get("muted", {})
        self.assertNotIn("const", muted_spec, "render_config muted must not be const")
        self.assertEqual(muted_spec.get("type"), "boolean")

    def test_render_job_schema_overrides_muted_boolean(self):
        schema = load_schema("render_job")
        overrides = schema["properties"]["overrides"]["properties"]
        self.assertEqual(overrides["muted"].get("type"), "boolean")
        self.assertNotIn("const", overrides["muted"])

    def test_job_override_muted_false_honoured(self):
        """The exact D06 scenario: muted=false override must reach the resolved config."""
        eff = resolve_effective_config(
            profile="local-standard",
            job_overrides={"muted": False},
        )
        self.assertIs(eff["muted"], False)

    def test_muted_default_true_when_unspecified(self):
        eff = resolve_effective_config(profile="local-standard")
        self.assertIs(eff["muted"], True)

    def test_config_loader_muted_override_honoured(self):
        cfg = load_render_config(profile="local-standard", cli_overrides={"muted": False})
        self.assertIs(cfg["muted"], False)


# ------------------------------------------------------- A17 override strict

class TestUnknownOverrideRejection(unittest.TestCase):
    """A17: unknown/unsupported overrides must be rejected, never silently dropped."""

    def test_config_loader_rejects_unknown_key(self):
        with self.assertRaises(RenderConfigError) as cm:
            load_render_config(profile="local-standard", cli_overrides={"bogus_field": 1})
        self.assertIn("bogus_field", str(cm.exception))

    def test_config_loader_rejects_none_valued_unknown(self):
        with self.assertRaises(RenderConfigError):
            load_render_config(profile="local-standard", cli_overrides={"mystery": True})

    def test_resolver_rejects_unknown_key(self):
        with self.assertRaises(RenderConfigError) as cm:
            resolve_effective_config(profile="local-standard", job_overrides={"bogus_field": 1})
        self.assertIn("bogus_field", str(cm.exception))

    def test_permitted_overrides_match_schema(self):
        schema = load_schema("render_job")
        schema_override_keys = set(
            schema["properties"]["overrides"]["properties"].keys()
        )
        self.assertEqual(set(PERMITTED_OVERRIDES), schema_override_keys)

    def test_invalid_override_values_rejected(self):
        for bad in (
            {"concurrency": 10},
            {"crf": 10},
            {"scale": 2.0},
            {"chunk_seconds": 10},
            {"quality_tier": "ultra"},
            {"muted": "yes"},
            {"log_level": "loud"},
        ):
            with self.assertRaises(RenderConfigError, msg=f"should reject {bad}"):
                resolve_effective_config(profile="local-standard", job_overrides=bad)


# ------------------------------------------------------------ effective conf

class TestEffectiveRenderConfig(unittest.TestCase):
    """EffectiveRenderConfig immutability and resolution semantics."""

    def test_immutable(self):
        eff = resolve_effective_config(profile="local-standard")
        with self.assertRaises(TypeError):
            eff["fps"] = 60
        with self.assertRaises(TypeError):
            setattr(eff, "anything", 1)

    def test_immutable_nested(self):
        """F-02: nested mutation must also raise TypeError (deep freeze)."""
        eff = resolve_effective_config(profile="local-standard")
        with self.assertRaises(TypeError):
            eff["quality"]["crf"] = 99
        with self.assertRaises(TypeError):
            eff["resolution"]["width"] = 1920
        # Original state intact after rejected mutations
        self.assertEqual(eff["quality"]["crf"], 20)
        self.assertEqual(eff["resolution"]["width"], 1280)

    def test_to_dict_fully_isolated(self):
        eff = resolve_effective_config(profile="local-standard")
        d = eff.to_dict()
        d["quality"]["crf"] = 99
        d["resolution"]["width"] = 1920
        self.assertEqual(eff["quality"]["crf"], 20)
        self.assertEqual(eff["resolution"]["width"], 1280)

    def test_unknown_project_config_key_rejected(self):
        """F-03: unknown keys at the project-config layer are rejected, not stripped."""
        with self.assertRaises(RenderConfigError) as cm:
            resolve_effective_config(
                profile="local-standard",
                project_config={"bogus_key": 1},
            )
        self.assertIn("bogus_key", str(cm.exception))

    def test_unknown_defaults_key_rejected(self):
        """F-03: foreign keys injected into defaults are rejected (fail closed)."""
        # Patch the SAME module object that resolve_effective_config uses.
        import config_resolver as resolver
        original = resolver.load_json
        def fake_load_json(path):
            data = dict(original(path))
            if str(path).endswith("defaults.json"):
                data["mystery_key"] = True
            return data
        with unittest.mock.patch.object(resolver, "load_json", fake_load_json):
            with self.assertRaises(RenderConfigError) as cm:
                resolve_effective_config(profile="local-standard")
        self.assertIn("mystery_key", str(cm.exception))

    def test_crf_precedence_explicit_over_tier(self):
        eff = resolve_effective_config(
            profile="local-standard",
            job_overrides={"crf": 24, "quality_tier": "preview"},
        )
        self.assertEqual(eff["quality"]["crf"], 24)
        self.assertEqual(eff["quality_tier"], "preview")

    def test_crf_precedence_tier_over_profile(self):
        eff = resolve_effective_config(
            profile="local-standard",
            job_overrides={"quality_tier": "preview"},
        )
        self.assertEqual(eff["quality"]["crf"], 26)
        self.assertEqual(eff["quality_tier"], "preview")

    def test_crf_precedence_profile_default(self):
        eff = resolve_effective_config(profile="local-standard")
        self.assertEqual(eff["quality"]["crf"], 20)  # master default
        self.assertEqual(eff["quality_tier"], "master")

    def test_scale_exact_rational_no_even_dimension_violation(self):
        """1280/1920 must resolve to exactly 2/3 so Remotion gets even dimensions."""
        eff = resolve_effective_config(profile="local-standard")
        scale = eff["scale"]
        width = 1920 * scale
        self.assertAlmostEqual(width, 1280.0, places=9)
        self.assertEqual(int(width) % 2, 0)

    def test_aspect_mismatch_rejected(self):
        with self.assertRaises(RenderConfigError):
            resolve_effective_config(
                profile=None,
                job_overrides={},
                project_config={"resolution": {"width": 1280, "height": 1080}},
            )

    def test_unknown_profile_rejected(self):
        with self.assertRaises(RenderConfigError):
            resolve_effective_config(profile="does-not-exist")

    def test_required_resolved_fields_present(self):
        eff = resolve_effective_config(profile="local-standard")
        for key in ("profile", "resolution", "fps", "concurrency", "quality",
                    "muted", "chunk_seconds", "audio_sample_rate", "scale"):
            self.assertIn(key, eff)

    def test_shared_argument_builder_uses_resolved_values(self):
        # Default mute policy (true) -> --muted present; log override honoured.
        eff = resolve_effective_config(
            profile="local-standard",
            job_overrides={"log_level": "warn"},
        )
        self.assertIs(eff["muted"], True)
        args = get_remotion_render_args(eff, "TestComp", "out.mp4", "0-9")
        self.assertIn("--muted", args)
        self.assertIn("--log=warn", args)

        # Job mute override (false) -> --muted absent; default log level.
        eff2 = resolve_effective_config(
            profile="local-standard",
            job_overrides={"muted": False},
        )
        args2 = get_remotion_render_args(eff2, "TestComp", "out.mp4")
        self.assertNotIn("--muted", args2)
        self.assertIn("--log=error", args2)


# ---------------------------------------------------------------- render job

class TestRenderJobContract(unittest.TestCase):
    """RenderJob build + validation + half-open frame semantics."""

    def _valid_job(self, **kw):
        base = dict(
            composition_id="TestComp",
            output_path="99-exports/test.mp4",
            duration_frames=300,
            start_frame=0,
            end_frame_exclusive=300,
        )
        base.update(kw)
        return build_render_job(**base)

    def test_build_and_validate(self):
        job = self._valid_job()
        validate_render_job(job)  # must not raise
        self.assertEqual(frame_count(job), 300)

    def test_half_open_frame_semantics(self):
        job = self._valid_job(start_frame=10, end_frame_exclusive=40)
        self.assertEqual(frame_count(job), 30)
        validate_render_job(job)

    def test_default_end_is_full_duration(self):
        job = self._valid_job()
        self.assertEqual(job["frame_range"]["end_frame_exclusive"], 300)

    def test_end_exceeding_duration_rejected(self):
        with self.assertRaises(RenderJobError):
            self._valid_job(end_frame_exclusive=301)

    def test_empty_range_rejected(self):
        with self.assertRaises(RenderJobError):
            self._valid_job(start_frame=50, end_frame_exclusive=50)

    def test_inverted_range_rejected(self):
        with self.assertRaises(RenderJobError):
            self._valid_job(start_frame=60, end_frame_exclusive=50)

    def test_missing_composition_rejected(self):
        with self.assertRaises(RenderJobError):
            build_render_job(composition_id="", output_path="x.mp4", duration_frames=10)

    def test_schema_rejects_legacy_end_frame_field(self):
        """Old inclusive field name must not validate against v2 contract."""
        job = self._valid_job()
        job["frame_range"]["end_frame"] = 299  # legacy closed-interval field
        valid, errors = render_job_errors(job)
        self.assertFalse(valid)

    def test_schema_rejects_unknown_top_level_key(self):
        job = self._valid_job()
        job["mystery_key"] = 1
        valid, errors = render_job_errors(job)
        self.assertFalse(valid)

    def test_job_with_overrides_and_effective_config(self):
        eff = resolve_effective_config(
            profile="local-standard",
            job_overrides={"crf": 22, "muted": False},
        )
        job = self._valid_job(
            overrides={"crf": 22, "muted": False},
            effective_render_config=eff.to_dict(),
        )
        validate_render_job(job)
        self.assertEqual(job["effective_render_config"]["muted"], False)


# ------------------------------------------------------- chunk manifest v2

class TestChunkManifestSchemaV2(unittest.TestCase):
    """chunk_manifest.schema.json v2 structure (producer integration lands in P2/P3)."""

    def _valid_manifest(self):
        fp = "a" * 64
        return {
            "schema_version": 2,
            "render_job_id": "job_001",
            "composition_id": "TestComp",
            "profile": "local-standard",
            "fps": 30,
            "resolution": {"width": 1280, "height": 720},
            "scale": 0.6666666666666666,
            "concurrency": 1,
            "crf": 20,
            "quality_tier": "master",
            "muted": True,
            "chunk_seconds": 60,
            "fingerprint_inputs": {
                "renderer_files": [
                    {"path": "src/videos/TestComp/World.tsx", "hash": "b" * 64}
                ]
            },
            "chunks": {
                "part_000": {
                    "chunk_index": 0,
                    "start_frame": 0,
                    "end_frame_exclusive": 150,
                    "frame_count": 150,
                    "expected_duration_sec": 5.0,
                    "output_filename": "part_000.mp4",
                    "fingerprint": fp,
                    "state": "valid",
                    "validated_at": "2026-12-13T00:00:00+00:00",
                    "validation_details": {"valid": True, "checks": []},
                }
            },
        }

    def test_v2_manifest_validates(self):
        m = self._valid_manifest()
        valid, errors = validate_or_collect(m, "chunk_manifest")
        self.assertTrue(valid, f"v2 manifest should validate: {errors}")

    def test_v1_array_manifest_rejected(self):
        m = self._valid_manifest()
        m["chunks"] = []  # v1 style
        valid, _ = validate_or_collect(m, "chunk_manifest")
        self.assertFalse(valid, "array chunks must be rejected by v2 schema")

    def test_short_fingerprint_rejected(self):
        m = self._valid_manifest()
        m["chunks"]["part_000"]["fingerprint"] = "a" * 16  # truncated v1 style
        valid, _ = validate_or_collect(m, "chunk_manifest")
        self.assertFalse(valid, "16-char fingerprint must be rejected (spec: 64)")

    def test_invalid_state_rejected(self):
        m = self._valid_manifest()
        m["chunks"]["part_000"]["state"] = "ok"
        valid, _ = validate_or_collect(m, "chunk_manifest")
        self.assertFalse(valid)

    def test_valid_without_evidence_rejected(self):
        """F-P2-1: schema binds validated_at+validation_details to state=='valid'."""
        m = self._valid_manifest()
        del m["chunks"]["part_000"]["validation_details"]
        valid, _ = validate_or_collect(m, "chunk_manifest")
        self.assertFalse(valid)
        m2 = self._valid_manifest()
        del m2["chunks"]["part_000"]["validated_at"]
        valid2, _ = validate_or_collect(m2, "chunk_manifest")
        self.assertFalse(valid2)

    def test_non_valid_state_needs_no_evidence(self):
        m = self._valid_manifest()
        rec = m["chunks"]["part_000"]
        rec.pop("validated_at")
        rec.pop("validation_details")
        rec["state"] = "stale"
        valid, errors = validate_or_collect(m, "chunk_manifest")
        self.assertTrue(valid, errors)

    def test_frame_count_consistency_is_semantic(self):
        """Schema accepts the structure; frame_count consistency enforced by
        producer code (P2). Here we assert the fields exist for that check."""
        m = self._valid_manifest()
        rec = m["chunks"]["part_000"]
        self.assertEqual(rec["frame_count"], rec["end_frame_exclusive"] - rec["start_frame"])


# ------------------------------------------------------- media_validation

class TestMediaValidationContract(unittest.TestCase):
    def test_valid_result_conforms(self):
        result = {
            "media_type": "video",
            "path": "out/chunk.mp4",
            "valid": True,
            "checks": [
                {"check_id": "video_stream_present", "passed": True},
                {"check_id": "resolution", "passed": True, "expected": "1280x720", "actual": "1280x720"},
                {"check_id": "frame_count", "passed": True, "expected": 150, "actual": 150},
            ],
            "probe": {"streams": []},
            "validated_at": "2026-12-13T00:00:00+00:00",
        }
        valid, errors = validate_or_collect(result, "media_validation")
        self.assertTrue(valid, errors)

    def test_invalid_result_with_failed_check_conforms(self):
        result = {
            "media_type": "video",
            "path": "out/bad.mp4",
            "valid": False,
            "checks": [
                {"check_id": "resolution", "passed": False,
                 "expected": "1280x720", "actual": "640x360",
                 "message": "resolution mismatch"},
            ],
            "validated_at": "2026-12-13T00:00:00+00:00",
        }
        valid, errors = validate_or_collect(result, "media_validation")
        self.assertTrue(valid, errors)

    def test_missing_required_fields_rejected(self):
        result = {"media_type": "video"}
        valid, _ = validate_or_collect(result, "media_validation")
        self.assertFalse(valid)


# ------------------------------------------- F-01 producer conformance

class TestEntrypointJobProducerConformance(unittest.TestCase):
    """
    F-01: the ACTUAL job builder used by both production entrypoints
    (render_standard.py and render_standard.sh) must emit v2-contract-
    conformant jobs. Both wrappers delegate to build_job_for_execution.
    """

    def _effective_config(self):
        return resolve_effective_config(
            profile="local-standard",
            job_overrides={"crf": 20, "muted": True},
        ).to_dict()

    def test_shared_builder_output_validates_against_v2_schema(self):
        eff = self._effective_config()
        job = build_job_for_execution(
            composition_id="SyntheticTest",
            output_path="99-exports/synthetic.mp4",
            effective_render_config=eff,
            total_frames=300,
            start_frame=0,
            end_frame_exclusive=300,
        )
        # Must validate against the canonical contract (raises on failure)
        validate_render_job(job)
        # v2 shape assertions
        self.assertIn("end_frame_exclusive", job["frame_range"])
        self.assertNotIn("end_frame", job["frame_range"])
        self.assertIn("effective_render_config", job)
        self.assertNotIn("render_config", job)
        self.assertEqual(frame_count(job), 300)

    def test_shared_builder_partial_range(self):
        eff = self._effective_config()
        job = build_job_for_execution(
            composition_id="SyntheticTest",
            output_path="99-exports/synthetic.mp4",
            effective_render_config=eff,
            total_frames=300,
            start_frame=60,
            end_frame_exclusive=120,
        )
        validate_render_job(job)
        self.assertEqual(frame_count(job), 60)

    def test_windows_wrapper_uses_shared_builder(self):
        """render_standard.py must delegate to the canonical builder."""
        wrapper = PROJECT_ROOT / "00-setup" / "windows" / "render_standard.py"
        content = wrapper.read_text(encoding="utf-8")
        self.assertIn("from render_job import build_job_for_execution", content)
        self.assertIn("build_job_for_execution(", content)
        # Must NOT construct the legacy v1 shape inline
        self.assertNotIn('"render_config": {', content)
        self.assertNotIn('"end_frame": end_frame', content)

    def test_unix_wrapper_uses_shared_builder(self):
        """render_standard.sh must delegate to the canonical builder."""
        wrapper = PROJECT_ROOT / "00-setup" / "tools" / "render_standard.sh"
        content = wrapper.read_text(encoding="utf-8")
        self.assertIn("from render_job import build_job_for_execution", content)
        self.assertIn("build_job_for_execution(", content)
        # Must NOT construct the legacy v1 shape inline
        self.assertNotIn("'render_config': {", content)
        self.assertNotIn("'end_frame': $END_FRAME", content)

    def test_builder_rejects_out_of_bounds_range(self):
        eff = self._effective_config()
        with self.assertRaises(RenderJobError):
            build_job_for_execution(
                composition_id="TestComp",
                output_path="out.mp4",
                effective_render_config=eff,
                total_frames=300,
                start_frame=0,
                end_frame_exclusive=301,
            )


# ------------------------------------------- F-04 semantic validation gate

class TestRenderJobSemanticValidation(unittest.TestCase):
    """F-04: validate_render_job enforces frame/duration consistency for
    external/untrusted job dicts, not just schema shape."""

    def _schema_valid_but_semantically_bad(self, mutate):
        job = {
            "job_id": "t",
            "composition_id": "TestComp",
            "output_path": "out.mp4",
            "duration_frames": 300,
            "frame_range": {"start_frame": 0, "end_frame_exclusive": 300},
        }
        mutate(job)
        return job

    def test_end_exceeding_duration_rejected_by_validator(self):
        def mutate(job):
            job["frame_range"]["end_frame_exclusive"] = 10000
        with self.assertRaises(RenderJobError):
            validate_render_job(self._schema_valid_but_semantically_bad(mutate))

    def test_empty_range_rejected_by_validator(self):
        def mutate(job):
            job["frame_range"]["start_frame"] = 300
            job["frame_range"]["end_frame_exclusive"] = 300
        with self.assertRaises(RenderJobError):
            validate_render_job(self._schema_valid_but_semantically_bad(mutate))

    def test_negative_start_rejected_by_validator(self):
        # note: schema minimum 0 also rejects; assert via semantic gate
        def mutate(job):
            job["frame_range"]["start_frame"] = -5
        with self.assertRaises(RenderJobError):
            validate_render_job(self._schema_valid_but_semantically_bad(mutate))

    def test_zero_duration_rejected_by_validator(self):
        def mutate(job):
            job["duration_frames"] = 0
        with self.assertRaises(RenderJobError):
            validate_render_job(self._schema_valid_but_semantically_bad(mutate))

    def test_empty_strings_rejected_by_validator(self):
        def mutate(job):
            job["composition_id"] = "  "
        with self.assertRaises(RenderJobError):
            validate_render_job(self._schema_valid_but_semantically_bad(mutate))

    def test_valid_external_job_passes(self):
        job = {
            "job_id": "t",
            "composition_id": "TestComp",
            "output_path": "out.mp4",
            "duration_frames": 300,
            "frame_range": {"start_frame": 10, "end_frame_exclusive": 40},
        }
        validate_render_job(job)  # must not raise
        self.assertEqual(frame_count(job), 30)


if __name__ == "__main__":
    unittest.main(verbosity=2)

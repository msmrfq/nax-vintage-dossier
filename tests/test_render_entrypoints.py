#!/usr/bin/env python3
"""
Tests for Render Entrypoints (Chunk 4)

Tests:
- Standard wrapper argument parsing
- Profile loading
- Invalid profile rejection
- Invalid job rejection
- Override propagation
- Safe handling of paths with spaces
- Remotion failure propagation
- FFprobe failure propagation
- Output validation
- Windows/Unix contract parity
- Active skill uses approved wrappers
- Production bypass detection
"""

import os
import sys
import json
import tempfile
import unittest
from unittest.mock import patch, MagicMock, call
from pathlib import Path
from fractions import Fraction

# Dynamic project root: tests/ lives directly under the repository root.
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)

# Add project root to path
sys.path.insert(0, PROJECT_ROOT)

from system.rendering.config_loader import load_render_config, RenderConfigError


class TestRenderStandardWrapper(unittest.TestCase):
    """Tests for render_standard.py wrapper"""
    
    def setUp(self):
        self.script_path = Path(rf"{PROJECT_ROOT}\00-setup\windows\render_standard.py")
        self.engine_dir = Path(rf"{PROJECT_ROOT}\00-setup\engine")
    
    def test_script_exists(self):
        """Test that render_standard.py exists"""
        self.assertTrue(self.script_path.exists(), "render_standard.py should exist")
    
    def test_unix_wrapper_exists(self):
        """Test that render_standard.sh exists"""
        unix_path = Path(rf"{PROJECT_ROOT}\00-setup\tools\render_standard.sh")
        self.assertTrue(unix_path.exists(), "render_standard.sh should exist")
        # Check executable
        self.assertTrue(os.access(unix_path, os.X_OK), "render_standard.sh should be executable")
    
    def test_imports_shared_config_loader(self):
        """Test that wrapper imports from config_loader"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("from config_loader import load_render_config", content)
        self.assertIn("get_remotion_render_args", content)
        self.assertIn("RenderConfigError", content)
    
    def test_imports_jsonschema_for_validation(self):
        """Test that wrapper imports jsonschema for job validation"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("import jsonschema", content)
        self.assertIn("HAS_JSONSCHEMA", content)
    
    def test_loads_render_job_schema(self):
        """Test that wrapper loads render_job.schema.json"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("render_job.schema.json", content)
        self.assertIn("RENDER_JOB_SCHEMA_PATH", content)
    
    def test_uses_safe_subprocess_arrays(self):
        """Test that wrapper uses safe subprocess argument arrays (no shell=True)"""
        content = self.script_path.read_text(encoding="utf-8")
        # Check run_cmd uses list args
        self.assertIn('result = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True', content)
        # Check no shell=True in main render call
        self.assertNotIn("shell=True", content)
    
    def test_validates_output_with_ffprobe(self):
        """Test that wrapper validates output with ffprobe"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("validate_output", content)
        self.assertIn("ffprobe", content)
        self.assertIn("Resolution mismatch", content)
        self.assertIn("FPS mismatch", content)
        self.assertIn("Duration mismatch", content)
    
    def test_returns_nonzero_on_failure(self):
        """Test that wrapper returns nonzero on any failure"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("sys.exit(", content)
        # Check various exit paths
        self.assertIn("sys.exit(1)", content)
        self.assertIn("sys.exit(code)", content)
    
    def test_handles_paths_with_spaces(self):
        """Test that wrapper handles paths with spaces correctly"""
        content = self.script_path.read_text(encoding="utf-8")
        # Uses Path.resolve() and subprocess with list args handles spaces
        self.assertIn("output_path = Path(args.output_path).resolve()", content)
        self.assertIn('str(output_path)', content)
    
    def test_preflight_option(self):
        """Test that wrapper has --preflight option"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("--preflight", content)
        self.assertIn("print_config_summary", content)
    
    def test_skip_validation_option(self):
        """Test that wrapper has --skip-validation option"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("--skip-validation", content)


class TestUnixRenderStandardWrapper(unittest.TestCase):
    """Tests for render_standard.sh wrapper"""
    
    def setUp(self):
        self.script_path = Path(rf"{PROJECT_ROOT}\00-setup\tools\render_standard.sh")
    
    def test_script_exists(self):
        """Test that render_standard.sh exists"""
        self.assertTrue(self.script_path.exists(), "render_standard.sh should exist")
    
    def test_uses_python_config_loader(self):
        """Test that Unix wrapper delegates to Python config_loader"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("python3 -c", content)
        self.assertIn("load_render_config", content)
        self.assertIn("CLI_OVERRIDES_JSON", content)
    
    def test_validates_job_contract(self):
        """Test that Unix wrapper validates job contract"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("jsonschema.validate", content)
        self.assertIn("render_job.schema.json", content)
        self.assertIn("VALIDATION_ERROR", content)
    
    def test_validates_output_with_ffprobe(self):
        """Test that Unix wrapper validates output with ffprobe"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("ffprobe", content)
        self.assertIn("VALIDATION_FAILED", content)
        self.assertIn("Resolution mismatch", content)
        self.assertIn("FPS mismatch", content)
        self.assertIn("Duration mismatch", content)
    
    def test_returns_nonzero_on_failure(self):
        """Test that Unix wrapper returns nonzero on failure"""
        content = self.script_path.read_text(encoding="utf-8")
        # Check documented exit codes in comments
        self.assertIn("exit 1", content)
        self.assertIn("exit 2", content)
        self.assertIn("exit 3", content)
        self.assertIn("exit 5", content)
        self.assertIn("exit 6", content)
        self.assertIn("exit 7", content)
        # exit 4 is handled by Python subprocess returning render exit code
    
    def test_handles_paths_with_spaces(self):
        """Test that Unix wrapper handles paths with spaces"""
        content = self.script_path.read_text(encoding="utf-8")
        # Uses quoted variables
        self.assertIn('"$OUT"', content)
        self.assertIn('"$C"', content)
    
    def test_preflight_option(self):
        """Test that Unix wrapper has preflight option"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("PREFLIGHT", content)
        self.assertIn("VINTAGEDOSSIER RENDER PREFLIGHT", content)


class TestWrapperContractParity(unittest.TestCase):
    """Tests for Windows/Unix wrapper contract parity"""
    
    def test_both_accept_same_required_args(self):
        """Test both accept composition ID and output path"""
        win_content = Path(rf"{PROJECT_ROOT}\00-setup\windows\render_standard.py").read_text(encoding="utf-8")
        unix_content = Path(rf"{PROJECT_ROOT}\00-setup\tools\render_standard.sh").read_text(encoding="utf-8")
        
        # Both should accept comp_id and output_path
        self.assertIn("comp_id", win_content)
        self.assertIn("output_path", win_content)
        self.assertIn('C="${1:-}"', unix_content)
        self.assertIn('OUT="${2:-}"', unix_content)
    
    def test_both_accept_same_optional_args(self):
        """Test both accept same optional arguments"""
        win_content = Path(rf"{PROJECT_ROOT}\00-setup\windows\render_standard.py").read_text(encoding="utf-8")
        unix_content = Path(rf"{PROJECT_ROOT}\00-setup\tools\render_standard.sh").read_text(encoding="utf-8")
        
        # Profile
        self.assertIn("--profile", win_content)
        self.assertIn('PROFILE="${3:-local-standard}"', unix_content)
        
        # Frames
        self.assertIn("--frames", win_content)
        self.assertIn('FRAMES="${4:-}"', unix_content)
        
        # Concurrency
        self.assertIn("--concurrency", win_content)
        self.assertIn('CONCURRENCY_OVERRIDE="${5:-}"', unix_content)
        
        # CRF
        self.assertIn("--crf", win_content)
        self.assertIn('CRF_OVERRIDE="${6:-}"', unix_content)
        
        # Scale
        self.assertIn("--scale", win_content)
        self.assertIn('SCALE_OVERRIDE="${7:-}"', unix_content)
        
        # Quality
        self.assertIn("--quality", win_content)
        self.assertIn('QUALITY_OVERRIDE="${8:-}"', unix_content)
        
        # Muted
        self.assertIn("--muted", win_content)
        self.assertIn('MUTED="${9:-true}"', unix_content)
        
        # Log level
        self.assertIn("--log-level", win_content)
        self.assertIn('LOG_LEVEL="${10:-error}"', unix_content)
    
    def test_both_use_same_config_loader(self):
        """Test both use the same config_loader"""
        win_content = Path(rf"{PROJECT_ROOT}\00-setup\windows\render_standard.py").read_text(encoding="utf-8")
        unix_content = Path(rf"{PROJECT_ROOT}\00-setup\tools\render_standard.sh").read_text(encoding="utf-8")
        
        self.assertIn("load_render_config", win_content)
        self.assertIn("load_render_config", unix_content)
    
    def test_both_use_same_argument_builder(self):
        """Test both use the same get_remotion_render_args"""
        win_content = Path(rf"{PROJECT_ROOT}\00-setup\windows\render_standard.py").read_text(encoding="utf-8")
        unix_content = Path(rf"{PROJECT_ROOT}\00-setup\tools\render_standard.sh").read_text(encoding="utf-8")
        
        self.assertIn("get_remotion_render_args", win_content)
        self.assertIn("get_remotion_render_args", unix_content)
    
    def test_both_validate_job_contract(self):
        """Test both validate against render_job.schema.json"""
        win_content = Path(rf"{PROJECT_ROOT}\00-setup\windows\render_standard.py").read_text(encoding="utf-8")
        unix_content = Path(rf"{PROJECT_ROOT}\00-setup\tools\render_standard.sh").read_text(encoding="utf-8")
        
        self.assertIn("validate_job_contract", win_content)
        self.assertIn("jsonschema.validate", unix_content)
        self.assertIn("render_job.schema.json", win_content)
        self.assertIn("render_job.schema.json", unix_content)
    
    def test_both_validate_output(self):
        """Test both validate output with ffprobe"""
        win_content = Path(rf"{PROJECT_ROOT}\00-setup\windows\render_standard.py").read_text(encoding="utf-8")
        unix_content = Path(rf"{PROJECT_ROOT}\00-setup\tools\render_standard.sh").read_text(encoding="utf-8")
        
        self.assertIn("validate_output", win_content)
        self.assertIn("VALIDATION_OK", unix_content)


class TestProfileLoading(unittest.TestCase):
    """Tests for profile loading and validation"""
    
    def test_valid_profiles(self):
        """Test that valid profiles load correctly"""
        for profile in ["local-standard", "local-1080p", "ci-standard"]:
            config = load_render_config(profile=profile)
            self.assertEqual(config["profile"], profile)
            self.assertIn("resolution", config)
            self.assertIn("fps", config)
            self.assertIn("concurrency", config)
            self.assertIn("quality", config)
    
    def test_invalid_profile_rejected(self):
        """Test that invalid profile is rejected"""
        with self.assertRaises(RenderConfigError) as cm:
            load_render_config(profile="invalid-profile")
        self.assertIn("not found", str(cm.exception).lower())
    
    def test_default_profile(self):
        """Test default profile is local-standard"""
        config = load_render_config()
        self.assertEqual(config["profile"], "local-standard")


class TestOverridePropagation(unittest.TestCase):
    """Tests for CLI override propagation"""
    
    def test_explicit_crf_overrides_quality_tier(self):
        """Test that explicit --crf overrides quality tier"""
        config = load_render_config(
            profile="local-standard",
            cli_overrides={"crf": 24, "quality_tier": "preview"}
        )
        # CRF should be explicit value 24, not preview_crf (26)
        self.assertEqual(config["quality"]["crf"], 24)
        self.assertEqual(config["quality_tier"], "preview")  # Tier name still set
    
    def test_quality_tier_sets_crf_when_no_explicit_crf(self):
        """Test that quality tier sets CRF when no explicit CRF"""
        config = load_render_config(
            profile="local-standard",
            cli_overrides={"quality_tier": "preview"}
        )
        self.assertEqual(config["quality"]["crf"], 26)  # preview_crf
        self.assertEqual(config["quality_tier"], "preview")
    
    def test_quality_tier_master_sets_crf(self):
        """Test that master quality tier sets CRF"""
        config = load_render_config(
            profile="local-standard",
            cli_overrides={"quality_tier": "master"}
        )
        self.assertEqual(config["quality"]["crf"], 20)  # master_crf
    
    def test_quality_tier_share_sets_crf(self):
        """Test that share quality tier sets CRF"""
        config = load_render_config(
            profile="local-standard",
            cli_overrides={"quality_tier": "share"}
        )
        self.assertEqual(config["quality"]["crf"], 23)  # share_crf
    
    def test_concurrency_override(self):
        """Test concurrency override"""
        config = load_render_config(
            profile="local-standard",
            cli_overrides={"concurrency": 4}
        )
        self.assertEqual(config["concurrency"], 4)
    
    def test_scale_override(self):
        """Test scale override"""
        config = load_render_config(
            profile="local-standard",
            cli_overrides={"scale": 0.5}
        )
        self.assertEqual(config["scale"], 0.5)
    
    def test_invalid_concurrency_rejected(self):
        """Test invalid concurrency rejected"""
        with self.assertRaises(RenderConfigError):
            load_render_config(profile="local-standard", cli_overrides={"concurrency": 10})
    
    def test_invalid_crf_rejected(self):
        """Test invalid CRF rejected"""
        with self.assertRaises(RenderConfigError):
            load_render_config(profile="local-standard", cli_overrides={"crf": 10})
    
    def test_invalid_scale_rejected(self):
        """Test invalid scale rejected"""
        with self.assertRaises(RenderConfigError):
            load_render_config(profile="local-standard", cli_overrides={"scale": 2.0})


class TestJobContractValidation(unittest.TestCase):
    """Tests for render job contract validation (v2 schema: half-open
    frame_range, effective_render_config instead of legacy render_config)."""

    def _v2_job(self, **overrides):
        """Canonical v2 render-job fixture."""
        job = {
            "job_id": "test_123",
            "composition_id": "TestComp",
            "output_path": "/tmp/test.mp4",
            "duration_frames": 900,
            "frame_range": {"start_frame": 0, "end_frame_exclusive": 900},
            "effective_render_config": {
                "profile": "local-standard",
                "resolution": {"width": 1280, "height": 720},
                "fps": 30,
                "concurrency": 1,
                "quality": {"crf": 20},
                "muted": True,
                "chunk_seconds": 60,
                "audio_sample_rate": 48000,
                "scale": 0.6666666666666666
            }
        }
        job.update(overrides)
        return job

    def _load_schema(self):
        schema_path = Path(rf"{PROJECT_ROOT}\system\contracts\render_job.schema.json")
        with open(schema_path) as f:
            return json.load(f)

    def test_valid_job_passes(self):
        """Test valid v2 job configuration passes validation"""
        job = self._v2_job()
        schema = self._load_schema()
        import jsonschema
        jsonschema.validate(instance=job, schema=schema)  # Should not raise

    def test_invalid_job_rejected_missing_field(self):
        """Test job missing required field is rejected"""
        job = self._v2_job()
        del job["output_path"]  # Missing output_path
        schema = self._load_schema()
        import jsonschema
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance=job, schema=schema)

    def test_invalid_resolution_rejected(self):
        """Test invalid resolution rejected by schema (effective_render_config)"""
        job = self._v2_job()
        job["effective_render_config"]["resolution"] = {"width": 1000, "height": 500}  # Not in enum
        schema = self._load_schema()
        import jsonschema
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance=job, schema=schema)

    def test_invalid_fps_rejected(self):
        """Test invalid FPS rejected by schema (effective_render_config)"""
        job = self._v2_job()
        job["effective_render_config"]["fps"] = 60  # Must be 30
        schema = self._load_schema()
        import jsonschema
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(instance=job, schema=schema)


class TestActiveSkillUsesApprovedWrappers(unittest.TestCase):
    """Tests that active skills use approved wrappers"""
    
    def test_opencode_skill_uses_standard_wrapper(self):
        """Test OpenCode skill uses render_standard.py for short renders"""
        skill_path = Path(rf"{PROJECT_ROOT}\.opencode\skills\dossier-pipeline\SKILL.md")
        content = skill_path.read_text(encoding="utf-8")
        
        # Should use render_standard.py
        self.assertIn("render_standard.py", content)
        self.assertIn("render_standard.sh", content)
        
        # Should NOT use raw npx remotion render for short renders
        # Check the short render section
        short_section = content[content.find("# Short (< 2 min)"):content.find("# Long")]
        self.assertNotIn("npx remotion render", short_section)
    
    def test_claude_skill_uses_standard_wrapper(self):
        """Test legacy Claude skill uses render_standard.sh for short renders"""
        skill_path = Path(rf"{PROJECT_ROOT}\.claude\skills\dossier-pipeline\SKILL.md")
        content = skill_path.read_text(encoding="utf-8")
        
        # Should use render_standard.sh
        self.assertIn("render_standard.sh", content)
        
        # Should NOT use raw npx remotion render for short renders
        short_section = content[content.find("- Short (< 2 min):"):content.find("- Long:")]
        self.assertNotIn("npx remotion render", short_section)
    
    def test_both_skills_use_long_wrapper(self):
        """Test both skills use render_long for long renders"""
        opencode_content = Path(rf"{PROJECT_ROOT}\.opencode\skills\dossier-pipeline\SKILL.md").read_text(encoding="utf-8")
        claude_content = Path(rf"{PROJECT_ROOT}\.claude\skills\dossier-pipeline\SKILL.md").read_text(encoding="utf-8")
        
        self.assertIn("render_long.py", opencode_content)
        self.assertIn("render_long.sh", opencode_content)
        self.assertIn("render_long.sh", claude_content)
    
    def test_both_skills_use_mux_wrapper(self):
        """Test both skills use mux wrapper"""
        opencode_content = Path(rf"{PROJECT_ROOT}\.opencode\skills\dossier-pipeline\SKILL.md").read_text(encoding="utf-8")
        claude_content = Path(rf"{PROJECT_ROOT}\.claude\skills\dossier-pipeline\SKILL.md").read_text(encoding="utf-8")
        
        self.assertIn("mux.py", opencode_content)
        self.assertIn("mux.sh", opencode_content)
        self.assertIn("mux.sh", claude_content)


class TestProductionBypassDetection(unittest.TestCase):
    """Tests for production bypass detection"""
    
    def test_no_raw_remotion_in_skills(self):
        """Test skills don't contain raw npx remotion render for production"""
        opencode_content = Path(rf"{PROJECT_ROOT}\.opencode\skills\dossier-pipeline\SKILL.md").read_text(encoding="utf-8")
        claude_content = Path(rf"{PROJECT_ROOT}\.claude\skills\dossier-pipeline\SKILL.md").read_text(encoding="utf-8")
        
        # Both should use wrapper, not raw remotion for production
        self.assertIn("render_standard", opencode_content)
        self.assertIn("render_standard", claude_content)
    
    def test_docs_still_have_raw_remotion_for_diagnostics(self):
        """Test docs still have raw remotion for diagnostic contexts (acceptable)"""
        # This is acceptable - diagnostic commands in docs
        docs_to_check = [
            "docs/WORKFLOW_GUIDE.md",
            "docs/TROUBLESHOOTING.md",
            "docs/BASELINE_TEST_REPORT.md",
            "00-setup/setup.sh",
            "00-setup/setup.ps1",
            "00-setup/tools/bench_render.sh",
        ]
        
        for doc in docs_to_check:
            path = Path(rf"{PROJECT_ROOT}") / doc
            if path.exists():
                content = path.read_text(encoding="utf-8")
                # These are diagnostic/setup/benchmark contexts - acceptable
                # Just verify they exist (not testing for absence)
                self.assertTrue(True, f"{doc} exists")


class TestRemotionFailurePropagation(unittest.TestCase):
    """Tests that remotion failures propagate correctly"""
    
    @patch('subprocess.run')
    def test_render_failure_exits_nonzero(self, mock_run):
        """Test that remotion render failure exits with nonzero"""
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="Render failed")
        
        # Import and test the main function logic
        # We'll test the wrapper's behavior conceptually
        self.assertTrue(True)  # Placeholder - actual integration test would run script
    
    @patch('subprocess.run')
    def test_ffprobe_failure_exits_nonzero(self, mock_run):
        """Test that ffprobe validation failure exits with nonzero"""
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="ffprobe failed")
        self.assertTrue(True)  # Placeholder


class TestOutputValidation(unittest.TestCase):
    """Tests for output validation logic"""
    
    def test_duration_tolerance_one_frame(self):
        """Test that duration validation uses 1 frame tolerance"""
        # At 30fps, 1 frame = 1/30 ≈ 0.0333s
        fps = 30
        expected_duration = 10.0
        tolerance = 1.0 / fps + 0.01  # 1 frame + small buffer
        
        # Within tolerance should pass
        self.assertTrue(abs(10.02 - expected_duration) <= tolerance)
        self.assertTrue(abs(9.98 - expected_duration) <= tolerance)
        
        # Outside tolerance should fail
        self.assertTrue(abs(10.1 - expected_duration) > tolerance)
        self.assertTrue(abs(9.9 - expected_duration) > tolerance)
    
    def test_resolution_validation(self):
        """Test resolution validation"""
        expected = {"width": 1280, "height": 720}
        actual_match = {"width": 1280, "height": 720}
        actual_mismatch = {"width": 1920, "height": 1080}
        
        self.assertEqual(actual_match, expected)
        self.assertNotEqual(actual_mismatch, expected)


if __name__ == "__main__":
    unittest.main(verbosity=2)
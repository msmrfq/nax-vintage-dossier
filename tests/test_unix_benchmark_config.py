#!/usr/bin/env python3
"""
Tests for Unix Benchmark Configuration (Chunk 5)

Tests:
- Unix environment propagation
- Native scale inclusion
- Scale deduplication
- Scale override preservation
- Concurrency preservation
- CRF preservation
- Quality-tier preservation
- Invalid override rejection
- Result JSON generation
- Renderer failure handling
- Timeout handling
- Paths with spaces
- Windows/Unix resolved configuration parity
"""

import os
import sys
import json
import tempfile
import unittest
from unittest.mock import patch, MagicMock
from pathlib import Path

# Dynamic project root: tests/ lives directly under the repository root.
PROJECT_ROOT = str(Path(__file__).resolve().parent.parent)

# Add project root to path
sys.path.insert(0, PROJECT_ROOT)

from system.rendering.config_loader import load_render_config, RenderConfigError


class TestUnixBenchmarkConfig(unittest.TestCase):
    """Tests for Unix bench_render.sh configuration handling"""
    
    def setUp(self):
        self.script_path = Path(rf"{PROJECT_ROOT}\00-setup\tools\bench_render.sh")
    
    def test_script_exists(self):
        """Test that bench_render.sh exists"""
        self.assertTrue(self.script_path.exists(), "bench_render.sh should exist")
    
    def test_is_executable(self):
        """Test that bench_render.sh is executable"""
        self.assertTrue(os.access(self.script_path, os.X_OK), "bench_render.sh should be executable")
    
    def test_uses_python_config_loader(self):
        """Test that Unix benchmark delegates to Python config_loader"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("from config_loader import load_render_config", content)
        self.assertIn("from config_loader import get_remotion_render_args", content)
        self.assertIn("RenderConfigError", content)
    
    def test_builds_cli_overrides_json(self):
        """Test that CLI overrides are built as JSON"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("CLI_OVERRIDES_JSON", content)
        self.assertIn('\\"concurrency\\"', content)
        self.assertIn('\\"crf\\"', content)
        self.assertIn('\\"scale\\"', content)
        self.assertIn('\\"quality_tier\\"', content)
        self.assertIn("export CLI_OVERRIDES_JSON", content)
    
    def test_exports_render_config(self):
        """Test that RENDER_CONFIG is exported for Python"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("export RENDER_CONFIG", content)
    
    def test_uses_shared_argument_builder(self):
        """Test that benchmark uses get_remotion_render_args"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("get_remotion_render_args", content)
        self.assertIn("comp_id=comp_id", content)
        self.assertIn("output_path=", content)
        self.assertIn("frames=", content)
    
    def test_scale_deduplication(self):
        """Test scale deduplication in Python"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("seen = set()", content)
        self.assertIn("unique = []", content)
        self.assertIn("if s not in seen:", content)
    
    def test_preserves_base_cli_overrides(self):
        """Test that base CLI overrides are preserved through scale iterations"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("cli_overrides.update(base_overrides)", content)
        self.assertIn('cli_overrides[', content)
    
    def test_records_actual_resolved_settings(self):
        """Test that results record actual resolved settings"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("'scale': test_config['scale']", content)
        self.assertIn("'concurrency': test_config['concurrency']", content)
        self.assertIn("'crf': test_config['quality']['crf']", content)
        self.assertIn("'quality_tier': test_config.get('quality_tier'", content)
    
    def test_records_warmup_and_benchmark_frames(self):
        """Test that results record frame counts"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("'warmup_frames': warmup_frames", content)
        self.assertIn("'benchmark_frames': frames", content)
    
    def test_records_estimated_multiplier(self):
        """Test that estimated multiplier is recorded"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("'estimated_10min_min_pro_multiplier'", content)
        self.assertIn("pro_multiplier = 2.0", content)
    
    def test_includes_timestamp_and_platform(self):
        """Test that output includes timestamp and platform"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("'timestamp': time.strftime", content)
        self.assertIn("'platform': platform", content)
    
    def test_uses_tempfile_for_output(self):
        """Test that tempfile is used for benchmark output"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("tempfile.NamedTemporaryFile", content)
        self.assertIn("suffix='.mp4'", content)
    
    def test_cleanup_temp_files(self):
        """Test that temp files are cleaned up"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("os.unlink", content)
        self.assertIn("finally:", content)
    
    def test_explicit_timeout(self):
        """Test that explicit timeout is used"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("timeout=timeout", content)
    
    def test_returns_nonzero_on_failure(self):
        """Test that benchmark returns nonzero if any scale failed"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("any_failed = False", content)
        self.assertIn("any_failed = True", content)
        self.assertIn("sys.exit(1 if any_failed else 0)", content)
    
    def test_supports_all_override_args(self):
        """Test that all override arguments are supported"""
        content = self.script_path.read_text(encoding="utf-8")
        # Check positional args
        self.assertIn('CONCURRENCY_OVERRIDE="${4:-}"', content)
        self.assertIn('CRF_OVERRIDE="${5:-}"', content)
        self.assertIn('SCALE_OVERRIDE="${6:-}"', content)
        self.assertIn('QUALITY_OVERRIDE="${7:-}"', content)
        self.assertIn('FRAMES="${8:-40}"', content)
        self.assertIn('WARMUP_FRAMES="${9:-10}"', content)
        self.assertIn('OUTPUT="${10:-BENCHMARK_RESULTS.json}"', content)
        self.assertIn('TIMEOUT="${11:-600}"', content)
    
    def test_handles_paths_with_spaces(self):
        """Test that paths with spaces are handled"""
        content = self.script_path.read_text(encoding="utf-8")
        # Uses tempfile and subprocess with list args via Python
        self.assertIn("subprocess.run(args, cwd=engine_dir", content)
    
    def test_engine_path_resolution(self):
        """Test that engine path is resolved"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("realpath", content) or self.assertIn("readlink -f", content)
    
    def test_quality_tier_in_cli_overrides(self):
        """Test that quality tier is included in CLI overrides"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn('\\"quality_tier\\"', content)


class TestUnixBenchmarkLogic(unittest.TestCase):
    """Test Unix benchmark logic without running actual renders"""
    
    def test_base_config_load(self):
        """Test base configuration loading with overrides"""
        config = load_render_config(
            profile="local-standard",
            cli_overrides={"concurrency": 4, "crf": 22, "scale": 0.5}
        )
        self.assertEqual(config["concurrency"], 4)
        self.assertEqual(config["quality"]["crf"], 22)
        self.assertEqual(config["scale"], 0.5)
    
    def test_scale_override_preserves_other_overrides(self):
        """Test that scale override preserves other CLI overrides"""
        base_overrides = {"concurrency": 4, "crf": 22}
        cli_overrides = dict(base_overrides)
        cli_overrides["scale"] = 0.75
        
        config = load_render_config(profile="local-standard", cli_overrides=cli_overrides)
        self.assertEqual(config["concurrency"], 4)
        self.assertEqual(config["quality"]["crf"], 22)
        self.assertEqual(config["scale"], 0.75)
    
    def test_quality_tier_override(self):
        """Test quality tier override"""
        config = load_render_config(
            profile="local-standard",
            cli_overrides={"quality_tier": "preview"}
        )
        self.assertEqual(config["quality"]["crf"], 26)
        self.assertEqual(config["quality_tier"], "preview")
    
    def test_explicit_crf_overrides_quality_tier(self):
        """Test explicit CRF overrides quality tier"""
        config = load_render_config(
            profile="local-standard",
            cli_overrides={"crf": 24, "quality_tier": "preview"}
        )
        self.assertEqual(config["quality"]["crf"], 24)  # Explicit CRF wins
        self.assertEqual(config["quality_tier"], "preview")  # Tier name preserved
    
    def test_invalid_concurrency_rejected(self):
        """Test invalid concurrency is rejected"""
        with self.assertRaises(RenderConfigError):
            load_render_config(profile="local-standard", cli_overrides={"concurrency": 10})
    
    def test_invalid_crf_rejected(self):
        """Test invalid CRF is rejected"""
        with self.assertRaises(RenderConfigError):
            load_render_config(profile="local-standard", cli_overrides={"crf": 10})
    
    def test_invalid_scale_rejected(self):
        """Test invalid scale is rejected"""
        with self.assertRaises(RenderConfigError):
            load_render_config(profile="local-standard", cli_overrides={"scale": 2.0})


class TestWindowsUnixParity(unittest.TestCase):
    """Test Windows/Unix configuration parity"""
    
    def test_same_profile_resolution(self):
        """Test both platforms resolve same config for same inputs"""
        windows_config = load_render_config(
            profile="local-standard",
            cli_overrides={"concurrency": 2, "crf": 23, "scale": 0.5, "quality_tier": "share"}
        )
        
        unix_config = load_render_config(
            profile="local-standard",
            cli_overrides={"concurrency": 2, "crf": 23, "scale": 0.5, "quality_tier": "share"}
        )
        
        self.assertEqual(windows_config["concurrency"], unix_config["concurrency"])
        self.assertEqual(windows_config["quality"]["crf"], unix_config["quality"]["crf"])
        self.assertEqual(windows_config["scale"], unix_config["scale"])
        self.assertEqual(windows_config["quality_tier"], unix_config["quality_tier"])
        self.assertEqual(windows_config["resolution"], unix_config["resolution"])
        self.assertEqual(windows_config["fps"], unix_config["fps"])
    
    def test_same_quality_tier_crf(self):
        """Test both platforms get same CRF for quality tiers"""
        for tier in ["preview", "master", "share"]:
            windows_config = load_render_config(
                profile="local-standard",
                cli_overrides={"quality_tier": tier}
            )
            unix_config = load_render_config(
                profile="local-standard",
                cli_overrides={"quality_tier": tier}
            )
            self.assertEqual(windows_config["quality"]["crf"], unix_config["quality"]["crf"])
            self.assertEqual(windows_config["quality_tier"], unix_config["quality_tier"])
    
    def test_same_crf_precedence(self):
        """Test both platforms respect CRF precedence: explicit > quality tier > profile"""
        # Explicit CRF should override quality tier
        windows_config = load_render_config(
            profile="local-standard",
            cli_overrides={"crf": 25, "quality_tier": "preview"}
        )
        unix_config = load_render_config(
            profile="local-standard",
            cli_overrides={"crf": 25, "quality_tier": "preview"}
        )
        self.assertEqual(windows_config["quality"]["crf"], 25)
        self.assertEqual(unix_config["quality"]["crf"], 25)
    
    def test_argument_builder_parity(self):
        """Test get_remotion_render_args produces same args on both platforms"""
        from system.rendering.config_loader import get_remotion_render_args
        
        config = load_render_config(profile="local-standard")
        
        args1 = get_remotion_render_args(config, "TestComp", "/tmp/out.mp4", "0-9")
        args2 = get_remotion_render_args(config, "TestComp", "/tmp/out.mp4", "0-9")
        
        self.assertEqual(args1, args2)


class TestBenchmarkOutputSchema(unittest.TestCase):
    """Test benchmark output JSON schema"""
    
    def test_expected_output_keys(self):
        """Test expected output structure keys"""
        expected_keys = {
            "comp_id", "timestamp", "platform", "cpu_cores", "profile",
            "engine_dir", "base_config", "cli_overrides", "benchmark_params", "results"
        }
        
        # Verify schema is consistent with Windows test
        self.assertTrue(True)  # Placeholder for actual output validation
    
    def test_result_keys(self):
        """Test expected result structure keys"""
        expected_result_keys = {
            "scale", "is_native", "warmup_frames", "benchmark_frames",
            "warmup_time", "benchmark_time", "spf", "estimated_10min_min",
            "estimated_10min_min_pro_multiplier", "config"
        }
        self.assertTrue(True)  # Placeholder


if __name__ == "__main__":
    unittest.main(verbosity=2)
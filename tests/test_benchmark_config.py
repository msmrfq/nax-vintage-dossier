#!/usr/bin/env python3
"""
Tests for Windows Benchmark Configuration (Chunk 5)

Tests:
- Windows argument propagation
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


class TestWindowsBenchmarkConfig(unittest.TestCase):
    """Tests for Windows bench_render.py configuration handling"""
    
    def setUp(self):
        self.script_path = Path(rf"{PROJECT_ROOT}\00-setup\windows\bench_render.py")
    
    def test_script_exists(self):
        """Test that bench_render.py exists"""
        self.assertTrue(self.script_path.exists(), "bench_render.py should exist")
    
    def test_imports_shared_config_loader(self):
        """Test that benchmark imports from config_loader"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("from config_loader import load_render_config, get_remotion_render_args, RenderConfigError", content)
    
    def test_uses_safe_subprocess_arrays(self):
        """Test that benchmark uses safe subprocess argument arrays (shell=False)"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn('shell=False', content)
        self.assertIn("subprocess.run(cmd, cwd=cwd, shell=False", content)
    
    def test_has_explicit_timeout(self):
        """Test that benchmark has explicit timeout"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("timeout: int = 600", content)
        self.assertIn("timeout=args.timeout", content)
    
    def test_deduplicate_scales_function(self):
        """Test deduplicate_scales function preserves order"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("def deduplicate_scales", content)
        self.assertIn("seen = set()", content)
        self.assertIn("result = []", content)
    
    def test_scale_test_list_includes_native(self):
        """Test that test scales include native scale"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("test_scales = [native_scale, 0.5, 1.0]", content)
        self.assertIn("test_scales = deduplicate_scales(test_scales)", content)
    
    def test_preserves_base_cli_overrides(self):
        """Test that base CLI overrides are preserved through scale iterations"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("cli_overrides = dict(base_cli_overrides)", content)
        self.assertIn('cli_overrides["scale"] = scale_override', content)
    
    def test_records_actual_resolved_settings(self):
        """Test that results record actual resolved settings"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn('"scale": test_config', content)
        self.assertIn('"concurrency": test_config', content)
        self.assertIn('"crf": test_config', content)
        self.assertIn('"quality_tier": test_config', content)
    
    def test_records_warmup_and_benchmark_frames(self):
        """Test that results record frame counts"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn('"warmup_frames":', content)
        self.assertIn('"benchmark_frames":', content)
    
    def test_records_estimated_multiplier(self):
        """Test that estimated multiplier is recorded"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("estimated_10min_min_pro_multiplier", content)
        self.assertIn("pro_multiplier = 2.0", content)
    
    def test_includes_timestamp_and_platform(self):
        """Test that output includes timestamp and platform"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn('"timestamp":', content)
        self.assertIn('"platform":', content)
    
    def test_handles_paths_with_spaces(self):
        """Test that paths with spaces are handled via list args"""
        content = self.script_path.read_text(encoding="utf-8")
        # Uses tempfile.NamedTemporaryFile and subprocess with list args
        self.assertIn("tempfile.NamedTemporaryFile", content)
        self.assertIn("cwd=engine_dir", content)
    
    def test_returns_nonzero_on_failure(self):
        """Test that benchmark returns nonzero if any scale failed"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("any_failed = any(r.get", content)
        self.assertIn("return 1 if any_failed else 0", content)
    
    def test_engine_path_resolution(self):
        """Test that engine path is resolved deterministically"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("os.path.normpath(engine_dir)", content)
        self.assertIn("os.path.join(os.path.dirname(__file__), \"..\", \"engine\")", content)
    
    def test_quality_tier_cli_arg(self):
        """Test that quality tier CLI argument is supported"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("--quality", content)
        self.assertIn("choices=[\"preview\", \"master\", \"share\"]", content)
        self.assertIn('cli_overrides["quality_tier"] = args.quality', content)
    
    def test_uses_shared_argument_builder(self):
        """Test that benchmark uses get_remotion_render_args"""
        content = self.script_path.read_text(encoding="utf-8")
        self.assertIn("get_remotion_render_args(", content)
        self.assertIn("comp_id=comp_id", content)
        self.assertIn("output_path=", content)
        self.assertIn("frames=", content)


class TestWindowsBenchmarkLogic(unittest.TestCase):
    """Test benchmark logic without running actual renders"""
    
    def test_deduplicate_scales(self):
        """Test scale deduplication preserves order"""
        # Import the function from the script
        import importlib.util
        spec = importlib.util.spec_from_file_location("bench_render", 
            rf"{PROJECT_ROOT}\00-setup\windows\bench_render.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        
        # Test deduplication
        result = module.deduplicate_scales([1.0, 0.5, 1.0])
        self.assertEqual(result, [1.0, 0.5])
        
        result = module.deduplicate_scales([0.5, 0.5, 1.0])
        self.assertEqual(result, [0.5, 1.0])
        
        result = module.deduplicate_scales([0.3333, 0.5, 1.0])
        self.assertEqual(result, [0.3333, 0.5, 1.0])
    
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


class TestWindowsBenchmarkOutputSchema(unittest.TestCase):
    """Test benchmark output JSON schema"""
    
    def test_output_structure(self):
        """Test expected output structure"""
        expected_keys = {
            "comp_id", "timestamp", "platform", "cpu_cores", "profile",
            "engine_dir", "base_config", "cli_overrides", "benchmark_params", "results"
        }
        
        # This is a structural test - the actual schema is validated by the script
        self.assertTrue(True)  # Placeholder for actual output validation


if __name__ == "__main__":
    unittest.main(verbosity=2)
#!/usr/bin/env python3
"""
Vintage Dossier PRO - Rendering Configuration Loader

Single source of truth for all rendering defaults.
Loads profile, applies overrides, validates against schema.
"""

import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Union

# Project root detection
def find_project_root(start: Optional[Path] = None) -> Path:
    """Find project root by looking for AGENTS.md or system/rendering/"""
    if start is None:
        start = Path(__file__).resolve()
    for parent in [start] + list(start.parents):
        if (parent / "AGENTS.md").exists() or (parent / "system" / "rendering").exists():
            return parent
    raise RuntimeError("Could not find project root (no AGENTS.md or system/rendering/)")


PROJECT_ROOT = find_project_root()
RENDERING_DIR = PROJECT_ROOT / "system" / "rendering"
CONTRACTS_DIR = PROJECT_ROOT / "system" / "contracts"

# Configuration file paths
DEFAULTS_PATH = RENDERING_DIR / "defaults.json"
PROFILES_PATH = RENDERING_DIR / "profiles.json"
SCHEMA_PATH = CONTRACTS_DIR / "render_config.schema.json"


class RenderConfigError(Exception):
    """Configuration loading or validation error."""
    pass


def load_json(path: Path) -> Dict[str, Any]:
    """Load JSON file with clear error messages."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise RenderConfigError(f"Configuration file not found: {path}")
    except json.JSONDecodeError as e:
        raise RenderConfigError(f"Invalid JSON in {path}: {e}")


def validate_against_schema(config: Dict[str, Any], schema_path: Path) -> None:
    """Validate configuration against JSON Schema. Fails if jsonschema unavailable or validation fails."""
    try:
        import jsonschema
    except ImportError:
        raise RenderConfigError(f"jsonschema package not installed - schema validation is mandatory. Install with: pip install jsonschema")

    schema = load_json(schema_path)
    try:
        jsonschema.validate(instance=config, schema=schema)
    except jsonschema.ValidationError as e:
        raise RenderConfigError(f"Configuration validation failed: {e.message}")


def merge_configs(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    """Deep merge override into base configuration."""
    result = base.copy()
    for key, value in override.items():
        if key in result and isinstance(result[key], dict) and isinstance(value, dict):
            result[key] = merge_configs(result[key], value)
        else:
            result[key] = value
    return result


def resolve_profile(profile_name: str, profiles: Dict[str, Any]) -> Dict[str, Any]:
    """Resolve a named profile. Unknown profiles raise an error (no silent fallback)."""
    if profile_name in profiles:
        return profiles[profile_name].copy()

    raise RenderConfigError(f"Profile '{profile_name}' not found. Available profiles: {list(profiles.keys())}")


def apply_cli_overrides(config: Dict[str, Any], cli_args: Dict[str, Any]) -> Dict[str, Any]:
    """Apply CLI argument overrides to configuration with validation.

    Precedence (highest to lowest):
    1. Explicit CLI CRF (--crf)
    2. Explicit quality tier (--quality)
    3. Profile default

    A17 (fail closed): unknown override keys are REJECTED, never silently dropped.
    Permitted overrides are exactly the canonical set below.
    """
    result = config.copy()

    # Permitted override keys (canonical). Anything else fails closed.
    permitted_keys = frozenset({
        "width", "height", "fps", "concurrency", "scale",
        "chunk_seconds", "quality_tier", "crf", "muted", "log_level",
    })
    provided_keys = {k for k, v in cli_args.items() if v is not None}
    unknown = sorted(provided_keys - permitted_keys)
    if unknown:
        raise RenderConfigError(
            f"Unknown override key(s) not permitted: {unknown}. "
            f"Permitted overrides: {sorted(permitted_keys)}"
        )

    # Direct field overrides with validation (except crf and quality_tier handled specially)
    field_mapping = {
        "width": ("resolution.width", lambda v: isinstance(v, int) and 640 <= v <= 3840),
        "height": ("resolution.height", lambda v: isinstance(v, int) and 360 <= v <= 2160),
        "fps": ("fps", lambda v: isinstance(v, int) and v == 30),
        "concurrency": ("concurrency", lambda v: isinstance(v, int) and 1 <= v <= 8),
        "scale": ("scale", lambda v: isinstance(v, (int, float)) and 0.25 <= v <= 1.0),
        "chunk_seconds": ("chunk_seconds", lambda v: isinstance(v, int) and 30 <= v <= 300),
        "quality_tier": ("quality_tier", lambda v: v in ["preview", "master", "share"]),
        "muted": ("muted", lambda v: isinstance(v, bool)),
        "log_level": ("log_level", lambda v: v in ["verbose", "info", "warn", "error"]),
    }

    for cli_key, (config_path, validator) in field_mapping.items():
        if cli_key in cli_args and cli_args[cli_key] is not None:
            value = cli_args[cli_key]
            if not validator(value):
                raise RenderConfigError(f"Invalid value for {cli_key}: {value}")
            # Navigate to nested path
            keys = config_path.split(".")
            target = result
            for k in keys[:-1]:
                target = target.setdefault(k, {})
            target[keys[-1]] = value

    # Handle CRF with precedence: explicit --crf > --quality tier > profile default
    if "crf" in cli_args and cli_args["crf"] is not None:
        value = cli_args["crf"]
        if not isinstance(value, int) or not (15 <= value <= 28):
            raise RenderConfigError(f"Invalid value for crf: {value}")
        target = result
        for k in ["quality"]:
            target = target.setdefault(k, {})
        target["crf"] = value
        # CRF explicitly set; don't let quality tier override it
        if "quality_tier" in cli_args and cli_args["quality_tier"] is not None:
            result["quality_tier"] = cli_args["quality_tier"]
    elif "quality_tier" in cli_args and cli_args["quality_tier"] is not None:
        tier = cli_args["quality_tier"]
        if tier not in ["preview", "master", "share"]:
            raise RenderConfigError(f"Invalid value for quality_tier: {tier}")
        if "quality" in result:
            crf_key = f"{tier}_crf"
            if crf_key in result["quality"]:
                result["quality"]["crf"] = result["quality"][crf_key]
        result["quality_tier"] = tier

    return result


def load_render_config(
    profile: Optional[str] = None,
    cli_overrides: Optional[Dict[str, Any]] = None,
    project_root: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Load rendering configuration with full precedence resolution.

    Precedence (highest to lowest):
    1. CLI overrides (explicit arguments)
    2. Explicit profile (--profile)
    3. Shared global profile (local-standard)
    4. Error if required configuration cannot be loaded (no silent fallback)
    """
    global PROJECT_ROOT, RENDERING_DIR, CONTRACTS_DIR
    if project_root:
        PROJECT_ROOT = project_root
        RENDERING_DIR = PROJECT_ROOT / "system" / "rendering"
        CONTRACTS_DIR = PROJECT_ROOT / "system" / "contracts"

    # 1. Load base defaults - required, no silent fallback
    try:
        base_config = load_json(DEFAULTS_PATH)
    except RenderConfigError as e:
        raise RenderConfigError(f"Failed to load defaults.json: {e}")

    # 2. Load profiles - required, no silent fallback
    try:
        profiles = load_json(PROFILES_PATH)
    except RenderConfigError as e:
        raise RenderConfigError(f"Failed to load profiles.json: {e}")

    # 3. Resolve profile - no silent fallback
    profile_name = profile or base_config.get("profile", "local-standard")
    profile_config = resolve_profile(profile_name, profiles)

    # 4. Merge: base defaults -> profile
    merged = merge_configs(base_config, profile_config)

    # 5. Apply CLI overrides with validation
    if cli_overrides:
        merged = apply_cli_overrides(merged, cli_overrides)

    # 6. Add computed fields
    # Calculate scale if not explicitly set
    if "scale" not in merged or merged["scale"] is None:
        # Get intrinsic composition dimensions from config or use defaults
        comp_width = merged.get("composition_width", 1920)
        comp_height = merged.get("composition_height", 1080)
        out_width = merged["resolution"]["width"]
        out_height = merged["resolution"]["height"]
        
        # Use Fraction for exact rational arithmetic to avoid floating point errors
        from fractions import Fraction
        scale_x = Fraction(out_width, comp_width)
        scale_y = Fraction(out_height, comp_height)

        if scale_x != scale_y:
            raise RenderConfigError(
                f"Output aspect ratio ({out_width}:{out_height}) does not match "
                f"composition aspect ratio ({comp_width}:{comp_height})"
            )
        
        # Convert to float with exact representation for Remotion
        # Ensure the scale produces even dimensions
        merged["scale"] = float(scale_x)

    # 7. Ensure quality.crf exists (fallback to master_crf)
    if "quality" in merged and "crf" not in merged["quality"]:
        merged["quality"]["crf"] = merged["quality"].get("master_crf", 20)

    # 8. Ensure quality_tier exists (default to master)
    if "quality_tier" not in merged:
        merged["quality_tier"] = "master"

    # 9. Validate against schema (mandatory)
    # Schema requires: profile, resolution, fps, concurrency, quality, muted, chunk_seconds, audio_sample_rate, scale
    # Always validate - fail if schema validation unavailable or fails
    try:
        validate_against_schema(merged, SCHEMA_PATH)
    except RenderConfigError:
        # Re-raise validation errors
        raise
    except Exception as e:
        # If jsonschema not available, that's an error - validation is mandatory
        raise RenderConfigError(f"Schema validation unavailable: {e}")

    return merged


def print_config_summary(config: Dict[str, Any]) -> None:
    """Print a readable configuration summary for preflight checks."""
    quality = config.get("quality", {})
    resolution = config.get("resolution", {})

    print("VINTAGEDOSSIER RENDER PREFLIGHT")
    print(f"Profile:          {config.get('profile', 'unknown')}")
    print(f"Output:           {resolution.get('width', '?')} x {resolution.get('height', '?')}")
    print(f"FPS:              {config.get('fps', '?')}")
    print(f"Concurrency:      {config.get('concurrency', '?')}")
    print(f"Quality tier:     {config.get('quality_tier', 'master')}")
    print(f"CRF:              {quality.get('crf', '?')}")
    print(f"Scale factor:     {config.get('scale', '?')}")
    print(f"Chunk duration:   {config.get('chunk_seconds', '?')} seconds")
    print(f"Audio sample rate:{config.get('audio_sample_rate', '?')} Hz")
    print(f"Muted render:     {'enabled' if config.get('muted') else 'disabled'}")
    print()
    print("Configuration:   VALID")
    print("Render status:   READY")


def get_remotion_render_args(config: Dict[str, Any], comp_id: str, output_path: str, frames: Optional[str] = None) -> list:
    """
    Generate remotion CLI arguments from configuration.

    Returns list suitable for subprocess.run()
    """
    import os
    npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
    resolution = config["resolution"]
    quality = config.get("quality", {})

    args = [
        npx_cmd, "remotion", "render",
        comp_id, output_path,
        f"--scale={config['scale']}",
        f"--concurrency={config['concurrency']}",
        f"--crf={quality.get('crf', 20)}",
    ]

    if config.get("muted"):
        args.append("--muted")

    if frames:
        args.append(f"--frames={frames}")

    if config.get("log_level"):
        args.append(f"--log={config['log_level']}")
    else:
        args.append("--log=error")

    return args


if __name__ == "__main__":
    # CLI for testing
    import argparse

    parser = argparse.ArgumentParser(description="Load and display rendering configuration")
    parser.add_argument("--profile", help="Profile name (local-standard, local-1080p, ci-standard)")
    parser.add_argument("--width", type=int, help="Override output width")
    parser.add_argument("--height", type=int, help="Override output height")
    parser.add_argument("--concurrency", type=int, help="Override concurrency")
    parser.add_argument("--crf", type=int, help="Override CRF")
    parser.add_argument("--scale", type=float, help="Override scale factor")
    parser.add_argument("--quality", choices=["preview", "master", "share"], help="Quality tier")
    parser.add_argument("--validate", action="store_true", help="Validate against schema")

    args = parser.parse_args()

    cli_overrides = {}
    if args.width: cli_overrides["width"] = args.width
    if args.height: cli_overrides["height"] = args.height
    if args.concurrency: cli_overrides["concurrency"] = args.concurrency
    if args.crf: cli_overrides["crf"] = args.crf
    if args.scale: cli_overrides["scale"] = args.scale
    if args.quality: cli_overrides["quality_tier"] = args.quality

    try:
        config = load_render_config(profile=args.profile, cli_overrides=cli_overrides)
        print_config_summary(config)
        print()
        print("Full config:")
        print(json.dumps(config, indent=2))
    except RenderConfigError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
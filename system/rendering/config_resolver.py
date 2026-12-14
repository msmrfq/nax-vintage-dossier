#!/usr/bin/env python3
"""
Vintage Dossier PRO - Configuration Resolver

Resolves the canonical configuration chain into an immutable
EffectiveRenderConfig:

    GLOBAL DEFAULTS
        -> PROFILE
        -> PROJECT CONFIG (if supported)
        -> JOB OVERRIDES
        -> VALIDATION
        -> EFFECTIVE CONFIG

Design rules enforced here:
- Unknown override keys are REJECTED (fail closed) - never silently dropped.
- Mute is a job/output policy value resolved from (config default, job override),
  NOT a hardcoded global invariant.
- The resolved result is immutable (types.MappingProxyType over a frozen dict)
  and re-validated against the render_config contract before being returned.
- CRF precedence: explicit crf > quality_tier > profile default.
- Scale uses exact rational arithmetic (Fraction) to avoid H.264
  even-dimension violations from float drift.
"""

import os
from fractions import Fraction
from types import MappingProxyType
from typing import Any, Dict, Mapping, Optional

from config_loader import (
    load_render_config,
    load_json,
    RenderConfigError,
    DEFAULTS_PATH,
    PROFILES_PATH,
)
from contract_registry import validate, ContractError  # noqa: F401  (re-export convenience)

# Re-export for callers that import errors from this module.
try:
    from contract_registry import ContractError as ConfigResolutionError
except ImportError:  # pragma: no cover
    ConfigResolutionError = RenderConfigError


# Permitted override keys (canonical). Anything else is rejected.
PERMITTED_OVERRIDES = frozenset({
    "crf",
    "quality_tier",
    "concurrency",
    "scale",
    "muted",
    "log_level",
    "chunk_seconds",
})

_QUALITY_TIERS = ("preview", "master", "share")
_DEFAULT_TIER_CRF = {"preview": 26, "master": 20, "share": 23}

# Canonical RenderConfig schema keys (F-03): any key outside this set coming
# from defaults/profiles/project_config is rejected, never silently stripped.
RENDER_CONFIG_SCHEMA_KEYS = frozenset({
    "profile", "resolution", "fps", "concurrency", "quality", "muted",
    "chunk_seconds", "audio_sample_rate", "scale", "composition_width",
    "composition_height", "log_level", "quality_tier",
})


def _reject_unknown_keys(source: Dict[str, Any], layer: str) -> None:
    """Fail closed on unknown keys at a configuration layer (F-03)."""
    unknown = sorted(set(source.keys()) - RENDER_CONFIG_SCHEMA_KEYS)
    if unknown:
        raise RenderConfigError(
            f"Unknown key(s) in {layer} not permitted by the render_config "
            f"contract: {unknown}. Permitted keys: {sorted(RENDER_CONFIG_SCHEMA_KEYS)}"
        )


def _freeze(value: Any) -> Any:
    """Recursively freeze a JSON-like structure into immutable views (F-02).

    dicts -> MappingProxyType (nested values frozen too)
    lists -> tuples (elements frozen)
    everything else -> as-is
    """
    if isinstance(value, dict):
        return MappingProxyType({k: _freeze(v) for k, v in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(v) for v in value)
    return value


def _thaw(value: Any) -> Any:
    """Recursively convert frozen views back to plain mutable JSON types."""
    if isinstance(value, MappingProxyType):
        return {k: _thaw(v) for k, v in value.items()}
    if isinstance(value, tuple):
        return [_thaw(v) for v in value]
    if isinstance(value, dict):
        return {k: _thaw(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_thaw(v) for v in value]
    return value


class EffectiveRenderConfig:
    """
    Immutable resolved execution configuration.

    The internal structure is DEEP-frozen (F-02): nested dicts are exposed as
    MappingProxyType views and lists as tuples, so mutation at any depth
    raises TypeError. Consumers must treat this as the single source of
    truth for a render execution.
    """

    __slots__ = ("_view",)

    def __init__(self, data: Dict[str, Any]):
        object.__setattr__(self, "_view", _freeze(data))

    # Mapping interface (read-only)
    def __getitem__(self, key: str) -> Any:
        return self._view[key]

    def __contains__(self, key: str) -> bool:
        return key in self._view

    def __iter__(self):
        return iter(self._view)

    def __len__(self) -> int:
        return len(self._view)

    def get(self, key: str, default: Any = None) -> Any:
        return self._view.get(key, default)

    def keys(self):
        return self._view.keys()

    def items(self):
        return self._view.items()

    def values(self):
        return self._view.values()

    def to_dict(self) -> Dict[str, Any]:
        """Deep copy back to plain mutable JSON types (fully isolated)."""
        return _thaw(self._view)

    def __repr__(self) -> str:  # pragma: no cover
        return f"EffectiveRenderConfig({dict(self._view)!r})"

    # Immutability guards
    def __setattr__(self, name: str, value: Any) -> None:
        raise TypeError("EffectiveRenderConfig is immutable")

    def __delattr__(self, name: str) -> None:
        raise TypeError("EffectiveRenderConfig is immutable")


def _apply_override(cfg: Dict[str, Any], dotted_key: str, value: Any) -> None:
    """Set a value at a dotted path inside cfg, creating intermediates."""
    keys = dotted_key.split(".")
    target = cfg
    for k in keys[:-1]:
        target = target.setdefault(k, {})
    target[keys[-1]] = value


def _resolve_crf(cfg: Dict[str, Any], overrides: Dict[str, Any]) -> None:
    """CRF precedence: explicit crf > quality_tier > profile default."""
    quality = cfg.setdefault("quality", {})

    explicit_crf = overrides.get("crf")
    tier = overrides.get("quality_tier")

    if explicit_crf is not None:
        if not isinstance(explicit_crf, int) or not (15 <= explicit_crf <= 28):
            raise RenderConfigError(f"Invalid value for crf: {explicit_crf!r}")
        quality["crf"] = explicit_crf
        if tier is not None:
            # Tier label is recorded; the explicit CRF wins the value.
            cfg["quality_tier"] = tier
        return

    if tier is not None:
        if tier not in _QUALITY_TIERS:
            raise RenderConfigError(f"Invalid value for quality_tier: {tier!r}")
        tier_crf = quality.get(f"{tier}_crf")
        if tier_crf is None:
            tier_crf = _DEFAULT_TIER_CRF.get(tier, 20)
        quality["crf"] = tier_crf
        cfg["quality_tier"] = tier


def resolve_effective_config(
    profile: Optional[str] = None,
    job_overrides: Optional[Mapping[str, Any]] = None,
    project_config: Optional[Mapping[str, Any]] = None,
    project_root: Optional[str] = None,
) -> EffectiveRenderConfig:
    """
    Resolve the full configuration chain into an immutable
    EffectiveRenderConfig.

    Precedence (highest wins):
        job_overrides > project_config > profile > global defaults

    Raises RenderConfigError on:
        - unknown override keys (fail closed; never silently dropped)
        - invalid override values
        - missing/invalid defaults or profiles files
        - schema validation failure of the resolved result
    """
    overrides: Dict[str, Any] = dict(job_overrides or {})

    # --- fail closed on unknown override keys (A17) ---
    unknown = sorted(set(overrides.keys()) - PERMITTED_OVERRIDES)
    if unknown:
        raise RenderConfigError(
            f"Unknown override key(s) not permitted: {unknown}. "
            f"Permitted overrides: {sorted(PERMITTED_OVERRIDES)}"
        )

    # --- load defaults and profiles (required, no silent fallback) ---
    defaults = load_json(DEFAULTS_PATH)
    profiles = load_json(PROFILES_PATH)

    # F-03: reject unknown keys at every source layer (fail closed)
    _reject_unknown_keys(defaults, "defaults.json")
    _reject_unknown_keys(project_config or {}, "project_config")

    profile_name = profile or overrides.get("profile") or defaults.get("profile", "local-standard")
    if profile_name not in profiles:
        raise RenderConfigError(
            f"Profile '{profile_name}' not found. Available profiles: {sorted(profiles.keys())}"
        )
    profile_cfg = profiles[profile_name]
    _reject_unknown_keys(profile_cfg, f"profiles.json[{profile_name}]")

    # --- merge: defaults -> profile ---
    cfg: Dict[str, Any] = dict(defaults)
    for key, value in profile_cfg.items():
        if isinstance(value, dict) and isinstance(cfg.get(key), dict):
            merged = dict(cfg[key])
            merged.update(value)
            cfg[key] = merged
        else:
            cfg[key] = value
    cfg["profile"] = profile_name

    # --- project config (optional layer) ---
    if project_config:
        for key, value in project_config.items():
            if isinstance(value, dict) and isinstance(cfg.get(key), dict):
                merged = dict(cfg[key])
                merged.update(value)
                cfg[key] = merged
            else:
                cfg[key] = value

    # --- scalar overrides (validated) ---
    def _require(cond: bool, msg: str) -> None:
        if not cond:
            raise RenderConfigError(msg)

    if "concurrency" in overrides:
        v = overrides["concurrency"]
        _require(isinstance(v, int) and 1 <= v <= 8, f"Invalid value for concurrency: {v!r}")
        cfg["concurrency"] = v

    if "scale" in overrides:
        v = overrides["scale"]
        _require(
            isinstance(v, (int, float)) and 0.25 <= float(v) <= 1.0,
            f"Invalid value for scale: {v!r}",
        )
        cfg["scale"] = float(v)

    if "chunk_seconds" in overrides:
        v = overrides["chunk_seconds"]
        _require(isinstance(v, int) and 30 <= v <= 300, f"Invalid value for chunk_seconds: {v!r}")
        cfg["chunk_seconds"] = v

    if "log_level" in overrides:
        v = overrides["log_level"]
        _require(v in ("verbose", "info", "warn", "error"), f"Invalid value for log_level: {v!r}")
        cfg["log_level"] = v

    if "muted" in overrides:
        v = overrides["muted"]
        _require(isinstance(v, bool), f"Invalid value for muted: {v!r}")
        cfg["muted"] = v

    # --- CRF / quality tier precedence ---
    _resolve_crf(cfg, overrides)

    # --- scale resolution via exact rational arithmetic ---
    if cfg.get("scale") in (None, "", 0):
        comp_w = cfg.get("composition_width", 1920)
        comp_h = cfg.get("composition_height", 1080)
        out_w = cfg["resolution"]["width"]
        out_h = cfg["resolution"]["height"]
        sx = Fraction(out_w, int(comp_w))
        sy = Fraction(out_h, int(comp_h))
        if sx != sy:
            raise RenderConfigError(
                f"Output aspect ratio ({out_w}:{out_h}) does not match "
                f"composition aspect ratio ({comp_w}:{comp_h})"
            )
        cfg["scale"] = float(sx)

    # --- guaranteed resolved values ---
    cfg.setdefault("fps", 30)
    if cfg["fps"] != 30:
        raise RenderConfigError(f"fps must be 30, got {cfg['fps']!r}")
    cfg.setdefault("audio_sample_rate", 48000)
    if cfg["audio_sample_rate"] != 48000:
        raise RenderConfigError(
            f"audio_sample_rate must be 48000, got {cfg['audio_sample_rate']!r}"
        )
    # Mute policy default: unmuted renders are not the default for production video.
    cfg.setdefault("muted", True)
    if not isinstance(cfg["muted"], bool):
        raise RenderConfigError(f"muted must be boolean, got {cfg['muted']!r}")
    quality = cfg.setdefault("quality", {})
    quality.setdefault("crf", quality.get("master_crf", 20))
    if not isinstance(quality.get("crf"), int) or not (15 <= quality["crf"] <= 28):
        raise RenderConfigError(f"Resolved CRF out of range: {quality.get('crf')!r}")
    cfg.setdefault("quality_tier", "master")
    cfg.setdefault("chunk_seconds", 60)
    resolution = cfg.setdefault("resolution", {})
    if set(resolution.keys()) - {"width", "height"}:
        raise RenderConfigError(f"resolution has unknown keys: {sorted(resolution.keys())}")

    # F-03: final fail-closed check on the merged result (no silent stripping)
    _reject_unknown_keys(cfg, "resolved configuration")

    # --- canonical contract validation (fail closed) ---
    try:
        validate(cfg, "render_config")
    except ContractError as e:
        raise RenderConfigError(f"Effective config failed contract validation: {e}")

    return EffectiveRenderConfig(cfg)


def get_remotion_render_args(
    config: Mapping[str, Any],
    comp_id: str,
    output_path: str,
    frames: Optional[str] = None,
) -> list:
    """
    Generate remotion CLI arguments from a resolved configuration.
    Shared by Windows and Unix entrypoints and the benchmark harness.
    """
    npx_cmd = "npx.cmd" if os.name == "nt" else "npx"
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

    log_level = config.get("log_level") or "error"
    args.append(f"--log={log_level}")

    return args


if __name__ == "__main__":
    # Smoke: resolve default profile and print summary.
    eff = resolve_effective_config()
    for k in ("profile", "resolution", "fps", "concurrency", "quality_tier", "muted", "scale"):
        print(f"{k}: {eff.get(k)}")
    print(f"crf: {eff['quality']['crf']}")

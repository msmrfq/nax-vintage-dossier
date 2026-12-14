#!/usr/bin/env python3
"""
Vintage Dossier PRO - Contract Registry

Single authoritative access point for canonical rendering contracts.
- Central schema discovery and loading.
- Fail-closed validation (jsonschema is MANDATORY; missing dependency is an error).
- Contract version registry for migration decisions.
"""

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional

try:
    import jsonschema
    HAS_JSONSCHEMA = True
except ImportError:  # pragma: no cover - environment guard
    HAS_JSONSCHEMA = False


class ContractError(Exception):
    """Raised when a contract cannot be loaded or an instance fails validation."""


# ---------------------------------------------------------------- paths

def contracts_dir() -> Path:
    """Directory holding the canonical contract schemas."""
    return Path(__file__).resolve().parent


def schema_path(name: str) -> Path:
    """Path of a named schema (without .schema.json suffix)."""
    p = contracts_dir() / f"{name}.schema.json"
    if not p.exists():
        raise ContractError(f"Contract schema not found: {p}")
    return p


# ---------------------------------------------------------------- versions

# Canonical contract versions. Bump together with the corresponding schema.
CONTRACT_VERSIONS: Dict[str, int] = {
    "render_config": 2,
    "render_job": 2,
    "chunk_manifest": 2,
    "media_validation": 1,
}


def contract_version(name: str) -> int:
    """Declared canonical version of a contract."""
    if name not in CONTRACT_VERSIONS:
        raise ContractError(f"Unknown contract: {name}")
    return CONTRACT_VERSIONS[name]


# ---------------------------------------------------------------- loading

_SCHEMA_CACHE: Dict[str, Dict[str, Any]] = {}


def load_schema(name: str) -> Dict[str, Any]:
    """Load (and cache) a canonical schema. Raises ContractError if missing/invalid."""
    if name in _SCHEMA_CACHE:
        return _SCHEMA_CACHE[name]
    path = schema_path(name)
    try:
        with open(path, "r", encoding="utf-8") as f:
            schema = json.load(f)
    except json.JSONDecodeError as e:
        raise ContractError(f"Invalid JSON in contract schema {path}: {e}")
    except OSError as e:
        raise ContractError(f"Cannot read contract schema {path}: {e}")
    if not isinstance(schema, dict):
        raise ContractError(f"Contract schema {path} is not a JSON object")
    _SCHEMA_CACHE[name] = schema
    return schema


# ---------------------------------------------------------------- validation

def _require_jsonschema() -> None:
    if not HAS_JSONSCHEMA:
        raise ContractError(
            "jsonschema package not installed - contract validation is mandatory. "
            "Install with: pip install jsonschema"
        )


def validate(instance: Any, contract_name: str) -> None:
    """
    Validate an instance against a canonical contract. Fail-closed:
    raises ContractError on any validation failure or missing dependency.
    """
    _require_jsonschema()
    schema = load_schema(contract_name)
    validator_cls = jsonschema.Draft7Validator
    validator = validator_cls(schema)
    errors = sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path))
    if errors:
        first = errors[0]
        loc = "/".join(str(p) for p in first.absolute_path) or "<root>"
        raise ContractError(
            f"Contract '{contract_name}' validation failed at '{loc}': {first.message}"
        )


def validate_or_collect(instance: Any, contract_name: str):
    """Validate and return (valid, errors). Errors are formatted strings."""
    _require_jsonschema()
    schema = load_schema(contract_name)
    validator = jsonschema.Draft7Validator(schema)
    errs = sorted(validator.iter_errors(instance), key=lambda e: list(e.absolute_path))
    if not errs:
        return True, []
    formatted = [
        f"{'/'.join(str(p) for p in e.absolute_path) or '<root>'}: {e.message}"
        for e in errs
    ]
    return False, formatted


# ---------------------------------------------------------------- helpers

def is_valid(instance: Any, contract_name: str) -> bool:
    """Boolean conformance check (still fail-closed on missing dependency)."""
    valid, _ = validate_or_collect(instance, contract_name)
    return valid


if __name__ == "__main__":
    # Self-check: every registered contract schema loads and is a draft-07 schema.
    ok = True
    for name in CONTRACT_VERSIONS:
        try:
            schema = load_schema(name)
            v = contract_version(name)
            print(f"[OK] {name} v{v}: {schema.get('title', '?')}")
        except ContractError as e:
            print(f"[FAIL] {name}: {e}")
            ok = False
    sys.exit(0 if ok else 1)

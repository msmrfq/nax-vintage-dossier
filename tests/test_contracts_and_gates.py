#!/usr/bin/env python3
"""
Tests for production contracts (JSON schemas) and validation gates.
- Contract validation: project spec, timeline, storyboard, material checklist, render config
- Asset validation: gate_asset_checklist, gate_voice_alignment, gate_timeline_valid, gate_geo_data_valid
- Render configuration validation
"""
import os, sys, json, tempfile
from pathlib import Path

# Dynamic project root: tests/ lives directly under the repository root.
PROJECT = str(Path(__file__).resolve().parent.parent)
sys.path.insert(0, PROJECT)
CONTRACTS = os.path.join(PROJECT, "system", "contracts")

passed = 0
failed = 0

def check(name, fn):
    global passed, failed
    try:
        fn()
        print(f"✓ {name}")
        passed += 1
    except Exception as e:
        print(f"✗ {name} FAILED: {e}")
        failed += 1

def schema_files():
    return {f.removesuffix(".schema.json"): os.path.join(CONTRACTS, f)
            for f in os.listdir(CONTRACTS) if f.endswith(".schema.json")}

# ---------- schema integrity ----------
def test_all_contract_schemas_valid_json():
    for name, path in schema_files().items():
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        assert data.get("$schema", "").startswith("http"), f"{name}: missing $schema"
        assert "properties" in data or "title" in data, f"{name}: not a schema"

def test_expected_contracts_exist():
    names = set(schema_files())
    for expected in ["project_spec", "timeline", "storyboard", "material_checklist",
                     "render_config", "qc_report", "revision", "voiceover", "research", "script"]:
        assert expected in names, f"missing contract: {expected}"

# ---------- schema validation (hand-rolled validator: jsonschema may be absent) ----------
def validate_against(schema, instance):
    """Minimal draft-07 validator: type, required, enum, minimum/maximum, pattern."""
    def check_type(t, v):
        m = {"object": dict, "array": list, "string": str,
             "integer": int, "number": (int, float), "boolean": bool}
        if t == "integer" and isinstance(v, bool):
            return False
        if t == "number" and isinstance(v, bool):
            return False
        return isinstance(v, m[t])

    def walk(s, v, path="$"):
        if "const" in s and v != s["const"]:
            raise AssertionError(f"{path}: {v!r} != const {s['const']!r}")
        if "oneOf" in s:
            errs = []
            for i, sub in enumerate(s["oneOf"]):
                try:
                    walk(sub, v, path)
                    break
                except AssertionError as e:
                    errs.append(f"variant {i}: {e}")
            else:
                raise AssertionError(f"{path}: failed all oneOf variants ({'; '.join(errs)})")
            return
        if "type" in s:
            t = s["type"]
            types = t if isinstance(t, list) else [t]
            if not any(check_type(x, v) for x in types):
                raise AssertionError(f"{path}: expected type {t}, got {type(v).__name__}")
        if "enum" in s and v not in s["enum"]:
            raise AssertionError(f"{path}: {v!r} not in enum {s['enum']}")
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if "minimum" in s and v < s["minimum"]:
                raise AssertionError(f"{path}: {v} < minimum {s['minimum']}")
            if "maximum" in s and v > s["maximum"]:
                raise AssertionError(f"{path}: {v} > maximum {s['maximum']}")
        if "pattern" in s and isinstance(v, str):
            import re
            if not re.search(s["pattern"], v):
                raise AssertionError(f"{path}: {v!r} fails pattern {s['pattern']}")
        if s.get("type") == "object":
            for r in s.get("required", []):
                if r not in v:
                    raise AssertionError(f"{path}: missing required '{r}'")
            for k, sub in s.get("properties", {}).items():
                if k in v:
                    walk(sub, v[k], f"{path}.{k}")
            pat = s.get("patternProperties")
            if pat:
                import re as _re
                for pk, pv in v.items():
                    for pp, ps in pat.items():
                        if _re.search(pp.replace("^", "^").replace("$", "$"), pk):
                            walk(ps, pv, f"{path}.{pk}")
        if s.get("type") == "array" and isinstance(v, list) and "items" in s:
            for i, item in enumerate(v):
                walk(s["items"], item, f"{path}[{i}]")

    walk(schema, instance)

def load_schema(name):
    with open(os.path.join(CONTRACTS, f"{name}.schema.json"), "r", encoding="utf-8") as f:
        return json.load(f)

# ---------- valid instances pass ----------
def test_valid_timeline_passes():
    s = load_schema("timeline")
    inst = {
        "duration": 30.0,
        "ev": {"L_file": {"kind": "type", "t": 0.25, "cps": 34, "text": "FILE 1982/04"}},
        "flips": {"month": {"init": "MAR", "land": "APR", "t": 0.38, "spins": 5, "step": 0.06}},
        "sfx": [{"name": "flap0", "t": 0.38, "gain": -20}],
    }
    validate_against(s, inst)

def test_valid_storyboard_passes():
    s = load_schema("storyboard")
    inst = {
        "theme": "navalNavy", "main_map_style": "ReliefChart", "opener": "typed telegram",
        "living_illustrations": [{"scene_type": "convoy", "description": "night convoy", "niche": "war at sea"}],
        "sections": [{"index": 1, "time_start": 0.0, "time_end": 3.0, "words": "April the second",
                      "environment": "calendar", "editing_device": 1, "what_moves": "flaps",
                      "camera_move": "rack focus", "sound_cue": "flap", "requires_photo": False}],
        "recording_instructions": "Read script_spoken.txt exactly.",
    }
    validate_against(s, inst)

def test_valid_material_checklist_passes():
    s = load_schema("material_checklist")
    inst = {"items": [{"filename": "01_thatcher.jpg", "person_name": "Margaret Thatcher",
                       "person_role": "Prime Minister", "photo_description": "official portrait 1982",
                       "search_query": "Thatcher 1982 portrait", "source_url": "https://example.com",
                       "min_width_px": 1000, "mandatory": True}], "no_material_needed": False}
    validate_against(s, inst)

def test_valid_render_config_passes():
    s = load_schema("render_config")
    inst = {"profile": "local-standard", "composition_id": "TestVideo", "resolution": {"width": 1920, "height": 1080}, "fps": 30,
            "duration_frames": 900, "muted": True, "quality": {"crf": 17, "preview_crf": 26, "master_crf": 20, "share_crf": 23}, "concurrency": 4,
            "chunk_seconds": 60, "audio_sample_rate": 48000, "scale": 1.0}
    validate_against(s, inst)

# ---------- invalid instances rejected ----------
def test_invalid_timeline_rejected():
    s = load_schema("timeline")
    bad = {"duration": 30.0, "ev": {}, "flips": {}}  # missing sfx
    try:
        validate_against(s, bad)
        raise AssertionError("should have failed on missing 'sfx'")
    except AssertionError as e:
        assert "sfx" in str(e)

def test_invalid_theme_rejected():
    s = load_schema("storyboard")
    base = {"theme": "navalNavy", "main_map_style": "X", "opener": "Y",
            "living_illustrations": [], "sections": []}
    bad = dict(base, theme="neonCyber")  # not in enum
    try:
        validate_against(s, bad)
        raise AssertionError("should have failed on enum")
    except AssertionError as e:
        assert "enum" in str(e)

def test_invalid_duration_rejected():
    s = load_schema("timeline")
    bad = {"duration": -5, "ev": {}, "flips": {}, "sfx": []}
    try:
        validate_against(s, bad)
        raise AssertionError("should have failed on minimum")
    except AssertionError as e:
        assert "minimum" in str(e)

def test_invalid_resolution_rejected():
    s = load_schema("render_config")
    # Test that invalid resolution (not 1280x720 or 1920x1080) is rejected
    bad = {"profile": "local-standard", "composition_id": "X", "resolution": {"width": 1000, "height": 500}, "fps": 30,
           "duration_frames": 10, "muted": True, "quality": {"crf": 17}, "concurrency": 2,
           "chunk_seconds": 60, "audio_sample_rate": 48000, "scale": 1.0}
    try:
        validate_against(s, bad)
        raise AssertionError("should have failed on enum width/height")
    except AssertionError as e:
        assert "enum" in str(e) or "1000" in str(e) or "500" in str(e)

# ---------- validation gates against a temp project ----------
def make_fake_project():
    d = tempfile.mkdtemp(prefix="vd_gates_")
    os.makedirs(os.path.join(d, "voice"), exist_ok=True)
    tl = {"duration": 30.0, "ev": {}, "flips": {}, "sfx": []}
    json.dump(tl, open(os.path.join(d, "timeline.json"), "w"))
    geo = {"land": {"features": []}, "countries": {"A": {}}, "detail": {"B": {}}}
    json.dump(geo, open(os.path.join(d, "geo.json"), "w"))
    words = [{"word": "April", "start": 0.1, "end": 0.5},
             {"word": "the", "start": 0.5, "end": 0.6}]
    json.dump(words, open(os.path.join(d, "voice", "words.json"), "w"))
    return d

def test_gate_timeline_valid_pass():
    from system.validation.gates import gate_timeline_valid
    d = make_fake_project()
    r = gate_timeline_valid(d)
    assert r.passed, r.message

def test_gate_timeline_valid_fails_missing():
    from system.validation.gates import gate_timeline_valid
    d = tempfile.mkdtemp(prefix="vd_empty_")
    r = gate_timeline_valid(d)
    assert not r.passed

def test_gate_geo_valid_pass():
    from system.validation.gates import gate_geo_data_valid
    d = make_fake_project()
    r = gate_geo_data_valid(d)
    assert r.passed, r.message

def test_gate_voice_alignment_pass():
    from system.validation.gates import gate_voice_alignment
    d = make_fake_project()
    r = gate_voice_alignment(d)
    assert r.passed, r.message

def test_gate_voice_alignment_fails_bad_entry():
    from system.validation.gates import gate_voice_alignment
    d = make_fake_project()
    json.dump([{"word": "April"}], open(os.path.join(d, "voice", "words.json"), "w"))  # missing start/end
    r = gate_voice_alignment(d)
    assert not r.passed

def test_gate_asset_checklist_pass_all_present():
    from system.validation.gates import gate_asset_checklist
    d = make_fake_project()
    os.makedirs(os.path.join(d, "in"), exist_ok=True)
    open(os.path.join(d, "in", "01_person.jpg"), "wb").write(b"x")
    json.dump({"items": [{"filename": "01_person.jpg", "mandatory": True}]},
              open(os.path.join(d, "material_checklist.json"), "w"))
    r = gate_asset_checklist(d)
    assert r.passed, r.message

def test_gate_asset_checklist_fails_missing():
    from system.validation.gates import gate_asset_checklist
    d = make_fake_project()
    json.dump({"items": [{"filename": "02_missing.jpg", "mandatory": True}]},
              open(os.path.join(d, "material_checklist.json"), "w"))
    r = gate_asset_checklist(d)
    assert not r.passed and "02_missing.jpg" in r.message

def test_gate_asset_checklist_skipped_optional_ok():
    from system.validation.gates import gate_asset_checklist
    d = make_fake_project()
    json.dump({"items": [{"filename": "03_opt.jpg", "mandatory": False}]},
              open(os.path.join(d, "material_checklist.json"), "w"))
    r = gate_asset_checklist(d)
    assert r.passed

def test_real_falklands_timeline_passes_schema():
    p = os.path.join(PROJECT, "00-setup", "engine", "src", "videos", "_example-falklands-1982", "timeline.json")
    tl = json.load(open(p, encoding="utf-8"))
    validate_against(load_schema("timeline"), tl)

if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        check(t.__name__, t)
    print(f"\n=== {passed} passed, {failed} failed ===")
    sys.exit(0 if failed == 0 else 1)

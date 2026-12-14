#!/usr/bin/env python3
"""Tests for status_utils: ledger parsing, conflict detection, STATUS.md round-trip,
and Unicode/space path handling."""
import os, sys, tempfile, json
from pathlib import Path

# Dynamic project root: tests/ lives directly under the repository root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from system.state import status_utils as su

passed = failed = 0
def check(name, fn):
    global passed, failed
    try:
        fn(); print(f"✓ {name}"); passed += 1
    except Exception as e:
        print(f"✗ {name} FAILED: {e}"); failed += 1

def test_ledger_round_trip():
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "02-videos"))
        su.append_to_ledger(d, "test-1", "classicSepia", "engraved globe", "flip calendar", "harbour")
        su.append_to_ledger(d, "test-2", "noirSteel", "SketchChart", "typed telegram", "night city")
        ledger = su.read_ledger(d)
        assert len(ledger) == 2, f"expected 2 entries, got {len(ledger)}"
        assert ledger[0]["theme"] == "classicSepia"
        assert ledger[1]["main_map_style"] == "SketchChart"

def test_ledger_conflict_detection():
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "02-videos"))
        su.append_to_ledger(d, "prev", "navalNavy", "WarTable", "radio dial", "convoy")
        ledger = su.read_ledger(d)
        # same theme as previous -> conflict
        c = su.check_ledger_conflict(ledger, "navalNavy", "ReliefChart", "case-file stamp")
        assert any("Theme" in x for x in c), c
        # all different -> no conflict
        c = su.check_ledger_conflict(ledger, "ashDisaster", "ReliefChart", "case-file stamp")
        assert c == [], c

def test_status_md_round_trip():
    with tempfile.TemporaryDirectory() as d:
        status = {
            "slug": "round-trip",
            "current_state": "STORYBOARD",
            "mode": "STEP",
            "created_at": "2026-12-12T00:00:00Z",
            "stage_history": [{"stage": "TOPIC_SELECTION", "status": "completed",
                               "completed_by": "agent", "timestamp": "2026-12-12T00:01:00Z",
                               "artifacts": ["topics.json"]}],
            "approvals": [{"stage": "TOPIC_SELECTION", "decision": "APPROVE", "by": "user",
                           "timestamp": "2026-12-12T00:01:30Z", "feedback": "picked #3"}],
            "project_spec": {"duration_seconds": 30},
            "errors": [],
        }
        su.write_status_md(d, status)
        parsed = su.read_status_md(d)
        assert parsed.get("current_state") == "STORYBOARD", parsed
        assert parsed.get("mode") == "STEP"
        # JSON round trip
        su.write_status_json(d, status)
        j = su.read_status_json(d)
        assert j["approvals"][0]["decision"] == "APPROVE"

def test_unicode_and_space_paths():
    # Project directories with spaces AND Unicode characters must work end to end
    with tempfile.TemporaryDirectory() as base:
        slug = "café Süßigkeiten-1982"  # Unicode + space
        d = os.path.join(base, "02-videos", slug)
        os.makedirs(d, exist_ok=True)
        status = {"slug": slug, "current_state": "INITIALIZED", "mode": "STEP",
                  "created_at": "2026-12-12T00:00:00Z", "stage_history": [],
                  "approvals": [], "errors": []}
        su.save_project_status(base, slug, status)
        loaded = su.load_project_status(base, slug)
        assert loaded.get("current_state") == "INITIALIZED"
        assert os.path.isfile(os.path.join(d, "status.json"))
        assert os.path.isfile(os.path.join(d, "STATUS.md"))
        # ledger with unicode slug
        su.append_to_ledger(base, slug, "ashDisaster", "SketchChart", "radio dial", "plume")
        ledger = su.read_ledger(base)
        assert ledger[-1]["video"] == slug

def test_state_machine_unicode_slug():
    from system.workflow.state_machine import create_project, WorkflowState
    with tempfile.TemporaryDirectory() as base:
        slug = "проект два"  # Cyrillic + space
        sm = create_project(base, slug)
        sm.record_approval("TOPIC_SELECTION", "APPROVE", "user")
        sm.transition(WorkflowState.TOPIC_SELECTION, "agent")
        sm2 = StateMachine2 = __import__("system.workflow.state_machine", fromlist=["StateMachine"]).StateMachine(
            os.path.join(base, "02-videos", slug))
        sm2.load()
        assert sm2.status.current_state == "TOPIC_SELECTION"
        assert sm2._is_approved("TOPIC_SELECTION")

if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        check(t.__name__, t)
    print(f"\n=== {passed} passed, {failed} failed ===")
    sys.exit(0 if failed == 0 else 1)

#!/usr/bin/env python3
"""
Regression tests for Workflow State Machine
Tests approval normalization, enforcement, duplicate prevention, and persistence.
"""

import tempfile
import os
import sys
import json
from pathlib import Path

# Add project root to path (dynamic: tests/ lives under the repository root)
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from system.workflow.state_machine import (
    StateMachine, WorkflowState, ApprovalDecision, WorkflowMode,
    create_project
)


def test_approval_decision_normalization():
    """Test that string decisions are normalized to enum"""
    with tempfile.TemporaryDirectory() as tmpdir:
        sm = create_project(tmpdir, "test-normalize")
        
        # Test string -> enum normalization
        sm.record_approval("TOPIC_SELECTION", "APPROVE", "user")
        appr = sm.get_last_approval("TOPIC_SELECTION")
        assert appr.decision == "APPROVE", f"Expected APPROVE, got {appr.decision}"
        
        # Test lowercase
        sm2 = create_project(tmpdir, "test-normalize2")
        sm2.record_approval("TOPIC_SELECTION", "approve", "user")
        appr2 = sm2.get_last_approval("TOPIC_SELECTION")
        assert appr2.decision == "APPROVE", f"Expected APPROVE, got {appr2.decision}"
        
        # Test enum passthrough
        sm3 = create_project(tmpdir, "test-normalize3")
        sm3.record_approval("TOPIC_SELECTION", ApprovalDecision.APPROVE, "user")
        appr3 = sm3.get_last_approval("TOPIC_SELECTION")
        assert appr3.decision == "APPROVE"
        
        print("✓ test_approval_decision_normalization passed")


def test_invalid_decision_rejected():
    """Test that invalid decisions raise ValueError"""
    with tempfile.TemporaryDirectory() as tmpdir:
        sm = create_project(tmpdir, "test-invalid")
        
        try:
            sm.record_approval("TOPIC_SELECTION", "INVALID", "user")
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "Invalid decision" in str(e)
            print("✓ test_invalid_decision_rejected passed")


def test_duplicate_approval_prevented():
    """Test that duplicate approvals are rejected"""
    with tempfile.TemporaryDirectory() as tmpdir:
        sm = create_project(tmpdir, "test-duplicate")
        sm.record_approval("TOPIC_SELECTION", "APPROVE", "user")
        
        try:
            sm.record_approval("TOPIC_SELECTION", "APPROVE", "user")
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "Duplicate approval" in str(e)
            print("✓ test_duplicate_approval_prevented passed")


def test_approval_required_enforcement():
    """Test that protected states require approval before transition"""
    with tempfile.TemporaryDirectory() as tmpdir:
        sm = create_project(tmpdir, "test-enforcement")
        
        # Try to transition to TOPIC_SELECTION without approval - should fail
        try:
            sm.transition(WorkflowState.TOPIC_SELECTION, "agent")
            assert False, "Should have raised ValueError"
        except ValueError as e:
            assert "requires APPROVE or AUTO approval" in str(e)
            print("✓ test_approval_required_enforcement (blocked) passed")
        
        # Now approve and transition - should work
        sm.record_approval("TOPIC_SELECTION", "APPROVE", "user")
        sm.transition(WorkflowState.TOPIC_SELECTION, "agent")
        assert sm.status.current_state == "TOPIC_SELECTION"
        print("✓ test_approval_required_enforcement (allowed after approve) passed")


def test_auto_approval_works():
    """Test that AUTO mode approval works"""
    with tempfile.TemporaryDirectory() as tmpdir:
        sm = create_project(tmpdir, "test-auto", WorkflowMode.AUTO)
        sm.record_approval("TOPIC_SELECTION", "AUTO", "agent")
        sm.transition(WorkflowState.TOPIC_SELECTION, "agent")
        assert sm.status.current_state == "TOPIC_SELECTION"
        print("✓ test_auto_approval_works passed")


def test_reject_then_approve():
    """Test that REJECT then APPROVE works"""
    with tempfile.TemporaryDirectory() as tmpdir:
        sm = create_project(tmpdir, "test-reject")
        sm.record_approval("TOPIC_SELECTION", "REJECT", "user")
        
        # Should not be approved
        assert not sm._is_approved("TOPIC_SELECTION")
        
        # Now approve
        sm.record_approval("TOPIC_SELECTION", "APPROVE", "user")
        assert sm._is_approved("TOPIC_SELECTION")
        print("✓ test_reject_then_approve passed")


def test_skip_allowed_only_for_material_check():
    """Test that SKIP is only valid for MATERIAL_CHECK"""
    with tempfile.TemporaryDirectory() as tmpdir:
        sm = create_project(tmpdir, "test-skip")
        
        # SKIP for TOPIC_SELECTION should not count as approval
        sm.record_approval("TOPIC_SELECTION", "SKIP", "user")
        assert not sm._is_approved("TOPIC_SELECTION")
        
        # SKIP for MATERIAL_CHECK should count as approval
        sm2 = create_project(tmpdir, "test-skip2")
        sm2.record_approval("MATERIAL_CHECK", "SKIP", "user")
        assert sm2._is_approved("MATERIAL_CHECK")
        print("✓ test_skip_allowed_only_for_material_check passed")


def test_persistence_and_recovery():
    """Test that state persists across save/load"""
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create and configure project
        sm1 = create_project(tmpdir, "test-persist")
        sm1.record_approval("TOPIC_SELECTION", "APPROVE", "user")
        sm1.transition(WorkflowState.TOPIC_SELECTION, "agent")
        sm1.record_approval("RESEARCH", "APPROVE", "user")
        sm1.transition(WorkflowState.RESEARCH, "agent")
        
        slug = sm1.status.slug
        
        # Load in new state machine
        sm2 = StateMachine(os.path.join(tmpdir, "02-videos", slug))
        sm2.load()
        
        assert sm2.status.slug == slug
        assert sm2.status.current_state == "RESEARCH"
        assert sm2._is_approved("TOPIC_SELECTION")
        assert sm2._is_approved("RESEARCH")
        assert len(sm2.status.stage_history) == 2
        print("✓ test_persistence_and_recovery passed")


def test_approval_history_preserved():
    """Test that approval history is never lost"""
    with tempfile.TemporaryDirectory() as tmpdir:
        sm = create_project(tmpdir, "test-history")
        sm.record_approval("TOPIC_SELECTION", "REJECT", "user")
        sm.record_approval("TOPIC_SELECTION", "APPROVE", "user")
        
        approvals = sm.status.approvals
        assert len(approvals) == 2
        assert approvals[0]["decision"] == "REJECT"
        assert approvals[1]["decision"] == "APPROVE"
        
        # Reload
        sm2 = StateMachine(os.path.join(tmpdir, "02-videos", "test-history"))
        sm2.load()
        
        approvals2 = sm2.status.approvals
        assert len(approvals2) == 2
        assert approvals2[0]["decision"] == "REJECT"
        assert approvals2[1]["decision"] == "APPROVE"
        print("✓ test_approval_history_preserved passed")


def test_step_mode_vs_auto_mode():
    """Test STEP vs AUTO mode behavior"""
    with tempfile.TemporaryDirectory() as tmpdir:
        # STEP mode - default
        sm1 = create_project(tmpdir, "test-step")
        assert sm1.status.mode == "STEP"
        
        # AUTO mode
        sm2 = create_project(tmpdir, "test-auto", WorkflowMode.AUTO)
        assert sm2.status.mode == "AUTO"
        print("✓ test_step_mode_vs_auto_mode passed")


def run_all_tests():
    """Run all regression tests"""
    tests = [
        test_approval_decision_normalization,
        test_invalid_decision_rejected,
        test_duplicate_approval_prevented,
        test_approval_required_enforcement,
        test_auto_approval_works,
        test_reject_then_approve,
        test_skip_allowed_only_for_material_check,
        test_persistence_and_recovery,
        test_approval_history_preserved,
        test_step_mode_vs_auto_mode,
    ]
    
    passed = 0
    failed = 0
    
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"✗ {test.__name__} FAILED: {e}")
            failed += 1
    
    print(f"\n=== Results: {passed} passed, {failed} failed ===")
    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
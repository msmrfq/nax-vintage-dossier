#!/usr/bin/env python3
"""
Vintage Dossier PRO - Workflow State Machine
Manages the 9-stage production workflow with persistent state.
"""

import json
import os
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional, Any
from dataclasses import dataclass, asdict, field
import uuid


class WorkflowState(Enum):
    INITIALIZED = "INITIALIZED"
    TOPIC_SELECTION = "TOPIC_SELECTION"
    RESEARCH = "RESEARCH"
    LENGTH_SPECIFICATION = "LENGTH_SPECIFICATION"
    SCRIPT = "SCRIPT"
    STORYBOARD = "STORYBOARD"
    VOICEOVER = "VOICEOVER"
    MATERIAL_CHECK = "MATERIAL_CHECK"
    READY_FOR_PRODUCTION = "READY_FOR_PRODUCTION"
    PRODUCTION = "PRODUCTION"
    QUALITY_CONTROL = "QUALITY_CONTROL"
    DELIVERED = "DELIVERED"
    REVISION = "REVISION"


class ApprovalDecision(Enum):
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    REVISE = "REVISE"
    SKIP = "SKIP"
    AUTO = "AUTO"


class WorkflowMode(Enum):
    STEP = "STEP"
    AUTO = "AUTO"


@dataclass
class StageRecord:
    stage: str
    status: str  # pending, in_progress, completed, rejected
    completed_by: Optional[str] = None  # "agent" or "user"
    timestamp: Optional[str] = None
    artifacts: List[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class ApprovalRecord:
    stage: str
    decision: str  # APPROVE, REJECT, REVISE, SKIP, AUTO
    by: str  # "agent" or "user"
    timestamp: str
    artifact_version: str = ""
    feedback: str = ""


@dataclass
class ProjectStatus:
    slug: str
    current_state: str
    mode: str
    created_at: str
    updated_at: str
    project_spec: Dict[str, Any] = field(default_factory=dict)
    stage_history: List[Dict[str, Any]] = field(default_factory=list)
    approvals: List[Dict[str, Any]] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    render_status: str = "pending"
    qc_status: str = "pending"
    final_output_path: str = ""


# Valid state transitions
STATE_TRANSITIONS = {
    WorkflowState.INITIALIZED: [WorkflowState.TOPIC_SELECTION],
    WorkflowState.TOPIC_SELECTION: [WorkflowState.RESEARCH],
    WorkflowState.RESEARCH: [WorkflowState.LENGTH_SPECIFICATION],
    WorkflowState.LENGTH_SPECIFICATION: [WorkflowState.SCRIPT],
    WorkflowState.SCRIPT: [WorkflowState.STORYBOARD],
    WorkflowState.STORYBOARD: [WorkflowState.VOICEOVER],
    WorkflowState.VOICEOVER: [WorkflowState.MATERIAL_CHECK],
    WorkflowState.MATERIAL_CHECK: [WorkflowState.READY_FOR_PRODUCTION],
    WorkflowState.READY_FOR_PRODUCTION: [WorkflowState.PRODUCTION],
    WorkflowState.PRODUCTION: [WorkflowState.QUALITY_CONTROL],
    WorkflowState.QUALITY_CONTROL: [WorkflowState.DELIVERED],
    WorkflowState.DELIVERED: [WorkflowState.REVISION, WorkflowState.INITIALIZED],
    WorkflowState.REVISION: [WorkflowState.PRODUCTION, WorkflowState.DELIVERED],
}


class StateMachine:
    def __init__(self, project_dir: str):
        self.project_dir = project_dir
        self.status_path = os.path.join(project_dir, "STATUS.md")
        self.status_json_path = os.path.join(project_dir, "status.json")
        self.status: Optional[ProjectStatus] = None

    def load(self) -> ProjectStatus:
        """Load status from JSON file, fall back to parsing STATUS.md"""
        if os.path.exists(self.status_json_path):
            with open(self.status_json_path, 'r') as f:
                data = json.load(f)
                self.status = ProjectStatus(**data)
        elif os.path.exists(self.status_path):
            self.status = self._parse_status_md()
        else:
            self.status = None
        return self.status

    def save(self):
        """Save status to both JSON and markdown"""
        if self.status:
            self.status.updated_at = datetime.utcnow().isoformat() + "Z"
            # Save JSON
            with open(self.status_json_path, 'w') as f:
                json.dump(asdict(self.status), f, indent=2)
            # Save markdown
            self._write_status_md()

    def _write_status_md(self):
        """Write human-readable STATUS.md"""
        if not self.status:
            return
        s = self.status
        lines = [
            f"# Project Status: {s.slug}",
            f"",
            f"## Current State: {s.current_state}",
            f"## Mode: {s.mode}",
            f"## Created: {s.created_at}",
            f"## Updated: {s.updated_at}",
            f"",
            f"## Stage History",
            f"| Stage | Status | Completed By | Timestamp | Artifacts |",
            f"|-------|--------|--------------|-----------|-----------|",
        ]
        for stage in s.stage_history:
            artifacts = ", ".join(stage.get("artifacts", []))
            lines.append(f"| {stage['stage']} | {stage['status']} | {stage.get('completed_by', '-')} | {stage.get('timestamp', '-')} | {artifacts} |")
        lines.append("")
        lines.append("## Approvals")
        lines.append("| Stage | Decision | By | Timestamp | Notes |")
        lines.append("|-------|----------|----|-----------|-------|")
        for appr in s.approvals:
            lines.append(f"| {appr['stage']} | {appr['decision']} | {appr['by']} | {appr['timestamp']} | {appr.get('feedback', '')} |")
        lines.append("")
        if s.project_spec:
            lines.append("## Configuration")
            for k, v in s.project_spec.items():
                lines.append(f"- **{k}**: {v}")
        lines.append("")
        if s.errors:
            lines.append("## Errors")
            for err in s.errors:
                lines.append(f"- {err}")
        lines.append("")
        lines.append(f"## Render Status: {s.render_status}")
        lines.append(f"## QC Status: {s.qc_status}")
        if s.final_output_path:
            lines.append(f"## Final Output: {s.final_output_path}")
        with open(self.status_path, 'w') as f:
            f.write("\n".join(lines))

    def _parse_status_md(self) -> ProjectStatus:
        """Parse STATUS.md (fallback)"""
        # Simplified - in practice would parse the markdown
        return ProjectStatus(
            slug=os.path.basename(self.project_dir),
            current_state=WorkflowState.INITIALIZED.value,
            mode=WorkflowMode.STEP.value,
            created_at=datetime.utcnow().isoformat() + "Z",
            updated_at=datetime.utcnow().isoformat() + "Z"
        )

    def initialize(self, slug: str, mode: WorkflowMode = WorkflowMode.STEP) -> ProjectStatus:
        """Initialize a new project"""
        self.status = ProjectStatus(
            slug=slug,
            current_state=WorkflowState.INITIALIZED.value,
            mode=mode.value,
            created_at=datetime.utcnow().isoformat() + "Z",
            updated_at=datetime.utcnow().isoformat() + "Z"
        )
        self.save()
        return self.status

    # Stages that require explicit user approval before transitioning
    APPROVAL_REQUIRED_STATES = {
        WorkflowState.TOPIC_SELECTION,
        WorkflowState.RESEARCH,
        WorkflowState.LENGTH_SPECIFICATION,
        WorkflowState.SCRIPT,
        WorkflowState.STORYBOARD,
        WorkflowState.VOICEOVER,
        WorkflowState.MATERIAL_CHECK,
        WorkflowState.READY_FOR_PRODUCTION,
    }

    def can_transition(self, from_state: WorkflowState, to_state: WorkflowState) -> bool:
        """Check if transition is valid"""
        return to_state in STATE_TRANSITIONS.get(from_state, [])

    def _requires_approval(self, to_state: WorkflowState) -> bool:
        """Check if entering this state requires explicit approval"""
        return to_state in self.APPROVAL_REQUIRED_STATES

    # Stages where SKIP is a permitted gate decision (optional material only)
    SKIP_PERMITTED_STAGES = {WorkflowState.MATERIAL_CHECK.value}

    def _is_approved(self, stage: str) -> bool:
        """Check if stage has been approved.
        APPROVE and AUTO are valid for all stages; SKIP only where permitted (MATERIAL_CHECK)."""
        appr = self.get_last_approval(stage)
        if not appr:
            return False
        if appr.decision in (ApprovalDecision.APPROVE.value, ApprovalDecision.AUTO.value):
            return True
        if appr.decision == ApprovalDecision.SKIP.value and stage in self.SKIP_PERMITTED_STAGES:
            return True
        return False

    def _stage_for_state(self, state: WorkflowState) -> str:
        """Map workflow state to approval stage name"""
        mapping = {
            WorkflowState.TOPIC_SELECTION: "TOPIC_SELECTION",
            WorkflowState.RESEARCH: "RESEARCH",
            WorkflowState.LENGTH_SPECIFICATION: "LENGTH_SPECIFICATION",
            WorkflowState.SCRIPT: "SCRIPT",
            WorkflowState.STORYBOARD: "STORYBOARD",
            WorkflowState.VOICEOVER: "VOICEOVER",
            WorkflowState.MATERIAL_CHECK: "MATERIAL_CHECK",
            WorkflowState.READY_FOR_PRODUCTION: "READY_FOR_PRODUCTION",
        }
        return mapping.get(state, state.value)

    def transition(self, to_state: WorkflowState, completed_by: str = "agent", artifacts: List[str] = None, notes: str = "") -> bool:
        """Transition to new state"""
        if not self.status:
            raise ValueError("No project loaded")
        from_state = WorkflowState(self.status.current_state)
        if not self.can_transition(from_state, to_state):
            raise ValueError(f"Invalid transition: {from_state.value} -> {to_state.value}")
        
        # Enforce approval requirement for protected states
        if self._requires_approval(to_state):
            stage_name = self._stage_for_state(to_state)
            if not self._is_approved(stage_name):
                raise ValueError(f"Cannot transition to {to_state.value}: stage '{stage_name}' requires APPROVE or AUTO approval")
        
        # Record stage completion
        stage_record = StageRecord(
            stage=to_state.value,
            status="completed" if completed_by else "in_progress",
            completed_by=completed_by,
            timestamp=datetime.utcnow().isoformat() + "Z",
            artifacts=artifacts or [],
            notes=notes
        )
        self.status.stage_history.append(asdict(stage_record))
        self.status.current_state = to_state.value
        self.save()
        return True

    def _normalize_decision(self, decision: Any) -> ApprovalDecision:
        """Normalize decision input to ApprovalDecision enum"""
        if isinstance(decision, ApprovalDecision):
            return decision
        if isinstance(decision, str):
            decision_upper = decision.upper().strip()
            try:
                return ApprovalDecision[decision_upper]
            except KeyError:
                valid = [d.name for d in ApprovalDecision]
                raise ValueError(f"Invalid decision '{decision}'. Valid options: {valid}")
        raise TypeError(f"Decision must be ApprovalDecision enum or string, got {type(decision).__name__}")

    def record_approval(self, stage: str, decision: Any, by: str, feedback: str = "", artifact_version: str = ""):
        """Record an approval decision"""
        if not self.status:
            raise ValueError("No project loaded")
        normalized = self._normalize_decision(decision)
        
        # Prevent duplicate approvals for same stage by same actor
        for appr in self.status.approvals:
            if appr["stage"] == stage and appr["by"] == by and appr["decision"] == normalized.value:
                raise ValueError(f"Duplicate approval: {stage} already {normalized.value} by {by}")
        
        approval = ApprovalRecord(
            stage=stage,
            decision=normalized.value,
            by=by,
            timestamp=datetime.utcnow().isoformat() + "Z",
            artifact_version=artifact_version,
            feedback=feedback
        )
        self.status.approvals.append(asdict(approval))
        self.save()

    def get_last_approval(self, stage: str) -> Optional[ApprovalRecord]:
        """Get the last approval for a stage"""
        if not self.status:
            return None
        for appr in reversed(self.status.approvals):
            if appr["stage"] == stage:
                return ApprovalRecord(**appr)
        return None

    def is_stage_approved(self, stage: str) -> bool:
        """Check if stage has been approved"""
        appr = self.get_last_approval(stage)
        return appr is not None and appr.decision == ApprovalDecision.APPROVE.value

    def set_project_spec(self, spec: Dict[str, Any]):
        """Set project specification"""
        if not self.status:
            raise ValueError("No project loaded")
        self.status.project_spec = spec
        self.save()

    def add_error(self, error: str):
        """Add an error to the status"""
        if not self.status:
            raise ValueError("No project loaded")
        self.status.errors.append(error)
        self.save()

    def clear_errors(self):
        """Clear errors"""
        if not self.status:
            raise ValueError("No project loaded")
        self.status.errors = []
        self.save()


def create_project(project_root: str, slug: str, mode: WorkflowMode = WorkflowMode.STEP) -> StateMachine:
    """Factory function to create and initialize a project"""
    project_dir = os.path.join(project_root, "02-videos", slug)
    os.makedirs(project_dir, exist_ok=True)
    sm = StateMachine(project_dir)
    sm.initialize(slug, mode)
    return sm


if __name__ == "__main__":
    # Test
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        sm = create_project(tmpdir, "test-project", WorkflowMode.STEP)
        print(f"Created: {sm.status.slug}")
        print(f"State: {sm.status.current_state}")
        sm.transition(WorkflowState.TOPIC_SELECTION, "agent", ["topics.json"])
        print(f"State: {sm.status.current_state}")
        sm.record_approval("TOPIC_SELECTION", ApprovalDecision.APPROVE, "user")
        print(f"Approved: {sm.is_stage_approved('TOPIC_SELECTION')}")
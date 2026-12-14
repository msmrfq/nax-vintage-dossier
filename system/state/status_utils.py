#!/usr/bin/env python3
"""
Vintage Dossier PRO - Status Utilities
Helper functions for reading/writing STATUS.md and project state.
"""

import os
import json
import re
from datetime import datetime
from typing import Dict, List, Optional, Any
from pathlib import Path


def find_project_root(start_path: str = ".") -> str:
    """Find the project root by looking for AGENTS.md"""
    current = Path(start_path).resolve()
    while current != current.parent:
        if (current / "AGENTS.md").exists():
            return str(current)
        current = current.parent
    raise FileNotFoundError("Project root not found (AGENTS.md missing)")


def get_project_dir(project_root: str, slug: str) -> str:
    """Get the project directory for a slug"""
    return os.path.join(project_root, "02-videos", slug)


def get_status_path(project_dir: str) -> str:
    """Get the STATUS.md path"""
    return os.path.join(project_dir, "STATUS.md")


def get_status_json_path(project_dir: str) -> str:
    """Get the status.json path"""
    return os.path.join(project_dir, "status.json")


def read_status_md(project_dir: str) -> Dict[str, Any]:
    """Read and parse STATUS.md into a dictionary"""
    status_path = get_status_path(project_dir)
    if not os.path.exists(status_path):
        return {}
    
    with open(status_path, 'r') as f:
        content = f.read()
    
    # Simple parsing - extract key-value pairs and tables
    result = {"raw": content}
    
    # Extract current state
    state_match = re.search(r'## Current State: (\w+)', content)
    if state_match:
        result["current_state"] = state_match.group(1)
    
    # Extract mode
    mode_match = re.search(r'## Mode: (\w+)', content)
    if mode_match:
        result["mode"] = mode_match.group(1)
    
    # Extract timestamps
    created_match = re.search(r'## Created: ([\d\-T:Z.]+)', content)
    if created_match:
        result["created_at"] = created_match.group(1)
    
    updated_match = re.search(r'## Updated: ([\d\-T:Z.]+)', content)
    if updated_match:
        result["updated_at"] = updated_match.group(1)
    
    return result


def write_status_md(project_dir: str, status: Dict[str, Any]):
    """Write status dictionary to STATUS.md"""
    status_path = get_status_path(project_dir)
    os.makedirs(project_dir, exist_ok=True)
    
    lines = [
        f"# Project Status: {status.get('slug', 'unknown')}",
        "",
        f"## Current State: {status.get('current_state', 'UNKNOWN')}",
        f"## Mode: {status.get('mode', 'STEP')}",
        f"## Created: {status.get('created_at', datetime.utcnow().isoformat() + 'Z')}",
        f"## Updated: {datetime.utcnow().isoformat() + 'Z'}",
        "",
        "## Stage History",
        "| Stage | Status | Completed By | Timestamp | Artifacts |",
        "|-------|--------|--------------|-----------|-----------|",
    ]
    
    for stage in status.get("stage_history", []):
        artifacts = ", ".join(stage.get("artifacts", []))
        lines.append(f"| {stage.get('stage', '')} | {stage.get('status', '')} | {stage.get('completed_by', '-')} | {stage.get('timestamp', '-')} | {artifacts} |")
    
    lines.append("")
    lines.append("## Approvals")
    lines.append("| Stage | Decision | By | Timestamp | Notes |")
    lines.append("|-------|----------|----|-----------|-------|")
    
    for appr in status.get("approvals", []):
        lines.append(f"| {appr.get('stage', '')} | {appr.get('decision', '')} | {appr.get('by', '')} | {appr.get('timestamp', '')} | {appr.get('feedback', '')} |")
    
    lines.append("")
    if status.get("project_spec"):
        lines.append("## Configuration")
        for k, v in status["project_spec"].items():
            lines.append(f"- **{k}**: {v}")
        lines.append("")
    
    if status.get("errors"):
        lines.append("## Errors")
        for err in status["errors"]:
            lines.append(f"- {err}")
        lines.append("")
    
    lines.append(f"## Render Status: {status.get('render_status', 'pending')}")
    lines.append(f"## QC Status: {status.get('qc_status', 'pending')}")
    if status.get("final_output_path"):
        lines.append(f"## Final Output: {status['final_output_path']}")
    
    with open(status_path, 'w') as f:
        f.write("\n".join(lines))


def read_status_json(project_dir: str) -> Dict[str, Any]:
    """Read status from JSON file"""
    json_path = get_status_json_path(project_dir)
    if os.path.exists(json_path):
        with open(json_path, 'r') as f:
            return json.load(f)
    return {}


def write_status_json(project_dir: str, status: Dict[str, Any]):
    """Write status to JSON file"""
    json_path = get_status_json_path(project_dir)
    os.makedirs(project_dir, exist_ok=True)
    status["updated_at"] = datetime.utcnow().isoformat() + "Z"
    with open(json_path, 'w') as f:
        json.dump(status, f, indent=2)


def load_project_status(project_root: str, slug: str) -> Dict[str, Any]:
    """Load complete project status (JSON preferred, fallback to markdown)"""
    project_dir = get_project_dir(project_root, slug)
    if os.path.exists(get_status_json_path(project_dir)):
        return read_status_json(project_dir)
    elif os.path.exists(get_status_path(project_dir)):
        return read_status_md(project_dir)
    return {}


def save_project_status(project_root: str, slug: str, status: Dict[str, Any]):
    """Save project status to both JSON and markdown"""
    project_dir = get_project_dir(project_root, slug)
    os.makedirs(project_dir, exist_ok=True)
    write_status_json(project_dir, status)
    write_status_md(project_dir, status)


def list_projects(project_root: str) -> List[str]:
    """List all project slugs"""
    videos_dir = os.path.join(project_root, "02-videos")
    if not os.path.exists(videos_dir):
        return []
    return [d for d in os.listdir(videos_dir) 
            if os.path.isdir(os.path.join(videos_dir, d)) and not d.startswith("_")]


def get_ledger_path(project_root: str) -> str:
    """Get the _ledger.md path"""
    return os.path.join(project_root, "02-videos", "_ledger.md")


def read_ledger(project_root: str) -> List[Dict[str, Any]]:
    """Parse _ledger.md into structured data"""
    ledger_path = get_ledger_path(project_root)
    if not os.path.exists(ledger_path):
        return []
    
    with open(ledger_path, 'r') as f:
        content = f.read()
    
    # Simple parsing for the video-level choices table
    videos = []
    in_video_table = False
    for line in content.split('\n'):
        if line.startswith('## Video-level choices'):
            in_video_table = True
            continue
        if in_video_table and line.startswith('|') and not line.startswith('|---'):
            parts = [p.strip() for p in line.split('|')[1:-1]]
            if len(parts) >= 4 and parts[0] not in ['video', '---']:
                videos.append({
                    "video": parts[0],
                    "theme": parts[1],
                    "main_map_style": parts[2],
                    "opener": parts[3],
                    "living_illustrations": parts[4] if len(parts) > 4 else ""
                })
    
    return videos


def check_ledger_conflict(ledger: List[Dict], theme: str, map_style: str, opener: str) -> List[str]:
    """Check if choices conflict with previous videos"""
    conflicts = []
    if not ledger:
        return conflicts
    
    last = ledger[-1]
    if last.get("theme") == theme:
        conflicts.append(f"Theme '{theme}' used in previous video ({last['video']})")
    if last.get("main_map_style") == map_style:
        conflicts.append(f"Main map style '{map_style}' used in previous video ({last['video']})")
    if last.get("opener") == opener:
        conflicts.append(f"Opener '{opener}' used in previous video ({last['video']})")
    
    # Check last 3 for theme
    for entry in ledger[-3:]:
        if entry.get("theme") == theme and entry != last:
            conflicts.append(f"Theme '{theme}' used in recent video ({entry['video']})")
    
    return conflicts


def append_to_ledger(project_root: str, slug: str, theme: str, map_style: str, opener: str, living_illustrations: str):
    """Append a new entry to _ledger.md (chronological: new rows go at the END of the video-level table)."""
    ledger_path = get_ledger_path(project_root)
    
    # Read existing
    if os.path.exists(ledger_path):
        with open(ledger_path, 'r') as f:
            content = f.read()
    else:
        content = "# Anti-template ledger (read before planning; add rows after every final video)\n## Video-level choices (the next video must differ in theme, main map style and opener)\n| video | theme | main map style | opener | living illustrations |\n| --- | --- | --- | --- | --- |\n"
    
    new_row = f"| {slug} | {theme} | {map_style} | {opener} | {living_illustrations} |"
    lines = content.split('\n')
    
    # Find the separator row of the video-level table, then walk past all data rows
    # (stop at the next '##' heading or EOF) so the new row lands after existing entries.
    insert_idx = None
    for i, line in enumerate(lines):
        if line.startswith('| ---') or line.startswith('|---'):
            insert_idx = i + 1
            break
    if insert_idx is None:
        lines.append(new_row)
    else:
        j = insert_idx
        while j < len(lines) and lines[j].startswith('|') and not lines[j].startswith('## '):
            j += 1
        lines.insert(j, new_row)
    
    with open(ledger_path, 'w') as f:
        f.write('\n'.join(lines))


if __name__ == "__main__":
    # Test
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        # Create minimal project structure
        os.makedirs(os.path.join(tmpdir, "02-videos"))
        with open(os.path.join(tmpdir, "AGENTS.md"), 'w') as f:
            f.write("# Test")
        
        # Test ledger
        append_to_ledger(tmpdir, "test-1", "classicSepia", "engraved globe", "flip calendar", "harbour")
        append_to_ledger(tmpdir, "test-2", "noirSteel", "SketchChart", "typed telegram", "night city")
        
        ledger = read_ledger(tmpdir)
        print("Ledger:", ledger)
        
        conflicts = check_ledger_conflict(ledger, "classicSepia", "WarTable", "case-file stamp")
        print("Conflicts for classicSepia:", conflicts)
        
        conflicts = check_ledger_conflict(ledger, "navalNavy", "ReliefChart", "radio dial")
        print("Conflicts for navalNavy:", conflicts)
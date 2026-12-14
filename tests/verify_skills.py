#!/usr/bin/env python3
"""Verify OpenCode V2 skill discovery requirements for all 7 skills.
Checks: SKILL.md exists, frontmatter has name+description, path-derived ID,
no autoinvoke:false, YAML parseable."""
import os, re, sys, json
from pathlib import Path

# Dynamic project root: tests/ lives directly under the repository root.
PROJECT = str(Path(__file__).resolve().parent.parent)
EXPECTED = [
    "dossier-style", "dossier-pipeline", "dossier-voice", "dossier-script",
    "dossier-sound", "dossier-illustration", "dossier-creative-toolkit",
]
ID_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")

def parse_frontmatter(path):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
    m = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.DOTALL)
    if not m:
        return None, text
    fm = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith((" ", "\t")):
            key, _, val = line.partition(":")
            fm[key.strip()] = val.strip()
    return fm, text

results = []
all_ok = True
for skill_id in EXPECTED:
    skill_dir = os.path.join(PROJECT, ".opencode", "skills", skill_id)
    skill_md = os.path.join(skill_dir, "SKILL.md")
    entry = {"id": skill_id, "errors": [], "warnings": []}
    if not os.path.isfile(skill_md):
        entry["errors"].append("SKILL.md missing")
        all_ok = False
        results.append(entry)
        continue
    fm, body = parse_frontmatter(skill_md)
    if fm is None:
        entry["errors"].append("No YAML frontmatter")
        all_ok = False
    else:
        if "name" not in fm:
            entry["warnings"].append("frontmatter name missing (falls back to path ID — OK per docs)")
        if "description" not in fm or not fm.get("description"):
            entry["errors"].append("description missing -> skill will NOT be advertised")
            all_ok = False
        # autoinvoke check
        if fm.get("disable-model-invocation", "").lower() == "true":
            entry["errors"].append("disable-model-invocation: true -> hidden from model")
            all_ok = False
        if "opencode/autoinvoke" in str(fm) and fm.get("metadata.opencode/autoinvoke") == "false":
            entry["errors"].append("opencode/autoinvoke: false -> hidden from model")
            all_ok = False
    # ID pattern
    if not ID_PATTERN.match(skill_id):
        entry["errors"].append(f"ID '{skill_id}' does not match kebab-case pattern")
        all_ok = False
    # dir name == id
    if os.path.basename(skill_dir) != skill_id:
        entry["errors"].append("directory name != ID")
        all_ok = False
    # supporting files referenced in body must exist
    for ref in re.findall(r"`(00-setup/[A-Za-z0-9_\-./]+|02-videos/[A-Za-z0-9_\-./]+|01-assets/[A-Za-z0-9_\-./]+)`", body):
        p = os.path.join(PROJECT, ref)
        if "*" in ref or "<" in ref:
            continue
        if not os.path.exists(p):
            entry["warnings"].append(f"referenced path missing: {ref}")
    entry["description_len"] = len(fm.get("description", "")) if fm else 0
    entry["body_lines"] = body.count("\n")
    results.append(entry)

# Check .claude compatibility source (discovered but overridden by .opencode)
claude_dir = os.path.join(PROJECT, ".claude", "skills")
claude_ids = []
if os.path.isdir(claude_dir):
    for d in sorted(os.listdir(claude_dir)):
        if os.path.isfile(os.path.join(claude_dir, d, "SKILL.md")):
            claude_ids.append(d)

print(json.dumps({
    "opencode_skills": results,
    "claude_compatibility_ids": claude_ids,
    "claude_overridden_by_opencode": all(i in EXPECTED for i in claude_ids),
}, indent=2))

print()
for r in results:
    status = "PASS" if not r["errors"] else "FAIL"
    print(f"[{status}] {r['id']}: desc={r['description_len']}ch, body={r['body_lines']} lines")
    for e in r["errors"]:
        print(f"    ERROR: {e}")
    for w in r["warnings"]:
        print(f"    warn: {w}")

print()
print(f"Claude compatibility skills: {claude_ids} -> overridden by .opencode versions: {all(i in EXPECTED for i in claude_ids)}")
sys.exit(0 if all_ok else 1)

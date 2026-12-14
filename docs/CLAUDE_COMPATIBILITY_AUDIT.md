# VintageDossier PRO Pack - Claude Compatibility Audit

**Date:** 2026-12-11  
**Source:** `C:\Users\Masum Rafique\.config\opencode\skills\VintageDossier-PRO-Pack`  
**Purpose:** Identify every Claude-specific dependency for migration to OpenCode

---

## Classification Legend

| Code | Meaning |
|------|---------|
| **A** | Pure documentation reference (no code change needed) |
| **B** | Agent instruction dependency (workflow logic) |
| **C** | Agent tool dependency (specific tool calls) |
| **D** | External provider dependency (AI services) |
| **E** | Runtime/OS dependency (bash, Linux assumptions) |
| **F** | Production architecture dependency (core engine) |

---

## File-by-File Analysis

### 1. CLAUDE.md (Root Instruction File)

| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 1 | `# CLAUDE.md: Vintage Dossier PRO pack` | A | Rename to `AGENTS.md` |
| 2 | `You are the production team...` | B | Rewrite for generic AI agent |
| 3 | `MASTER-PROMPT.md is the main guide` | A | Keep reference |
| 4 | `bash 00-setup/setup.sh` | E | Support PowerShell on Windows |
| 5 | `STEP mode by default...` | B | Implement as workflow state |
| 6 | `Voiceover: the viewer either sends their own recording or asks you to make it with the platform's voice feature` | D | Abstract TTS capability |
| 7 | `Stage 7: list the real-people photos needed...` | B | Keep workflow, persist state |
| 8 | `When the viewer types "start": build the whole video` | B | Implement approval gate |
| 9 | `Keep 02-videos/<slug>/STATUS.md updated` | B | Persistent state file |
| 10 | `never claim a step was done if it was not` | B | Enforce via state validation |
| 11 | `Quality bar = 02-videos/_example-falklands-1982/` | A | Keep reference |
| 12 | `Every video: its own theme...` | F | Core production rule |
| 13 | `Give the script in the chat as plain paragraphs` | B | Output format |
| 14 | `Reply in the viewer's language...` | B | Localization |
| 15 | `Skills: dossier-script...` | C | Migrate skill system |

---

### 2. MASTER-PROMPT.md (Production Orchestration)

#### Section 0: STARTUP
| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 15 | `Read this file, CLAUDE.md, every .claude/skills/*/SKILL.md...` | B | Update paths to .opencode/skills/ |
| 17 | `Run bash 00-setup/setup.sh` | E | Cross-platform setup |
| 18 | `Open 99-exports/selftest.jpg` | B | Agent must verify visually |
| 19 | `build a FRESH premium SFX library...` | D | Abstract AI SFX capability |
| 22 | `Reply in the viewer's language...` | B | Keep |

#### Section 1: MODES + STAGE GATE
| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 25 | `STEP mode (default): exactly ONE stage per reply...` | B | Workflow state machine |
| 27 | `AUTO mode: if the viewer says "auto"...` | B | Workflow mode flag |
| 32 | `Memory: after every step update STATUS.md...` | B | Persistent state |
| 47-51 | Stage 1: Topics format | F | Keep production format |
| 53-56 | Stage 2: Research requirements | F | Keep production requirements |
| 58-60 | Stage 3: Length menu + render estimate | F | Keep, use actual benchmarks |
| 62-72 | Stage 4: Script rules | F | Keep production quality rules |
| 74-85 | Stage 5: Storyboard + variety rules | F | Keep production rules |
| 87-92 | Stage 5 voiceover handoff | B | Output format for agent |
| 94-103 | Stage 6: Voiceover handling | D | Abstract TTS, keep workflow |
| 105-118 | Stage 7: Material check | B | Persist checklist in state |
| 120-126 | Stage 8: Build (after "start") | B | Approval gate + full pipeline |
| 128-130 | Stage 9: Revisions | B | Revision tracking |

#### Section 2: RULES (Production Constants)
| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 134-146 | Technical specs, voice clock, motion, editing, hygiene, palette, honesty, IP | F | **PRESERVE EXACTLY** - Core production DNA |

#### Section 3: STYLE BIBLE
| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 148-154 | Visual style summary | F | **PRESERVE** - Reference for skills |

#### Section 4: SOUND BIBLE
| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 156-160 | Audio rules | F | **PRESERVE** - Reference for skills |

#### Section 5: FILES & COMMANDS
| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 162-167 | Engine paths, tools paths | E | Update for cross-platform |

#### Section 6: QA CHECKLIST
| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 169-173 | Pre-delivery verification | F | **PRESERVE** - Quality gates |

#### Section 7: TECHNIQUE LADDER
| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 175-177 | Stack: Remotion, d3-geo, numpy/scipy, rubberband, ffmpeg | F | **PRESERVE** - Tech stack |

#### Section 8: TROUBLESHOOTING
| Line | Content | Classification | Required Change |
|------|---------|----------------|-----------------|
| 179-185 | Common issues | F | **PRESERVE** - Operational knowledge |

---

### 3. START-HERE.md (User Guide)

| Section | Classification | Required Change |
|---------|----------------|-----------------|
| "Open a new **Claude Code** chat" | A | Update to "Open in OpenCode" |
| "Attach this zip" | A | Update to project workflow |
| "Type: 'Read MASTER-PROMPT.md and start.'" | B | Update command syntax |
| Cloud environment references | E | Remove cloud assumptions |
| "Claude cannot hear audio" | D | Abstract: "Agent cannot hear audio" |

---

### 4. Skills Analysis (7 Skills in .claude/skills/)

#### dossier-style (5849 bytes)
| Reference | Classification | Change |
|-----------|----------------|--------|
| "Claude" mentions | A | Update to "the agent" |
| Tool calls | C | None (pure reference skill) |
| Quality standards | F | **PRESERVE** |

#### dossier-pipeline (4402 bytes)
| Reference | Classification | Change |
|-----------|----------------|--------|
| `bash` commands | E | Document as shell commands |
| Platform AI sound generator | D | Abstract capability |
| `npx tsc -p .` | E | Cross-platform command |

#### dossier-voice (3941 bytes)
| Reference | Classification | Change |
|-----------|----------------|--------|
| "Claude" (multiple) | A | Update to "the agent" |
| "platform's voice feature (e.g. Abacus voice / ElevenLabs)" | D | Abstract TTS capability |
| "Claude gives an estimate at Stage 3" | A | Update agent reference |

#### dossier-script (3127 bytes)
| Reference | Classification | Change |
|-----------|----------------|--------|
| "Claude builds all visuals" | A | Update to "the agent builds" |
| "Web search 4-8 times" | D | Abstract research capability |

#### dossier-sound (3700 bytes)
| Reference | Classification | Change |
|-----------|----------------|--------|
| "Claude" (once) | A | Update |
| "chat/platform has an AI sound-effect generator" | D | Abstract capability |
| "viewer may also send a zip" | B | Keep workflow |

#### dossier-illustration (4373 bytes)
| Reference | Classification | Change |
|-----------|----------------|--------|
| "the viewer called..." | A | Keep as user feedback quote |
| "Future videos must use MORE of this" | F | **PRESERVE** - Quality mandate |

#### dossier-creative-toolkit (5194 bytes)
| Reference | Classification | Change |
|-----------|----------------|--------|
| "Claude" (none found) | - | Clean |
| Component catalog | F | **PRESERVE** - Technical reference |

---

### 5. Setup & Tools (00-setup/)

#### setup.sh (3508 bytes) - **CRITICAL: Bash-only**
| Line | Command | Classification | Windows Equivalent Needed |
|------|---------|----------------|---------------------------|
| 8-9 | `apt-get` / `brew` install | E | `winget` / `choco` / manual |
| 10 | `command -v` checks | E | `where` / `Get-Command` |
| 14 | `pip install --break-system-packages` | E | Standard pip |
| 19 | `npm install` | E | Same (cross-platform) |
| 21-22 | Python scripts | E | Same (cross-platform) |
| 24-25 | `bash fetch_geo.sh` | E | PowerShell equivalent |
| 27 | `bash env_report.sh` | E | PowerShell equivalent |
| 29 | `npx tsc -p .` | E | Same |
| 30 | `npx remotion still` | E | Same |
| 32 | `npx remotion render` | E | Same |
| 33 | `nproc` for concurrency | E | `(Get-ComputerInfo).CsProcessors.Count` |

#### Python Tools - Mostly Cross-Platform
| Tool | Platform Issues | Fix |
|------|-----------------|-----|
| `make_textures.py` | None | ✅ |
| `make_textures_pro.py` | None | ✅ |
| `make_sfx_studio.py` | None | ✅ |
| `import_sfx.py` | `ffmpeg` path | Use `shutil.which()` |
| `fetch_geo.sh` | Bash script | Rewrite in Python |
| `fetch_basemap.sh` | Bash script | Rewrite in Python |
| `make_geo.py` | None | ✅ |
| `make_map.py` | None | ✅ |
| `mix_studio.py` | `ffmpeg`, `rubberband` paths | Use `shutil.which()` |
| `mux.sh` | Bash script | Rewrite in Python or keep with Git Bash |
| `render_long.sh` | Bash, `nproc` | Rewrite in Python |
| `stills.mjs` | Node script | ✅ Cross-platform |
| `contact_sheets.py` | None | ✅ |
| `bench_render.sh` | Bash, `nproc`, `bc` | Rewrite in Python |
| `env_report.sh` | Bash, `nproc`, `free`, `df`, `nvidia-smi` | Rewrite in Python |
| `voice/trim.py` | `ffmpeg`, `ffprobe` | Use `shutil.which()` |
| `voice/align.py` | `ffmpeg`, pocketsphinx | Use `shutil.which()` |
| `voice/warp_to_timeline.py` | `ffmpeg`, `rubberband` | Use `shutil.which()` |

#### Engine Config - Cross-Platform
| File | Status |
|------|--------|
| `package.json` | ✅ |
| `tsconfig.json` | ✅ |
| `remotion.config.ts` | ⚠️ Hardcoded `/opt/pw-browsers` path |
| `src/index.ts` | ✅ |
| `src/Root.tsx` | ✅ |
| `src/styles/dossier/*.tsx` | ✅ |
| `src/videos/_example-falklands-1982/*.tsx` | ✅ |

---

### 6. Reference Project (02-videos/_example-falklands-1982/)

| File | Status | Notes |
|------|--------|-------|
| `script.txt` | ✅ | Plain text |
| `script_spoken.txt` | ✅ | Plain text |
| `spoken.json` | ✅ | JSON |
| `words.json` | ✅ | JSON |
| `words_demo_voice.json` | ✅ | JSON |
| `credits.txt` | ✅ | Plain text |
| `contact_sheet.jpg` | ✅ | Binary |
| `README.md` | ⚠️ | References "Claude Code" |
| `reference/*.mp4` | ✅ | Binary |
| `reference/screens/*.jpg` | ✅ | Binary |
| `reference/study/*.jpg` | ✅ | Binary |
| `reference/REFERENCE.md` | ⚠️ | References "Claude" |

---

## Summary: Migration Scope

### Must Change (Blocking)
1. **CLAUDE.md → AGENTS.md** - Complete rewrite for OpenCode
2. **MASTER-PROMPT.md** - Update all "Claude" references, add state machine
3. **START-HERE.md** - Update for OpenCode workflow
4. **setup.sh → setup.ps1** - PowerShell setup for Windows
5. **All bash tools → Python/PowerShell** - Cross-platform execution
6. **Skill paths** - `.claude/skills/` → `.opencode/skills/`
7. **remotion.config.ts** - Remove hardcoded Chromium path

### Should Change (Quality)
1. **package-lock.json** - Commit for reproducibility
2. **requirements.txt** - Pin Python versions
3. **Reference docs** - Update "Claude" to "agent"
4. **ENV-REPORT** - Cross-platform environment detection

### Preserve Exactly (Production DNA)
1. **All style rules** (MASTER-PROMPT Sections 2-4)
2. **All component code** (kit.tsx, pro.tsx, anim.tsx, env.tsx, variety.tsx)
3. **All Python tool logic** (mix_studio.py, make_sfx_studio.py, etc.)
4. **Falklands reference** - Quality benchmark unchanged
5. **Timeline format** - words.json, timeline.json structure
6. **Render pipeline** - Remotion → FFmpeg → mix_studio → mux

---

## Risk Assessment

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Remotion config breaks on Windows | Medium | High | Test Chromium detection |
| pocketsphinx install fails on Windows | High | Medium | Document fallback |
| rubberband not available on Windows | Medium | Low | Warn only (re-voicing optional) |
| Path separator bugs | Medium | Medium | Use `pathlib` everywhere |
| AI capability detection | Medium | Medium | Explicit capability checks |
| State persistence complexity | Low | High | JSON state files + validation |

---

## Recommended Migration Order

1. **Phase A** - Complete audit (this document) ✅
2. **Phase B** - OpenCode architecture design
3. **Phase C** - Model-independent contracts (JSON schemas)
4. **Phase D** - Nine-stage workflow implementation
5. **Phase E** - State management + approval system
6. **Phase F** - Windows tooling (setup.ps1, Python tools)
7. **Phase G** - Remotion engine integration verification
8. **Phase H** - Sound/voice pipeline verification
9. **Phase I** - Research/factual integrity system
10. **Phase J** - Testing & QA (end-to-end render)
11. **Phase K** - Security & reliability
12. **Phase L** - Documentation & delivery
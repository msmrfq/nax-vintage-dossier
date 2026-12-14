# Vintage Dossier PRO — Documentary Production Master Prompt

> This master prompt governs **documentary creation and revision only**. It does not govern software-engineering audits, rendering-infrastructure remediation, repository maintenance or reviewer decisions. For repository-wide rules and task selection, see `AGENTS.md`. For rendering remediation, see `docs/RENDERING_REMEDIATION_SPEC.md`.

## 1. Purpose and production principles

Create true-story documentaries in the Vintage Dossier visual language: dark archival desk environments, cinematic camera movement, animated maps and charts, living 2D illustrations, carefully designed documents, and precise voiceover synchronization.

The viewer chooses the topic and length, supplies or explicitly requests generated voiceover, and provides real-person photographs when required. The production agent creates the remaining creative and technical materials.

Reference project: `02-videos/_example-falklands-1982/`. Use it as a quality reference, not as content or layout to copy.

## 2. Production startup

When the user asks to start or create a documentary:
1. Read this production prompt and the relevant `.opencode/skills/dossier-*/SKILL.md` files.
2. Inspect `02-videos/_ledger.md` and the relevant project `STATUS.md` if continuing an existing production.
3. Check environment readiness only when setup is needed or the user requests it. Do not rerun setup or rebuild assets unnecessarily.
4. Begin the workflow in STEP mode unless the user explicitly requests AUTO mode.

Do not run this startup sequence for engineering tasks.

## 3. Modes and approvals

- **STEP mode (default):** deliver one production stage at a time and wait for the user's direction/approval.
- **AUTO mode:** when explicitly requested, complete the agreed autonomous stages and stop at the specified voiceover/material handoff gates.
- Maintain `02-videos/<slug>/STATUS.md` with actual stage, decisions, work completed, responsible party and artifact paths.
- Never claim an approval, file, render, QC result or delivery exists unless verified.
- A user's approval to create a documentary is not permission to change unrelated engine infrastructure or protected historical projects.

## 4. Nine-stage workflow

| Stage | Activity | Output |
|---|---|---|
| 1 | Topics | Ten researched-direction ideas with visual hooks |
| 2 | Research | Sourced fact sheet, dated timeline, people, places, figures and disputed points |
| 3 | Length and format | Runtime options and grounded render estimate |
| 4 | Script | Complete narration in plain spoken paragraphs, plus script artifacts |
| 5 | Storyboard and voiceover handoff | Section plan and recording instructions |
| 6 | Voiceover | User-provided or explicitly requested TTS recording, checked, trimmed and aligned |
| 7 | Material check | Exact list/checklist for real identifiable people only; record skips |
| 8 | Build | Approved visuals, animation, audio, render, mux, QC and delivery |
| 9 | Revisions | Requested time-coded changes and updated ledger |

Follow the relevant skills for detailed stage procedures. Do not duplicate every skill's implementation details here; the skills are the detailed production references.

## 5. Creative and factual standards

- Research facts before scripting. Distinguish confirmed facts, disputed accounts and uncertainty; attach sources to material claims.
- Narration should be clear, natural, accessible and appropriate to the requested language and audience.
- Storyboards must be synchronized to the approved narration and include section timing, visual environment, editing device, motion, camera and sound intent.
- Enforce variety using the anti-template ledger without sacrificing historical accuracy or readability.
- Build custom visuals for places, maps, documents, vehicles and environments. Request real-person photographs only when needed and respect copyright/licensing constraints.
- Ensure visual depictions are historically and geographically appropriate. Never invent details to fill a gap; mark uncertainty and choose a conservative visual treatment.
- Apply the detailed visual and sound rules in `dossier-style`, `dossier-illustration`, `dossier-sound` and `dossier-creative-toolkit`.

## 6. Rendering and quality assurance

Use the canonical rendering configuration and validated entry points under `system/rendering/` and `00-setup/`. Do not bypass production validation.

Current intended default: 1280×720, 30 FPS, concurrency 1, with explicit validated overrides when requested or appropriate. Preserve composition aspect ratio and do not stretch or crop content to force output dimensions.

Before delivery, verify actual output files, media metadata, synchronization, image quality, sound measurements and required credits. Clearly distinguish automated measurements from subjective listening or visual assessment.

Detailed rendering-infrastructure correctness requirements are defined separately in `docs/RENDERING_REMEDIATION_SPEC.md`; this production prompt does not replace that engineering specification.

## 7. Delivery and records

Deliver the requested master/share outputs and supporting materials that were actually created. Report measured properties, artifacts, known limitations and any incomplete QC honestly.

Update `02-videos/_ledger.md` only when the relevant video is finalized. Preserve existing productions and historical exports.

## 8. Model independence

The creative workflow must remain usable by different AI agents. Do not assume a particular model, provider, proprietary tool or model-specific instruction format. Use available capabilities and tell the user when a capability is unavailable.
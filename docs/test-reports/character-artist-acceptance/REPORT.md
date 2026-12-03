# Character Artist v3 — user acceptance recorded

## Decision recorded
User approved v3 **only as Concept Art / Character Design**, with conditions. Artifacts preserved: images and `spec/character-bible.md` are approved conceptual references. GDD v5 and Art Direction v6 unchanged (`78b7432f…`, `1f4c0d5b…`). Archives, versions and Workflow history preserved. Rejected `trio-group.png` remains excluded.

## Fixes applied before approval
- SVG Persian labels replaced with REAL RTL-shaped PNG labels rendered by `pango-view` (verified rendering); no character design changes.
- `core/workflow.py`: additive `amend_artifact_hash()` records a formatting-only SHA amendment in history without creating a new version (14/14 workflow tests pass).
- v3 SVG SHA amended from `83158242…` to `daefead781e9b7d697e43f8e0db988a18b4a3150d1a826b682b4b57536977be7`; XML valid.
- v3 approved via `workflow.approve` with `ap-user-character-artist-v3-concept`.

## Limitations registered
`spec/project-limitations.md`: no Reference Image support, no 3D model, no animation-ready Unity asset; images are not final models/animations. `spec/environment-stage-prep.md` records the next stage brief.

## Workflow after approval
`wf-2cb419bb6cf3`: `s04-character` **APPROVED v3**, `s05-environment` is the next **PENDING** stage, state `RUNNING`, rev **78**. **Environment Artist was NOT executed.** A separate user approval is required.

## Validation
Core 228/228, focused tests 26/26, SVG XML valid, usage entries 8 / total cost 0.0 USD, Health 200. HEAD `3878db2`, 0 commits, uncommitted **144** (this report).

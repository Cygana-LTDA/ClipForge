---
name: clipforge-clip-producer
description: Promote reviewed ClipForge candidates into draft clips and optionally render their MP4 files through the local API. Use when the user asks to create cuts from imported candidates or render those cuts; do not select moments, import candidate JSON, alter timestamps, or delete project data.
---

# ClipForge clip producer

Turn persisted candidates into ClipForge `Clip` records without browser automation or direct database writes. Promotion and rendering are separate mutations and require separate user intent.

## Workflow

1. Require a project ID. Candidate selection and import must already be complete; use the corresponding skills first when they are not.
2. Run a dry-run for either all eligible candidates or an explicit candidate list:

   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-clip-producer/scripts/produce_clips.py --project-id "<project-id>" --all-eligible
   ```

   Or repeat `--candidate-id <id>` for a subset. Add `--analysis-id <id>` when the user identifies a historical batch; otherwise the script uses the newest batch containing candidates.
3. Report the selected analysis, candidate titles and intervals, candidates skipped as ineligible, and already-promoted cuts. The script never changes editorial boundaries.
4. Promote only when the current request explicitly authorizes creating the cuts. “Crie todos/todas” authorizes approval and promotion of every item listed by the `--all-eligible` dry-run. It does not authorize rendering.
5. Promotion uses subtitles by default. Honor an explicit request without subtitles with `--no-subtitles`. Run once with `--apply`:

   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-clip-producer/scripts/produce_clips.py --project-id "<project-id>" --all-eligible --apply
   ```

6. Render only when the user explicitly asks to render/export the cuts. Add `--render --wait` to the authorized apply command. Rendering may be slow and is not implied by “criar cortes”.
7. Report every created or existing clip ID, every skipped candidate, and any failure. If one mutation fails, the script stops and reports the partial result; do not conceal or automatically repair it.

## Eligibility and boundaries

- `--all-eligible` includes candidates from the chosen batch that belong to the current transcript, are deduplication-kept, are ranked `selected` or `not_selected`, are not human-rejected, and have not already been promoted.
- Approval preserves the candidate's current start/end values, then promotion calls `POST /api/candidates/{id}/promote`.
- Already-promoted candidates are reported but never duplicated. Stale, suppressed, ranking-rejected, and human-rejected candidates remain untouched.
- Do not create clips directly from timestamps, modify candidate reviews beyond the approval required for promotion, or promote candidates from a different project/batch.
- Do not render, cancel jobs, delete, or edit clips unless the user separately requests that action.

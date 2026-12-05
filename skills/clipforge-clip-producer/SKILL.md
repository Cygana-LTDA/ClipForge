---
name: clipforge-clip-producer
description: Create and automatically render ClipForge cuts through the local API from reviewed candidates or user-specified timestamps, including batches, animated caption presets, word highlights, motion graphics, and custom caption styling. Use when the user asks to create, approve, render, export, or restyle ClipForge clips; do not choose editorial moments without supplied candidates or intervals, import candidate JSON, alter the source transcript, or delete project data.
---

# ClipForge clip producer

Operate ClipForge through its local API and the deterministic helper script. Never write directly to SQLite or reproduce the FFmpeg/ASS pipeline outside ClipForge.

Creating or approving a cut now enqueues its render automatically. Do not ask for a second render confirmation. A saved edit revision also enqueues a replacement render; obsolete revisions must not replace the current output.

For finishing, composed previews, QC, perception alerts or export of a project sequence, use the [editorial editing skill](../clipforge-editorial-editing/SKILL.md). The sequence can reference a saved cut revision by ID. Use the workflow below to export an individual cut.

## Workflow

1. Confirm that `GET http://127.0.0.1:5187/api/health` is healthy. Start the repository with `scripts/start.ps1` only when the user asked to operate the local system and it is not running.
2. Resolve the intended project from `GET /api/projects`. Use an explicit project ID/name when supplied; if multiple projects are plausible, report them and ask which one.
3. Choose the source mode:
   - **Reviewed candidates:** use `--all-eligible` or repeat `--candidate-id`, optionally fixing a historical `--analysis-id`.
   - **Explicit intervals:** repeat `--clip "START|END|TITLE"`. Omit the title after the second `|` to derive it from the transcript.
4. Run the helper without `--apply` first. Report the project, selected batch when applicable, intervals, eligibility/skips, caption style, and expected mutations.
5. Run the same command with `--apply` only when the current request authorizes creating/approving the listed cuts. Add `--wait` when the user wants the completed MP4 in this turn.
6. Report clip numbers, IDs, titles, final states, failures, and the output folder. A failed item may be retried; do not conceal partial results.

The helper supplies a deterministic request ID for explicit batches. Successful items are persisted and enqueued one at a time, so a later preparation failure does not discard earlier clips and rendering may overlap the remaining preparation.

## Commands

Reviewed candidates:

```powershell
& .venv\Scripts\python.exe skills/clipforge-clip-producer/scripts/produce_clips.py --project-id "<project-id>" --all-eligible --caption-style gaming
& .venv\Scripts\python.exe skills/clipforge-clip-producer/scripts/produce_clips.py --project-id "<project-id>" --all-eligible --caption-style gaming --apply --wait
```

Explicit interval or batch:

```powershell
& .venv\Scripts\python.exe skills/clipforge-clip-producer/scripts/produce_clips.py --project-id "<project-id>" --clip "12.5|39.8|Título opcional" --clip "85|112|Segundo corte" --caption-style tiktok
& .venv\Scripts\python.exe skills/clipforge-clip-producer/scripts/produce_clips.py --project-id "<project-id>" --clip "12.5|39.8|Título opcional" --clip "85|112|Segundo corte" --caption-style tiktok --apply --wait
```

Personalized captions:

```powershell
& .venv\Scripts\python.exe skills/clipforge-clip-producer/scripts/produce_clips.py --project-id "<project-id>" --clip "12.5|39.8|Título" --caption-style custom --font-name "Montserrat" --text-color "#FFFFFF" --highlight-color "#39FF88" --font-size 72 --position center --apply --wait
```

Use `--no-subtitles` only when explicitly requested. Motion graphics remain enabled even without captions.

## Candidate eligibility

- The default candidate set is current-transcript, deduplication-kept, ranked `selected` or `not_selected`, not human-rejected, and not already promoted.
- `--approve-pending` is allowed only with an explicit `--analysis-id` from `gpt-file-import`. It adds otherwise eligible `pending` candidates because the user explicitly approved that batch; it never rewrites `rankingState`.
- Preserve candidate boundaries. Approval uses the current start/end values and the API performs promotion idempotently.
- Already-promoted, stale, suppressed, ranking-rejected, ranking-suppressed, or human-rejected candidates are reported and left untouched.

## Rendering and outputs

- The API generates numbered clips, transcript-derived metadata when needed, animated ASS captions, word highlighting, the numbered badge/title, and progress motion graphics.
- A render is complete only after MP4 stream, duration, resolution, FPS, codec, caption artifact, and requested style validation. Job reports include queue, preparation, render, and validation timings.
- Final MP4 files belong in `Clips\{Project Name}\{Number} - {Title}.mp4`.
- Downloaded source videos belong in `Clips\Originais`; treat them as inputs, never as completed clip outputs.
- Available styles are `karaoke`, `minimal`, `tiktok`, `gaming`, `mrbeast`, `clean`, and `custom`.
- For style behavior and customization constraints, read [references/caption-styles.md](references/caption-styles.md).
- For endpoint contracts or when changing the helper, read [references/api.md](references/api.md).

## Boundaries

- Do not infer moments from raw media. Require reviewed candidates or intervals explicitly supplied by the user.
- A dry-run is read-only. `--apply` is the mutation boundary.
- Creation implies automatic rendering because this is ClipForge product behavior; it does not authorize publication, upload, deletion, or external sharing.
- Never modify transcript JSON, candidate timestamps, ranking fields, source video, or project authorization metadata.

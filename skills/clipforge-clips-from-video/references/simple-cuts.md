# Simple cuts

Many cuts at once, each a single interval showing the whole picture, with one look for all. For split screen, a followed person or joined moments, use [composed-clip.md](composed-clip.md).

Contents: [What happens by itself](#what-happens-by-itself) · [Appearance is the user's choice](#appearance-is-the-users-choice) · [Workflow](#workflow) · [Commands](#commands) · [Without the helper](#without-the-helper) · [Candidate eligibility](#candidate-eligibility) · [Rendering and outputs](#rendering-and-outputs) · [Boundaries](#boundaries)

Use the local API and the helper. Never reproduce the FFmpeg/ASS pipeline outside ClipForge.

## What happens by itself

Creating or approving a cut now enqueues its render automatically. Do not ask for a second render confirmation. A saved edit revision also enqueues a replacement render; obsolete revisions must not replace the current output.

For finishing, composed previews, QC, perception alerts or export of a project sequence, use the [editorial editing Skill](../../clipforge-editorial-editing/SKILL.md). The sequence can reference a saved cut revision by ID. To change a cut that exists, see [editor-do-corte.md](editor-do-corte.md).

## Appearance is the user's choice

Caption style, background, numbered badge, on-screen title and progress bar belong to the channel. Before the first batch, read the channel file; without an approved style for cuts, build one with the user through the [shared step](../../../canais/README.md). The small test here is one short cut. A request that only fixes timestamps keeps the look already approved, or asks one question when there is none.

What each choice accepts is in [caption-styles.md](caption-styles.md). A cut created without a choice keeps the old look: `karaoke` captions, badge, animated title and bar. Say so before `--apply`, so nobody receives it by surprise.

## Workflow

1. Confirm that `GET http://127.0.0.1:5187/api/health` is healthy. Start the repository with `scripts/start.ps1` only when the user asked to operate the local system and it is not running.
2. Resolve the intended project from `GET /api/projects`. Use an explicit project ID/name when supplied; if multiple projects are plausible, report them and ask which one.
3. Choose the source mode:
   - **Reviewed candidates:** use `--all-eligible` or repeat `--candidate-id`, optionally fixing a historical `--analysis-id`.
   - **Explicit intervals:** repeat `--clip "START|END|TITLE"`. Omit the title after the second `|` to derive it from the transcript.
4. Run the helper without `--apply` first. Report the project, selected batch when applicable, intervals, eligibility/skips, appearance, and expected mutations.
5. Run the same command with `--apply` only when the current request authorizes creating/approving the listed cuts. Add `--wait` when the user wants the completed MP4 in this turn.
6. Report clip numbers, IDs, titles, final states, failures, and the output folder. A failed item may be retried; do not conceal partial results.

The helper supplies a deterministic request ID for explicit batches. Successful items are persisted and enqueued one at a time, so a later preparation failure does not discard earlier clips and rendering may overlap the remaining preparation.

## Commands

Reviewed candidates:

```powershell
& .venv\Scripts\python.exe skills/clipforge-clips-from-video/scripts/produce_clips.py --project-id "<project-id>" --all-eligible --caption-style gaming
& .venv\Scripts\python.exe skills/clipforge-clips-from-video/scripts/produce_clips.py --project-id "<project-id>" --all-eligible --caption-style gaming --apply --wait
```

Explicit interval or batch:

```powershell
& .venv\Scripts\python.exe skills/clipforge-clips-from-video/scripts/produce_clips.py --project-id "<project-id>" --clip "12.5|39.8|Título opcional" --clip "85|112|Segundo corte" --caption-style tiktok
& .venv\Scripts\python.exe skills/clipforge-clips-from-video/scripts/produce_clips.py --project-id "<project-id>" --clip "12.5|39.8|Título opcional" --clip "85|112|Segundo corte" --caption-style tiktok --apply --wait
```

Personalized captions:

```powershell
& .venv\Scripts\python.exe skills/clipforge-clips-from-video/scripts/produce_clips.py --project-id "<project-id>" --clip "12.5|39.8|Título" --caption-style custom --font-name "Montserrat" --text-color "#FFFFFF" --highlight-color "#39FF88" --font-size 72 --position center --apply --wait
```

Background, badge, title and bar, each one optional and sent only when given:

```powershell
& .venv\Scripts\python.exe skills/clipforge-clips-from-video/scripts/produce_clips.py --project-id "<project-id>" --clip "12.5|39.8|Título" --background full-screen --no-number --no-title --no-progress
```

The styles above are examples of syntax, not suggestions. Use `--no-subtitles` when the chosen style has no captions; it removes only the captions, never the badge, the title or the bar.

## Without the helper

The helper covers the normal work. To call the API yourself, or to change the helper, [look the route up](../../rotas-da-api.md) with `^/api/candidates` and `^/api/projects/.*clips`; its types give every field. What the route does not say:

- Approving a candidate and creating a cut are the same mutation as `--apply`: show the plan and have the authorization first.
- `POST /projects/{projectId}/clips/batch` takes a `requestId` of yours. Keep it and send the same one again when the answer is lost; a new one makes the cuts twice.
- Read `failures` too: a batch is accepted even when some items failed. Follow each item of `jobs` by its ID.
- `captionStyle` and `appearance` left out mean the old look, not «no style». Send what the user chose; the accepted values are in [caption-styles.md](caption-styles.md).

## Candidate eligibility

- The default candidate set is current-transcript, deduplication-kept, ranked `selected` or `not_selected`, not human-rejected, and not already promoted.
- `--approve-pending` is allowed only with an explicit `--analysis-id` from `gpt-file-import`. It adds otherwise eligible `pending` candidates because the user explicitly approved that batch; it never rewrites `rankingState`.
- Preserve candidate boundaries. Approval uses the current start/end values and the API performs promotion idempotently.
- Already-promoted, stale, suppressed, ranking-rejected, ranking-suppressed, or human-rejected candidates are reported and left untouched.

## Rendering and outputs

- The API generates numbered clips, transcript-derived metadata when needed, ASS captions, and the background, badge, title and progress bar when the cut has them.
- A render is complete only after MP4 stream, duration, resolution, FPS, codec, caption artifact, and requested style validation. Job reports include queue, preparation, render, and validation timings.
- Final MP4 files belong in `Clips\{Project Name}\{Number} - {Title}.mp4`.
- Downloaded source videos belong in `Clips\Originais`; treat them as inputs, never as completed clip outputs.
- Available styles are `karaoke`, `minimal`, `tiktok`, `gaming`, `mrbeast`, `clean`, and `custom`.
- For style behavior and customization constraints, read [caption-styles.md](caption-styles.md).

## Boundaries

- Do not infer moments from raw media. Require reviewed candidates or moments supplied by the user.
- A loose time («aos 02:10») is a moment, not yet an interval. When the recording allows both, ask whether it is mm:ss or hh:mm. Then propose a start and an end at the edges of the speech around it, with the words that open and close it, and use them once the user accepts.
- A dry-run is read-only. `--apply` is the mutation boundary.
- Creation implies automatic rendering because this is ClipForge product behavior; it does not authorize publication, upload, deletion, or external sharing.
- Never modify transcript JSON, candidate timestamps, ranking fields, source video, or project authorization metadata.

# From a video to finished clips

Contents: [Order](#order) · [Resume ledger](#resume-ledger) · [Recovery](#recovery) · [Stages](#stages) · [Files and validation](#files-and-validation) · [Final report](#final-report)

From an authorized source to checked MP4 files. Resume valid existing work instead of restarting completed stages. The local API base is `http://127.0.0.1:5187/api`.

## Order

1. Resolve the project and inspect its transcript, analyses, active jobs, clips and terminal failures. Build the ledger below from what the API shows; never create a duplicate after a restart or an uncertain response. The source may be a file or a link ([baixar-por-link.md](baixar-por-link.md)).
2. Without a current transcript, start one transcription and wait for its terminal state. ClipForge owns the audio cache (lossless, mono, 16 kHz) and the scheduling; do not extract audio outside it.
3. Export the official `clipforge.analysis-package` only after the transcription succeeds. Save it as an audit artifact, verify project, revision and hash, and select ([selection.md](selection.md)): complete chronological coverage, then global consolidation.
4. Import in dry-run mode, then apply the same file when the request authorizes it ([import.md](import.md)). Record the analysis ID and every accepted or rejected item.
5. Produce the clips in the kind the user chose (below). Preserve transcript revision, source identity, word indexes, content hash and import provenance across stages.
6. Wait until every requested clip reaches a terminal state. `completed` is success only because the render validation passed. Cross-check the files on disk.

Keep the configured Whisper model, decoding and render quality unless the user asks for another profile. Speed comes from cache, resume and overlapping stages, never from lower quality.

Stop when all requested outputs are validated, when the user cancels, or when a non-transient failure needs an authority or information nobody gave.

## Resume ledger

Record the observable result of each stage before mutating anything:

| Stage | Evidence | Resume rule |
|---|---|---|
| Runtime | `GET /health` | Start `scripts/start.ps1` only when local operation is requested and health is unavailable. |
| Project | `GET /projects` and `GET /projects/{id}` | Resolve an explicit ID/name. Ask only when multiple projects remain plausible. |
| Active work | `GET /projects/{id}/jobs/active` and known `GET /jobs/{jobId}` responses | Follow an existing queued/running job; do not create a duplicate. |
| Transcript | project transcript state and `GET /projects/{id}/transcript` | Reuse the current promoted revision. Start `POST /projects/{id}/transcribe` only when missing or explicitly retranscribing. |
| Analysis package | `GET /projects/{id}/analysis-package` | Export after transcript completion and preserve the returned identity/hash unchanged. |
| Candidate import | `GET /projects/{id}/analyses` | Reuse the matching imported batch; the importer reports idempotent re-imports. |
| Simple cuts | `GET /projects/{id}/clips` | Reuse completed/promoted items and follow queued/rendering jobs. |
| Composed clips | `GET /projects/{id}/sequence` and the saved documents | The same document returns the same version. Export again only what has no confirmed MP4. |

Job terminal states are `completed`, `failed`, and `cancelled`. Poll at a measured interval and report state changes rather than emitting unchanged snapshots.

## Recovery

- After a reboot, query project and job state first. ClipForge recovers running jobs; do not submit a second one because the client lost its connection.
- Before retrying a mutation, establish whether the first attempt committed. Reuse stable request IDs and idempotent endpoints. Retry by yourself at most once, and only for a clearly transient failure whose prior outcome is known.
- Preserve completed stages and partial successes. One failed candidate or render must not hide or discard the others.
- If a product defect blocks the flow, diagnose it from the persisted error and logs. Correct the code, with a regression test, only when the request includes repairing the local system; otherwise report the defect and the blocked stage. Never work around it by editing data or lowering quality.

## Stages

### Editorial selection

Follow [selection.md](selection.md) with the complete exported package. The first pass must cover every ordered word block; the second pass compares the full provisional pool, refines word-index boundaries, removes editorial duplicates, enforces useful diversity, and ranks globally. Only the closed candidate-import JSON is an output; block notes remain working state.

### Candidate import

Use `skills/clipforge-clips-from-video/scripts/import_candidates.py` first without `--apply`, then with `--apply` under the rules of [import.md](import.md). Preserve the JSON under `pacotes\` (or the user-selected audit location) after import.

### Clip production

Settle the kind of clip with the user first.

**Composed clips.** For each approved moment, write one `clipforge.clip-montage` document and use `skills/clipforge-clips-from-video/scripts/compose_clip.py` ([composed-clip.md](composed-clip.md)): simulate all, save, look at the frames, export. A project has one sequence, so export each clip before saving the next; earlier versions stay in the history. A candidate gives the moment and its word indexes; what to join, the framing, the captions and the titles come from the approved style. The exported files stay where you chose to save them. Keep the documents with the audit artifacts: they are what makes a clip reproducible.

**Simple cuts.** Use `skills/clipforge-clips-from-video/scripts/produce_clips.py` ([simple-cuts.md](simple-cuts.md)) first without `--apply`, then repeat the same arguments with `--apply --wait` when completed MP4s are requested. Supply an explicit caption style; use `--approve-pending` only under its [reviewed-import rule](simple-cuts.md#candidate-eligibility).

The server's batch endpoint is pipelined: successful items are persisted and enqueued individually, so rendering may overlap preparation of later items. The client should submit the stable batch once and observe its per-item successes/failures rather than recreating the batch sequentially.

## Files and validation

- New downloaded originals: `Clips\Originais\{source-id}.mp4`.
- Legacy originals already referenced from `videos\`: valid in place; do not migrate automatically.
- Final outputs: `Clips\{Project Name}\{Number} - {Title}.mp4`.

ClipForge validates existence, non-zero size, decodable video/audio streams, duration tolerance, 1080×1920 orientation, 60 fps, H.264/AAC, caption artifact, and requested caption style before marking a render complete. For final delivery, also confirm the expected file count and surface every missing or failed item.

## Final report

Report concise counts and paths for:

- transcription attempts and final revision;
- package and import artifacts;
- candidates requested, accepted, rejected, eligible, skipped, and promoted;
- clips created, completed, failed, or cancelled;
- validated output files and destination folders;
- queue, preparation, audio extraction/cache, transcription, render, and validation timings when returned by jobs;
- corrections or retries performed, including failures that preceded the successful result;
- confirmation that no publication, upload, deletion, or direct database/transcript edit occurred.

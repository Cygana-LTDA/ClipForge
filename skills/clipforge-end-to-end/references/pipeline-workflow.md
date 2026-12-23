# ClipForge pipeline workflow

Use this reference for the orchestration details that connect the specialized skills. The local API base is `http://127.0.0.1:5187/api`.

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

## Specialized stages

### Editorial selection

Give the complete exported package to `clipforge-editorial-selection`. Its first pass must cover every ordered word block; its second pass compares the full provisional pool, refines word-index boundaries, removes editorial duplicates, enforces useful diversity, and ranks globally. Only the closed candidate-import JSON is an output; block notes remain working state.

### Candidate import

Use `skills/clipforge-candidate-importer/scripts/import_candidates.py` first without `--apply`, then with `--apply` under the authorization rules in that skill. Preserve the JSON under `pacotes\` (or the user-selected audit location) after import.

### Clip production

Settle the kind of clip with the user first.

**Composed clips.** For each approved moment, write one `clipforge.clip-montage` document and use `skills/clipforge-clip-producer/scripts/compose_clip.py`, as in the clip producer Skill. A candidate gives the moment and its word indexes; what to join, the framing, the captions and the titles come from the approved style. The exported files stay where you chose to save them. Keep the documents with the audit artifacts: they are what makes a clip reproducible.

**Simple cuts.** Use `skills/clipforge-clip-producer/scripts/produce_clips.py` first without `--apply`, then repeat the same arguments with `--apply --wait` when completed MP4s are requested. Supply an explicit caption style; use `--approve-pending` only under the producer skill's reviewed-import rule.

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

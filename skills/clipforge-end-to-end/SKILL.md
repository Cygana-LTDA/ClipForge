---
name: clipforge-end-to-end
description: Fluxo de cortes (clipes) de ponta a ponta no ClipForge: de um projeto ou fonte autorizada à transcrição, seleção editorial em duas passadas, importação, render e conferência dos MP4. Use para processar um vídeo, VOD ou live inteiro; não para só selecionar, só importar, só renderizar ou publicar.
metadata:
  version: "1.1.0"
---

# ClipForge end to end

Complete the requested local pipeline without replacing official ClipForge artifacts or bypassing its API. Resume valid existing work after interruption instead of restarting completed stages.

Before operating, read [references/pipeline-workflow.md](references/pipeline-workflow.md). At each specialized stage, also read and follow the corresponding skill:

- `clipforge-editorial-selection` for selecting moments from the exported analysis package;
- `clipforge-candidate-importer` for dry-running and importing the resulting candidate JSON;
- `clipforge-clip-producer` for producing the clips, either as simple cuts or as composed clips.

## Authority and invariants

- Require an authorized local project/source. A request to complete the full flow authorizes normal project creation, transcription, candidate import, clip creation, and rendering for that source; it does not authorize publication, upload, deletion, or external sharing.
- Operate through the local API and bundled helpers. Never write directly to SQLite, promoted transcript files, candidate state, or source media.
- Preserve the current transcript revision, source identity, analysis-package identity, word indexes, content hash, and candidate-import provenance across stages.
- The look of the clips is settled with the user before anything is rendered, through the [shared step](../../canais/README.md). Simple cuts always show the blurred background or a plain crop; split screen, enlarged camera, a window that follows and joined moments need composed clips. Say which kind you understood. Neither is a default.
- Keep the configured Whisper model/decoding and render quality unless the user explicitly requests a different profile. Speed must come from cache reuse, resume behavior, pipelining, and bounded concurrency rather than lower quality.
- Downloaded originals belong in `Clips\Originais`; completed vertical clips belong in `Clips\{Project Name}`. Do not move legacy sources from `videos\` automatically.

## Workflow

1. Confirm API health, resolve the intended project, and inspect its transcript, analyses, active jobs, clips, and terminal failures. Start ClipForge only when local operation is requested and the services are not already running.
2. Build a resume ledger from observable state. Reuse a current transcript, matching analysis package/import, promoted candidates, completed clips, and active jobs. Do not create duplicates after a restart or an uncertain response.
3. If the project lacks a current transcript, start one transcription and wait for its terminal job state. ClipForge owns the lossless mono/16 kHz audio cache and resource scheduling; do not reproduce extraction outside the application.
4. Export the official `clipforge.analysis-package` only after transcription succeeds. Save it as an audit artifact, verify the project/revision/hash identity, and use the editorial-selection skill to perform complete chronological coverage plus global consolidation.
5. Run the candidate importer in dry-run mode. Apply the same file only when the request authorizes the end-to-end mutation, then record the returned analysis ID and every accepted or rejected item.
6. Produce the clips in the kind the user chose. **Composed clips:** each selected moment becomes one montage document, following `clipforge-clip-producer`; simulate all of them, save, look at the frames and export. A project has one sequence, so export each clip before saving the next; the earlier versions stay in the history. **Simple cuts:** run the clip producer in dry-run mode with the requested caption style and the exact eligible batch. Apply the same selection and wait when final MP4s are part of the request. ClipForge may persist and enqueue each successful item while later items are still being prepared; do not serialize that pipeline from the client.
7. Wait until every requested clip reaches a terminal state. Treat `completed` as success only when ClipForge's render validation passed. Cross-check the files on disk when delivering local outputs.
8. Report the full funnel: transcript revision, analysis package, imported/eligible candidates, created clips, completed/failed renders, validation results, output folders, stage timings when available, retries, and unresolved failures.

## Recovery

- After a reboot, query existing project and job state first. Running jobs are recoverable by ClipForge; do not submit a second job merely because the client lost its connection.
- Before retrying a mutation, establish whether the first attempt committed. Reuse stable request IDs and idempotent endpoints. Automatically retry at most once, and only for a clearly transient failure whose prior outcome is known.
- Preserve completed stages and partial batch successes. A failure in one candidate or render must not hide or discard successful items.
- If a product defect blocks the flow, diagnose it from the persisted error and logs. Make a scoped code correction with a regression test only when the user's request includes repairing/completing the local system; otherwise report the defect and the exact blocked stage. Never work around a defect by editing data directly or lowering quality.

Stop when all requested outputs are validated, when the user cancels, or when a non-transient failure requires authority or information not already provided.

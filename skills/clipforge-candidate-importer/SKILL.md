---
name: clipforge-candidate-importer
description: Import a completed ClipForge candidate-import v2 JSON into the matching local ClipForge project through its API. Use when the user asks to add, apply, or import GPT-selected clip candidates into ClipForge; do not select moments, edit candidate JSON, promote candidates, create clips, or automate the browser.
metadata:
  version: "1.0.0"
---

# ClipForge candidate importer

Import an already-produced candidate file without browser automation or direct database writes. ClipForge remains responsible for identity checks, transcript/revision validation, timestamps, boundary refinement, deduplication, ranking, and persistence.

## Workflow

1. Require the path to exactly one completed JSON file. This skill does not generate or repair candidates; use the editorial-selection workflow first when selection is still needed.
2. Run the bundled script without `--apply`:

   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-candidate-importer/scripts/import_candidates.py "<candidate-json>"
   ```

   The dry run validates the envelope, reads its `projectId`, checks the local API, resolves the matching project, and reports the candidate count. It performs no mutation.
3. Stop on any validation, identity, API-health, or project lookup error. Do not edit the candidate file to bypass a rejection and never write directly to SQLite.
4. Import only when the user's current request explicitly authorizes adding/importing the candidates. A request such as “adicione no sistema” is sufficient; a request to inspect, validate, or prepare the file is not. When authorization is absent, present the dry-run summary and ask for it.
5. After authorization, run the same command once with `--apply`:

   ```powershell
   & .venv\Scripts\python.exe skills/clipforge-candidate-importer/scripts/import_candidates.py "<candidate-json>" --apply
   ```

6. Report the project name, requested candidate count, accepted candidate count, rejected-item diagnostics, whether the import was already present, and the analysis identifier returned by ClipForge. A partially accepted import is not a full success; surface every returned validation error.

## Boundaries

- Use the API endpoint derived by the script: `POST /api/projects/{projectId}/candidate-imports` with `application/json`.
- Never infer a different project ID, transcript revision, content hash, producer, or schema version.
- Do not retry an ambiguous POST automatically. The endpoint is idempotent, so the user can authorize a later retry after the outcome is checked.
- Importing creates a reviewable candidate batch only. Do not approve/promote candidates, create clips, render, delete, or modify projects unless the user separately requests that action.
- Preserve the JSON file after import as an audit artifact.

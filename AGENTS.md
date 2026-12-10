# ClipForge Agent Guidance

## Project overview

ClipForge is a local-first application for importing authorized media,
transcribing it, exchanging versioned editorial packages, reviewing candidates,
and rendering vertical clips with captions.

Read `docs/index.html` before changing architecture, public contracts, storage
behavior, or production workflows.

## Repository map

- `backend/src/ClipForge.Api`: ASP.NET Core API, SQLite persistence, jobs, and
  process orchestration.
- `backend/src/ClipForge.Core`: deterministic domain logic without database,
  network, filesystem, or media-process dependencies.
- `backend/tests`: API and Core tests.
- `frontend`: React/Vite user interface.
- `worker`: Python transcription worker and tests.
- `skills`: versioned ClipForge workflows and supporting scripts.
- `radar`: Content Radar research instructions, mode configuration, and package model.
- `scripts`: local setup and startup scripts.
- `docs/index.html`: architecture, versioned contracts, and API reference.

## Non-negotiable invariants

- Keep the application local-first.
- Do not introduce Ollama or another local LLM provider.
- GPT exchange happens through versioned files, not runtime API calls.
- Word indexes from the matching transcript revision are the temporal authority.
- External candidate files must not provide authoritative timestamps.
- Original media and transcript revisions are immutable.
- Preview and render must consume the same `EditRevision` document.
- Candidate approval or promotion does not authorize external publication.
- Preserve compatibility with historical analysis data and existing databases.
- Validate external input before persistence; never silently repair invalid
  contract data.

## Versioned contracts

Current contracts and versions:

- `clipforge.analysis-package` v1;
- `clipforge.candidate-import` v2, with v1 import compatibility;
- `candidateDocument` v2;
- `clipforge.edit-document` v1;
- `clipforge.sequence-document` v4 for B-roll, with v1/v2/v3 reading and restore, v1 initial save, v2 assembly and v3 finishing;
- `clipforge.sequence-operations` v1;
- `clipforge.sequence-broll-asset` v1;
- `clipforge.sequence-review`, `clipforge.sequence-review-result` e `clipforge.sequence-qc` v1;
- `clipforge.sequence-review-context` v1;
- `clipforge.sequence-text-legibility` v1;
- `clipforge.sequence-reframing` v1;
- `clipforge.sequence-perception` e `clipforge.sequence-alert-decision` v1;
- `clipforge.sequence-audio-recovery` v1;
- `clipforge.sequence-audio-level` and `clipforge.sequence-pause-cut` v1;
- `clipforge.sequence-account-variant` v1;
- `clipforge.performance-import` v1;
- `clipforge.production-state` v1;
- `clipforge.production-brief` v1;
- `clipforge.opportunity-import` v1;
- `clipforge.video-plan-package` v1;
- `clipforge.research-package` e `clipforge.research-import` v1;
- `clipforge.script-package` e `clipforge.script-import` v1;
- `clipforge.timeline-document` v1;
- `clipforge.publication-package` v1;
- `clipforge.vertical-ad-edit` v2, with v1 read compatibility (local file of
  the `clipforge-vertical-ad` Skill);
- `clipforge.vertical-ad-ingest` v1 (`ingest.py` of the `clipforge-vertical-ad` Skill);
- `clipforge.speaker-map` v1, with legacy v0 (no `schema`) read compatibility;
- `clipforge.listening-queue` v1;
- `clipforge.listening-decisions` v1;
- `clipforge.vertical-ad-stems` v1;
- `clipforge.site-scroll` v1 (`renderer/site.cjs` of the `clipforge-vertical-ad` Skill);
- `clipforge.vertical-ad-sync` v1 (`sync.py` of the `clipforge-vertical-ad` Skill);
- `clipforge.track-catalog` v1;
- `clipforge.radar-research` v1;
- `clipforge.radar-idea-bank` v1;
- `clipforge.motion-document` v2, with v1 read, save and silent render compatibility;
  optional frame size, layer anchor, text font/weight/align and the `pill` kind
  in both versions, omitted when absent so older revisions render unchanged;
- editorial editing Skill v1.13.0;
- editorial rubric v1.0.0.

Do not change a contract without updating all affected parsers, validation,
tests, fixtures, Skills, compatibility paths, and `docs/index.html`.

## Local data safety

The following directories may contain user data and must not be deleted, moved,
rewritten, or committed unless the user explicitly requests it:

- `data/`;
- `Clips/`;
- `videos/`;
- `pacotes/`.

Before destructive filesystem operations, resolve and verify the exact target.
Do not replace, recreate, or migrate a real SQLite database without a verified
backup. Preserve WAL and SHM files with their matching database.

## Working tree safety

- Inspect `git status` before editing.
- Existing modifications and untracked files belong to the user.
- Do not discard, overwrite, reformat, stage, or commit unrelated changes.
- Stage and commit only files belonging to the current task.
- Do not create a commit unless the user requests one.

## Code comments and maintainability

This project is expected to undergo significant architectural changes. Code
added or modified during that work must remain understandable to another agent
or developer without reconstructing every decision from Git history.

Add concise comments when code contains:

- architectural or domain invariants;
- non-obvious business rules;
- backward-compatibility behavior;
- concurrency, cancellation, or queue coordination;
- atomicity or idempotency guarantees;
- filesystem or database safety constraints;
- contract validation decisions;
- FFmpeg, yt-dlp, or Whisper workarounds;
- behavior that intentionally differs from the obvious implementation;
- temporary compatibility paths that may be removed later.

Comments must explain why the behavior exists, what must remain true, or what
could break if it changes. Do not add comments that merely restate the code;
prefer clear names and small functions for straightforward behavior.

When modifying commented code:

1. verify that the comment is still accurate;
2. update or remove stale comments;
3. preserve comments that document safety or compatibility constraints;
4. reference the relevant contract, migration, or documentation section when
   that context is necessary.

Use documentation comments for public contracts, important services, and
complex domain types when they clarify intended usage or invariants.

TODO comments must state a concrete reason and removal condition. Do not leave
generic TODOs such as `fix later` or `improve this`.

## Engineering boundaries

### Core

`ClipForge.Core` must remain independent from SQLite, Entity Framework,
filesystem, network, FFmpeg, Whisper, yt-dlp, frontend code, and external AI
providers.

### API

- Persist jobs before dispatching them.
- Propagate cancellation tokens through asynchronous operations.
- Keep imports atomic and repeatable requests idempotent.
- Keep compatibility behavior explicit and covered by tests.
- Do not let process output or external JSON bypass validation.

### Frontend

- Preserve the local API boundary.
- Do not introduce analytics, web fonts, or unnecessary external services.
- Keep loading, failure, progress, and cancellation states visible.
- Keep browser preview behavior aligned with the FFmpeg result.

### Worker and media

- Preserve word-level timestamps.
- Do not change the default Whisper model without comparable regression tests.
- Treat FFmpeg and yt-dlp output as untrusted process output.
- Keep downloads gated by explicit authorization.
- Preserve cancellation, retry, and partial-file cleanup behavior.

## Validation

Run focused tests while iterating. Before completing changes to contracts,
persistence, media processing, or production workflows, run the complete
relevant suite:

```powershell
dotnet build ClipForge.slnx
dotnet test ClipForge.slnx --no-build

Push-Location frontend
npm run build
npm run lint
Pop-Location

& .venv/Scripts/python.exe -m pytest worker/tests
& .venv/Scripts/python.exe -m pytest skills/clipforge-vertical-ad/tests
```

Add or update tests for behavior changes and regressions. Do not weaken an
existing assertion merely to make a change pass.

## Documentation

Update `docs/index.html` when a change affects architecture, system boundaries,
public endpoints, versioned contracts, or data and configuration models.
Keep installation and operational procedures in `README.md` and editing
workflows in the relevant Skills. Keep implementation status out of the
architecture reference.

Do not create additional phase, status, baseline, or roadmap documents unless
explicitly requested. Prefer updating the consolidated documentation.

## Definition of done

Before reporting completion:

1. review the final diff;
2. confirm that no unrelated user files are included;
3. run the appropriate validation;
4. check whether documentation or comments must be updated;
5. report the tests executed and any validation not performed;
6. commit only when explicitly requested.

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
- `animation`: animation engine package (TypeScript validator, frame runtime,
  templates, manifest build), its Node renderer in `animation/render`, and the
  fixtures shared with the C# validator in `animation/fixtures`.
- `scene3d`: Cenário 3D module (3D rooms built by code in Blender, with the filmed
  person cut out): pure-Python validators of the `clipforge.scene3d-*` contracts,
  the asset catalog (`scene3d/library/library.json`), the N0 geometric lint, the
  `bpy` builder (`scene3d/builder`, runs inside Blender), the render command
  (`python -m scene3d.render`), the F0 measurements (`scene3d/bench`), the recording
  sheet (`scene3d/sheet`), the filmed person (`scene3d/person`), the preview boards and
  their automatic checks (`scene3d/boards`, `scene3d/checks`), the approval file
  (`scene3d/approval`), the authoring commands of the Skill `clipforge-scene3d`
  (`python -m scene3d.author`, F5), the versioned pilot (`scene3d/pilots`) and fixtures.
- `worker`: Python transcription worker and tests.
- `skills`: versioned ClipForge workflows and supporting scripts.
- `radar`: Content Radar research instructions, mode configuration, and package model.
- `scripts`: local setup and startup scripts.
- `docs/index.html`: architecture, versioned contracts, and API reference.
- `voices/`: the user's narration voice references (gitignored except its README;
  never commit, move or delete them without an explicit request).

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
- `clipforge.sequence-document` v5 for animation-engine graphics (overlay), written only
  when a graphics item exists, with v1/v2/v3/v4 reading and restore, v1 initial save,
  v2 assembly, v3 finishing and v4 B-roll;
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
- `clipforge.production-brief` v2 (`language` `pt-BR`), with v1 (`en`) still written
  for English briefs and read;
- `clipforge.opportunity-import` v1;
- `clipforge.video-plan-package` v1;
- `clipforge.research-package` e `clipforge.research-import` v1;
- `clipforge.script-package` e `clipforge.script-import` v2 (`language` `en` or
  `pt-BR`, matching the brief), with v1 (English only) import compatibility; English
  productions keep exporting the v1 package;
- `clipforge.timeline-document` v1;
- `clipforge.publication-package` v1;
- `clipforge.vertical-ad-edit` v2, with v1 read compatibility (local file of
  the `clipforge-vertical-ad` Skill); `sources.<id>.kind` `scene3d` (a Cenário 3D room
  the build renders with `python -m scene3d.render`, `document` + `profile` N2/N6/N7) is
  additive inside v2 since F5, like `site`;
- `clipforge.vertical-ad-ingest` v1 (`ingest.py` of the `clipforge-vertical-ad` Skill);
- `clipforge.speaker-map` v1, with legacy v0 (no `schema`) read compatibility;
- `clipforge.listening-queue` v1;
- `clipforge.listening-decisions` v1;
- `clipforge.vertical-ad-stems` v1;
- `clipforge.site-scroll` v1 (`renderer/site.cjs` of the `clipforge-vertical-ad` Skill);
- `clipforge.vertical-ad-sync` v1 (`sync.py` of the `clipforge-vertical-ad` Skill);
- `clipforge.machine-profile` v1 (`machine.json` of the machine scheduler, in
  `%LOCALAPPDATA%\ClipForge\scheduler\`, outside the repository; missing = one heavy job
  at a time), `clipforge.job-resources` v1 (`job-resources.json` of the
  `clipforge-vertical-ad` Skill, what each kind of job declares) and
  `clipforge.scheduler-ticket` v1 (the `<ticket>.job.json` sidecar of the scheduler
  queue; optional, display-only `pieces` since F3.5, and a `hold` line in its
  `history.jsonl`, both ignored by readers that do not know them). `scheduler.py`
  and the API (`Services/Scheduling`) implement the same file protocol and share
  the fixtures in `skills/clipforge-vertical-ad/tests/fixtures/scheduler/`;
- `clipforge.track-catalog` v1;
- `clipforge.radar-research` v1;
- `clipforge.radar-idea-bank` v1;
- `clipforge.scene3d-document` v1 (Cenário 3D scene document: data, never code;
  no render engine, which belongs to the profile; rooms bound to the takes of the
  `clipforge.vertical-ad-edit`; fixtures in `scene3d/fixtures/`; the `dolly-lateral`
  rig with the pillar since F3, optional `inset` and `pillarWidth`; optional
  `props[].procedural`, equipment modelled by code and named in `PROCEDURAL_PROPS`);
- `clipforge.scene3d-render-input` v1 (input of the `bpy` builder: profile N1-N7
  with engine, samples and `--threads` fixed, Blender 5.2.6 and the builder version
  pinned, resolved takes and rooms, catalog and assets with role and SHA-256; optional
  and additive `people` since F2: the recorded person of each cast entry, whose
  material enters the room's take hash only when it exists);
- `clipforge.scene3d-render-result` v1 (manifest written by the render command next
  to the PNGs or the MP4: profile, versions, take hashes, pixel hash of each frame,
  one chunk per take with cache key and hash; optional `blenderSessions`, `flash` and,
  for the N2 animatic, `audio` since F3; optional per-room `procedural` facts since the
  procedural props);
- `clipforge.scene3d-approval` v1 (`scene3d/approval/`: local file
  `<scene>.approval.json`, outside Git, append-only; each approval stores the user's
  literal phrase, the date with offset, the level, the room and take, the room's
  `takeHash` and the `editTake` (SHA-256 of the take in the `edit.json`); a change of
  either hash drops it. N7 runs only with a piece approval (`piece`, N6) matching every
  room. `authorizesPublication` is always false; fixtures in
  `scene3d/fixtures/approval/`);
- `clipforge.scene3d-person` v1 (internal to the render cache: manifest of the RGBA PNG
  sequence of a recorded person, with the SHA-256 of every frame, checked by the
  builder before loading);
- `clipforge.scene3d-boards` v1 (report of one round of `python -m scene3d.boards`;
  written only, `--before` reads it without validating);
- `clipforge.scene3d-library` v1 (`scene3d/library/library.json`: asset catalog with
  license, source, author, URL and SHA-256, scale and size of each model, `tile` of
  each material, slots and a budget in 2k equivalents and triangles; CC0 only for now);
- `clipforge.motion-document` v2, with v1 read, save and silent render compatibility;
  optional frame size, layer anchor, text font/weight/align and the `pill` kind
  in both versions, omitted when absent so older revisions render unchanged;
- `clipforge.animation-document` v2 (animation engine: `audio.music` and
  `audio.sonify`), with v1 read, save and render compatibility; shared C#/TS
  fixtures in `animation/fixtures/`;
- `clipforge.animation-manifest` v1 (`animation.manifest.json` generated by the
  `animation/` package build);
- `clipforge.animation-package` v1 (export) and `clipforge.animation-import` v1
  (GPT/Claude exchange of the animation engine: the import carries only a
  `clipforge.animation-document`, v2 or v1, and the package `basis`; validated
  like a saved revision, idempotent by the file's SHA-256);
- `clipforge.animation-brand-guide` v1 (`animation.brand-guides.json`, the
  per-kit brand and motion guide generated by the same build; names tokens, the
  values come from the brand code);
- `clipforge.animation-render-input` v3 (the `overlay` profile: a frame range
  captured with alpha and packed as a PNG MOV, no audio), still written as v2
  (`audio.mix`, the final mix built by the API) for the other profiles, with
  v1 (`audio.narration`) read compatibility in the renderer, including the
  renderer stdout protocol and `frame-hashes.json`, and the `lint` profile
  with its `lint.json` result (layout lint, validated by the Core's
  `AnimationLint.ParseResult`);
- editorial editing Skill v1.14.0;
- Cenário 3D authoring Skill `clipforge-scene3d` v1.0.0 (F5);
- editorial rubric v1.0.0.

Do not change a contract without updating all affected parsers, validation,
tests, fixtures, Skills, compatibility paths, and `docs/index.html`.

## Local data safety

The following directories may contain user data and must not be deleted, moved,
rewritten, or committed unless the user explicitly requests it:

- `data/`;
- `Clips/`;
- `videos/`;
- `pacotes/`;
- `voices/` (the user's voice references).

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
- Narration engines (Kokoro CPU; Qwen3-TTS and VoxCPM2 on the ROCm GPU) run only
  from pinned, hash-verified local weights; never download models at runtime, and
  keep the user's voice reference only in the gitignored `voices/` folder at the
  repository root (`voices/pt-BR/clone-reference.24k.wav` and `.txt`), never
  committed or pushed; the narration venv and model weights stay in
  `%USERPROFILE%\.cache\clipforge\`, outside the repository.
- Every published narration revision is transcribed by the pipeline Whisper
  (English: the `Worker` model and language; pt-BR: the multilingual
  `Narration:Transcription:PortugueseModel` with `pt`); that immutable transcript,
  not the script text, is the temporal authority for animation scenes and captions.
- Cenário 3D: assets and Blender stay outside the repository, in
  `%USERPROFILE%\.cache\clipforge\` (`scene3d-assets\`, `blender\5.2.6\`), and are
  downloaded only by the explicit command `python -m scene3d.library fetch
  --download`, with the SHA-256 checked; validation, builder input and render never
  download. An asset without an accepted license in the catalog never enters a scene.
  Modern electronics (rack, servers, switch, cords, crash cart) are procedural props drawn
  by code (`scene3d/builder/equipment.py`, pure Python, no brand, fictitious labels and
  screens only); their triangle bound in `PROCEDURAL_PROPS` must stay honest
  (`test_equipment.py` checks it) and their blinking LEDs keep holds of at least 6
  frames, so they never break the flash rule.
  Blender runs only on the desktop, with `--gpu-backend vulkan --gpu-device <RX>
  --gpu-device-no-fallback` and `HIP_VISIBLE_DEVICES=0`, and goes through the machine
  scheduler (`render_lock.py`) with its own job kinds: `blender-preview` for N1, N2,
  N3 and N6, `blender-cycles` for N4, N5 and N7 (the `kind=` parameter of
  `render_turn` and `BuildTurns`). A long render (N6, N7) hands the slots over between
  Blender sessions (F3.5, `BuildTurns`): its seat carries the remaining time measured in
  the run, a preview or a shorter job runs at the boundary, a session is never
  interrupted and the render gives way at most 3 times in a row. Whoever changes what
  the builder draws must bump `BUILDER_VERSION` in `scene3d/validate/registry.py`
  (0.3.0 since the procedural props): it is part of the frame and chunk cache keys. The lateral dolly
  hides every cut behind the pillar
  (`PILLAR_MIN_COVER_FRAMES`, `PILLAR_MIN_SIDE_FRAMES` and `PILLAR_MARGIN_PX` in the
  same file, measured on the RX 9060 XT); each take renders in its own Blender session
  and the per-take cache is honest only because of that rule, so do not relax it
  without measuring again. The cache stays one MP4 chunk per take; one Blender session
  may render several consecutive missing takes (`scene3d/render/sessions.py`, costs
  measured in F0), and the long queue turn happens once per session.
  The N2 animatic mixes the takes' sound from the `edit.json` sources (FFmpeg,
  checked by ffprobe before promotion; a missing source is an error, never a
  silent animatic unless `--no-audio`). Every range render runs the animation
  engine's flash rule (`scene3d/lint/flash.py` keeps the same constants as
  `animation/src/lint/motion.ts`; a test compares them); the result goes to the
  manifest as a warning and never blocks the render.
  The filmed person is never modelled: she is the vertical ad's RVM cut-out
  (`matte.py`), bound to the cast entries through the ad's own `build.layer_plans`
  (`scene3d/person/footage.py`), never through a copy of its rules; the render command
  never runs the RVM (an `"auto"` layer without a cached matte means no recording).
  `vertical-ad-edit` does not change. The layer mode renders the room without her but
  with her shadow (a plane invisible to the camera that only casts shadow, cut by her
  alpha, projected exactly onto the ad's layer rectangle; static camera only). The
  card mode is the disposable F2 test: static camera and recording only
  (`cast.card_needs_static_camera`, `cast.card_without_footage`, refused before the
  queue); the moving-camera card is F4, pending the user's decision on the board.
  The recording decides pixels of the room, so its material (matte SHA-256, frame
  mapping, layer rectangle, plane) enters the take hash; without a recording the hash
  stays the F1 one and the F1 cache stays valid, which is why F2 did not bump
  `BUILDER_VERSION`. The builder hashes every PNG of her sequence against its manifest.
  The automatic checks find the head and neck in her alpha, never by skin colour (wood
  and amber light pass for skin in 3D), and measure the matte edge on `pha.mp4` at full
  resolution. Record an approval (`python -m scene3d.approval record`) only from the
  user's literal phrase: never invent, summarise or simulate one. Approving never
  authorizes publication, and the approval file, recordings, mattes and pilot
  workspaces stay outside Git. The pilot's narration draft comes from the user's voice
  clone through the production narration pipeline, with provisional text; keep that
  text out of the documentation.
  The vertical ad's `scene3d` source (F5) renders through the same command: `build.py`
  asks it once per run, before its first render turn (a turn or a queue seat held by the
  build would make Blender's turn wait behind the build itself), times the scene by the
  edit that shows it and its `words.json`, makes the `"auto"` mattes of the covered takes
  first (the room's shadow comes from them) and checks the manifest, SHA-256 and frame
  count before using the video. The scene document is written only through
  `python -m scene3d.author` (validated before every write, previous content kept in
  `revisoes/`); the user never edits it by hand.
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
& .venv/Scripts/python.exe -m pytest scene3d
```

For changes under `animation/` or to the animation contracts, also run:

```powershell
Push-Location animation
npm run build
npm test
npm run lint:determinism
Pop-Location
Push-Location animation/render
npm test
Pop-Location
```

`npm run test:integration` in `animation/render` and the API test enabled by
`CLIPFORGE_ANIMATION_E2E=1` render with a real browser and GPU; run them when
the renderer, the runtime or the render job changes.

The real Cenário 3D render uses Blender and the desktop GPU; run it when the builder,
the profiles or the render command change:

```powershell
$env:CLIPFORGE_SCENE3D_E2E = "1"
& .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_render.py -s
& .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_dolly.py -s
& .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_pilot.py -s
& .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_handover.py -s
& .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_skill.py -s
& .venv/Scripts/python.exe -m pytest scene3d/tests/test_e2e_cancel.py -s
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

Open follow-ups (pendências) live in one list, `docs/pendencias.md`, by area. Add a
pendência there when work leaves one, and delete the item in the same commit that
resolves it.

## Definition of done

Before reporting completion:

1. review the final diff;
2. confirm that no unrelated user files are included;
3. run the appropriate validation;
4. check whether documentation or comments must be updated;
5. report the tests executed and any validation not performed;
6. commit only when explicitly requested.

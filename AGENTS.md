# ClipForge Agent Guidance

ClipForge is the production tool, local-first: it imports authorized media, transcribes it,
exchanges versioned editorial packages, reviews candidates and renders vertical videos.
The creative hub is the neighbour repository Content Creation: requests arrive in its folder
«Relatórios do ClipForge», and creative decisions and channel rules stay there. The two
repositories stay separate. This file holds only what applies to every task; module detail
lives in the Skills and in the sections of `docs/index.html#conteudo`.

## Repository map

- `backend/src/ClipForge.Api`: ASP.NET Core API, SQLite, jobs, process orchestration.
- `backend/src/ClipForge.Core`: deterministic domain logic. `backend/tests`: API and Core tests. `backend/tools`: the Core's colour math as a program, for the vertical ad.
- `frontend`: React/Vite interface.
- `animation`: animation engine (validator, frame runtime, templates, manifest); Node
  renderer in `animation/render`; fixtures shared with C# in `animation/fixtures`.
- `scene3d`: Cenário 3D, rooms built by code in Blender with the filmed person cut out.
- `pixelstudio`: pixel-art studio in Python for story videos with characters: engine, people, commands, `acervo/`, the reusable library (one file per subject), and `historias/`, the sources of each approved video.
- `audio`: all sound made and treated by code (effects, music, voice cut, mix), for every module, and `audio/narracao`, the AI narration, isolated in its own Python environment; its doors and what stays out: `docs/index.html#audio`.
- `formats`: the video formats shared by the pixel art, the animation and Edição, vertical and horizontal (`docs/index.html#formato-video`).
- `library`: one list of what every module has to reuse, read from its own catalogue (`docs/index.html#biblioteca`).
- `verticalad`: the program that builds the vertical ads (scripts by subject, Node renderer, template, tests).
- `skills`: versioned workflows and their scripts; `skills/README.md` is the authoring standard.
- `canais`: the style step every creative Skill runs first, and the channel files (`canais/README.md`).
- `worker`: Python transcription, cut-out, framing and download checks. `radar`: Content Radar instructions and package model.
- `scheduler`: the machine's job queue, shared by all. `scripts`: setup, startup, `run_tests.py` (its parts in `testrunner/`), `check_skills.py`, `boundaries.py` (which module may use which: `docs/index.html#arquitetura-fronteiras`).
- `docs/index.html#<anchor>`: architecture, contracts and API; `docs/pendencias.md`: open items (plans: `docs/planos/`).
- `voices/`: the user's voice references (gitignored except its README).

## Reading the architecture reference by anchor

`docs/index.html#<anchor>` has ~86k tokens in total: never read it whole. Find the section with
`Grep -n 'id="<anchor>"'` and read from that line to the next `id=`. Read the matching section
before changing architecture, a contract, persistence or a production workflow.

| Anchor | Covers |
|---|---|
| `#visao-geral`, `#arquitetura` | scope, components, execution |
| `#fila-recursos`, `#agendador-regras` | job queues and the machine scheduler |
| `#midia`, `#transcricao`, `#editorial` | media input, Whisper, candidate exchange |
| `#producao`, `#composicoes-verticais` | editing, render, vertical ads |
| `#producao-narrativa` | narrative production |
| `#contratos` | every versioned contract with its current version |
| `#motor-animacao` (and `#animacao-*`) | animation engine; narration voices in `#animacao-voz` |
| `#cenario-3d` (and `#cenario-3d-*`) | Cenário 3D |
| `#estudio-pixel`, `#audio` | pixel-art studio; the sound by code |
| `#api` | local API |
| `#dados`, `#configuracao`, `#decisoes` | persistence and recovery, configuration, trust limits |

## Non-negotiable invariants

- Local-first. No Ollama or other local LLM provider (local TTS is allowed).
- GPT/Claude exchange happens through versioned files, never runtime API calls.
- Word indexes from the matching transcript revision are the temporal authority; external
  candidate files never provide authoritative timestamps. For narration, the Whisper
  transcript of the published narration is the authority, not the script text.
- Original media and transcript revisions are immutable.
- Preview and render consume the same `EditRevision` document.
- No approval (candidate, promotion, plan, track, scene or piece) authorizes external
  publication. Publishing is the user's.
- Preserve compatibility with historical analysis data and existing databases.
- Validate external input before persistence and treat process output (FFmpeg, ffprobe,
  yt-dlp, Whisper, Blender, renderers) as untrusted; never silently repair invalid contract data.

## Contracts

Contracts and their versions are listed in `docs/index.html#contratos`. Do not change a
contract without updating every affected parser, validation, test, fixture, Skill,
compatibility path and that section.

## Local data safety

- Never delete, move, rewrite or commit `data/`, `Clips/`, `videos/`, `pacotes/` or
  `voices/` without an explicit request. Deliveries always get new names.
- Before a destructive filesystem operation, resolve and verify the exact target.
- Never replace, recreate or migrate a real SQLite database without a verified backup;
  keep WAL and SHM files with their database.
- Raw footage, mattes, recordings, approval files and ad or pilot workspaces stay outside
  Git. Provisional narration texts of pilots stay out of the documentation.

## Working tree safety

- Inspect `git status` before editing. Existing changes and untracked files belong to the
  user: never discard, overwrite, reformat, stage or commit them.
- Stage and commit only the current task's files, and commit only when asked.
- In a worktree shared by several agents, commit with `python scripts/commit_paths.py`
  (private index; only your files and your hunks of shared files).
- There, the queue and the runner are live, with all they import: `scheduler/*.py`, `run_tests.py`, `testrunner/`, `suite_map.py`, `suite_parts.py`, `changed_tests.py`, `time_limit.py`, `run_log.py`, `deliveries.py`, `full_alone.py`, `commit_checkout.py` and `commit_paths.py`. Edit a copy, check it, then swap it in at once.

## Downloads, models and approvals

- Download only with the user's explicit authorization: media, models, weights, assets,
  tracks and packages. Validation, render and narration never download at runtime.
- Models run only from pinned, SHA-256-verified local weights. Narration venv and weights,
  Blender and Cenário 3D assets live in `%USERPROFILE%\.cache\clipforge\`, outside the
  repository. Cenário 3D assets come only from `python -m scene3d.library fetch --download`
  or, for a `manual` catalog entry (a source that needs the user's login), from a file the
  user approved and put in place by hand, which `fetch` checks against the catalog SHA-256;
  an asset without an accepted license never enters a scene.
- The user's voice reference lives only in `voices/pt-BR/`; never commit or push it.
- Record an approval only from the user's literal words: never invent, summarise or
  simulate one, and never take another agent's "ok" as the user's.

## GPU and heavy jobs

- Heavy jobs (Whisper, renders, GPU narration, Blender) go through the machine scheduler
  (`docs/index.html#fila-recursos`): the Whisper queue first, the machine second.
- Blender runs only on the desktop RX, only through `python -m scene3d.render` (or the
  commands that call it), never directly (`docs/index.html#cenario-3d-render`).
- Whoever changes what `scene3d/builder` draws bumps `BUILDER_VERSION` and never relaxes
  the `PILLAR_*` constants without measuring again (`scene3d/validate/registry.py`).
- Do not change the default Whisper model without comparable regression tests; preserve
  word-level timestamps.

## Engineering boundaries

- Core: no SQLite, Entity Framework, filesystem, network, FFmpeg, Whisper, yt-dlp,
  frontend code or external AI providers.
- API: persist jobs before dispatching them; propagate cancellation tokens; keep imports
  atomic and repeated requests idempotent; keep compatibility explicit and tested.
- Frontend: keep the local API boundary; no analytics, web fonts or unnecessary external
  services; keep loading, failure, progress and cancellation visible; keep the browser
  preview aligned with the FFmpeg result.
- Media: preserve cancellation, retry and partial-file cleanup.

## Code comments

Comment the why: invariants, non-obvious rules, compatibility paths, concurrency and
cancellation, atomicity and idempotency, filesystem and database safety, contract validation,
FFmpeg/yt-dlp/Whisper workarounds, deliberate deviations and temporary paths (with their removal
condition). Do not restate the code. When editing commented code, fix stale comments and keep the
safety and compatibility ones; cite the contract or `docs/index.html#…` section when it helps. Use
documentation comments on public contracts, important services and complex domain types. A TODO
states its reason and removal condition.

## Skill routing

Pick the Skill for the task, read its `SKILL.md`, then only the references it points to.

| Task | Skill |
|---|---|
| Orchestrating one or more plans with subagents («orquestração») | `clipforge-plan-orchestrator` |
| Vertical ad from recorded footage | `clipforge-vertical-ad` |
| 3D room in a vertical ad | `clipforge-scene3d` |
| Narrated animation, theme to MP4 | `clipforge-animation-composer` |
| Story video acted by characters, any channel | `clipforge-story-animation` |
| Animation engine API, documents, templates | `clipforge-animation-engine` |
| Re-measure the engine or voice benchmarks | `clipforge-animation-benchmarks` |
| Video carousel (`/motion`) | `clipforge-motion-composer` |
| Narration jobs | `clipforge-narration-producer` |
| Editing a sequence in Edição | `clipforge-editorial-editing` |
| Colour only: correction, look, or changing its code | `clipforge-color` |
| Clip pipeline end to end | `clipforge-end-to-end` |
| Clip steps: select, import, compose or render | `clipforge-editorial-selection`, `clipforge-candidate-importer`, `clipforge-clip-producer` |
| Trend research (Radar) | `clipforge-content-radar` |
| Narrative production end to end | `clipforge-production-end-to-end` |
| Narrative production steps | `clipforge-production-manager`, `clipforge-opportunity-researcher`, `clipforge-video-planner`, `clipforge-research-dossier`, `clipforge-english-scriptwriter`, `clipforge-visual-asset-curator`, `clipforge-timeline-editor`, `clipforge-production-renderer`, `clipforge-publication-packager` |

Before creating or changing a Skill, follow `skills/README.md` (SKILL.md as a short index, detail in
references, sections cited by anchor); `scripts/check_skills.py` must pass. A new Skill gets a row here.

## Validation

Run tests only through `python scripts/run_tests.py` (three lanes, low priority, RAM ceiling; finds the `.venv`, also from a worktree). Two levels:

```powershell
python scripts/run_tests.py scene3d -- test_x.py   # while iterating: one suite, focused (code 5: no test ran)
python scripts/run_tests.py --changed              # every agent: the suites of what changed
python scripts/run_tests.py --full                 # whoever coordinates, once, before integrating; every other test run waits for it
```

`--changed [paths]` leaves out the tests marked `render` / `Category=Render` and says so: it is
not a full validation. Agents sharing a worktree pass their own paths (files or folders). `dotnet build -m:2` before
`--full` if the solution must compile as a whole. A suite that passed is reused while the tree, tools
and arguments are the same; the runner says so, and `--no-reuse` runs it again.

- `animation/` or its contracts: in `animation`, `npm run build`, `npm test` and
  `npm run lint:determinism`; in `animation/render`, `npm test`. When the renderer, the runtime
  or the render job changes, also `run_tests.py animation-golden animation-transitions animation-integration animation-e2e`
  (real browser, GPU: only `--full` or their names run them).
- Cenário 3D builder, profiles or render command: the Blender E2E tests in the
  `clipforge-scene3d` Skill (section «Para quem muda o módulo»).
- `pixelstudio/`: its suite; a change in the base must keep the approved rooms and cast pixel-identical.
- Skills or this file: `scripts/tests` runs `scripts/check_skills.py`.
- Add or update tests for behavior changes; never weaken an assertion to make a change pass.
- A new test over 1 s (3 s if it starts a process, 15 s if `render`) fails the run of who made or changed it, and `--full`; the exception, with its reason, goes in `scripts/test-time/exceptions.json`.

## Documentation

Update the matching `docs/index.html#…` section when architecture, boundaries, endpoints,
contracts or data and configuration models change. Installation goes in `README.md`, workflows in
the Skills, open items in `docs/pendencias.md`. Keep implementation status out of the architecture
reference, and create no phase, status or roadmap documents unless asked.

## Definition of done

1. Review the final diff and confirm that no unrelated user files are included.
2. Run the appropriate validation; update documentation and comments where needed.
3. Every asset of an approved video, brand-only ones too, is in the library (`python -m library`) with owner and license; client data never is.
4. Report the tests run and any validation not performed. Commit only when explicitly requested.

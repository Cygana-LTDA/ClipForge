# Changelog

## 0.1.12 (2026-12-29)

- O cabeçalho ganhou `requests`, `creates` e `why-own-skill`, de onde sai o índice do `AGENTS.md`.
- **A narração mudou de pasta (2026-12-28).** `corpus.py`, `textmetrics.py` e `clone_audition.py` importam da porta `audio.narracao`, e não mais arquivos de dentro dela; os caminhos citados nas referências mudaram.

- **0.1.11 — um normalizador de texto só (25/12/2026).** `corpus.py` e `textmetrics.py` importam `worker/narration/normalize_{ptbr,en}.py`; as cópias `en_normalizer.py` e `ptbr_normalizer.py` (mesmo código) e o `tests/voice/test_normalizers.py`, igual a testes de `worker/tests/test_narration_text.py`, saíram.

- **0.1.10 (2026-12-25).** `references/render-results.md` gains the measure of 1 to 120 copies of a pattern, with and without shadow, from which the limit of `motion.pattern` comes.

- **0.1.9 (23/12/2026).** **The tests run through `scripts/run_tests.py` (23/12/2026).** `references/voice-workflow.md` no longer calls pytest directly.

- **0.1.8 (23/12/2026).** **A trava de medição não espera de dentro de uma vez da máquina (23/12/2026).** `lib/lock.mjs` recusa com `LOCK_INSIDE_TURN` e diz como medir; antes, um esperava o outro.

- **0.1.7 (2026-12-23).** `clone_audition.py --equivalences`: spellings of the same speech («9h30» for «nove e meia») no longer discard a good take; the list also works on an audition already transcribed.

- **0.1.6 (2026-12-22).** `measure_lock.py` and its test live in `scheduler/`, at the root of the repository, with the queue they protect; the lock file and its rules are the same.

- **0.1.5 (2026-12-22).** `scripts/voice/clone_audition.py`: blind A/B audition of clone references generated directly, without a production, only with the user's ok; `corpus.py` accepts a corpus marked `subset`.

- **0.1.4 (2026-12-22).** A lock left by a process that no longer exists (shutdown, kill) no longer blocks `lock.mjs` and `measure_lock.py`; an unreadable one is dated by its file.

- **0.1.3 (2026-12-22).** `scheduler.py --measure -- <benchmark>` waited for ever: `lock.mjs` and `measure_lock.py` now run inside the lock their parent holds.

- **0.1.2 (2026-12-21).** `references/voice-workflow.md`: onde medir uma referência nova do clone (`voicebase evaluate`, pela API) e como reusar o corpus pt-BR.

- **0.1.1 (2026-12-18, reestruturação das Skills).** Só Markdown: `description` mais curta (527 → ~270 caracteres) e sem citar arquivos; o `SKILL.md` deixa de mandar reler o `AGENTS.md` (já carregado) e lista as seções do `docs/index.html` pela âncora completa.
  - Sumário («Conteúdo:») no topo das references com mais de 100 linhas.

- **Voice panel (2026-12-11).** `scripts/voice/panel_template.html` opens straight on the clips with a prefilled listener name (last one used, or "Ouvinte 1"); the button becomes "Trocar ouvinte". Every `localStorage` access is guarded, so the panel still lists and plays the clips where storage is blocked (scores stay in memory until exported). `references/voice-workflow.md` tells each listener to set their own name first.

- **0.1.0 (2026-12-10, F0 of `docs/motor-animacao.md`).** First version, render half.
  - `scripts/render/setup-browser.mjs`: pinned `chrome-headless-shell` 159.0.8154.59 (Chrome for Testing stable on 2026-12-10, also the revision of `puppeteer-core` 26.1.0) installed through `@puppeteer/browsers` 3.3.2 into `%USERPROFILE%\.cache\clipforge\chrome-headless-shell`, with URL, size and SHA-256 of the archive and of the executable in `browser.json`.
  - `scripts/render/bench.mjs` with dry-run by default and `--apply`: `inventory`, `gpu` (item 1), `capture` (items 2-3), `legibility` (item 3), `workers` (items 4-5), `encode` (item 6) and `stability` (item 7). Measured commands hold the `heavy-measure.lock` shared with the voice benchmarks.
  - Synthetic deterministic scenes (`scenes/scene.html?scene=typical|heavy`) implementing `window.__clipforge.{ready,durationFrames,seek}`, local Windows fonts through `FontFace`, network limited to `file:`/`data:`.
  - `dxgi-adapters.ps1` (adapter LUIDs) and `gpu-sampler.ps1` (GPU engine use per LUID, VRAM, free RAM, browser/FFmpeg working set).
  - `scripts/render/summarize.mjs`: Markdown tables from each command's `latest.json`.
  - Findings encoded in the scripts: `--disable-features=SkiaGraphite` (Graphite made every capture take ~1.3-2 s and the heavy scene non-deterministic), `--disable-lcd-text`, `--use-adapter-luid` in decimal (hex silently disables the GPU), `--force-device-scale-factor` for the beginFrame draft scale, `setparams` for BT.709 tags (FFmpeg 9 ignores `-color_primaries`/`-color_trc` alone), metrics paired by frame index, AMD's "Video Codec Engine" counter name, free RAM through CIM (the `\Memory` counter path is localized on pt-BR Windows), `CLIPFORGE_F0_LOCK_POLL_MS` for the shared lock.
  - Offline `node:test` suite in `tests/render/` (14 tests).
  - Results and recommendations in `references/render-results.md`.

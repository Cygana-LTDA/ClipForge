# Changelog

## Unreleased

- **0.3.0 (2026-12-11, F4 captions of `docs/motor-animacao.md`).** Captions, tech elements and the "Palco preto tech" template.
  - New `references/captions.md`: `text.caption` v1 (`fromWords`) synced to `composition.words` with the modes `punch`, `progressive`, `pill` and `minimal`; keywords as transcript word indexes; the chunking rules (anchor frame, breaks on `maxWords`/punctuation/0.2 s pause/0.8 s span, 0.3 s minimum, 0.2 s hold); default positions kept above y 1300 (caption conservative area) with `y` to reach the 69–78% of the references.
  - New `references/template-tech-stage.md`: `tech-stage.scene` v1 (progressive caption with SelectionBox, 1–2 device mockups with leader-line or chip labels, spec table with highlighted column and crown, gray footnote, reacting mascot), word-timed scenes, the `tech-stage-demo.json` example narrated by the fixture transcript and how to plug a real narration; the elements `text.selection-box`, `label.chip`, `label.leader-line`, `ui.device-mock`, `ui.reaction-mascot` and `ui.spec-table`.
  - `references/document-contract.md` and `references/lint.md`: new blocking validation code `scene.narration.does_not_fit` ("narração não cabe na cena": an interior cut inside a word by more than 3 frames on each side); the reserved `lint.narration.does_not_fit` is not used.
  - `references/package-and-templates.md`: `useNarrationWords()` and the new folders; `references/template-data-sound.md`: golden suites (`--suite data-sound|tech-stage|caption-modes`).
  - `SKILL.md`: links the two new references.
  - `references/captions.md`: zero-length words (Whisper start = end) keep one frame and are always drawn; chunks that would enter on the same frame are merged past the mode limit (rule 5). Shared fixtures `transcripts/narration-zero-length.*` and `documents/*/narration-zero-length-word*`.
  - `references/lint.md`: the drawn scale ignores the ≤ 0.5 px rounding of `offsetHeight`; a 3 px border on a fractional-height box (the caption SelectionBox) no longer reads 2.99 px (false `lint.stroke.too_thin`).

- **0.2.1 (2026-12-11, F2 user feedback on the DataSound chart).** Fixed Y scale by default.
  - `references/elements-data.md` and `references/template-data-sound.md`: new prop `yScale` (`fixed` default, `rescale`) in `data.line-chart` v1, `data-sound.metric` v1 and `data-sound.sequence` v1. `fixed` uses one domain for the whole series (top = series max, base 0 for non-negative data, otherwise the series min): the line starts at its real height and reaches the top only at the peak, and the scale label never changes. `rescale` keeps the previous reference-video look (top follows the visible peak). Documents without `yScale` now draw the fixed chart.
  - `references/audio.md`: Sonify `scale: "series"` is exactly the head height of the fixed chart (`series` ≡ `fixed`); `screen` is the head height of the `rescale` chart. Levels and `animation/fixtures/sonify/score.json` are unchanged.

- **0.2.0 (2026-12-11, F2 audio of `docs/motor-animacao.md`).** Document v2 with music and Sonify.
  - New `references/audio.md`: `audio.music` (track from `clipforge.track-catalog`, volume, ducking under the transcript words, `startSeconds`), `audio.sonify` (mode `pitch`, scale `series`/`screen`, waveform, frequency range, volume), the API mix (−14 LUFS / −1 dBTP, 48 kHz stereo, AAC 128 kbps draft / 320 kbps delivery), how to pick a track and the `audio.*` job failures.
  - `references/document-contract.md`: `clipforge.animation-document` v2 (v1 still accepted), the `audio.music.*` and `audio.sonify.*` codes and their check order.
  - `references/template-data-sound.md`: the Sonify option and the `data-sound-demo-sonify.json` example.
  - `SKILL.md`: links every reference (`elements-data.md`, `template-data-sound.md`, `audio.md`, `studio.md`, `lint.md`), starts new documents on version 2 and lists the audio failures.
  - New `references/lint.md` (F2 layout lint): `POST …/revisions/{rev}/lint`, the `lint.*` codes and thresholds, delivery blocked by lint errors (422 `animation.lint_blocking`), draft never; `references/api.md` and `references/renderer-cli.md` gain the route and the renderer `lint` profile.
  - DataSound: axis labels the line has not reached yet are `#858585` (was `#5C5C5C`, 2.93:1, `lint.contrast.low`).
  - `references/studio.md`: the Studio lists lint issues of a blocked delivery and has a "Rodar lint" button.

- **0.1.0 (2026-12-10, F1 of `docs/motor-animacao.md`).** First version.
  - `SKILL.md`: end-to-end flow for an agent without UI: check the machine (`GET /api/animation/environment`), read the manifest, write a `clipforge.animation-document` v1, validate without saving, save immutable revisions with `expectedCurrentRevisionId`, self-check with frame PNGs and the contact sheet, render `draft`/`delivery`, wait, download and act on each failure code.
  - `references/api.md`: routes, bodies, responses, error format (`code`, `error`, `hint`, `issues`) and PowerShell examples of the `/api/animation` endpoints.
  - Sibling references written with the package and the renderer: `references/document-contract.md`, `references/package-and-templates.md`, `references/renderer-cli.md`.
  - Validation error `audio.narration.transcript_missing` (narration whose audio has no transcript yet) and the fixed order of the narration checks in `references/document-contract.md`; renderer exit code `render.bundle_mismatch` (bundle changed after the render input was written) in `references/renderer-cli.md`.

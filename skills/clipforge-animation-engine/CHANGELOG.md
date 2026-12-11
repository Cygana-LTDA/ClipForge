# Changelog

## Unreleased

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

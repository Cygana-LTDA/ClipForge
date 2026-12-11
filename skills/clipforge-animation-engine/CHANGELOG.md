# Changelog

## Unreleased

- **0.1.0 (2026-12-10, F1 of `docs/motor-animacao.md`).** First version.
  - `SKILL.md`: end-to-end flow for an agent without UI: check the machine (`GET /api/animation/environment`), read the manifest, write a `clipforge.animation-document` v1, validate without saving, save immutable revisions with `expectedCurrentRevisionId`, self-check with frame PNGs and the contact sheet, render `draft`/`delivery`, wait, download and act on each failure code.
  - `references/api.md`: routes, bodies, responses, error format (`code`, `error`, `hint`, `issues`) and PowerShell examples of the `/api/animation` endpoints.
  - Sibling references written with the package and the renderer: `references/document-contract.md`, `references/package-and-templates.md`, `references/renderer-cli.md`.
  - Validation error `audio.narration.transcript_missing` (narration whose audio has no transcript yet) and the fixed order of the narration checks in `references/document-contract.md`; renderer exit code `render.bundle_mismatch` (bundle changed after the render input was written) in `references/renderer-cli.md`.

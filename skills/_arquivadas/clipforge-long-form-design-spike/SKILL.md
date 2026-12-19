---
name: clipforge-long-form-design-spike
description: Run or review the ClipForge Marco 0B long-form editor prototype, compare editor and engine candidates, and reproduce keyboard, accessibility, proxy, and timeline performance measurements on local synthetic fixtures.
metadata:
  version: "0.1.0"
---

# ClipForge Marco 0B design spike

Use this Skill for the disposable long-form prototype and its gate. Read the [gate, criteria and accepted results](references/gate-and-results.md), the [wireframes and tasks](references/wireframes.md), and the [engine comparison](references/engine-comparison.md). The editor architecture that came out of the spike is in `docs/index.html` (section `producao-editor`).

The prototype uses three synthetic assets and a generated sequence. It serves loopback only, uses no production API or SQLite, and stores reversible draft choices only in memory. Route parameters and track structures are fixture details. Run against a clean browser context. Do not use real projects or alter the runtime editor as part of this spike.

## Run

From the repository root on Windows, with Node, Python 3.12+, the existing `frontend` packages, FFmpeg, ffprobe, and a Chromium-based browser installed:

```powershell
node --test skills/clipforge-long-form-design-spike/tests/sequence.test.mjs
python skills/clipforge-long-form-design-spike/scripts/spike.py media
python skills/clipforge-long-form-design-spike/scripts/spike.py build
python skills/clipforge-long-form-design-spike/scripts/spike.py serve
```

Review `http://127.0.0.1:5181/?minutes=30&scene=173#story`. Change the fixture via `?minutes=5`, `?minutes=15`, or `?minutes=30`. Use `#story` or `#timeline` and the `scene` parameter to link to the initial selection. Stop the server with `Ctrl+C` when finished.

### Browser validation

With the server running, prepare the isolated browser harness and run it from a second terminal. A local browser is reused. Set `CHROME_EXECUTABLE` only if the default Chrome or Edge location does not match. If the prototype is on another loopback port, set `CLIPFORGE_SPIKE_URL` accordingly.

```powershell
npm install --prefix artifacts/milestone-0b/tools --no-audit --no-fund --save-exact playwright-core@1.65.1
node skills/clipforge-long-form-design-spike/scripts/browser-check.mjs
```

Read `artifacts/milestone-0b/media-metrics.json` and `browser-metrics.json` for local generation and browser timings. `story.png` and `timeline.png` show the tested flow and `accessibility.txt` records its accessible names and roles. The media step verifies hashes and reuses matching data. A browser rerun begins from the same fixture and replaces its derived report. If interrupted, keep the last complete report and record which stage stopped. Local package installation is the only network step and is unnecessary if the harness is present.

### Review and handoff

- Verify clean startup in the 5-minute fixture and deep link to a distant scene in the 30-minute fixture. Jump to a scene using the number field and confirm the inspector, status, timeline, and preview agree.
- Check keyboard navigation without the mouse, including asset replacement, switching views, one-second movement, and Home/End. Confirm that the browser automation can find the controls by role and name.
- Report per-fixture maximum visible nodes, seek and scroll percentiles, sample sizes, machine/browser, and FFmpeg proxy, thumbnail, and waveform times. Treat warm, reused synthetic proxy timings as a local baseline. Proxy seek measures the first presented frame within one frame of the target. Scroll measures DOM-window update followed by a browser animation-frame callback.
- If media is unavailable, the editor can demonstrate layout and keyboard navigation, but browser validation remains incomplete. If a required role or state is absent, report the failed action. Preserve passing fixture results alongside any incomplete point.
- Present the wireframes and findings for explicit human approval before definitive design. The approval is outside prototype state and does not change production.

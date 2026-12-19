# Marco 0B gate, comparison criteria and accepted results

The goal, the criteria the prototype and the candidates are judged by, the measurements accepted on 2026-11-28 and the decision that came out of them. The architecture that resulted is in `docs/index.html`, section `producao-editor`.

## Objectives

- Map real editing tasks for videos of 5, 15 and 30 minutes.
- Wireframes of Story view, Timeline view, library and inspector.
- A virtualized timeline with hundreds of scenes and thousands of cues.
- Measure seek, thumbnail generation, waveform and preview with proxies.
- Evaluate OpenCut, OpenTimelineIO, libopenshot, MLT and Remotion; audit license, dependencies, activity and Windows distribution (see [engine-comparison.md](engine-comparison.md)).
- A disposable multitrack prototype; a full flow by keyboard and by automation based on the browser accessibility tree.
- Decide the boundary between React UI, ASP.NET API, worker and FFmpeg.

## Comparison criteria

- Compatibility with React/Vite and the local API; works offline.
- License compatible with distribution and monetization.
- Can persist the versioned ClipForge document.
- Deterministic preview that FFmpeg reproduces.
- Performance on long videos; accessibility and shortcuts.
- Cost of maintaining a fork; surface of native dependencies.
- Testable without a browser or real media in the whole suite.

## Accepted results (2026-11-28)

The disposable React prototype exercised Story view, Timeline view, library and inspector. The keyboard and accessibility-tree test opened a scene by deep link, swapped its asset, checked the selection in both views and navigated the timeline by keys and semantic roles. The operator approved the wireframes on 2026-11-28.

| Test project | Scenes / cues | Max timeline items in the DOM | Seek p95 | Scroll to DOM update and next frame p95 |
|---|---:|---:|---:|---:|
| 5 min | 60 / 600 | 71 | 10.0 ms | 9.7 ms |
| 15 min | 180 / 1,800 | 70 | 8.6 ms | 10.0 ms |
| 30 min | 360 / 3,600 | 71 | 9.8 ms | 10.2 ms |

Chrome 157, viewport 1280x1000, eight seeks and seven scrolls per duration. FFmpeg built a 15 s proxy in 553 ms, three thumbnails in 48-73 ms each and a waveform in 74 ms. The test uses three excerpts of the same synthetic proxy and measures virtualization, navigation and seek only: audio parity, effects and composition of long projects still need validation in the definitive flow.

The native libopenshot 1.1.1 probe reproduced a cut and a four-position overlay and matched 24 samples between preview and renders. The choice nevertheless reuses the FFmpeg pipeline and the current installation profile.

## Decision

Build the narrative editor in React/Vite. The ASP.NET API validates commands, persists revisions and coordinates jobs; the Core keeps the deterministic rules; FFmpeg runs the same composition plan for the approval preview and the render. Fast navigation may use proxies. `ClipEditor` stays dedicated to the clip flow, and OpenTimelineIO is a modelling reference only.

## Exit gate

- A recorded decision between building, embedding components or integrating an engine.
- Wireframe approved before the definitive visual implementation.
- The prototype keeps interaction fluid on the test corpus.
- License and distribution risks resolved.
- The current `ClipEditor` does not need rewriting to support the new mode.
- Critical prototype actions are identifiable by route, role and accessible name, with no fixed coordinates and no mandatory drag-and-drop.

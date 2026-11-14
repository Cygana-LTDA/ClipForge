---
name: clipforge-editorial-selection
description: Select editorial clip candidates from a ClipForge analysis package v1 and return only a ClipForge candidate import v2 containing versioned producer provenance and candidateDocument schema v2. Use when a user provides a clipforge.analysis-package export or asks for import-ready candidates; do not use to edit transcripts, invent timestamps, or integrate an LLM provider into ClipForge.
metadata:
  version: "1.1.0"
  input_contract: "clipforge.analysis-package/v1"
  output_contract: "clipforge.candidate-import/v2; candidateDocument/v2"
---

# ClipForge editorial selection

Turn one supported analysis package into one import-ready JSON object. Make editorial judgments; leave validation, timestamps, boundary refinement, deduplication, ranking, persistence, review, and rendering to ClipForge.

Before selecting candidates, read [references/editorial-rubric.md](references/editorial-rubric.md). Read [references/examples.md](references/examples.md) when calibrating a new content type, resolving an ambiguous boundary, or checking a rejected pattern.

## Workflow

1. Accept only an object whose `contract` is `clipforge.analysis-package`, whose `schemaVersion` is `1`, and whose `candidateLimits.candidateSchemaVersion` is `2`. If any differs, stop and request a supported export instead of guessing a migration.
2. Start from `expectedImportIdentity` and preserve its contract, versions, project, revision, hash, and `producer` object exactly; replace only its empty `candidateDocument.candidates` array. Treat the ordered `words` array and its global `index` values as the only transcript evidence.
3. Use an explicit objective, audience, or platform from the user's request when present. Otherwise infer the content type from the transcript and use the neutral objective “select the strongest self-contained excerpts”; do not invent audience or campaign facts.
4. Evaluate contiguous word intervals under the exported `candidateLimits`. Prefer complete, distinct excerpts over filling a quota. An empty `candidates` array is valid when nothing qualifies.
5. For every candidate, verify editorially that the opening works as a hook, the necessary context is inside the interval, the idea develops, and the promised payoff or useful conclusion arrives before the end. Apply these elements according to content type and objective; do not mark every element `present` mechanically.
6. Set `hook` to consecutive, literal transcript words near the candidate start. Set each evidence item to a literal word interval inside the candidate. Titles and justifications may summarize; they must not introduce unsupported claims.
7. Remove incomplete, context-dependent, fabricated, or substantially redundant candidates. When two candidates express the same moment, keep the stronger self-contained interval rather than relying on downstream deduplication.
8. Return exactly one JSON object matching the output shape below. Do not add Markdown fences, prose, comments, timestamps, durations, citations, confidence fields, total scores, or unknown properties.

## External research

Research only when a material factual claim needs contextual verification. Research may help exclude a misleading candidate or calibrate its `value`/`clarity`; it is never transcript evidence and must not add words or facts to the candidate. Never use trends, view counts, engagement benchmarks, or search popularity as a prediction of viral performance. If a material claim remains uncertain, omit that candidate.

## Output shape

```json
{
  "contract": "clipforge.candidate-import",
  "schemaVersion": 2,
  "projectId": "<copy project.id>",
  "transcriptRevisionId": "<copy transcriptRevision.id>",
  "transcriptContentHash": "<copy transcriptRevision.contentHash>",
  "producer": {
    "skillName": "clipforge-editorial-selection",
    "skillVersion": "1.1.0",
    "rubricVersion": "1.0.0"
  },
  "candidateDocument": {
    "schemaVersion": 2,
    "candidates": []
  }
}
```

The exact candidate fields, enums, score anchors, and selection rubric are defined in the editorial reference. The exported limits override examples and defaults.

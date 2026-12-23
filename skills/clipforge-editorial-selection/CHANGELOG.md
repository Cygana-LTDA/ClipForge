# Changelog

## 1.4.1

- `pacing` is rhythm that suits the channel and the request, not density; paused speech no longer loses points by itself. Field, scale, contract and `producer.skillVersion` (1.4.0) do not change.
- Says where an explanation goes (the conversation, outside the JSON), what to ask when “short” or “long” has no number, and when to request a new package.
- Choosing excerpts uses the channel file or one question, not the shared style steps.

## 1.4.0

- Excerpt limits are chosen per request: the export takes them, and the import returns them in the optional `candidateLimits`. Packages without a choice stay as they were.
- Explains why the skill version and the package's `producer.skillVersion` may differ; packages now carry 1.4.0.
- Says what to do when the criterion is unknown and nobody can be asked.
- Adds a synthetic seven-minute package for practice, without an expected answer.

## 1.3.0

- What a good clip is comes from the request or the channel file; the rubric is the neutral starting point. Contract, limits, literal hook and evidence do not change. `producer` is copied from the package, which still carries 1.2.0.

## 1.2.0

- Adds complete chronological block coverage followed by a global consolidation pass.
- Makes global boundary adjustment, semantic deduplication, diversity, and final ordering explicit while preserving word-index-only output.

## 1.1.0

- Changes the output envelope from `clipforge.candidate-import` v1 to v2.
- Preserves explicit Skill and rubric provenance from `expectedImportIdentity` so P3 cohorts can compare versions.
- Does not change the editorial rubric or candidate selection policy.

## 1.0.0

- First supported selection workflow for analysis package v1 and candidate import v1.
- Uses editorial rubric v1.0.0 and candidate document schema v2.
- Archived at `versions/1.0.0/SKILL.md`.

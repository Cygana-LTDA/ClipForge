# Selecting the excerpts

Turn one supported analysis package into one import-ready JSON object. Make the editorial boundary, deduplication, diversity, and global-ranking judgments in the required two-pass workflow. Leave deterministic schema/index validation, timestamp derivation, local safety refinement, persistence, human review, and rendering to ClipForge.

Contents: [Workflow](#workflow) · [Limits of a request](#limits-of-a-request) · [Two names and two versions, on purpose](#two-names-and-two-versions-on-purpose) · [External research](#external-research) · [Output shape](#output-shape)

Input: `clipforge.analysis-package` v1. Output: `clipforge.candidate-import` v2 with `candidateDocument` v2. Do not use this chapter to edit transcripts, invent timestamps or connect an LLM to ClipForge.

Before selecting candidates, read [editorial-rubric.md](editorial-rubric.md) and [two-pass-workflow.md](two-pass-workflow.md). Read [examples.md](examples.md) when calibrating a new content type, resolving an ambiguous boundary, or checking a rejected pattern.

## Workflow

1. Accept only an object whose `contract` is `clipforge.analysis-package`, whose `schemaVersion` is `1`, and whose `candidateLimits.candidateSchemaVersion` is `2`. If any differs, stop and request a supported export instead of guessing a migration.
2. Start from `expectedImportIdentity` and preserve its contract, versions, project, revision, hash, and `producer` object exactly; replace only its empty `candidateDocument.candidates` array. When it carries `candidateLimits`, keep them: they are the limits chosen for this request, and the import is checked against them. Treat the ordered `words` array and its global `index` values as the only transcript evidence.
3. Take what a good clip is from the user's request, then from the channel file ([where it lives](../../../canais/README.md#a-ficha)): objective, audience, platform, preferred structure and length, what to leave out. When neither says it and you can ask, ask once, in one message. Choosing excerpts creates no style, so the shared style steps do not apply here: the channel file or that one question is enough. If the request says “short” or “long” without a number, the same message asks for the range in seconds, showing the package's limits ([Limits of a request](#limits-of-a-request)). When you cannot ask (the run is unattended or only the JSON may be returned), infer the content type from the transcript, use the neutral objective “select the strongest self-contained excerpts”, keep excerpts of different tones and paces, and do not invent audience or campaign facts. The JSON has no place for that assumption: state it outside the file when you can talk to the user, and otherwise let the `justification` say what each excerpt is good for. The channel's criterion outranks the rubric's preferences, never the contract, the exported limits, the literal hook, or the evidence.
4. Perform the two-pass workflow. In pass one, cover the complete ordered word range in chronological blocks and extract a deliberately over-complete provisional pool from every block. In pass two, compare the full pool globally, refine boundaries only against official word indexes, remove duplicates, enforce chronological/topic/recipe diversity, rank, and keep no more than `maximumCandidates`.
5. For every provisional and final candidate, verify editorially that the opening gives a reason to stay, the necessary context is inside the interval, and the excerpt delivers what its opening sets up before the end. Apply these elements according to content type and objective; do not mark every element `present` mechanically.
6. Set `hook` to consecutive, literal transcript words near the candidate start. Set each evidence item to a literal word interval inside the candidate. Titles and justifications may summarize; they must not introduce unsupported claims.
7. Prefer complete, distinct excerpts over filling a quota. An empty final `candidates` array is valid. Order the final array from strongest to weakest after the global pass; do not expose provisional candidates or block notes.
8. Return exactly one JSON object matching the output shape below. Do not add Markdown fences, prose, comments, timestamps, durations, citations, confidence fields, total scores, intermediate-pass data, or unknown properties. That is about the file. When the person asks why an excerpt was chosen or left out, or about an assumption, answer in the conversation, outside the JSON: save the JSON to its own file and explain in the message, or, when the reply itself is the JSON, explain in the next one.

## Limits of a request

`candidateLimits` holds the length, word count, and share of speech an excerpt must meet. They are choices of the request, not a definition of a good clip. The program's own values (15 to 75 s, 8 words, 0.35 of speech) apply when nobody chose others.

If the request asks for something the package does not allow (a 6-second reaction, a two-minute story, a slow passage with long silences), do not return a candidate that breaks the limits: the import refuses it. Ask for a new export with the limits the request needs, before selecting. Compare the range in seconds with `minimumDurationSeconds` and `maximumDurationSeconds`: inside them, select with this package and respect the narrower range; if any part of it falls outside, a new export is needed. When nobody can say what “short” or “long” means, stay within the package, lean toward that end where the excerpt is still complete, and treat it as an assumption.

```text
GET /api/projects/{id}/analysis-package?minimumDurationSeconds=5&maximumDurationSeconds=150&minimumSpokenWordCount=3&minimumSpeechCoverageRatio=0.1
```

Every parameter is optional; the ones left out keep the program's value. The same choice is under **Limites dos trechos** in the browser. Two limits do not move: 180 seconds, the longest clip ClipForge cuts, and one word, because times come from words.

## Two names and two versions, on purpose

`producer.skillName` is `clipforge-editorial-selection`. It was the name of a Skill that is now this chapter, and it stays as a value of the contract: the program writes it in every package and refuses an import with another one, and packages already exported carry it. Never replace it with the name of this Skill.

The version of this Skill (`metadata.version`) counts every revision of its text. `producer.skillVersion` in the package is the version of the selection procedure the program exports for, and it changes only when the exchange or the procedure does. They may differ. Always copy the one in `expectedImportIdentity`; never replace it with this skill's version. An older package keeps its own number and is still accepted.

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
    "skillVersion": "<copy expectedImportIdentity.producer.skillVersion>",
    "rubricVersion": "<copy expectedImportIdentity.producer.rubricVersion>"
  },
  "candidateDocument": {
    "schemaVersion": 2,
    "candidates": []
  }
}
```

The exact candidate fields, enums, score anchors, and selection rubric are defined in the editorial reference. The exported limits override examples and defaults.

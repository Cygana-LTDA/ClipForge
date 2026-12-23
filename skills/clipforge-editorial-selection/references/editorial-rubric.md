# Editorial rubric v1.0.0

Use this rubric only for editorial selection. Its preferences are a neutral starting point: when the request or the channel file defines a good clip differently, follow that definition and record the fit in `contentFit` and `justification`. The analysis package owns identity, word indexes, and limits. ClipForge owns deterministic validation and all time calculations.

## Adapt structure to the content

- `storytelling`: the opening creates curiosity or tension; context identifies the situation and stakes; development changes or escalates the situation; payoff resolves, reveals, or lands the lesson.
- `humor_stream`: the opening establishes a premise; context is only what the joke needs; development builds rhythm or expectation; payoff contains the punchline or comic turn. Use `notApplicable` only when an element genuinely does not apply, not to excuse a missing ending.
- `informative`: the opening states a useful claim, question, or contrast; context makes the subject intelligible; development explains the mechanism or reasoning; payoff delivers a conclusion, implication, or memorable takeaway.
- `tutorial`: the opening names the problem or promised result; context includes essential prerequisites; development contains actionable steps in a usable order; payoff shows the result, check, or decisive caveat.
- `other`: state the closest honest recipe and judge whether the excerpt creates and fulfills a clear expectation. Do not force a story arc onto material that uses another coherent structure.

Match the user's objective without weakening factual support or self-containment. For education, favor useful explanation and retention. For awareness, favor a clear problem and consequence. For consideration or conversion, favor demonstrated value and resolved objections, but reject unsupported promises. No objective makes popularity predictable.

## Candidate boundaries

Choose one contiguous inclusive interval `[startWordIndex, endWordIndex]`.

- Start early enough to resolve pronouns, comparisons, responses, and references such as “isso”, “ele”, “depois”, or “como eu disse”. Do not start on a dependent clause merely because it sounds energetic.
- End after the answer, punchline, result, consequence, or usable takeaway. Do not cut immediately before the explanation completes.
- Keep only context required for comprehension and payoff. Remove greetings, housekeeping, repeated setup, and unrelated trailing material when the remaining interval stays coherent.
- Respect every exported `candidateLimits` field. Use the package's local word timings only to screen intervals against minimum/maximum duration, keep at least `minimumSpokenWordCount`, keep the share of speech at or above `minimumSpeechCoverageRatio` (above it, denser is not better), never exceed `maximumCandidates`, and keep `candidateSchemaVersion` unchanged. Do not emit timestamps or treat a derived time as authoritative; ClipForge validates the interval and derives final times locally.
- Avoid candidates that substantially overlap in wording and deliver the same payoff. Distinct excerpts may share brief framing only when they deliver materially different value.

## Literal hook and evidence

`hook` must reproduce consecutive words that occur near the beginning of the candidate. Preserve the spoken wording; harmless differences in capitalization or punctuation are unnecessary and should be avoided.

`evidence` contains one to four word ranges, with no text field. Every range must be ordered and fully inside the candidate. Include ranges that support the opening promise, the key development, and the payoff when those are separate. External sources, titles, summaries, and inferred facts are never evidence.

## Required candidate object

Use exactly these properties:

```json
{
  "startWordIndex": 0,
  "endWordIndex": 37,
  "title": "A decisão antes da automação",
  "hook": "Pare de automatizar antes de entender",
  "narrativeRecipe": "informative",
  "narrativeElements": {
    "hook": "present",
    "context": "present",
    "development": "present",
    "payoff": "present",
    "selfContainment": "present",
    "clarity": "present"
  },
  "evidence": [
    { "startWordIndex": 0, "endWordIndex": 11 },
    { "startWordIndex": 12, "endWordIndex": 26 },
    { "startWordIndex": 27, "endWordIndex": 37 }
  ],
  "justification": "A abertura contrasta automação e decisão humana, o meio oferece uma sequência prática e o fim entrega a consequência.",
  "scores": {
    "hookStrength": 8,
    "selfContainment": 9,
    "payoff": 8,
    "clarity": 9,
    "value": 8,
    "pacing": 8,
    "contentFit": 9
  }
}
```

Allowed `narrativeRecipe` values are `storytelling`, `humor_stream`, `informative`, `tutorial`, and `other`. Every narrative element is `present`, `absent`, or `notApplicable`.

## Score anchors

Score each dimension independently from 0 to 10. Use 0–2 for absent or actively harmful, 3–4 for weak, 5–6 for serviceable, 7–8 for strong, and 9–10 for exceptional evidence in this transcript. Avoid uniform scores.

- `hookStrength`: immediate curiosity, tension, utility, surprise, or relevance in the actual opening words.
- `selfContainment`: understandable without unseen setup, visuals, names, or prior questions.
- `payoff`: degree to which the interval fulfills its opening expectation.
- `clarity`: intelligibility of wording and progression.
- `value`: entertainment, insight, emotion, or practical usefulness actually delivered.
- `pacing`: rhythm that suits the channel and the request, without empty stretches that serve nothing. Slow speech and meaningful pauses are not a defect in a calm channel; dense speech is not a merit by itself.
- `contentFit`: fit to the inferred content type and the user's stated objective.

Scores describe editorial qualities; they are not predicted views, reach, conversion, or virality.

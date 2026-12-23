# Examples and rejection patterns

The complete positive fixtures are in [fixtures/informative.expected-candidate-import.json](fixtures/informative.expected-candidate-import.json) and [fixtures/storytelling.expected-candidate-import.json](fixtures/storytelling.expected-candidate-import.json). They are paired with analysis packages in the same directory and are validated by the ClipForge test suite.

[fixtures/open-kiln.analysis-package.json](fixtures/open-kiln.analysis-package.json) is a longer synthetic package for practice. It has no expected answer on purpose: different requests should lead to different excerpts.

## Positive patterns

### Informative, objective: teach a decision process

Select the full progression from “Pare de automatizar...” through the ordered decision process and its consequence. The hook is literal, the middle explains what to do, and the ending states why it matters. See the informative fixture.

### Storytelling, objective: communicate a sales lesson

Select the failure, the changed behavior, the discovery, and the lasting lesson. Beginning only at “Quando pedi...” would remove the mistake that gives the change meaning. See the storytelling fixture.

## Reject these patterns

### Incomplete development

Reject an interval that states a premise and begins an explanation but stops before the result, punchline, answer, or takeaway. A structurally valid range is still editorially incomplete.

### Redundant candidates

Do not return both a broad interval and a slightly shifted interval when they use the same development and land the same payoff. Keep the version with the clearest literal hook and least required setup.

### Invented support

Reject a candidate whose proposed hook paraphrases or strengthens the transcript, or whose justification depends on a claim not spoken in the interval. Never add a text property to `evidence`; the indexed words are the evidence.

### Missing context

Reject an energetic fragment beginning with a response, pronoun, comparison, or transition whose referent lies outside the candidate. Expand the start to include the minimum context if the exported limits permit it; otherwise omit the candidate.

### External popularity inference

Search results, trends, competitor views, and engagement averages do not show that this excerpt will go viral. Do not raise scores or select a weaker candidate for that reason. External research is limited to checking material factual context.

The machine-readable catalog [fixtures/editorial-cases.json](fixtures/editorial-cases.json) records the positive and negative fixture decisions.

# Two-pass chronological and global selection

Use this procedure internally. The output remains the closed candidate-import contract and must not contain block metadata or intermediate candidates.

## Pass one: complete chronological coverage

1. Read the package's ordered `words` range from the first index through the last. Partition it into consecutive working blocks sized for reliable comparison. Use a small word overlap only to avoid losing a moment that crosses a block edge.
2. Visit every block exactly once in chronological order. Do not stop after finding strong early moments and do not sample only high-energy-looking sections.
3. Extract a provisional pool of complete candidate intervals. A provisional interval may cross a block boundary when the official neighboring words are needed for context or payoff.
4. Record internally the block range and the reason each provisional item qualifies. These notes are working state only; the import schema does not accept them.
5. Keep word indexes as the sole anchors. Local timestamps may screen exported duration limits, but they never enter the output.

Choose block size adaptively: smaller blocks for dense conversation or rapid topic changes, larger blocks for continuous explanation. The blocks together must cover the full transcript without gaps.

## Pass two: global consolidation

Compare every provisional candidate against the full pool before selecting the final array.

1. Recheck start and end indexes against the official ordered words. Expand for unresolved references or a missing payoff; trim greetings, repeated setup, or unrelated tails. Reject an item if a complete interval cannot fit the exported limits.
2. Deduplicate by delivered idea and payoff, not only by overlap. When variants compete, keep the one with the clearest literal hook, sufficient context, strongest ending, and least excess.
3. Build diversity across the complete source. Prefer meaningful separation in chronology, topic, insight/payoff, emotional tone, and narrative recipe. Diversity never rescues a weak or incomplete item.
4. Rank the remaining pool globally using the rubric's independent scores. Resolve close calls in this order: self-containment, payoff, clarity, value, hook, pacing, then content fit. Do not invent a total-score field.
5. Keep at most `maximumCandidates`, ordered strongest to weakest. Re-run redundancy and limit checks on that final array.

ClipForge will validate indexes, derive timestamps from official words, refine boundaries deterministically, and run its own safety deduplication after import. The global pass should still deliver a clean final set rather than relying on those safeguards for editorial work.

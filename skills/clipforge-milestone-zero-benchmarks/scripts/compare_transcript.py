"""Compare Whisper diagnostic output with a known benchmark corpus prefix."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


def words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text.lower())


def edit_counts(reference: list[str], hypothesis: list[str]) -> dict[str, int]:
    rows = [[(0, 0, 0, 0)] * (len(hypothesis) + 1) for _ in range(len(reference) + 1)]
    for i in range(1, len(reference) + 1):
        rows[i][0] = (i, i, 0, 0)
    for j in range(1, len(hypothesis) + 1):
        rows[0][j] = (j, 0, j, 0)
    for i, expected in enumerate(reference, 1):
        for j, actual in enumerate(hypothesis, 1):
            if expected == actual:
                rows[i][j] = rows[i - 1][j - 1]
                continue
            deletion = rows[i - 1][j]
            insertion = rows[i][j - 1]
            substitution = rows[i - 1][j - 1]
            candidates = [
                (deletion[0] + 1, deletion[1] + 1, deletion[2], deletion[3]),
                (insertion[0] + 1, insertion[1], insertion[2] + 1, insertion[3]),
                (substitution[0] + 1, substitution[1], substitution[2], substitution[3] + 1),
            ]
            rows[i][j] = min(candidates)
    distance, deletions, insertions, substitutions = rows[-1][-1]
    return {"distance": distance, "deletions": deletions, "insertions": insertions, "substitutions": substitutions}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--transcript", type=Path, required=True)
    parser.add_argument("--segments", type=int, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    transcript = json.loads(args.transcript.read_text(encoding="utf-8"))
    reference = words(" ".join(item["text"] for item in corpus["segments"][: args.segments]))
    hypothesis = words(" ".join(item.get("text", "") for item in transcript["segments"]))
    counts = edit_counts(reference, hypothesis)
    report = {"referenceWords": len(reference), "hypothesisWords": len(hypothesis), **counts, "diagnosticWer": round(counts["distance"] / max(1, len(reference)), 5), "caveat": "Whisper disagreement is diagnostic and is not definitive evidence of a TTS defect."}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

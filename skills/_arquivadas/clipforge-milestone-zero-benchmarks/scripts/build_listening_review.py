"""Build a local, blinded voice listening panel from matching corpus fragments."""

from __future__ import annotations

import argparse
import csv
import html
import json
import random
import shutil
from pathlib import Path

from voice_benchmark import load_corpus, sha256


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--voice", metavar="LABEL=FRAGMENT_DIRECTORY", action="append", required=True)
    parser.add_argument("--segment", action="append", required=True)
    parser.add_argument("--seed", type=int, required=True)
    args = parser.parse_args()

    digest, segments = load_corpus(args.corpus, None)
    texts = {segment["id"]: segment["text"] for segment in segments}
    if len(set(args.segment)) != len(args.segment) or any(identifier not in texts for identifier in args.segment):
        parser.error("Use distinct segment IDs present in the corpus")
    sources = [argument.partition("=") for argument in args.voice]
    if len(sources) < 2 or any(not label or not value for label, _, value in sources):
        parser.error("Provide at least two --voice LABEL=FRAGMENT_DIRECTORY arguments")
    if len({label for label, _, _ in sources}) != len(sources):
        parser.error("Voice labels must be distinct")

    # Keep the same blind ID across passages so a listener can score timbre
    # consistency without seeing the identity or filenames of the source WAVs.
    random.Random(args.seed).shuffle(sources)
    voices = []
    for index, (label, _, directory) in enumerate(sources, 1):
        folder = Path(directory)
        identity = json.loads((folder.parent.parent / "identity.json").read_text(encoding="utf-8"))
        if identity["corpusSha256"] != digest:
            raise RuntimeError(f"Voice {label} belongs to another corpus")
        samples = [(identifier, folder / f"{identifier}.wav") for identifier in args.segment]
        voices.append({"blindId": f"V{index:02d}", "voice": label,
                       "samples": {identifier: sha256(path) for identifier, path in samples}, "folder": folder})

    output = args.output_dir
    key_path = output / "answer-key.json"
    key = {"corpusSha256": digest, "voices": [{name: value for name, value in voice.items() if name != "folder"} for voice in voices]}
    if key_path.exists() and json.loads(key_path.read_text(encoding="utf-8")) != key:
        raise RuntimeError("Existing review belongs to another run. Choose a separate output directory.")
    audio_dir = output / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    passages = []
    for identifier in args.segment:
        controls = []
        for voice in voices:
            blind_id = voice["blindId"]
            filename = f"{identifier}-{blind_id}.wav"
            target = audio_dir / filename
            if not target.exists() or sha256(target) != voice["samples"][identifier]:
                shutil.copyfile(voice["folder"] / f"{identifier}.wav", target)
            controls.append(f'<div><strong>{blind_id}</strong><audio controls preload="none" aria-label="{blind_id}, {identifier}" src="audio/{filename}"></audio></div>')
        passages.append(f'<section><h2>{identifier}</h2><p>{html.escape(texts[identifier])}</p><div class="samples">{"".join(controls)}</div></section>')

    (output / "index.html").write_text(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>ClipForge Voice Review</title><style>
body{{font:16px/1.55 system-ui,sans-serif;max-width:60rem;margin:2rem auto;padding:0 1rem;color:#202733;background:#f6f7fb}}
section{{background:white;padding:1rem 1.5rem;margin:1rem 0;border:1px solid #c9d1df;border-radius:.5rem}}
.samples{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(16rem,100%),1fr));gap:1rem}}
audio{{display:block;max-width:100%}}
</style></head><body><main><h1>ClipForge Voice Review</h1>
<p>Listen to every voice reading the same passages. Enter 1–5 scores in <a href="scorecard.csv">the scorecard</a>
for naturalness, clarity, rhythm, credibility, and timbre consistency. Use 1 for poor and 5 for excellent.
Record the passage and exact words for pronunciation, omissions, repetitions, or invented words.
Mark whether each voice is acceptable for English narration. At least one acceptable voice is required to pass the listening review.
Reveal the identities after scoring.</p>
{"".join(passages)}</main></body></html>
""", encoding="utf-8")
    scorecard = output / "scorecard.csv"
    if not scorecard.exists():
        with scorecard.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.writer(stream)
            writer.writerow(["voice", "naturalness_1_to_5", "clarity_1_to_5", "rhythm_1_to_5", "credibility_1_to_5", "timbre_consistency_1_to_5", "acceptable_yes_or_no", "defects_and_notes"])
            for voice in voices:
                writer.writerow([voice["blindId"], "", "", "", "", "", "", ""])
    key_path.write_text(json.dumps(key, indent=2) + "\n", encoding="utf-8")
    print(output / "index.html")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Create the deterministic English regression corpus for ClipForge Marco 0."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path


SEEDS = [
    ("news", "neutral", "short", "At 7:30 a.m. on Tuesday, March 12, 2024, the regional transit office reopened the north bridge after a forty-eight-hour safety inspection."),
    ("news", "neutral", "medium", "A quarterly report from Meridian Research says household battery installations rose 18.6 percent, from 42,150 units to 49,990 units. Analysts Priya Nair and Daniel Okafor cautioned that one strong quarter does not establish a long-term trend."),
    ("news", "dramatic", "long", "The storm reached Port Sterling just after midnight. Wind pushed rain beneath the station doors, emergency radios repeated the code Alpha Seven, and a backup generator failed for ninety seconds. Then the lights returned, the pumps restarted, and the evacuation train departed with all 312 passengers accounted for."),
    ("story", "neutral", "short", "Maya placed the brass key beside the blue envelope and waited for Jonah to notice."),
    ("story", "dramatic", "medium", "The elevator stopped between floors. Elena Ruiz heard three knocks from the shaft, counted to ten, and pressed the alarm again. A calm voice answered, but it knew her name before she had spoken."),
    ("story", "dramatic", "long", "For eleven years, Marcus Vale had avoided the lighthouse at Cape Arden. On October 31, he returned with a notebook, a compass, and the final recording made by his sister. The tape contained only waves at first. At minute 4:17, a bell rang from a tower that had been silent since 1986."),
    ("numbers", "neutral", "medium", "The invoice lists 1,204 components at $17.45 each, a 6.25 percent tax, and a delivery charge of $318. The reference number is N Q R dash 2048, and the support line ends in 0 7 3 9."),
    ("science", "neutral", "long", "NASA, NOAA, and the ESA use different instruments to observe the same atmosphere. Agreement among independent measurements can increase confidence, while disagreement can reveal calibration errors, sampling bias, or a genuinely unusual event. The acronym LIDAR is commonly pronounced like the word radar with an L."),
    ("business", "neutral", "medium", "Chief financial officer Aisha Bennett told the board that revenue reached 3.4 million dollars, operating costs were 2.9 million, and the remaining margin should not be confused with free cash flow."),
    ("dialogue", "dramatic", "short", "Do not open that door, Noah. We have exactly seventeen seconds left."),
    ("dates", "neutral", "medium", "The archive includes entries from July 4, 1776; December 17, 1903; January 1, 2000; and February 29, 2024. Each date should be spoken clearly without dropping the year."),
    ("names", "neutral", "long", "The panel welcomed Siobhan O'Connor, José Álvarez, Nguyễn Minh Anh, Chiwetel Nwosu, and Zoe Kravitz. The moderator explained that pronunciation should remain careful even when the surrounding sentence is fast, technical, or emotionally charged."),
]


def build_segments(target_words: int) -> list[dict]:
    segments: list[dict] = []
    words = 0
    cycle = 1
    while words < target_words:
        for category, tone, length_class, seed in SEEDS:
            text = f"Regression passage {cycle}. {seed} This fixed passage is read for comparison across voices and future software revisions."
            count = len(text.split())
            segments.append({"id": f"segment-{len(segments) + 1:04d}", "category": category, "tone": tone, "lengthClass": length_class, "text": text, "wordCount": count})
            words += count
            if words >= target_words:
                break
        cycle += 1
    return segments


def serialize(target_words: int, words_per_minute: int) -> tuple[dict, str]:
    segments = build_segments(target_words)
    text = "\n\n".join(item["text"] for item in segments) + "\n"
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
    word_count = sum(item["wordCount"] for item in segments)
    document = {"schema": "clipforge.milestone-zero.voice-corpus", "version": 1, "sha256": digest, "wordCount": word_count, "assumedWordsPerMinute": words_per_minute, "estimatedDurationSeconds": round(word_count * 60 / words_per_minute, 2), "segments": segments}
    return document, text


def write_stable(path: Path, content: str, force: bool) -> None:
    if path.exists():
        current = path.read_text(encoding="utf-8")
        if current == content:
            return
        if not force:
            raise RuntimeError(f"Refusing to replace conflicting corpus artifact: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--target-words", type=int, default=4_800)
    parser.add_argument("--words-per-minute", type=int, default=150)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()
    if args.target_words * 60 / args.words_per_minute < 1_800:
        raise ValueError("Marco 0 requires an estimated corpus duration of at least 30 minutes")
    document, corpus_text = serialize(args.target_words, args.words_per_minute)
    write_stable(args.output_dir / "voice-corpus.txt", corpus_text, args.force)
    write_stable(args.output_dir / "voice-corpus.json", json.dumps(document, ensure_ascii=False, indent=2) + "\n", args.force)
    print(json.dumps({key: document[key] for key in ("sha256", "wordCount", "estimatedDurationSeconds")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

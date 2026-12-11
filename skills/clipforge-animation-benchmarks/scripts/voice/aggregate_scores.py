"""Join exported listener scorecards with the answer key and rank voices.

Usage (any Python 3.12, standard library only):

    python aggregate_scores.py --key <voice-root>/panel-key/pt-BR-answer-key.json \
        --scorecards <folder with scorecard-*.json|csv> [--metrics <voice-root>/results/voice-metrics.json]

A scorecard from another panel (different panelId) or language is rejected,
not silently mixed. Each voice gets the mean of every rating per dimension,
an overall mean (mean of the three dimensions) and the per-listener means.
The section 9 criterion compares each candidate with the BEST Kokoro voice of
the same language (the stricter reading of "0.5 above Kokoro") and, when
--metrics is given, adds the objective WER <= 3 % and RTF <= 1 checks.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
from pathlib import Path

DIMENSIONS = ("naturalness", "expressiveness", "pronunciation")
SCHEMA = "clipforge.animation-f0.voice-scorecard"
MIN_LISTENERS = 3
HUMAN_DELTA = 0.5


def read_scorecard(path: Path) -> dict:
    if path.suffix.lower() == ".json":
        card = json.loads(path.read_text(encoding="utf-8"))
        if card.get("schema") != SCHEMA:
            raise ValueError(f"{path.name} is not a voice scorecard")
        return card
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if not rows:
        raise ValueError(f"{path.name} is empty")
    first = rows[0]
    return {"schema": SCHEMA, "panelId": first["panelId"], "language": first["language"], "listener": first["listener"],
            "nativeSpeaker": first["nativeSpeaker"].strip().lower() == "true",
            "scores": [{"clipId": row["clipId"], **{dimension: int(row[dimension]) if row[dimension] else None for dimension in DIMENSIONS},
                        "note": row.get("note", "")} for row in rows]}


def validate(card: dict, key: dict) -> list[str]:
    if card["panelId"] != key["panelId"] or card["language"] != key["language"]:
        raise ValueError(f"Scorecard of {card.get('listener')} belongs to panel {card['panelId']} ({card['language']}), "
                         f"not {key['panelId']} ({key['language']})")
    known = {clip["clipId"] for clip in key["clips"]}
    warnings = []
    for score in card["scores"]:
        if score["clipId"] not in known:
            raise ValueError(f"Unknown clip {score['clipId']} in scorecard of {card['listener']}")
        for dimension in DIMENSIONS:
            value = score.get(dimension)
            if value is not None and value not in (1, 2, 3, 4, 5):
                raise ValueError(f"Score out of range in scorecard of {card['listener']}: {value}")
    rated = sum(1 for score in card["scores"] if all(score.get(dimension) for dimension in DIMENSIONS))
    if rated < len(known):
        warnings.append(f"{card['listener']}: {rated}/{len(known)} clips fully rated")
    return warnings


def aggregate(key: dict, cards: list[dict], include_non_native: bool = False) -> dict:
    by_clip = {clip["clipId"]: clip for clip in key["clips"]}
    listeners = [card for card in cards if include_non_native or card.get("nativeSpeaker")]
    if len({card["listener"] for card in listeners}) != len(listeners):
        raise ValueError("Two scorecards share a listener name")
    voices: dict[str, dict] = {}
    for card in listeners:
        for score in card["scores"]:
            clip = by_clip[score["clipId"]]
            entry = voices.setdefault(clip["voice"], {"voice": clip["voice"], "system": clip["system"], "kind": clip["kind"],
                                                      "ratings": {dimension: [] for dimension in DIMENSIONS}, "perListener": {}})
            for dimension in DIMENSIONS:
                if score.get(dimension):
                    entry["ratings"][dimension].append(score[dimension])
                    entry["perListener"].setdefault(card["listener"], []).append(score[dimension])
    rows = []
    for entry in voices.values():
        means = {dimension: round(statistics.mean(values), 3) if values else None for dimension, values in entry["ratings"].items()}
        complete = [value for value in means.values() if value is not None]
        rows.append({"voice": entry["voice"], "system": entry["system"], "kind": entry["kind"], **means,
                     "overall": round(statistics.mean(complete), 3) if len(complete) == len(DIMENSIONS) else None,
                     "ratings": sum(len(values) for values in entry["ratings"].values()),
                     "listeners": len(entry["perListener"]),
                     "perListenerOverall": {name: round(statistics.mean(values), 3) for name, values in sorted(entry["perListener"].items())}})
    anchors = [row["overall"] for row in rows if row["kind"] == "anchor" and row["system"].startswith("kokoro") and row["overall"] is not None]
    best_kokoro = max(anchors) if anchors else None
    for row in rows:
        row["deltaVsBestKokoro"] = None if best_kokoro is None or row["overall"] is None else round(row["overall"] - best_kokoro, 3)
        row["humanOk"] = None if row["deltaVsBestKokoro"] is None or row["kind"] == "anchor" else row["deltaVsBestKokoro"] >= HUMAN_DELTA
    rows.sort(key=lambda row: -(row["overall"] or 0))
    return {"panelId": key["panelId"], "language": key["language"], "listeners": sorted(card["listener"] for card in listeners),
            "excludedNonNative": sorted(card["listener"] for card in cards if card not in listeners),
            "enoughListeners": len(listeners) >= MIN_LISTENERS, "bestKokoroOverall": best_kokoro, "voices": rows}


def attach_objective(result: dict, metrics: dict) -> None:
    by_voice = {row["voice"]: row for row in metrics["voices"]}
    for row in result["voices"]:
        objective = by_voice.get(row["voice"], {})
        row["wer"] = (objective.get("asr") or {}).get("wer")
        row["rtfWarmAggregate"] = objective.get("rtfWarmAggregate")
        checks = [row.get("humanOk"), (objective.get("objective") or {}).get("werOk"), (objective.get("objective") or {}).get("rtfOk")]
        row["passesCriterion"] = None if row["kind"] == "anchor" or any(check is None for check in checks) else all(checks)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--key", type=Path, required=True)
    parser.add_argument("--scorecards", type=Path, required=True, help="Folder with exported scorecard JSON/CSV files")
    parser.add_argument("--metrics", type=Path)
    parser.add_argument("--include-non-native", action="store_true", help="Count listeners who did not tick the native box")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    key = json.loads(args.key.read_text(encoding="utf-8"))
    cards, warnings = [], []
    for path in sorted(args.scorecards.iterdir()):
        if path.suffix.lower() in (".json", ".csv") and path.name.startswith("scorecard"):
            card = read_scorecard(path)
            if card["language"] != key["language"]:
                continue
            warnings += validate(card, key)
            cards.append(card)
    result = aggregate(key, cards, args.include_non_native)
    if args.metrics:
        attach_objective(result, json.loads(args.metrics.read_text(encoding="utf-8")))
    result["warnings"] = warnings + ([] if result["enoughListeners"] else [f"Fewer than {MIN_LISTENERS} listeners counted"])
    output = args.output or args.key.with_name(f"{key['language']}-scores.json")
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

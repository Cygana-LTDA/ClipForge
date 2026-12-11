"""Build the offline blind listening panel and its separate answer key.

For each language a balanced subset is drawn (default: 2 narrative,
2 emotion, 1 numbers, 1 long, 2 hooks = 8 sentences). Every voice of that
language contributes one clip per sentence; the seed rotates across sentences
so no system is judged on its luckiest draw. Clips are copied from the
-16 LUFS set, resampled to 48 kHz PCM16 (so file properties do not reveal the
model's native rate) and renamed to random IDs.

The page (`panel/<lang>/index.html`) is fully offline: no network, fonts or
scripts from elsewhere. It shows only random clip IDs. The answer key goes
to `panel-key/`, a sibling folder the page never references; do not open it
before every listener has exported a scorecard.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import random
import subprocess
from pathlib import Path

import bench_common as common
import corpus as corpus_module

PANEL_COMPOSITION = {"narrative": 2, "emotion": 2, "numbers": 1, "long": 1, "hook": 2}
SCORECARD_SCHEMA = "clipforge.animation-f0.voice-scorecard"


def select_sentences(sentences: list[dict], language: str, seed: int, composition: dict = PANEL_COMPOSITION) -> list[str]:
    rng = random.Random(f"{seed}:{language}:sentences")
    chosen = []
    for category, count in composition.items():
        pool = sorted(item["id"] for item in sentences if item["lang"] == language and item["category"] == category)
        if len(pool) < count:
            raise ValueError(f"Not enough {category} sentences for {language}")
        chosen += rng.sample(pool, count)
    return chosen


def assign_clips(sentence_ids: list[str], voices: list[str], available: dict[tuple[str, str, int], dict],
                 seeds: tuple[int, ...], seed: int) -> tuple[list[dict], list[dict]]:
    """Pick one clip per (sentence, voice) with rotating seeds; return clips and gaps.

    `available` maps (voice, sentence, seed) to a usable clip record.
    """
    rng = random.Random(f"{seed}:clip-ids")
    used_ids: set[str] = set()
    clips, missing = [], []
    for voice_index, voice in enumerate(voices):
        for sentence_index, sentence in enumerate(sentence_ids):
            start = (sentence_index + voice_index) % len(seeds)
            rotation = seeds[start:] + seeds[:start]
            match = next(((candidate, available[(voice, sentence, candidate)]) for candidate in rotation
                          if (voice, sentence, candidate) in available), None)
            if match is None:
                missing.append({"voice": voice, "sentence": sentence})
                continue
            while (clip_id := f"{rng.getrandbits(32):08x}") in used_ids:
                pass
            used_ids.add(clip_id)
            clips.append({"clipId": clip_id, "voice": voice, "sentence": sentence, "seed": match[0], **match[1]})
    # Shuffle so key order and page order carry no information about voices.
    rng.shuffle(clips)
    return clips, missing


def panel_id(clips: list[dict]) -> str:
    material = "|".join(sorted(f"{clip['clipId']}={clip['voice']}" for clip in clips))
    return hashlib.sha256(material.encode("utf-8")).hexdigest()[:12]


def page_payload(language: str, identifier: str, sentence_ids: list[str], texts: dict[str, str], clips: list[dict]) -> dict:
    """Everything the page may know: texts and random clip IDs, nothing else."""
    return {"schema": SCORECARD_SCHEMA, "panelId": identifier, "language": language,
            "sentences": [{"id": f"F{index + 1}", "text": texts[sentence],
                           "clips": sorted(clip["clipId"] for clip in clips if clip["sentence"] == sentence)}
                          for index, sentence in enumerate(sentence_ids)]}


def resample(ffmpeg: str, source: Path, target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-ac", "1", "-ar", "48000",
                    "-c:a", "pcm_s16le", "-map_metadata", "-1", "-fflags", "+bitexact", str(target)], check=True)


def available_clips(voice_root: Path, voice: dict, corpus: dict, config: str) -> dict[tuple[str, str, int], dict]:
    records = common.valid_records(voice_root, voice["id"], config, corpus["sha256"])
    loudness = common.latest_by_key(common.read_jsonl(voice_root / "loudness" / f"{voice['id']}.jsonl"), "rawFile")
    result = {}
    for record in records.values():
        if record["status"] != "ok" or record.get("repeatOf"):
            continue
        entry = loudness.get(record["rawFile"])
        clip = voice_root / "clips" / voice["id"] / record["rawFile"]
        if entry and entry.get("clipSha256") and clip.exists():
            result[(voice["id"], record["sentence"], record["seed"])] = {"key": record["key"], "rawFile": record["rawFile"],
                                                                        "clipSha256": entry["clipSha256"], "configHash": config}
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice-root", type=Path, required=True)
    parser.add_argument("--language", action="append", choices=("pt-BR", "en"))
    parser.add_argument("--seed", type=int, default=20261210)
    parser.add_argument("--ffmpeg", default="ffmpeg")
    parser.add_argument("--panel-name", default="panel", help="Use a new name after listeners have started scoring")
    args = parser.parse_args()

    corpus = corpus_module.load(args.voice_root / "corpus.json")
    texts = {item["id"]: item["text"] for item in corpus["sentences"]}
    catalog = common.load_catalog()
    summaries = {}
    for summary in common.read_jsonl(args.voice_root / "runs" / "runs.jsonl"):
        for voice in summary["voices"]:
            summaries[voice] = summary
    template = (Path(__file__).resolve().parent / "panel_template.html").read_text(encoding="utf-8")

    for language in args.language or ["pt-BR", "en"]:
        voices = [voice for voice in catalog["voices"] if voice["lang"] == language and voice["id"] in summaries]
        available: dict = {}
        for voice in voices:
            available.update(available_clips(args.voice_root, voice, corpus, summaries[voice["id"]]["configHashes"][voice["id"]]))
        voices = [voice for voice in voices if any(key[0] == voice["id"] for key in available)]
        sentence_ids = select_sentences(corpus["sentences"], language, args.seed)
        clips, missing = assign_clips(sentence_ids, [voice["id"] for voice in voices], available, common.SEEDS, args.seed)
        identifier = panel_id(clips)
        folder = args.voice_root / args.panel_name / language
        key_path = args.voice_root / f"{args.panel_name}-key" / f"{language}-answer-key.json"
        if key_path.exists() and json.loads(key_path.read_text(encoding="utf-8"))["panelId"] != identifier:
            raise SystemExit(f"{key_path} belongs to another panel; use --panel-name to build a new one")
        for clip in clips:
            resample(args.ffmpeg, args.voice_root / "clips" / clip["voice"] / clip["rawFile"], folder / "audio" / f"{clip['clipId']}.wav")
        payload = page_payload(language, identifier, sentence_ids, texts, clips)
        page = template.replace("__PANEL_JSON__", json.dumps(payload, ensure_ascii=False).replace("</", "<\\/"))
        page = page.replace("__LANG__", "pt-BR" if language == "pt-BR" else "en").replace("__TITLE__", html.escape(
            "Painel cego de vozes — português (Brasil)" if language == "pt-BR" else "Painel cego de vozes — inglês"))
        (folder / "index.html").write_text(page, encoding="utf-8")
        by_voice = {voice["id"]: voice for voice in voices}
        key = {"schema": "clipforge.animation-f0.voice-panel-key", "version": 1, "panelId": identifier, "language": language,
               "seed": args.seed, "corpusSha256": corpus["sha256"],
               "sentences": [{"panelSentence": f"F{index + 1}", "sentence": sentence} for index, sentence in enumerate(sentence_ids)],
               "clips": [{**clip, "system": by_voice[clip["voice"]]["system"], "kind": by_voice[clip["voice"]]["kind"]} for clip in clips],
               "missing": missing}
        common.write_json(key_path, key)
        print(json.dumps({"language": language, "panel": str(folder / "index.html"), "clips": len(clips), "voices": len(voices),
                          "missing": len(missing), "panelId": identifier}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

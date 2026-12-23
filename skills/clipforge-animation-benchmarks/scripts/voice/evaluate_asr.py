"""Transcribe normalized clips with the pipeline Whisper and score WER/CER.

Run with the project venv (faster-whisper 1.2.1). The transcription settings
copy worker/transcription/transcribe.py: CPU, int8, beam 5, batched pipeline
(batch 8), VAD, word timestamps, no conditioning on previous text, 10 CPU
threads (appsettings Worker:CpuThreads). English uses `small.en`, the
configured Worker:WhisperModel. The product has no Portuguese transcription
setting yet, so pt-BR uses `small` (the worker's default model) with
language "pt".

Whisper runs only after every TTS process has exited, under the shared
heavy-measurement lock, one language model at a time. Results are appended
per clip and resumed by clip hash.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import bench_common as common
import corpus as corpus_module
import textmetrics

sys.path.append(str(Path(__file__).resolve().parents[4] / "scheduler"))      # last: nothing here is shadowed
import measure_lock  # noqa: E402

MODELS = {"en": ("small.en", "en"), "pt-BR": ("small", "pt")}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--voice-root", type=Path, required=True)
    parser.add_argument("--voice", action="append")
    parser.add_argument("--cpu-threads", type=int, default=10)
    parser.add_argument("--lock-file", type=Path, default=measure_lock.DEFAULT_LOCK)
    args = parser.parse_args()

    corpus = corpus_module.load(args.voice_root / "corpus.json")
    sentences = {item["id"]: item for item in corpus["sentences"]}
    catalog = {voice["id"]: voice for voice in common.load_catalog()["voices"]}
    voices = args.voice or sorted(path.stem for path in (args.voice_root / "loudness").glob("*.jsonl"))

    pending: dict[str, list[tuple[str, dict]]] = {"en": [], "pt-BR": []}
    for voice in voices:
        done = common.latest_by_key(common.read_jsonl(args.voice_root / "asr" / f"{voice}.jsonl"), "clipSha256")
        for entry in common.latest_by_key(common.read_jsonl(args.voice_root / "loudness" / f"{voice}.jsonl"), "rawFile").values():
            if entry.get("clipSha256") and entry["clipSha256"] not in done:
                pending[catalog[voice]["lang"]].append((voice, entry))

    from faster_whisper import BatchedInferencePipeline, WhisperModel

    with measure_lock.MeasurementLock(args.lock_file, log=lambda event: print(json.dumps({"lock": event}), flush=True)):
        for language, items in pending.items():
            if not items:
                continue
            model_name, whisper_language = MODELS[language]
            loaded = time.perf_counter()
            model = WhisperModel(model_name, device="cpu", compute_type="int8", cpu_threads=args.cpu_threads, num_workers=1)
            pipeline = BatchedInferencePipeline(model=model)
            print(json.dumps({"language": language, "model": model_name, "clips": len(items),
                              "loadSeconds": round(time.perf_counter() - loaded, 2)}), flush=True)
            for voice, entry in items:
                sentence_id = entry["key"].split("|")[1]
                clip = args.voice_root / "clips" / voice / entry["rawFile"]
                began = time.perf_counter()
                segments, info = pipeline.transcribe(str(clip), language=whisper_language, beam_size=5, batch_size=8, vad_filter=True,
                                                     word_timestamps=True, condition_on_previous_text=False)
                text = " ".join(segment.text.strip() for segment in segments).strip()
                result = textmetrics.score(sentences[sentence_id]["reference"], text, language)
                common.append_jsonl(args.voice_root / "asr" / f"{voice}.jsonl", {
                    "key": entry["key"], "rawFile": entry["rawFile"], "clipSha256": entry["clipSha256"], "language": language,
                    "whisperModel": model_name, "transcript": text, "seconds": round(time.perf_counter() - began, 3),
                    "audioSeconds": round(info.duration, 3), **result})
            print(json.dumps({"language": language, "done": len(items)}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

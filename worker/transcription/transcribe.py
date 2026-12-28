"""CPU-first local transcription worker for ClipForge."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import threading
import time
from pathlib import Path


def srt_time(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Transcreve áudio local com faster-whisper.")
    parser.add_argument("--audio", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--model", default="small")
    parser.add_argument("--device", choices=("cpu", "cuda", "auto"), default="cpu")
    parser.add_argument("--compute-type", default="int8")
    parser.add_argument("--language", default="en")
    parser.add_argument("--cpu-threads", type=int, default=max(1, (os.cpu_count() or 4) - 2))
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--hotwords", default="")
    parser.add_argument("--sequential", action="store_true", help="uma janela depois da outra, sem lote: mais lento")
    parser.add_argument("--local-files-only", action="store_true", help="nunca procura o modelo na rede")
    return parser.parse_args()


def join_words(words: list[dict]) -> str:
    text = " ".join(str(item["text"]).strip() for item in words)
    text = re.sub(r"\s+([,.;:!?%\)\]\}])", r"\1", text)
    text = re.sub(r"([\(\[\{\$£€])\s+", r"\1", text)
    return re.sub(r"\s*([-’'])\s*", r"\1", text)


def captions_from_words(
    words: list[dict],
    max_characters: int = 32,
    max_duration: float = 5.0,
    include_words: bool = False,
) -> list[dict]:
    """Groups word timestamps into short, readable subtitle cues."""
    captions: list[dict] = []
    current: list[dict] = []
    for word in words:
        text = str(word.get("text", "")).strip()
        if not text:
            continue
        normalized = {**word, "text": text}
        candidate = join_words([*current, normalized])
        gap = float(normalized["start"]) - float(current[-1]["end"]) if current else 0.0
        duration = float(normalized["end"]) - float(current[0]["start"]) if current else 0.0
        attaches_to_previous = bool(re.match(r"^[,.;:!?%\)\]\}’'\-]", text))
        if current and not attaches_to_previous and (len(candidate) > max_characters or duration > max_duration or gap > 1.0):
            caption = {
                "start": current[0]["start"],
                "end": max(float(item["end"]) for item in current),
                "text": join_words(current),
            }
            if include_words:
                caption["words"] = list(current)
            captions.append(caption)
            current = []
        current.append(normalized)
    if current:
        caption = {
            "start": current[0]["start"],
            "end": max(float(item["end"]) for item in current),
            "text": join_words(current),
        }
        if include_words:
            caption["words"] = list(current)
        captions.append(caption)
    return captions


def segments_from_words(words: list[dict]) -> list[dict]:
    """Builds transcript segments from measured words in chronological order.

    Batched Whisper windows can overlap, so a word from the next generated
    segment may start slightly before the final word of the preceding segment.
    Sorting the measured words before regrouping preserves every timestamp while
    producing the monotonic global word order required by ClipForge.
    """
    ordered = sorted(words, key=lambda item: float(item["start"]))
    return captions_from_words(ordered, include_words=True)


_progress_lock = threading.Lock()
_progress_state: dict = {"type": "progress", "stage": "starting", "percent": 0.0}


def report_progress(stage: str, percent: float, eta_seconds: int | None = None) -> None:
    event = {
        "type": "progress",
        "stage": stage,
        "percent": round(max(0.0, min(100.0, percent)), 2),
    }
    if eta_seconds is not None:
        event["etaSeconds"] = max(0, eta_seconds)
    with _progress_lock:
        _progress_state.clear()
        _progress_state.update(event)
        print(json.dumps(event, ensure_ascii=False), flush=True)


def heartbeat(stop: threading.Event) -> None:
    while not stop.wait(10):
        with _progress_lock:
            print(json.dumps(_progress_state, ensure_ascii=False), flush=True)


def main() -> int:
    args = parse_args()
    audio = args.audio.resolve()
    output_dir = args.output_dir.resolve()
    if not audio.is_file():
        raise FileNotFoundError(f"Áudio não encontrado: {audio}")
    output_dir.mkdir(parents=True, exist_ok=True)

    heartbeat_stop = threading.Event()
    heartbeat_thread = threading.Thread(target=heartbeat, args=(heartbeat_stop,), daemon=True)
    heartbeat_thread.start()
    report_progress("loading_model", 0)
    from faster_whisper import BatchedInferencePipeline, WhisperModel

    model = WhisperModel(
        args.model,
        device=args.device,
        compute_type=args.compute_type,
        cpu_threads=max(1, args.cpu_threads),
        num_workers=1,
        local_files_only=args.local_files_only,
    )
    # The batch pads the last window, and the alignment may put a word past the end of the audio, which the API refuses.
    # Window after window the alignment knows how much of the last one is audio.
    pipeline = model if args.sequential else BatchedInferencePipeline(model=model)
    batch = {} if args.sequential else {"batch_size": max(1, args.batch_size)}
    report_progress("transcribing", 0)
    transcription_started = time.monotonic()
    generated, info = pipeline.transcribe(
        str(audio),
        language=args.language or None,
        beam_size=5,
        vad_filter=True,
        word_timestamps=True,
        condition_on_previous_text=False,
        log_progress=False,
        hotwords=args.hotwords or None,
        **batch,
    )
    segments = []
    all_words = []
    furthest_end = 0.0
    for segment in generated:
        text = segment.text.strip()
        if text:
            words = []
            for word in segment.words or []:
                word_text = word.word.strip()
                if word_text:
                    item = {
                        "start": round(word.start, 3),
                        "end": round(word.end, 3),
                        "text": word_text,
                        "probability": round(word.probability, 5),
                    }
                    words.append(item)
                    all_words.append(item)
            segments.append({"start": round(segment.start, 3), "end": round(segment.end, 3), "text": text, "words": words})
        furthest_end = max(furthest_end, float(segment.end))
        percent = 100.0 if info.duration <= 0 else min(99.5, furthest_end * 100.0 / info.duration)
        elapsed = time.monotonic() - transcription_started
        eta = round(elapsed * (100.0 - percent) / percent) if percent > 0 else None
        report_progress("transcribing", percent, eta)

    report_progress("finalizing", 100, 0)
    if all_words:
        segments = segments_from_words(all_words)
        all_words = [word for segment in segments for word in segment["words"]]
    else:
        segments.sort(key=lambda item: float(item["start"]))

    document = {
        "language": info.language,
        "languageProbability": round(info.language_probability, 5),
        "duration": round(info.duration, 3),
        "wordTimestamps": True,
        "processing": {
            "model": args.model,
            "device": args.device,
            "computeType": args.compute_type,
            "cpuThreads": max(1, args.cpu_threads),
            "batchSize": 1 if args.sequential else max(1, args.batch_size),
        },
        "segments": segments,
    }
    (output_dir / "transcript.json").write_text(
        json.dumps(document, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    cues = captions_from_words(all_words) if all_words else segments
    lines = []
    for index, segment in enumerate(cues, 1):
        lines.extend(
            [str(index), f"{srt_time(segment['start'])} --> {srt_time(segment['end'])}", segment["text"], ""]
        )
    (output_dir / "transcript.srt").write_text("\n".join(lines), encoding="utf-8")
    heartbeat_stop.set()
    print(json.dumps({"ok": True, "segments": len(segments), "words": len(all_words), "language": info.language}))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        raise SystemExit(1)

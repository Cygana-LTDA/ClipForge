"""Prepare a voice-clone reference: copy, convert, transcribe, record.

Run with the project venv (it has faster-whisper). The source recording is
COPIED, never moved or modified. The copy is converted to mono 24 kHz PCM16
(the rate Qwen3-TTS Base and Chatterbox expect; VoxCPM2 resamples itself)
and transcribed with the same faster-whisper settings as
worker/transcription/transcribe.py. Pass --text to use a transcript typed by
the speaker instead, which is better than ASR for ICL cloning.

The resulting reference.json is what `supervise.py --clone-ref` consumes.
Its WAV hash is part of every clone voice's configHash, so replacing the
reference makes only the clone voices regenerate on the next run. A previous
reference.json is kept as reference-<hash>.json for the record.

Consent: clone only a voice whose owner agreed, as section 9 of
docs/motor-animacao.md requires. Clone outputs stay in the private artifacts
folder.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import bench_common as common

# Recommended by the model cards and section 9: 10-20 s of clean speech.
RECOMMENDED_SECONDS = (10.0, 20.0)
MINIMUM_SECONDS = 3.0


def probe(path: Path) -> dict:
    output = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,bit_rate:stream=codec_name,sample_rate,channels",
                             "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    data = json.loads(output)
    stream = data["streams"][0]
    return {"codec": stream.get("codec_name"), "sampleRate": int(stream.get("sample_rate", 0)), "channels": stream.get("channels"),
            "durationSeconds": round(float(data["format"]["duration"]), 3), "bitRate": int(data["format"].get("bit_rate") or 0)}


def transcribe(wav: Path, model: str, language: str) -> tuple[str, float]:
    from faster_whisper import BatchedInferencePipeline, WhisperModel

    pipeline = BatchedInferencePipeline(model=WhisperModel(model, device="cpu", compute_type="int8", cpu_threads=10, num_workers=1))
    segments, _ = pipeline.transcribe(str(wav), language=language, beam_size=5, batch_size=8, vad_filter=True,
                                      word_timestamps=True, condition_on_previous_text=False)
    segments = list(segments)
    words = [word for segment in segments for word in (segment.words or [])]
    confidence = sum(word.probability for word in words) / max(1, len(words))
    return " ".join(segment.text.strip() for segment in segments).strip(), round(confidence, 4)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True, help="Original recording (left untouched)")
    parser.add_argument("--voice-root", type=Path, required=True)
    parser.add_argument("--label", required=True, help="Short label for the copy, e.g. user-reference-v2-8s")
    parser.add_argument("--text", help="Exact transcript; skips Whisper")
    parser.add_argument("--whisper-model", default="small")
    parser.add_argument("--language", default="pt")
    args = parser.parse_args()

    directory = args.voice_root / "clone-reference"
    directory.mkdir(parents=True, exist_ok=True)
    copy = directory / f"{args.label}{args.source.suffix.lower()}"
    if copy.exists() and common.sha256_file(copy) != common.sha256_file(args.source):
        raise SystemExit(f"{copy} exists with different content; choose another --label")
    shutil.copy2(args.source, copy)
    wav = directory / f"{args.label}.24k.wav"
    subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(copy), "-ac", "1", "-ar", "24000",
                    "-c:a", "pcm_s16le", str(wav)], check=True)
    source_info = probe(copy)
    text, confidence = (args.text, None) if args.text else transcribe(wav, args.whisper_model, args.language)
    duration = source_info["durationSeconds"]
    warnings = []
    if duration < MINIMUM_SECONDS:
        warnings.append(f"{duration:.1f} s is below the {MINIMUM_SECONDS:.0f} s minimum")
    elif duration < RECOMMENDED_SECONDS[0]:
        warnings.append(f"{duration:.1f} s is above the minimum but below the recommended {RECOMMENDED_SECONDS[0]:.0f}-{RECOMMENDED_SECONDS[1]:.0f} s")
    if source_info["codec"] == "opus" and source_info["bitRate"] and source_info["bitRate"] < 32000:
        warnings.append(f"lossy Opus at {source_info['bitRate'] // 1000} kbps (messaging-app compression), not a clean recording")
    if not args.text:
        warnings.append("transcript comes from Whisper, not from the speaker; ICL cloning quality depends on it")

    reference = {
        "schema": "clipforge.animation-f0.clone-reference", "version": 1, "label": args.label,
        "sourceName": args.source.name, "sourceSha256": common.sha256_file(args.source), "copy": str(copy),
        "source": source_info, "wav": str(wav), "wavSha256": common.sha256_file(wav), "durationSeconds": duration,
        "text": text, "textOrigin": "speaker" if args.text else f"faster-whisper {args.whisper_model} ({args.language})",
        "whisperMeanWordProbability": confidence, "warnings": warnings,
        "consent": "Owner's own voice; consent given for this private benchmark only.",
        "preparedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    target = directory / "reference.json"
    if target.exists():
        previous = json.loads(target.read_text(encoding="utf-8"))
        if previous.get("wavSha256") != reference["wavSha256"] or previous.get("text") != reference["text"]:
            target.replace(directory / f"reference-{previous['wavSha256'][:8]}.json")
    common.write_json(target, reference)
    print(json.dumps(reference, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

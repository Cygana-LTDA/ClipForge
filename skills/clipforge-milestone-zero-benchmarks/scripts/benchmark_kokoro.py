"""Run resumable Kokoro ONNX CPU measurements against a versioned corpus."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import statistics
import threading
import time
from pathlib import Path

import numpy as np
import psutil
import soundfile as sf
from kokoro_onnx import Kokoro


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class RssSampler:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self.peak = 0
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        process = psutil.Process()
        while not self._stop.wait(0.05):
            self.peak = max(self.peak, process.memory_info().rss)

    def __enter__(self) -> "RssSampler":
        self._thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.peak = max(self.peak, psutil.Process().memory_info().rss)
        self._stop.set()
        self._thread.join()


def dbfs(samples: np.ndarray) -> float:
    rms = float(np.sqrt(np.mean(np.square(samples.astype(np.float64)))))
    return -120.0 if rms <= 0 else 20 * math.log10(rms)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--voices", type=Path, required=True)
    parser.add_argument("--corpus", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--voice", action="append", required=True)
    parser.add_argument("--max-segments", type=int)
    args = parser.parse_args()

    corpus = json.loads(args.corpus.read_text(encoding="utf-8"))
    if corpus.get("schema") != "clipforge.milestone-zero.voice-corpus" or corpus.get("version") != 1:
        raise ValueError("Unsupported corpus contract")
    segments = corpus["segments"][: args.max_segments]
    args.output_dir.mkdir(parents=True, exist_ok=True)
    identity = {"corpusSha256": corpus["sha256"], "modelSha256": sha256(args.model), "voicesSha256": sha256(args.voices), "voices": args.voice, "segmentCount": len(segments)}
    identity_path = args.output_dir / "identity.json"
    if identity_path.exists() and json.loads(identity_path.read_text(encoding="utf-8")) != identity:
        raise RuntimeError("Existing fragments belong to incompatible benchmark inputs")
    identity_path.write_text(json.dumps(identity, indent=2) + "\n", encoding="utf-8")

    with RssSampler() as sampler:
        loaded_at = time.perf_counter()
        engine = Kokoro(str(args.model), str(args.voices))
        load_seconds = time.perf_counter() - loaded_at
        results = []
        for voice in args.voice:
            voice_dir = args.output_dir / "fragments" / voice
            voice_dir.mkdir(parents=True, exist_ok=True)
            generation_seconds = 0.0
            new_audio_seconds = 0.0
            reused = 0
            levels = []
            sample_rate = None
            for segment in segments:
                fragment = voice_dir / f"{segment['id']}.wav"
                if fragment.exists():
                    samples, current_rate = sf.read(fragment, dtype="float32")
                    reused += 1
                else:
                    started = time.perf_counter()
                    samples, current_rate = engine.create(segment["text"], voice=voice, speed=1.0, lang="en-us")
                    generation_seconds += time.perf_counter() - started
                    new_audio_seconds += len(samples) / current_rate
                    temp = fragment.with_suffix(".tmp.wav")
                    sf.write(temp, samples, current_rate, subtype="PCM_16")
                    os.replace(temp, fragment)
                if sample_rate is not None and current_rate != sample_rate:
                    raise RuntimeError("Kokoro changed sample rate within a voice run")
                sample_rate = current_rate
                levels.append(dbfs(np.asarray(samples)))

            aggregate = args.output_dir / f"{voice}.wav"
            temp_aggregate = aggregate.with_suffix(".tmp.wav")
            audio_seconds = 0.0
            with sf.SoundFile(temp_aggregate, mode="w", samplerate=sample_rate, channels=1, subtype="PCM_16") as output:
                for segment in segments:
                    samples, current_rate = sf.read(voice_dir / f"{segment['id']}.wav", dtype="float32")
                    if current_rate != sample_rate:
                        raise RuntimeError("Fragment sample-rate mismatch")
                    output.write(samples)
                    audio_seconds += len(samples) / sample_rate
            os.replace(temp_aggregate, aggregate)
            results.append({"voice": voice, "segments": len(segments), "reusedSegments": reused, "newGenerationSeconds": round(generation_seconds, 3), "audioSeconds": round(audio_seconds, 3), "rtfForNewSegments": None if new_audio_seconds == 0 else round(generation_seconds / new_audio_seconds, 5), "meanSegmentDbfs": round(statistics.mean(levels), 3), "segmentDbfsStdev": round(statistics.pstdev(levels), 3), "wavSha256": sha256(aggregate)})

    report = {**identity, "loadSeconds": round(load_seconds, 3), "peakRssMiB": round(sampler.peak / 1024 / 1024, 2), "modelBytes": args.model.stat().st_size, "voicesBytes": args.voices.stat().st_size, "results": results}
    (args.output_dir / "results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

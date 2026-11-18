"""Probe Qwen3-TTS 0.6B on an official Windows PyTorch/ROCm environment."""

from __future__ import annotations

import argparse
import json
import threading
import time
from pathlib import Path

import psutil
import soundfile as sf
import torch
from qwen_tts import Qwen3TTSModel


class RssSampler:
    def __init__(self) -> None:
        self.stop = threading.Event()
        self.peak = 0
        self.thread = threading.Thread(target=self.run, daemon=True)

    def run(self) -> None:
        process = psutil.Process()
        while not self.stop.wait(0.05):
            self.peak = max(self.peak, process.memory_info().rss)

    def __enter__(self) -> "RssSampler":
        self.thread.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.peak = max(self.peak, psutil.Process().memory_info().rss)
        self.stop.set()
        self.thread.join()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default="Qwen/Qwen3-TTS-12Hz-0.6B-CustomVoice")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)

    environment = {"torchVersion": torch.__version__, "hipVersion": torch.version.hip, "cudaAvailable": torch.cuda.is_available()}
    if not environment["cudaAvailable"]:
        (args.output_dir / "qwen-results.json").write_text(json.dumps({**environment, "status": "blocked", "reason": "Official PyTorch/ROCm wheel did not expose the GPU"}, indent=2) + "\n", encoding="utf-8")
        print(json.dumps({**environment, "status": "blocked"}))
        return 2

    environment.update({"deviceName": torch.cuda.get_device_name(0), "deviceTotalMemoryBytes": torch.cuda.get_device_properties(0).total_memory})
    torch.cuda.reset_peak_memory_stats(0)
    with RssSampler() as sampler:
        loaded_at = time.perf_counter()
        model = Qwen3TTSModel.from_pretrained(args.model, device_map="cuda:0", dtype=torch.float16, attn_implementation="sdpa")
        load_seconds = time.perf_counter() - loaded_at
        generations = []
        for speaker in ("Ryan", "Aiden"):
            started = time.perf_counter()
            wavs, sample_rate = model.generate_custom_voice(text="The ClipForge benchmark reads this sentence on November eighteenth, twenty twenty-six.", language="English", speaker=speaker)
            generation_seconds = time.perf_counter() - started
            output = args.output_dir / f"{speaker.lower()}.wav"
            sf.write(output, wavs[0], sample_rate, subtype="PCM_16")
            audio_seconds = len(wavs[0]) / sample_rate
            generations.append({"speaker": speaker, "generationSeconds": round(generation_seconds, 3), "audioSeconds": round(audio_seconds, 3), "rtf": round(generation_seconds / audio_seconds, 5), "output": str(output.resolve())})

    report = {**environment, "status": "completed", "loadSeconds": round(load_seconds, 3), "peakRssMiB": round(sampler.peak / 1024 / 1024, 2), "peakVramMiB": round(torch.cuda.max_memory_allocated(0) / 1024 / 1024, 2), "generations": generations}
    (args.output_dir / "qwen-results.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

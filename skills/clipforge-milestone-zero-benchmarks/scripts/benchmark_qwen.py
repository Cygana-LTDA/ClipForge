"""Measure Qwen3-TTS 0.6B on Windows ROCm using the same corpus as Kokoro."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import time
from importlib.metadata import version
from pathlib import Path

import numpy as np
import psutil
import soundfile as sf

from voice_benchmark import RssSampler, dbfs, load_corpus, sha256


SPEAKERS = ("Ryan", "Aiden")
MIB = 1024 * 1024
GENERATION_SEED = 7541


def write_report(path: Path, content: dict) -> None:
    temporary = path.with_suffix(".tmp.json")
    temporary.write_text(json.dumps(content, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)


def run_voice(torch, model, speaker: str, device: int, segments: list[dict], output_dir: Path, max_new_tokens: int) -> dict:
    directory = output_dir / "fragments" / speaker.lower()
    directory.mkdir(parents=True, exist_ok=True)
    fragments = []
    levels = []
    reused = 0
    for segment in segments:
        wav_path = directory / f"{segment['id']}.wav"
        report_path = wav_path.with_suffix(".json")
        if report_path.is_file() and wav_path.is_file():
            fragment = json.loads(report_path.read_text(encoding="utf-8"))
            if sha256(wav_path) != fragment["sha256"]:
                raise RuntimeError(f"Fragment hash mismatch for {wav_path.name}")
            reused += 1
        else:
            # Use the checkpoint's sampling profile. A per-passage seed keeps
            # the draw stable when a run resumes partway through the corpus.
            torch.manual_seed(GENERATION_SEED + int(segment["id"].split("-")[1]))
            print(f"{speaker} {segment['id']} starting (token cap {max_new_tokens})", flush=True)
            started = time.perf_counter()
            waveforms, rate = model.generate_custom_voice(
                text=segment["text"], language="English", speaker=speaker,
                max_new_tokens=max_new_tokens,
            )
            torch.cuda.synchronize(device)
            generation_seconds = time.perf_counter() - started
            samples = waveforms[0]
            if rate <= 0 or samples.ndim != 1 or len(samples) == 0 or not np.isfinite(samples).all():
                raise RuntimeError(f"Qwen returned invalid audio for {segment['id']}")
            temporary = wav_path.with_suffix(".tmp.wav")
            sf.write(temporary, samples, rate, subtype="PCM_16")
            os.replace(temporary, wav_path)
            fragment = {"sha256": sha256(wav_path), "generationSeconds": generation_seconds}
            # Publish metadata last so an interrupted write is regenerated on resume.
            write_report(report_path, fragment)
        samples, rate = sf.read(wav_path, dtype="float32")
        fragments.append((wav_path, len(samples) / rate, rate, fragment["generationSeconds"]))
        levels.append(dbfs(samples))
        print(f"{speaker} {segment['id']} {len(samples) / rate:.2f}s audio", flush=True)

    sample_rate = fragments[0][2]
    if any(fragment[2] != sample_rate for fragment in fragments):
        raise RuntimeError("Qwen changed sample rate within a voice run")
    output = output_dir / f"{speaker.lower()}.wav"
    temporary = output.with_suffix(".tmp.wav")
    with sf.SoundFile(temporary, mode="w", samplerate=sample_rate, channels=1, subtype="PCM_16") as aggregate:
        for wav_path, *_ in fragments:
            with sf.SoundFile(wav_path) as fragment_audio:
                for samples in fragment_audio.blocks(blocksize=65_536, dtype="int16"):
                    aggregate.write(samples)
    os.replace(temporary, output)

    audio_seconds = sum(fragment[1] for fragment in fragments)
    generation_seconds = sum(fragment[3] for fragment in fragments)
    return {
        "speaker": speaker,
        "segments": len(fragments),
        "reusedSegments": reused,
        "audioSeconds": round(audio_seconds, 3),
        "totalGenerationSeconds": round(generation_seconds, 3),
        "rtf": round(generation_seconds / audio_seconds, 5),
        "meanSegmentDbfs": round(statistics.mean(levels), 3),
        "segmentDbfsStdev": round(statistics.pstdev(levels), 3),
        "wavSha256": sha256(output),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", type=Path, help="Local directory of the pinned Qwen model snapshot")
    parser.add_argument("--corpus", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--max-segments", type=int)
    selection.add_argument("--segment", action="append", help="Select a corpus segment by ID; can be repeated")
    parser.add_argument("--max-new-tokens", type=int, default=1024)
    parser.add_argument("--device-name", default="RX 9060 XT")
    parser.add_argument("--probe-only", action="store_true")
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    if not args.probe_only and (not args.model or not args.model.is_dir() or not args.corpus):
        parser.error("Generation requires --model with a local snapshot and --corpus")
    if args.max_new_tokens < 1:
        parser.error("--max-new-tokens must be positive")

    import torch

    args.output_dir.mkdir(parents=True, exist_ok=True)
    probe_path = args.output_dir / "probe.json"
    available = torch.cuda.is_available()
    device_names = [torch.cuda.get_device_name(index) for index in range(torch.cuda.device_count())] if available else []
    environment = {
        "torchVersion": torch.__version__, "hipVersion": torch.version.hip,
        "cudaAvailable": available, "reportedDevices": device_names,
        "availableRamMiB": round(psutil.virtual_memory().available / MIB, 2),
    }
    device = next((index for index, name in enumerate(device_names) if args.device_name.casefold() in name.casefold()), None)
    if not torch.version.hip or device is None:
        write_report(probe_path, {**environment, "status": "blocked", "reason": "ROCm did not expose the requested AMD GPU"})
        return 2

    free, total = torch.cuda.mem_get_info(device)
    # PyTorch retains its CUDA device API for HIP. Exercise an actual FP16
    # kernel so the probe verifies more than driver enumeration.
    allocation = torch.ones(1, device=f"cuda:{device}", dtype=torch.float16)
    result = (allocation + allocation).item()
    del allocation
    environment.update({"deviceName": device_names[device], "fp16ProbeResult": result,
                        "deviceFreeMiB": round(free / MIB, 2), "deviceTotalMiB": round(total / MIB, 2)})
    if result != 2.0:
        write_report(probe_path, {**environment, "status": "failed", "reason": "Unexpected result from the FP16 probe"})
        return 2
    write_report(probe_path, {**environment, "status": "passed"})
    if args.probe_only:
        return 0

    from qwen_tts import Qwen3TTSModel

    digest, segments = load_corpus(args.corpus, args.max_segments)
    if args.segment:
        by_id = {segment["id"]: segment for segment in segments}
        if len(set(args.segment)) != len(args.segment) or any(identifier not in by_id for identifier in args.segment):
            parser.error("Use distinct segment IDs present in the corpus")
        segments = [by_id[identifier] for identifier in args.segment]
    model_files = sorted(path for path in args.model.rglob("*") if path.is_file())
    identity = {
        "corpusSha256": digest, "segments": [segment["id"] for segment in segments], "speakers": list(SPEAKERS),
        "modelFiles": [{"name": path.relative_to(args.model).as_posix(), "bytes": path.stat().st_size,
                        "sha256": sha256(path)} for path in model_files],
        "modelBytes": sum(path.stat().st_size for path in model_files),
        "qwenTtsVersion": version("qwen-tts"), "torchVersion": torch.__version__,
        "deviceName": device_names[device], "dtype": "float16", "attention": "sdpa",
        "generationSeed": GENERATION_SEED, "maxNewTokens": args.max_new_tokens,
    }
    identity_path = args.output_dir / "identity.json"
    if identity_path.is_file() and json.loads(identity_path.read_text(encoding="utf-8")) != identity:
        raise RuntimeError("Existing fragments belong to incompatible benchmark inputs")
    write_report(identity_path, identity)

    torch.cuda.reset_peak_memory_stats(device)
    with RssSampler() as sampler:
        loaded_at = time.perf_counter()
        model = Qwen3TTSModel.from_pretrained(str(args.model.resolve()), device_map=f"cuda:{device}",
                                                   dtype=torch.float16, attn_implementation="sdpa", local_files_only=True)
        torch.cuda.synchronize(device)
        load_seconds = time.perf_counter() - loaded_at
        generated = [run_voice(torch, model, speaker, device, segments, args.output_dir, args.max_new_tokens) for speaker in SPEAKERS]

    report = {**environment, **identity, "status": "completed", "loadSeconds": round(load_seconds, 3),
              "peakRssMiB": round(sampler.peak / MIB, 2),
              "peakVramAllocatedMiB": round(torch.cuda.max_memory_allocated(device) / MIB, 2),
              "peakVramReservedMiB": round(torch.cuda.max_memory_reserved(device) / MIB, 2),
              "generations": generated}
    write_report(args.output_dir / "qwen-results.json", report)
    print(json.dumps(report), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

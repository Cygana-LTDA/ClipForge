"""Opt-in end-to-end narration test on the real GPU (F4 of docs/motor-animacao.md).

Skipped unless CLIPFORGE_NARRATION_GPU_E2E=1. It renders, through the same
narrate.py commands the API sends:
- pt-BR with the VoxCPM2 clone of the user's voice (the pt-BR default), twice
  with the same seed, to check that the PCM is bit-identical;
- one pt-BR sentence with Qwen3-TTS (the designed voice);
- one English sentence with Kokoro am_michael (the English default), as a
  regression.
Each is transcribed by the pipeline Whisper (worker/transcription, `small.en`
for English and the multilingual `small` with language `pt` for pt-BR) and
scored as WER after the scoring normalizers. RTF and peak VRAM are reported.

Environment:
- CLIPFORGE_NARRATION_PYTHON: python.exe of the narration venv (required);
- CLIPFORGE_NARRATION_CLONE_WAV / CLIPFORGE_NARRATION_CLONE_TEXT: the user's
  reference clip and its exact transcript, kept outside the repository (required);
- CLIPFORGE_NARRATION_MODELS: GPU weights (default: the F0 benchmark cache);
- CLIPFORGE_KOKORO_DIR: folder with kokoro-v1.0.onnx and voices-v1.0.bin (required);
- CLIPFORGE_NARRATION_E2E_REPORT: optional JSON file for the measurements.

The GPU is shared with animation renders and other measurements, so the test
holds the heavy-measure lock (exclusive create; a lock older than 3 h is
reported as stale, never removed here) for the whole run.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import wave
from datetime import datetime, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NARRATE = ROOT / "worker" / "narration" / "narrate.py"
TRANSCRIBE = ROOT / "worker" / "transcription" / "transcribe.py"
LOCK = Path.home() / ".cache" / "clipforge" / "animation-f0" / "heavy-measure.lock"
LOCK_POLL_SECONDS = 2
LOCK_STALE_SECONDS = 3 * 3600
# The RX 9060 XT used here has 8 GB; reserving more spills into shared memory, which F0 saw with VoxCPM2.
VRAM_LIMIT_MIB = 8192
DESIGN = ("A warm, natural Brazilian Portuguese male narrator in his early thirties, native accent from Sao Paulo, "
          "medium-low pitch, relaxed and confident, clear diction, engaging storytelling pace for short social videos, "
          "friendly and human, not robotic and not an exaggerated radio announcer.")
PT_SENTENCE = "Em 2024, a equipe testou 3 versões do motor e escolheu a mais rápida para o lançamento de março."
EN_SENTENCE = "The team tested three engines in 2024 and shipped the fastest one in March."

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_NARRATION_GPU_E2E") != "1",
                                reason="set CLIPFORGE_NARRATION_GPU_E2E=1 to render on the real GPU")

sys.path.insert(0, str(ROOT / "worker" / "narration"))


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        pytest.fail(f"{name} is required for the GPU narration test")
    return value


class HeavyMeasureLock:
    """Exclusive-create lock shared with the F0 benchmarks and the animation measurements."""

    def __enter__(self):
        LOCK.parent.mkdir(parents=True, exist_ok=True)
        while True:
            try:
                with LOCK.open("x", encoding="utf-8") as handle:
                    json.dump({"owner": "f4-narration", "pid": os.getpid(),
                               "timestamp": datetime.now(timezone.utc).isoformat()}, handle)
                return self
            except FileExistsError:
                age = time.time() - LOCK.stat().st_mtime
                if age > LOCK_STALE_SECONDS:
                    pytest.fail(f"stale GPU lock ({age / 3600:.1f} h): {LOCK}; remove it after checking its owner")
                time.sleep(LOCK_POLL_SECONDS)

    def __exit__(self, *_):
        try:
            if json.loads(LOCK.read_text(encoding="utf-8")).get("owner") == "f4-narration":
                LOCK.unlink()
        except (OSError, ValueError):
            pass


def _narrate(python: str, command: dict, target: Path, folder: Path) -> dict:
    """Runs narrate.py; `target` is its second argument (the batch workspace, or the Kokoro output WAV)."""
    path = folder / f"{command['action']}-{time.monotonic_ns()}.json"
    path.write_text(json.dumps(command), encoding="utf-8")
    # Process output is untrusted and may not be UTF-8 (native libraries log in the console code page).
    completed = subprocess.run([python, str(NARRATE), str(path), str(target)], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=1800)
    assert completed.returncode == 0, completed.stderr[-4000:]
    lines = [line for line in completed.stdout.splitlines() if line.startswith("{")]
    return json.loads(lines[-1])


def _pcm_sha(path: Path) -> str:
    with wave.open(str(path), "rb") as source:
        return hashlib.sha256(source.readframes(source.getnframes())).hexdigest()


def _seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as source:
        return source.getnframes() / source.getframerate()


def _transcribe(audio: Path, language: str, workspace: Path) -> str:
    model, whisper_language = ("small", "pt") if language == "pt-br" else ("small.en", "en")
    output = workspace / f"asr-{audio.stem}"
    completed = subprocess.run([sys.executable, str(TRANSCRIBE), "--audio", str(audio), "--output-dir", str(output),
                                "--model", model, "--language", whisper_language], capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=900)
    assert completed.returncode == 0, completed.stderr[-4000:]
    document = json.loads((output / "transcript.json").read_text(encoding="utf-8"))
    return " ".join(segment["text"].strip() for segment in document["segments"])


def _wer(reference: str, hypothesis: str, language: str) -> float:
    """Word error rate on the scoring form, as the F0 benchmark (textmetrics.py) computed it."""
    import normalize_en
    import normalize_ptbr

    normalizer = normalize_ptbr if language == "pt-br" else normalize_en
    aliases = {"tá": "está", "pra": "para", "okay": "ok"}

    def tokens(text: str) -> list[str]:
        text = unicodedata.normalize("NFC", normalizer.normalize(text, for_tts=False)).lower()
        words = []
        for raw in text.replace("’", "'").split():
            raw = re.sub(r"[^\w'\-]", "", raw.replace(".", "")).strip("'-")
            words.extend(part for part in aliases.get(raw, raw).split("-") if part)
        return words

    ref, hyp = tokens(reference), tokens(hypothesis)
    previous = list(range(len(hyp) + 1))
    for i, word in enumerate(ref, 1):
        current = [i]
        for j, other in enumerate(hyp, 1):
            current.append(min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + (word != other)))
        previous = current
    return previous[-1] / max(1, len(ref))


def _gpu_batch(python: str, workspace: Path, engine: str, voice: dict, runtime: dict, items: list[dict]) -> tuple[dict, float]:
    models = Path(os.environ.get("CLIPFORGE_NARRATION_MODELS")
                  or Path.home() / ".cache" / "clipforge" / "voice-bench" / "models")
    folder = "voxcpm2" if engine == "voxcpm2" else "qwen3-tts-1.7b-voicedesign"
    command = {
        "action": "render-batch", "engine": engine, "language": "pt-br", "modelPath": str(models / folder),
        "voice": voice, "style": None, "items": items, "ffmpeg": "ffmpeg",
        "runtime": {"deviceName": "RX 9060 XT", "hipVisibleDevices": "0", "generationTimeoutSeconds": 120,
                    "loadTimeoutSeconds": 600, "allocConf": "expandable_segments:True", **runtime},
    }
    started = time.monotonic()
    result = _narrate(python, command, workspace, workspace)
    return result, time.monotonic() - started


def _summary(result: dict, wall: float, outputs: list[Path]) -> dict:
    stats = result["engine"]["items"]
    speech = sum(_seconds(path) for path in outputs)
    generation = sum(row["generationSeconds"] for row in stats)
    return {
        "loadSeconds": result["engine"]["loads"][0]["loadSeconds"],
        "loads": len(result["engine"]["loads"]),
        "speechSeconds": round(speech, 3),
        "rtfGeneration": round(generation / speech, 3),
        "rtfWallWithLoad": round(wall / speech, 3),
        "peakVramReservedMiB": max(row["peakVramReservedMiB"] for row in stats),
        "peakVramAllocatedMiB": max(row["peakVramAllocatedMiB"] for row in stats),
        "deviceTotalMiB": stats[0]["deviceTotalMiB"],
        "device": result["engine"]["loads"][0]["info"],
    }


def test_gpu_engines_and_kokoro_render_intelligible_bounded_and_deterministic_narration(tmp_path):
    python = _required("CLIPFORGE_NARRATION_PYTHON")
    clone_wav, clone_text = _required("CLIPFORGE_NARRATION_CLONE_WAV"), _required("CLIPFORGE_NARRATION_CLONE_TEXT")
    kokoro = Path(_required("CLIPFORGE_KOKORO_DIR"))
    report: dict = {}
    with HeavyMeasureLock():
        # VoxCPM2 clone: the same sentence twice with the same seed in one process (after the warm-up).
        outputs = [tmp_path / "vox-a.wav", tmp_path / "vox-b.wav"]
        result, wall = _gpu_batch(python, tmp_path, "voxcpm2",
                                  {"mode": "clone", "reference": {"wav": clone_wav, "text": clone_text}},
                                  {"cfgValue": 2.0, "inferenceTimesteps": 10},
                                  [{"text": PT_SENTENCE, "output": str(path), "seed": 1} for path in outputs])
        vox = _summary(result, wall, outputs)
        vox["pcmSha256"] = [_pcm_sha(path) for path in outputs]
        vox["deterministic"] = vox["pcmSha256"][0] == vox["pcmSha256"][1]
        vox["transcript"] = _transcribe(outputs[0], "pt-br", tmp_path)
        vox["wer"] = round(_wer(PT_SENTENCE, vox["transcript"], "pt-br"), 4)
        report["voxcpm2Clone"] = vox

        qwen_output = tmp_path / "qwen.wav"
        result, wall = _gpu_batch(python, tmp_path, "qwen", {"mode": "design", "description": DESIGN},
                                  {"attention": "sdpa", "maxNewTokens": 2048},
                                  [{"text": PT_SENTENCE, "output": str(qwen_output), "seed": 1}])
        qwen = _summary(result, wall, [qwen_output])
        qwen["transcript"] = _transcribe(qwen_output, "pt-br", tmp_path)
        qwen["wer"] = round(_wer(PT_SENTENCE, qwen["transcript"], "pt-br"), 4)
        report["qwenDesign"] = qwen

    # Kokoro runs on the CPU and needs no GPU lock.
    kokoro_output = tmp_path / "kokoro.wav"
    started = time.monotonic()
    _narrate(python, {"action": "render", "model": str(kokoro / "kokoro-v1.0.onnx"),
                      "voices": str(kokoro / "voices-v1.0.bin"), "voice": "am_michael", "speed": 1.0,
                      "language": "en-us", "text": EN_SENTENCE}, kokoro_output, tmp_path)
    seconds = _seconds(kokoro_output)
    english = {"speechSeconds": round(seconds, 3), "rtfWall": round((time.monotonic() - started) / seconds, 3),
               "transcript": _transcribe(kokoro_output, "en-us", tmp_path)}
    english["wer"] = round(_wer(EN_SENTENCE, english["transcript"], "en-us"), 4)
    report["kokoro"] = english

    print(json.dumps(report, ensure_ascii=False, indent=2))
    if destination := os.environ.get("CLIPFORGE_NARRATION_E2E_REPORT"):
        Path(destination).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    assert vox["deterministic"], "VoxCPM2 must render the same PCM for the same seed"
    assert vox["loads"] == 1 and vox["peakVramReservedMiB"] < VRAM_LIMIT_MIB, vox
    assert qwen["peakVramReservedMiB"] < VRAM_LIMIT_MIB, qwen
    # Loose intelligibility bounds: a broken engine scores far above them; voice quality is judged by listening.
    assert vox["wer"] <= 0.35 and qwen["wer"] <= 0.35 and english["wer"] <= 0.2, report

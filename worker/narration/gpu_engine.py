"""GPU narration synthesis process, supervised by gpu_supervisor.

Never started by a person or by the API directly: gpu_supervisor writes a
plan, launches this script with the narration venv and enforces the load and
per-generation time limits from outside. A stuck GPU kernel cannot be
interrupted from inside the process, which is why the hang limit lives in the
parent (same design as the F0 benchmark supervisor).

Engines are adapters in ENGINES with the same small interface (load,
synthesize, peak, release), ported from the F0 benchmark (tts_worker.py):
- VoxCPM2: clone of the user's voice (the pt-BR default the user chose on
  11/12/2026 after the F0 blind listening test) and the designed voice;
- Qwen3-TTS 1.7B: CustomVoice speakers (Ryan, Aiden), VoiceDesign and the
  Base-model clone.
Kokoro stays on the CPU path of narrate.py. Another engine plugs in as one more
adapter here plus its voice modes in gpu_supervisor.ENGINES.

ROCm rules from F0 (docs/motor-animacao.md section 9): fp16 instead of bf16,
SDPA or eager attention for Qwen (FlashAttention 2 does not exist on ROCm for
Windows), cuDNN/MIOpen disabled, the RX pinned through HIP_VISIBLE_DEVICES and
checked by device name so the integrated Radeon never receives the model. VRAM: F0
saw VoxCPM2 reserve more than the card's 8 GB (spilling into shared memory)
while live tensors peaked at ~6.4 GB, because the caching allocator kept
growing over a long run. Mitigation here: `torch.cuda.empty_cache()` after
every sentence and paragraph, and the supervisor sets
PYTORCH_HIP_ALLOC_CONF=expandable_segments:True.

Protocol: one JSON object per line on the original stdout. Library output is
redirected to stderr first, so nothing a dependency prints can be mistaken for
an event. The parent still treats every line as untrusted.
"""

from __future__ import annotations

import json
import os
import random
import sys
import time
import traceback
from pathlib import Path

import numpy as np

import audio_post

PROTOCOL = sys.stdout


def isolate_protocol() -> None:
    """Keep the original stdout for events and send everything else to stderr."""
    global PROTOCOL
    PROTOCOL = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
    os.dup2(2, 1)
    sys.stdout = sys.stderr


def emit(event: str, **fields) -> None:
    PROTOCOL.write(json.dumps({"event": event, **fields}, ensure_ascii=False, allow_nan=False) + "\n")
    PROTOCOL.flush()


def seed_everything(torch, seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)


class GpuAdapter:
    """ROCm setup and VRAM accounting shared by every GPU engine."""

    def __init__(self, plan: dict) -> None:
        self.plan = plan
        self.voice = plan["voice"]
        self.runtime = plan["runtime"]

    def setup_gpu(self) -> list[str]:
        import torch

        self.torch = torch
        # MIOpen kernel search was one suspected cause of the Marco 0 hang.
        torch.backends.cudnn.enabled = False
        if not torch.cuda.is_available():
            raise RuntimeError("PyTorch does not see a ROCm device")
        names = [torch.cuda.get_device_name(index) for index in range(torch.cuda.device_count())]
        expected = self.runtime["deviceName"]
        if not names or expected.casefold() not in names[0].casefold():
            raise RuntimeError(f"Device 0 is not the expected GPU ({expected}): {names}")
        return names

    def info(self, names: list[str]) -> dict:
        torch = self.torch
        return {"devices": names, "torch": torch.__version__, "hip": torch.version.hip,
                "hipVisibleDevices": os.environ.get("HIP_VISIBLE_DEVICES"),
                "allocConf": os.environ.get("PYTORCH_HIP_ALLOC_CONF")}

    def reset_peak(self) -> None:
        self.torch.cuda.synchronize()
        self.torch.cuda.reset_peak_memory_stats()

    def peak(self) -> dict:
        torch = self.torch
        torch.cuda.synchronize()
        free, total = torch.cuda.mem_get_info()
        return {"peakVramAllocatedMiB": round(torch.cuda.max_memory_allocated() / 2**20, 1),
                "peakVramReservedMiB": round(torch.cuda.max_memory_reserved() / 2**20, 1),
                "deviceUsedMiB": round((total - free) / 2**20, 1), "deviceTotalMiB": round(total / 2**20, 1)}

    def release(self) -> None:
        self.torch.cuda.synchronize()
        self.torch.cuda.empty_cache()


class VoxCpmAdapter(GpuAdapter):
    """VoxCPM2 (openbmb/VoxCPM2), ported from the F0 benchmark adapter."""

    def load(self) -> dict:
        names = self.setup_gpu()
        import voxcpm.model.voxcpm2 as voxcpm2_module
        from voxcpm import VoxCPM

        # The checkpoint config asks for bf16. Section 9 avoids bf16 on the AMD
        # card, so the runtime dtype is forced to fp16 (the audio VAE stays fp32
        # inside the package), exactly as in F0.
        dtype = "float16"
        voxcpm2_module.pick_runtime_dtype = lambda device, configured: dtype
        # optimize=False: torch.compile needs Triton, which the Windows ROCm
        # wheels do not ship. No denoiser: it would download a ModelScope model.
        self.model = VoxCPM(voxcpm_model_path=self.plan["modelPath"], zipenhancer_model_path=None, enable_denoiser=False,
                            optimize=False, device="cuda:0")
        self.rate = int(self.model.tts_model.sample_rate)
        # F0: only the very first generation after a load differed from its
        # repeat. One discarded warm-up makes every real sentence depend only
        # on its seed.
        seed_everything(self.torch, 0)
        self._generate("Olá.", None)
        self.release()
        return {**self.info(names), "dtype": dtype, "sampleRate": self.rate,
                "cfgValue": self.runtime["cfgValue"], "inferenceTimesteps": self.runtime["inferenceTimesteps"]}

    def _generate(self, text: str, style: str | None) -> np.ndarray:
        options = {"cfg_value": float(self.runtime["cfgValue"]), "inference_timesteps": int(self.runtime["inferenceTimesteps"])}
        if self.voice["mode"] == "clone":
            if style:
                raise ValueError("The cloned voice does not accept style instructions")
            reference = self.voice["reference"]
            # "Ultimate cloning": the same clip as reference and as prompt with
            # its transcript, the model card's highest-similarity mode (F0).
            options.update(reference_wav_path=reference["wav"], prompt_wav_path=reference["wav"], prompt_text=reference["text"])
        elif self.voice["mode"] == "design":
            # Voice design is a parenthesized description before the text; a
            # paragraph style extends the description, so the identity stays.
            description = self.voice["description"] + (f" {style}" if style else "")
            text = f"({description}){text}"
        else:
            raise ValueError(f"Unknown voice mode: {self.voice['mode']}")
        return np.asarray(self.model.generate(text=text, **options), dtype=np.float32).reshape(-1)

    def synthesize(self, text: str, style: str | None) -> tuple[np.ndarray, int]:
        return self._generate(text, style), self.rate


class QwenAdapter(GpuAdapter):
    """Qwen3-TTS 1.7B (CustomVoice, VoiceDesign or Base clone), ported from the F0 benchmark adapter.

    F0 ran 372 Qwen generations on the RX without a hang with these settings and
    found its output bit-identical for a fixed seed (3/3 repeats).
    """

    LANGUAGES = {"pt": "Portuguese", "en": "English"}

    def load(self) -> dict:
        names = self.setup_gpu()
        from qwen_tts import Qwen3TTSModel

        import textprep

        self.language = self.LANGUAGES[textprep.language_family(self.plan["language"])]
        self.model = Qwen3TTSModel.from_pretrained(
            self.plan["modelPath"], device_map="cuda:0", dtype=self.torch.float16,
            attn_implementation=self.runtime["attention"], local_files_only=True)
        self.prompt = None
        if self.voice["mode"] == "clone":
            reference = self.voice["reference"]
            # ICL mode (reference audio plus its transcript) is the documented
            # high-similarity path of the Base model.
            self.prompt = self.model.create_voice_clone_prompt(
                ref_audio=reference["wav"], ref_text=reference["text"], x_vector_only_mode=False)
        return {**self.info(names), "dtype": "float16", "attention": self.runtime["attention"]}

    def synthesize(self, text: str, style: str | None) -> tuple[np.ndarray, int]:
        options = {"max_new_tokens": int(self.runtime["maxNewTokens"])}
        mode = self.voice["mode"]
        if mode == "custom":
            wavs, rate = self.model.generate_custom_voice(
                text=text, language=self.language, speaker=self.voice["speaker"], instruct=style or "", **options)
        elif mode == "design":
            # The description defines the voice; a style is appended so the
            # identity stays and only the delivery changes.
            instruct = self.voice["description"] + (f" {style}" if style else "")
            wavs, rate = self.model.generate_voice_design(text=text, language=self.language, instruct=instruct, **options)
        elif mode == "clone":
            if style:
                raise ValueError("The cloned voice does not accept style instructions")
            wavs, rate = self.model.generate_voice_clone(
                text=text, language=self.language, voice_clone_prompt=self.prompt, **options)
        else:
            raise ValueError(f"Unknown voice mode: {mode}")
        return np.asarray(wavs[0], dtype=np.float32).reshape(-1), int(rate)


ENGINES = {"voxcpm2": VoxCpmAdapter, "qwen": QwenAdapter}


def run(plan: dict) -> int:
    engine = ENGINES[plan["engine"]](plan)
    started = time.perf_counter()
    try:
        info = engine.load()
    except Exception as error:  # noqa: BLE001 - reported to the supervisor as a load failure
        emit("load-failed", error=f"{type(error).__name__}: {error}"[:800])
        traceback.print_exc()
        return 3
    emit("ready", loadSeconds=round(time.perf_counter() - started, 3), info=info)

    for item in plan["items"]:
        index = item["index"]
        try:
            engine.reset_peak()
            chunks, pauses = [], []
            generation_seconds = audio_seconds = 0.0
            rate = None
            for number, sentence in enumerate(item["sentences"]):
                emit("gen-start", item=index, sentence=number)
                # Reseeding per sentence makes each sentence reproducible on its
                # own, whatever was generated before it in this process.
                seed_everything(engine.torch, item["seed"])
                began = time.perf_counter()
                samples, rate = engine.synthesize(sentence["text"], item.get("style"))
                elapsed = time.perf_counter() - began
                engine.release()
                generation_seconds += elapsed
                if samples.ndim != 1 or not samples.size or not np.isfinite(samples).all() or not np.any(samples):
                    raise ValueError("The engine returned empty, silent or non-finite audio")
                chunks.append(samples)
                pauses.append(int(sentence["pauseAfterMs"]))
                audio_seconds += samples.size / rate
                emit("gen-done", item=index, sentence=number, seconds=round(elapsed, 3), audioSeconds=round(samples.size / rate, 3))
            pcm = audio_post.to_pcm16(audio_post.join_sentences(chunks, pauses, rate))
            raw = Path(item["rawPath"])
            temporary = raw.with_suffix(".tmp.wav")
            audio_post.write_wav(temporary, pcm, rate)
            os.replace(temporary, raw)
            emit("item-done", item=index, frames=int(pcm.size), sampleRate=rate, generationSeconds=round(generation_seconds, 3),
                 speechSeconds=round(audio_seconds, 3), **engine.peak())
        except Exception as error:  # noqa: BLE001 - the supervisor decides whether to retry
            emit("item-failed", item=index, error=f"{type(error).__name__}: {error}"[:800])
            traceback.print_exc()
            return 4
        finally:
            engine.release()
    emit("finished")
    return 0


def main() -> int:
    isolate_protocol()
    plan = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    return run(plan)


if __name__ == "__main__":
    sys.exit(main())

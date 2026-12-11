"""Generate benchmark clips for one voice group inside its isolated venv.

Launched by `supervise.py`, never directly by a person. Reads a job file,
loads the model once, synthesizes each pending job and appends one JSON line
per finished clip to the voice manifest. Progress goes to stdout as JSON
events ("ready", "start", "done") so the supervisor can enforce the 120 s
per-generation hang limit from outside: a stuck GPU kernel cannot be
interrupted from inside the process.

GPU adapters apply the fixes listed in docs/motor-animacao.md section 9 for
the earlier Qwen hang on ROCm/Windows: SDPA or eager attention (no
FlashAttention 2), fp16 instead of bf16, cuDNN/MIOpen disabled and the RX
pinned through HIP_VISIBLE_DEVICES (checked here by device name).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import time
import traceback
from pathlib import Path

import numpy as np
import soundfile as sf


def emit(event: str, **fields) -> None:
    print(json.dumps({"event": event, "t": round(time.time(), 3), **fields}), flush=True)


def pcm16(samples: np.ndarray) -> np.ndarray:
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    return np.rint(np.clip(samples, -1.0, 32767 / 32768) * 32768).astype("<i2")


def seed_everything(seed: int) -> None:
    random.seed(seed)
    np.random.seed(seed)
    try:
        import torch

        torch.manual_seed(seed)
        if torch.cuda.is_available():
            torch.cuda.manual_seed_all(seed)
    except ImportError:
        pass


class GpuMixin:
    """Shared ROCm setup and per-generation VRAM accounting."""

    def setup_gpu(self, expected_device: str) -> None:
        import torch

        self.torch = torch
        # MIOpen kernel search was one suspected cause of the original hang.
        torch.backends.cudnn.enabled = False
        if not torch.cuda.is_available():
            raise RuntimeError("PyTorch does not see a ROCm device")
        names = [torch.cuda.get_device_name(index) for index in range(torch.cuda.device_count())]
        if not names or expected_device.casefold() not in names[0].casefold():
            # HIP_VISIBLE_DEVICES must leave the RX as device 0; the
            # integrated Radeon must never receive the model.
            raise RuntimeError(f"Device 0 is not the expected GPU: {names}")
        self.device = "cuda:0"
        self.device_info = {"visibleDevices": names, "torch": torch.__version__, "hip": torch.version.hip,
                            "hipVisibleDevices": os.environ.get("HIP_VISIBLE_DEVICES")}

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


class QwenAdapter(GpuMixin):
    def __init__(self, voices: list[dict], context: dict) -> None:
        self.voices, self.context = voices, context

    def load(self) -> dict:
        self.setup_gpu(self.context["device_name"])
        from qwen_tts import Qwen3TTSModel

        model_id = self.voices[0]["params"]["model"]
        path = Path(self.context["models_root"]) / model_id
        self.model = Qwen3TTSModel.from_pretrained(str(path), device_map=self.device, dtype=self.torch.float16,
                                                   attn_implementation=self.context["attention"], local_files_only=True)
        self.prompts = {}
        for voice in self.voices:
            if voice["adapter"] == "qwen_clone":
                reference = self.context["clone_reference"]
                # ICL mode (reference audio plus its transcript) is the
                # documented high-similarity path for the Base model.
                self.prompts[voice["id"]] = self.model.create_voice_clone_prompt(
                    ref_audio=reference["wav"], ref_text=reference["text"], x_vector_only_mode=False)
        return {"modelPath": str(path), "dtype": "float16", "attention": self.context["attention"], **self.device_info}

    def synthesize(self, voice: dict, text: str) -> tuple[np.ndarray, int]:
        params = voice["params"]
        common = {"max_new_tokens": self.context["max_new_tokens"]}
        if voice["adapter"] == "qwen_custom":
            wavs, rate = self.model.generate_custom_voice(text=text, language=params["language"], speaker=params["speaker"], **common)
        elif voice["adapter"] == "qwen_design":
            wavs, rate = self.model.generate_voice_design(text=text, language=params["language"],
                                                          instruct=self.context["descriptions"][params["description"]], **common)
        else:
            wavs, rate = self.model.generate_voice_clone(text=text, language=params["language"],
                                                         voice_clone_prompt=self.prompts[voice["id"]], **common)
        return np.asarray(wavs[0], dtype=np.float32), int(rate)


class ChatterboxAdapter(GpuMixin):
    """Chatterbox Multilingual V3 assembled from the pinned files.

    chatterbox-tts 0.1.7 on PyPI loads only the V2 multilingual files. The V3
    single-language pack (pt-BR finetune) ships a T3 state dict with the same
    multilingual shapes (text vocab 2454, speech vocab 8194) plus the V3
    S3Gen decoder, which the official demo Space loads into the same S3Gen
    class with strict=False. This adapter reproduces that assembly with the
    package classes instead of running the Space code.
    """

    def __init__(self, voices: list[dict], context: dict) -> None:
        self.voices, self.context = voices, context

    def load(self) -> dict:
        self.setup_gpu(self.context["device_name"])
        torch = self.torch
        from safetensors.torch import load_file
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS, Conditionals
        from chatterbox.models.s3gen import S3Gen
        from chatterbox.models.t3 import T3
        from chatterbox.models.t3.modules.t3_config import T3Config
        from chatterbox.models.tokenizers import MTLTokenizer
        from chatterbox.models.voice_encoder import VoiceEncoder

        root = Path(self.context["models_root"])
        base = root / "chatterbox-multilingual-v3"
        t3_path = root / self.voices[0]["params"]["t3"]
        if any((root / voice["params"]["t3"]) != t3_path for voice in self.voices):
            raise RuntimeError("A Chatterbox group must share one T3 checkpoint")
        ve = VoiceEncoder()
        ve.load_state_dict(load_file(base / "ve.safetensors"))
        ve.to(self.device).eval()
        t3 = T3(T3Config.multilingual())
        state = load_file(t3_path)
        if "model" in state:
            state = state["model"][0]
        t3.load_state_dict(state)
        t3.to(self.device).eval()
        s3gen = S3Gen()
        missing, unexpected = s3gen.load_state_dict(load_file(base / "s3gen_v3.safetensors"), strict=False)
        s3gen.to(self.device).eval()
        tokenizer = MTLTokenizer(str(base / "grapheme_mtl_merged_expanded_v1.json"))
        conds = Conditionals.load(base / "conds.pt", map_location="cpu").to(self.device)
        # fp32 weights: Chatterbox has no fp16 inference path in 0.1.7 and the
        # 0.5B T3 plus S3Gen fit in 8 GB at full precision.
        self.model = ChatterboxMultilingualTTS(t3, s3gen, ve, tokenizer, self.device, conds=conds)
        self.default_conds = conds
        self.clone_conds = None
        if any(voice["params"].get("clone") for voice in self.voices):
            self.model.prepare_conditionals(self.context["clone_reference"]["wav"], exaggeration=0.5)
            self.clone_conds = self.model.conds
            self.model.conds = self.default_conds
        return {"t3": str(t3_path), "s3gen": "s3gen_v3.safetensors", "dtype": "float32",
                "s3genMissingKeys": len(missing), "s3genUnexpectedKeys": len(unexpected), **self.device_info}

    def synthesize(self, voice: dict, text: str) -> tuple[np.ndarray, int]:
        params = voice["params"]
        self.model.conds = self.clone_conds if params.get("clone") else self.default_conds
        wav = self.model.generate(text, language_id=params["language"], exaggeration=params["exaggeration"],
                                  cfg_weight=params["cfg_weight"], temperature=params["temperature"])
        return wav.squeeze(0).cpu().numpy().astype(np.float32), int(self.model.sr)


class VoxCpmAdapter(GpuMixin):
    def __init__(self, voices: list[dict], context: dict) -> None:
        self.voices, self.context = voices, context

    def load(self) -> dict:
        self.setup_gpu(self.context["device_name"])
        import voxcpm.model.voxcpm2 as voxcpm2_module
        from voxcpm import VoxCPM

        # The checkpoint config asks for bf16. Section 9 avoids bf16 on the
        # AMD card, so the runtime dtype is forced to fp16 (the audio VAE stays
        # fp32 inside the package). A NaN or silent output is recorded as a
        # failure by the caller rather than retried in another precision.
        dtype = self.context["voxcpm_dtype"]
        voxcpm2_module.pick_runtime_dtype = lambda device, configured: dtype
        path = Path(self.context["models_root"]) / "voxcpm2"
        # optimize=False: torch.compile needs Triton, which the Windows ROCm
        # wheels do not ship.
        self.model = VoxCPM(voxcpm_model_path=str(path), zipenhancer_model_path=None, enable_denoiser=False,
                            optimize=False, device=self.device)
        return {"modelPath": str(path), "dtype": dtype, **self.device_info}

    def synthesize(self, voice: dict, text: str) -> tuple[np.ndarray, int]:
        params = voice["params"]
        kwargs = {"cfg_value": params["cfg_value"], "inference_timesteps": params["inference_timesteps"]}
        if params.get("clone"):
            reference = self.context["clone_reference"]
            # "Ultimate cloning": the same clip as reference and as prompt with
            # its transcript, the model card's highest-similarity mode.
            kwargs.update(reference_wav_path=reference["wav"], prompt_wav_path=reference["wav"], prompt_text=reference["text"])
        else:
            text = f"({self.context['descriptions'][params['description']]}){text}"
        wav = self.model.generate(text=text, **kwargs)
        return np.asarray(wav, dtype=np.float32), int(self.model.tts_model.sample_rate)


class KokoroAdapter:
    def __init__(self, voices: list[dict], context: dict) -> None:
        self.voices, self.context = voices, context

    def load(self) -> dict:
        import onnxruntime as ort
        from kokoro_onnx import Kokoro

        directory = Path(self.context["kokoro_dir"])
        # Same CPU provider choice as worker/narration/narrate.py.
        session = ort.InferenceSession(str(directory / "kokoro-v1.0.onnx"), providers=["CPUExecutionProvider"])
        self.model = Kokoro.from_session(session, str(directory / "voices-v1.0.bin"))
        return {"model": "kokoro-v1.0.onnx", "provider": "CPUExecutionProvider"}

    def synthesize(self, voice: dict, text: str) -> tuple[np.ndarray, int]:
        params = voice["params"]
        samples, rate = self.model.create(text, voice=params["voice"], speed=1.0, lang=params["lang"])
        return np.asarray(samples, dtype=np.float32), int(rate)


class PiperAdapter:
    def __init__(self, voices: list[dict], context: dict) -> None:
        self.voices, self.context = voices, context

    def load(self) -> dict:
        from piper_tts.voice import PiperVoice

        path = Path(self.context["models_root"]) / self.voices[0]["params"]["model"]
        self.model = PiperVoice.load(str(path), use_cuda=False)
        return {"model": str(path), "provider": "CPUExecutionProvider"}

    def synthesize(self, voice: dict, text: str) -> tuple[np.ndarray, int]:
        chunks = list(self.model.synthesize(text))
        return np.concatenate([chunk.audio_float_array for chunk in chunks]).astype(np.float32), int(chunks[0].sample_rate)


ADAPTERS = {"qwen_custom": QwenAdapter, "qwen_design": QwenAdapter, "qwen_clone": QwenAdapter, "chatterbox": ChatterboxAdapter,
            "voxcpm": VoxCpmAdapter, "kokoro": KokoroAdapter, "piper": PiperAdapter}


def append_record(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")
        stream.flush()
        os.fsync(stream.fileno())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=Path, required=True)
    args = parser.parse_args()
    plan = json.loads(args.jobs.read_text(encoding="utf-8"))
    voices = {voice["id"]: voice for voice in plan["voices"]}
    adapter_class = {ADAPTERS[voice["adapter"]] for voice in voices.values()}
    if len(adapter_class) != 1:
        raise SystemExit("A worker runs one adapter class")
    adapter = adapter_class.pop()(list(voices.values()), plan["context"])

    started = time.perf_counter()
    try:
        info = adapter.load()
    except Exception as error:  # noqa: BLE001 - reported to the supervisor as a load failure
        emit("load-failed", error=f"{type(error).__name__}: {error}", traceback=traceback.format_exc(limit=8))
        return 3
    emit("ready", loadSeconds=round(time.perf_counter() - started, 3), info=info)

    first = True
    for job in plan["jobs"]:
        voice = voices[job["voice"]]
        raw_path = Path(job["rawPath"])
        raw_path.parent.mkdir(parents=True, exist_ok=True)
        emit("start", key=job["key"], chars=len(job["text"]))
        seed_everything(job["seedValue"])
        if isinstance(adapter, GpuMixin):
            adapter.reset_peak()
        began = time.perf_counter()
        record = {"key": job["key"], "voice": voice["id"], "sentence": job["sentence"], "seed": job["seed"],
                  "repeatOf": job.get("repeatOf"), "configHash": job["configHash"], "corpusSha256": plan["corpusSha256"],
                  "runId": plan["runId"], "coldAfterLoad": first}
        try:
            samples, rate = adapter.synthesize(voice, job["text"])
            seconds = time.perf_counter() - began
            if samples.ndim != 1 or samples.size == 0 or not np.isfinite(samples).all() or not np.any(samples):
                raise ValueError("Model returned empty, silent or non-finite audio")
            pcm = pcm16(samples)
            temporary = raw_path.with_suffix(".tmp.wav")
            sf.write(temporary, pcm, rate, subtype="PCM_16")
            os.replace(temporary, raw_path)
            duration = pcm.size / rate
            record.update(status="ok", rawFile=raw_path.name, sampleRate=rate, samples=int(pcm.size),
                          audioSeconds=round(duration, 4), generationSeconds=round(seconds, 4),
                          rtf=round(seconds / duration, 5), pcmSha256=hashlib.sha256(pcm.tobytes()).hexdigest())
            if isinstance(adapter, GpuMixin):
                record.update(adapter.peak())
        except Exception as error:  # noqa: BLE001 - one bad clip is a recorded failure, not a crash
            record.update(status="error", generationSeconds=round(time.perf_counter() - began, 4),
                          error=f"{type(error).__name__}: {error}"[:500])
        first = False
        # Wall-clock end time lets the report join clips with cpu-load.jsonl.
        record["finishedAt"] = time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime())
        append_record(Path(job["manifest"]), record)
        emit("done", key=job["key"], status=record["status"], rtf=record.get("rtf"))
    emit("finished")
    return 0


if __name__ == "__main__":
    sys.exit(main())

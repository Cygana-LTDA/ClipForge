"""Deterministic audio post-processing for GPU (Qwen3-TTS, VoxCPM2) narration.

docs/motor-animacao.md section 9 lists the humanization chain: high-pass at
about 80 Hz, a light de-esser, low room tone, an optional low real breath at
paragraph cuts and a two-pass loudnorm. They run in two places:

- per paragraph (this module, called by gpu_supervisor): sentences joined
  with their pauses at the engine's rate (VoxCPM2 outputs 48 kHz), then
  FFmpeg `highpass` + `deesser` and the resampling to the 24 kHz mono PCM16
  every narration segment uses. The per-paragraph WAV
  is the one a person auditions in the narration panel, so it already carries
  the voice-shaping filters;
- per master (narrate.assemble, `finishing`): room tone under the whole
  narration and the optional breath, before the existing two-pass loudnorm.

Every step is deterministic for a fixed seed: the FFmpeg filters have no
random state and the room tone comes from numpy's PCG64 seeded by the caller.
Kokoro masters never receive `finishing`, so their bytes are unchanged.
"""

from __future__ import annotations

import subprocess
import wave
from pathlib import Path

import numpy as np

SAMPLE_RATE = 24_000
HIGHPASS_HZ = 80
# FFmpeg deesser: i is the intensity (0 = off). 0.3 trims sibilance without
# the lisp that higher values cause.
DEESSER_INTENSITY = 0.3
DEESSER_MAX_REDUCTION = 0.5
DEESSER_FREQUENCY = 0.5
EDGE_FADE_MS = 4
TRIM_THRESHOLD_DBFS = -50.0
TRIM_KEEP_MS = 30
ROOM_TONE_DBFS = -62.0
BREATH_PEAK_DBFS = -35.0
BREATH_MIN_PAUSE_MS = 400
BREATH_GAP_MS = 60
FFMPEG_TIMEOUT_SECONDS = 300


def segment_filter() -> str:
    """FFmpeg filter applied to each synthesized paragraph."""
    return (f"highpass=f={HIGHPASS_HZ}:poles=2,"
            f"deesser=i={DEESSER_INTENSITY}:m={DEESSER_MAX_REDUCTION}:f={DEESSER_FREQUENCY}")


def segment_command(ffmpeg: str, source: Path, destination: Path) -> list[str]:
    return [ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y", "-i", str(source), "-af", segment_filter(),
            "-ac", "1", "-ar", str(SAMPLE_RATE), "-c:a", "pcm_s16le", "-f", "wav", str(destination)]


def to_float(pcm: np.ndarray) -> np.ndarray:
    return np.asarray(pcm, dtype=np.float32).reshape(-1)


def to_pcm16(samples: np.ndarray) -> np.ndarray:
    samples = np.asarray(samples, dtype=np.float32).reshape(-1)
    return np.rint(np.clip(samples, -1.0, 32767 / 32768) * 32768).astype("<i2")


def trim_silence(samples: np.ndarray, rate: int = SAMPLE_RATE, threshold_dbfs: float = TRIM_THRESHOLD_DBFS,
                 keep_ms: int = TRIM_KEEP_MS) -> np.ndarray:
    """Remove leading and trailing near-silence, keeping a short margin.

    TTS engines pad their output with a variable amount of silence; without trimming
    the 150-300 ms sentence pauses would drift by that padding.
    """
    samples = to_float(samples)
    threshold = 10 ** (threshold_dbfs / 20)
    loud = np.flatnonzero(np.abs(samples) >= threshold)
    if loud.size == 0:
        raise ValueError("Generated sentence is silent")
    keep = rate * keep_ms // 1000
    start = max(0, int(loud[0]) - keep)
    end = min(samples.size, int(loud[-1]) + 1 + keep)
    return samples[start:end]


def fade_edges(samples: np.ndarray, rate: int = SAMPLE_RATE, fade_ms: int = EDGE_FADE_MS) -> np.ndarray:
    samples = to_float(samples).copy()
    fade = min(samples.size // 2, rate * fade_ms // 1000)
    if fade > 0:
        ramp = np.linspace(0.0, 1.0, fade, endpoint=False, dtype=np.float32)
        samples[:fade] *= ramp
        samples[-fade:] *= ramp[::-1]
    return samples


def join_sentences(chunks: list[np.ndarray], pauses_ms: list[int], rate: int = SAMPLE_RATE) -> np.ndarray:
    """Concatenate trimmed sentences with exact digital-silence pauses."""
    if len(chunks) != len(pauses_ms) or not chunks:
        raise ValueError("Each sentence needs exactly one pause value")
    parts: list[np.ndarray] = []
    for chunk, pause in zip(chunks, pauses_ms):
        if not 0 <= pause <= 10_000:
            raise ValueError("Sentence pause is out of range")
        parts.append(fade_edges(trim_silence(chunk, rate), rate))
        parts.append(np.zeros(rate * pause // 1000, dtype=np.float32))
    return np.concatenate(parts)


def write_wav(path: Path, pcm: np.ndarray, rate: int = SAMPLE_RATE) -> None:
    with wave.open(str(path), "wb") as destination:
        destination.setnchannels(1)
        destination.setsampwidth(2)
        destination.setframerate(rate)
        destination.writeframes(np.asarray(pcm, dtype="<i2").tobytes())


def read_any_wav(path: Path) -> tuple[np.ndarray, int]:
    """Mono PCM16 samples and rate of a WAV written by the engine or the pipeline."""
    with wave.open(str(path), "rb") as source:
        if (source.getnchannels(), source.getsampwidth(), source.getcomptype()) != (1, 2, "NONE") \
                or not 8_000 <= source.getframerate() <= 96_000:
            raise ValueError("Expected a mono PCM16 WAV")
        return np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").copy(), source.getframerate()


def read_wav(path: Path) -> np.ndarray:
    pcm, rate = read_any_wav(path)
    if rate != SAMPLE_RATE:
        raise ValueError("Expected mono PCM16 WAV at 24 kHz")
    return pcm


def filter_segment(ffmpeg: str, source: Path, destination: Path) -> int:
    """Apply the per-paragraph filters, resample to 24 kHz and return the frame count."""
    subprocess.run(segment_command(ffmpeg, source, destination), check=True, capture_output=True,
                   timeout=FFMPEG_TIMEOUT_SECONDS)
    pcm, rate = read_any_wav(source)
    frames = read_wav(destination).size
    # Resampling may round the edge by a sample; anything more means the filters changed the timing.
    if abs(frames - pcm.size * SAMPLE_RATE / rate) > 2:
        raise ValueError("Segment filters changed the narration duration")
    return frames


def _splitmix64(counter: np.ndarray, seed: int) -> np.ndarray:
    # Counter-based generator written with explicit uint64 arithmetic: unlike
    # numpy.random.Generator streams, its output is fixed by this formula and
    # cannot change with a numpy upgrade, so a recorded seed stays reproducible.
    with np.errstate(over="ignore"):
        z = counter.astype(np.uint64) + np.uint64(seed) * np.uint64(0x9E3779B97F4A7C15) + np.uint64(0x9E3779B97F4A7C15)
        z = (z ^ (z >> np.uint64(30))) * np.uint64(0xBF58476D1CE4E5B9)
        z = (z ^ (z >> np.uint64(27))) * np.uint64(0x94D049BB133111EB)
        return z ^ (z >> np.uint64(31))


def room_tone(frames: int, seed: int, level_dbfs: float = ROOM_TONE_DBFS) -> np.ndarray:
    """Seeded low-level noise with a gentle low-pass, like a quiet room.

    Uniform white noise through an 8-tap moving average (first null at 3 kHz)
    sounds like air instead of hiss; the RMS is then set to `level_dbfs`.
    """
    if frames <= 0:
        return np.zeros(0, dtype=np.float32)
    bits = _splitmix64(np.arange(frames + 7, dtype=np.uint64), seed)
    white = (bits >> np.uint64(11)).astype(np.float64) * (2.0 / 2**53) - 1.0
    shaped = np.convolve(white, np.full(8, 1 / 8), mode="valid")
    rms = float(np.sqrt(np.mean(shaped ** 2))) or 1.0
    return (shaped * (10 ** (level_dbfs / 20) / rms)).astype(np.float32)


def breath_positions(parts: list[dict], frames_per_part: list[int], breath_frames: int,
                     rate: int = SAMPLE_RATE) -> list[int]:
    """Start frame of a breath in each paragraph cut long enough to hold one.

    The breath ends BREATH_GAP_MS before the next paragraph, the way a
    narrator inhales right before speaking. The last paragraph gets none.
    """
    positions = []
    cursor = 0
    gap = rate * BREATH_GAP_MS // 1000
    for index, (part, frames) in enumerate(zip(parts, frames_per_part)):
        pause = part["pauseAfterMilliseconds"] * rate // 1000
        cursor += frames
        if index < len(parts) - 1 and part["pauseAfterMilliseconds"] >= BREATH_MIN_PAUSE_MS and breath_frames + gap <= pause:
            positions.append(cursor + pause - gap - breath_frames)
        cursor += pause
    return positions


def finish(raw: Path, destination: Path, parts: list[dict], frames_per_part: list[int], finishing: dict) -> int:
    """Add room tone and the optional breath to an assembled master."""
    seed = finishing["seed"]
    if not isinstance(seed, int) or isinstance(seed, bool) or not 0 <= seed < 2**31:
        raise ValueError("Finishing seed is out of range")
    pcm = read_wav(raw)
    mixed = pcm.astype(np.float32) / 32768
    level = float(finishing.get("roomToneDbfs", ROOM_TONE_DBFS))
    if not -90 <= level <= -40:
        raise ValueError("Room tone level is out of range")
    mixed += room_tone(mixed.size, seed, level)
    breath_path = finishing.get("breathPath")
    if breath_path:
        breath = read_wav(Path(breath_path)).astype(np.float32) / 32768
        peak = float(np.max(np.abs(breath))) if breath.size else 0.0
        if peak <= 0:
            raise ValueError("Breath sample is silent")
        breath = fade_edges(breath * (10 ** (BREATH_PEAK_DBFS / 20) / peak))
        for start in breath_positions(parts, frames_per_part, breath.size):
            mixed[start:start + breath.size] += breath
    write_wav(destination, to_pcm16(mixed))
    return mixed.size

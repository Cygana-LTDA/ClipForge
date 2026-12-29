"""O som de um arquivo em amostras: o de uma gravação, para medir a fala, e o de um arquivo que veio de fora, para tocar."""
from __future__ import annotations

import json
import subprocess
import wave
from fractions import Fraction
from pathlib import Path

import numpy as np

from audio.base.processo import run
from audio.base.sinal import SR

SR_FALA = 16000          # analysis sample rate


def wav_command(src: str, out: Path, start: float | None, dur: float | None, sr: int) -> list[str]:
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if start is not None:
        cmd += ["-ss", f"{start:.4f}"]
    cmd += ["-i", src]
    if dur is not None:
        cmd += ["-t", f"{dur:.4f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(out)]
    return cmd


def extract_wav(src: str, out: Path, start: float | None = None, dur: float | None = None, sr: int = SR_FALA) -> Path:
    run(wav_command(src, out, start, dur, sr))
    return out


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        return a.reshape(-1, w.getnchannels()).mean(1), w.getframerate()


def at_speech_rate(pcm: np.ndarray, rate: int, tmp: Path) -> np.ndarray:
    """Mono 16-bit samples of `rate`, resampled to SR_FALA by FFmpeg as extract_wav does. `tmp` is a name nobody else uses."""
    out = tmp.with_suffix(".16k.wav")
    try:
        with wave.open(str(tmp), "wb") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
            w.writeframes(pcm.tobytes())
        return read_wav(extract_wav(str(tmp), out))[0]
    finally:
        tmp.unlink(missing_ok=True)
        out.unlink(missing_ok=True)


def wav_samples(path: Path) -> int:
    """Samples per channel of a PCM WAV (its stream duration in 1/sample_rate units)."""
    s = next(x for x in json.loads(run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)]).stdout)["streams"] if x.get("codec_type") == "audio")
    return round(float(Fraction(int(s["duration_ts"])) * Fraction(s["time_base"]) * int(s["sample_rate"])))


# ---------------------------------------------------------------- a sound file from somewhere else
# It is untrusted input: ffprobe has to find sound of a plausible length, and FFmpeg only opens plain audio containers from the disk (a .wav
# that is really a playlist would otherwise reach other files or the network). It is only read.

MAX_SECONDS = 600.0             # a longer file is not an effect, and its samples would not fit in memory with the rest
FADE = 0.005                    # s; only where the sound is cut before its end, so the cut does not click
PLAIN = ["-protocol_whitelist", "file", "-format_whitelist", "wav,mp3,mov,mp4,m4a,aac,ogg,flac"]


def read_sound(path: Path, start: float, dur: float | None) -> np.ndarray:
    """(channels, samples) at 48 kHz, one or two channels, from `start` for at most `dur` seconds."""
    # the sound keeps its own volume and its own two sides: no normalisation and no mixing down here
    out = run(["ffprobe", "-v", "error", *PLAIN, "-select_streams", "a:0", "-show_entries",
                           "stream=channels:format=duration", "-of", "default=nw=1", str(path)]).stdout
    info = dict(line.split("=", 1) for line in out.splitlines() if "=" in line)
    try:
        channels, seconds = int(info["channels"]), float(info["duration"])
    except (KeyError, ValueError):
        raise ValueError(f"sfx: {path.name} não tem som que o FFmpeg leia") from None
    if channels < 1 or not 0 < seconds <= MAX_SECONDS:
        raise ValueError(f"sfx: {path.name} tem {seconds:g} s; um efeito vai de 0 a {MAX_SECONDS:g} s")
    if start >= seconds:
        raise ValueError(f"sfx: start {start:g} s passa do fim de {path.name} ({seconds:g} s)")
    channels = min(channels, 2)
    cut = min(dur if dur is not None else MAX_SECONDS, MAX_SECONDS)
    raw = subprocess.run(["ffmpeg", "-v", "error", *PLAIN, "-i", str(path), "-map", "a:0", "-ss", f"{start:.6f}", "-t", f"{cut:.6f}",
                          "-ac", str(channels), "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if raw.returncode or not raw.stdout:
        raise ValueError(f"sfx: o FFmpeg não leu {path.name}: {raw.stderr.decode('utf-8', 'replace')[-400:]}")
    x = np.nan_to_num(np.frombuffer(raw.stdout, np.float32).astype(np.float64)).reshape(-1, channels).T.copy()
    n = min(int(FADE * SR), x.shape[1] // 2)
    if n and start > 0:
        x[:, :n] *= np.linspace(0, 1, n)
    if n and seconds - start - cut > 1 / SR:
        x[:, -n:] *= np.linspace(1, 0, n)
    return x


def cut_sound(x: np.ndarray, start: float, dur: float | None) -> np.ndarray:
    """The same stretch of a sound that is already in memory."""
    x = x[:, int(start * SR):]
    if dur is not None and dur * SR < x.shape[1]:
        x = x[:, :max(1, int(dur * SR))].copy()
        n = min(int(FADE * SR), x.shape[1])
        x[:, -n:] *= np.linspace(1, 0, n)
    return x

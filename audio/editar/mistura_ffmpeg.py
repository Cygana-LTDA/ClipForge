"""Voz, música e efeitos num som só, pelo FFmpeg: a música cede à voz, e o volume final sai em duas passadas. É a mistura do anúncio; a dos
vídeos de pixel art, feita em numpy, é audio/editar/mistura.py.

Todo número vem em `mix`, de quem chama: lufs, truePeak, musicDb, sfxDb, duckThreshold e duckRatio."""
from __future__ import annotations

import math
import subprocess
from pathlib import Path

from audio.analisar.volume import measured as measured_loudness
from audio.base.gravacao import wav_samples
from audio.base.processo import log
from audio.base.processo import run as run_command


def voice_music_filter(mix: dict, inputs: tuple[str, str] = ("[0]", "[1]")) -> str:
    """The voice and ducked-music buses of mix_filter, labelled [v1] (voice, stereo) and [duck]
    (music after the sidechain). They lose their last blocks when an input ends: bus_filter is the
    one to render."""
    return (f"{inputs[0]}pan=stereo|c0=c0|c1=c0,asplit=2[v1][vsc];{inputs[1]}volume={mix['musicDb']}dB[mus];"
            f"[mus][vsc]sidechaincompress=threshold={mix['duckThreshold']}:ratio={mix['duckRatio']}:attack=25:release=400:knee=6[duck]")


def bus_filter(mix: dict, samples: int) -> str:
    """The two buses with exactly `samples` samples each, always the same ones: [voiceBus] and
    [musicBus]. The mix adds them up and review.py renders them apart to measure how far the music
    sits under the voice; loudnorm's second pass is linear, so that gap is the one of the delivery.

    When an input of sidechaincompress ends, the filter drops the blocks of the other input it still
    holds, and how many they are depends on the order FFmpeg reads the inputs: the last 0.09 to
    0.26 s of the mix came out silent in two builds of three (23/12/2026, 120 runs of the same
    files). So the voice and the music go into it with endless silence after them, and each bus is
    cut after it. The rate is pinned where the samples are counted: loudnorm, next in the graph of
    the mix, asks for 192 kHz, and FFmpeg may move that conversion up to the buses, where the same
    count is a quarter of the time."""
    cut = f"aformat=sample_rates=48000,atrim=end_sample={samples}"
    return ("[0]apad[voice];[1]apad[music];" + voice_music_filter(mix, ("[voice]", "[music]")) +
            f";[v1]{cut}[voiceBus];[duck]{cut}[musicBus]")


def mix_filter(mix: dict, samples: int | None = None) -> str:
    """Mix graph: voice (mono -> stereo) + music ducked by the voice + sfx. Inputs: 0 = voice,
    1 = music, 2 = sfx. `mix` values are formatted as given (they are written in the graph).

    `samples`: exactly that many samples come out, always the same ones (bus_filter says why)."""
    if samples is None:
        return (voice_music_filter(mix) +
                f";[2]volume={mix['sfxDb']}dB[fx];[v1][duck][fx]amix=inputs=3:normalize=0")
    return (bus_filter(mix, samples) + f";[2]{fixed_length(samples)},volume={mix['sfxDb']}dB[fx];"
            "[voiceBus][musicBus][fx]amix=inputs=3:normalize=0")


def fixed_length(samples: int) -> str:
    """Audio filter: silence up to `samples`, nothing after it."""
    return f"apad=whole_len={samples},atrim=end_sample={samples}"


def _measure(cmd: list[str]) -> subprocess.CompletedProcess:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError(f"loudnorm measurement failed ({r.returncode}):\n{r.stderr[-2000:]}")
    return r


def measure_command(ins: list[Path], mix: dict, samples: int) -> list[str]:
    """First pass of the loudness: the mix is measured and goes nowhere. `ins`: voice, music, sfx."""
    return ["ffmpeg", "-hide_banner", *[a for p in ins for a in ("-i", str(p))], "-filter_complex",
            f"{mix_filter(mix, samples)},loudnorm=I={float(mix['lufs'])}:TP={float(mix['truePeak'])}:LRA=11:print_format=json", "-f", "null", "-"]


def mix_command(ins: list[Path], mix: dict, samples: int, measured: dict | None, out: Path) -> list[str]:
    """Second pass: the mix brought to the loudness of `mix` by what the first one measured, or left as it is without it."""
    level = "" if measured is None else (
        f"loudnorm=I={float(mix['lufs'])}:TP={float(mix['truePeak'])}:LRA=11:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:measured_LRA={measured['input_lra']}"
        f":measured_thresh={measured['input_thresh']}:offset={measured['target_offset']}:linear=true,")
    return ["ffmpeg", "-v", "error", "-y", *[a for p in ins for a in ("-i", str(p))], "-filter_complex",
            f"{mix_filter(mix, samples)},{level}aresample=48000,{fixed_length(samples)}", "-c:a", "pcm_s16le", str(out)]


def mix_tracks(voice: Path, music: Path, sfx: Path, mix: dict, out: Path, *, run=None, on_measured=None) -> Path:
    """voice + music + sfx -> `out` (48 kHz s16 stereo WAV) with mix_filter and a two-pass
    loudnorm (pass 1 measures, pass 2 applies linearly) to mix["lufs"] / mix["truePeak"].

    The single implementation for stage_audio and music.py apply: a remix with a new track
    must sound like a fresh build with the same parameters, so the graph lives only here. The mix
    has exactly the length of `voice` (cut at the video's total by stage_audio), and the same
    inputs always give the same samples (tests/test_determinism.py).
    `run(cmd)` executes both FFmpeg passes and must return
    an object with text `.stderr` and raise on failure (music.py passes its cancellable runner);
    by default pass 1 uses subprocess.run and pass 2 the runner of audio/base/processo.py. `on_measured()` is called between
    the passes (progress reporting)."""
    samples = wav_samples(voice)
    ins = [voice, music, sfx]
    r = (run or _measure)(measure_command(ins, mix, samples))
    j = measured_loudness(r.stderr)
    if on_measured:
        on_measured()
    if not math.isfinite(float(j["input_i"])):
        # nothing sounds (every take mute, no music, no effect): there is no loudness to bring to the
        # target, and loudnorm refuses measured_I=-inf
        log("! mixagem sem som nenhum: volume final não ajustado")
        j = None
    (run or run_command)(mix_command(ins, mix, samples, j, out))
    return out

"""An effect that is a recording: `sfx[]` with `"type": "file"`, from the video's own folder or from the library.

The file is untrusted input. adlib.validate_sfx checks the shape of the entry; here the path has to end inside the folder
of edit.json even through a link, ffprobe has to find sound of a plausible length, and FFmpeg only opens plain audio
containers from the disk (a .wav that is really a playlist would otherwise reach other files or the network). It is only
read: the samples go to sfx.wav, never back to the file.
"""
from __future__ import annotations

import functools
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import media_tools

ROOT = adpaths.SCRIPTS.parents[1]
SR = 48000
MAX_SECONDS = 600.0             # a longer file is not an effect, and its samples would not fit in memory with the rest
FADE = 0.005                    # s; only where the sound is cut before its end, so the cut does not click
PLAIN = ["-protocol_whitelist", "file", "-format_whitelist", "wav,mp3,mov,mp4,m4a,aac,ogg,flac"]
HEARD = ("sound", "track")      # library kinds that are something to hear


def video_file(ed, spec: str) -> Path:
    folder = ed.path.parent.resolve()
    path = (folder / spec).resolve()
    if not path.is_relative_to(folder):
        raise ValueError(f"sfx: {spec} aponta para fora da pasta do edit.json; copie o arquivo para dentro dela")
    if not path.is_file():
        raise FileNotFoundError(f"sfx: {path} not found")
    return path


@functools.lru_cache(maxsize=None)
def library_sound(ref: str) -> tuple[Path | None, str, str]:
    """(file, owner, license) of a library item. No file means a sound the pixel studio makes by code."""
    if str(ROOT) not in sys.path:
        sys.path.append(str(ROOT))              # last: `build` and the other plain names keep coming from this module
    from library import index, paths
    cards = {c["id"]: c for c in index.load().cards}
    card = cards.get(ref) or cards.get(ref.split(":")[0])       # «patinho:triste» is a variant of one item
    if card is None or card["kind"] not in HEARD:
        raise ValueError(f"sfx: {ref!r} não é um som da biblioteca (veja: python -m library list --kind sound)")
    if not card["owner"] or not card["license"]:
        raise ValueError(f"sfx: {ref!r} está na biblioteca sem dono ou sem licença, então não entra no vídeo")
    source = paths.resolve(card["source"])
    if source.suffix.lower() in adlib.SFX_FILE_EXT:
        if not source.is_file():
            raise FileNotFoundError(f"sfx: {ref!r}: {source} not found")
        return source, card["owner"], card["license"]
    if card["module"] != "pixelstudio" or card["kind"] != "sound":
        raise ValueError(f"sfx: {ref!r} não tem arquivo de som para tocar")
    return None, card["owner"], card["license"]


@functools.lru_cache(maxsize=None)
def studio_sound(name: str) -> np.ndarray:
    """A sound of the studio, made by its own command with its fixed seed. In a process of its own: the studio puts loose
    names on the import path."""
    with tempfile.TemporaryDirectory(prefix="clipforge-sfx-") as folder:
        media_tools.run([sys.executable, "comandos/sons.py", "gerar", folder, name], cwd=ROOT / "pixelstudio", timeout=120)
        made = list(Path(folder).glob("*.wav"))
        if len(made) != 1:
            raise ValueError(f"sfx: o estúdio não fez um som só para {name!r}; diga a variante, como «nome:variante»")
        return read(made[0], 0.0, None)


def read(path: Path, start: float, dur: float | None) -> np.ndarray:
    """(channels, samples) at 48 kHz, one or two channels, from `start` for at most `dur` seconds."""
    # the sound keeps its own volume and its own two sides: no normalisation and no mixing down here
    out = media_tools.run(["ffprobe", "-v", "error", *PLAIN, "-select_streams", "a:0", "-show_entries",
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


def samples(ed, ev: dict, at: float, until: float | None) -> np.ndarray:
    """The sound of one `"type": "file"` entry, with its `gain` applied (peak 0..1; absent is the volume of the recording)."""
    start, dur = float(ev.get("start", 0)), ev.get("dur")
    if until is not None:
        if until <= at:
            raise ValueError(f"sfx: until ({until:.3f} s) precisa vir depois de at ({at:.3f} s)")
        dur = min(until - at, dur if dur is not None else until - at)
    if "library" in ev:
        path, owner, license_ = library_sound(ev["library"])
        name = ev["library"]
    else:
        path, owner, license_, name = video_file(ed, ev["file"]), ev["owner"], ev["license"], ev["file"]
    if path is not None:
        x = read(path, start, dur)
    else:
        x = studio_sound(name.split("/", 2)[-1])[:, int(start * SR):]
        if dur is not None and dur * SR < x.shape[1]:
            x = x[:, :max(1, int(dur * SR))].copy()
            n = min(int(FADE * SR), x.shape[1])
            x[:, -n:] *= np.linspace(1, 0, n)
        if not x.shape[1]:
            raise ValueError(f"sfx: start {start:g} s passa do fim de {name}")
    media_tools.log(f"sfx: {name} em {at:.2f} s (dono: {owner}; licença: {license_})")
    if ev.get("gain") is None:
        return x
    return x * (float(ev["gain"]) / max(float(np.abs(x).max()), 1e-9))

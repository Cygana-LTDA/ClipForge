"""An effect that is a recording: `sfx[]` with `"type": "file"`, from the video's own folder or from the library.

The file is untrusted input. adlib.validate_sfx checks the shape of the entry; here the path has to end inside the folder
of edit.json even through a link, ffprobe has to find sound of a plausible length, and FFmpeg only opens plain audio
containers from the disk (a .wav that is really a playlist would otherwise reach other files or the network). It is only
read: the samples go to sfx.wav, never back to the file.
"""
from __future__ import annotations

import functools
import json
import sys
import tempfile
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adpaths  # noqa: E402,F401  (every subject folder and scheduler/ on sys.path)
import adlib
import audio
from media import media_tools

ROOT = adpaths.SCRIPTS.parents[1]
SR = 48000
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
def library_cards() -> dict[str, dict]:
    """{id: card} of everything there is to reuse, old versions too, by the command of the library: asked once per build, and only by a video
    that uses a sound of it."""
    said = media_tools.run([sys.executable, "-X", "utf8", "-m", "library", "list", "--json", "--all-versions"], cwd=ROOT, timeout=120).stdout
    try:
        return {card["id"]: card for card in json.loads(said)}
    except json.JSONDecodeError:
        raise ValueError(f"sfx: a biblioteca não respondeu com a lista dela (python -m library list --json): {said.strip()[:200]!r}") from None


@functools.lru_cache(maxsize=None)
def library_sound(ref: str) -> tuple[Path | None, str, str]:
    """(file, owner, license) of a library item. No file means a sound made by code."""
    cards = library_cards()
    card = cards.get(ref) or cards.get(ref.split(":")[0])       # «patinho:triste» is a variant of one item
    if card is None or card["kind"] not in HEARD:
        raise ValueError(f"sfx: {ref!r} não é um som da biblioteca (veja: python -m library list --kind sound)")
    if not card["owner"] or not card["license"]:
        raise ValueError(f"sfx: {ref!r} está na biblioteca sem dono ou sem licença, então não entra no vídeo")
    source = ROOT / Path(card["source"]).expanduser()           # as a card writes it: from the repository, or «~/...» outside it
    if source.suffix.lower() in adlib.SFX_FILE_EXT:
        if not source.is_file():
            raise FileNotFoundError(f"sfx: {ref!r}: {source} not found")
        return source, card["owner"], card["license"]
    if source.suffix != ".py" or card["kind"] != "sound":
        raise ValueError(f"sfx: {ref!r} não tem arquivo de som para tocar")
    return None, card["owner"], card["license"]


@functools.lru_cache(maxsize=None)
def studio_sound(name: str) -> np.ndarray:
    """A sound made by code, by the command of the audio module, with its fixed seed. In a process of its own, so nothing of
    it stays in the memory of the ad."""
    with tempfile.TemporaryDirectory(prefix="clipforge-sfx-") as folder:
        media_tools.run([sys.executable, "-m", "audio", "gerar", folder, name], cwd=ROOT, timeout=120)
        made = list(Path(folder).glob("*.wav"))
        if len(made) != 1:
            raise ValueError(f"sfx: não saiu um som só para {name!r}; diga a variante, como «nome:variante»")
        return audio.read_sound(made[0], 0.0, None)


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
        x = audio.read_sound(path, start, dur)
    else:
        x = audio.cut_sound(studio_sound(name.split("/", 2)[-1]), start, dur)
        if not x.shape[1]:
            raise ValueError(f"sfx: start {start:g} s passa do fim de {name}")
    media_tools.log(f"sfx: {name} em {at:.2f} s (dono: {owner}; licença: {license_})")
    if ev.get("gain") is None:
        return x
    return x * (float(ev["gain"]) / max(float(np.abs(x).max()), 1e-9))

"""The part of the vertical ad's edit.json (`clipforge.vertical-ad-edit` v1/v2) a scene depends on.

The edit is the temporal authority (docs/index.html#cenario-3d-regras): a room that follows a
take lasts exactly that take, and the take's duration comes from the edit, never from the scene.
This reader mirrors the rules of verticalad/scripts/comum/adlib.py that decide time
and word indexes, without importing it (adlib pulls numpy and the Skill's modules, and the scene
validator must stay pure Python on the notebooks):

- take frames = round((end - start) * fps)   (adlib.load_edit: "frame-exact durations")
- output start of a take = round(intro.seconds * fps) frames + the frames of the takes before it
- words of a take = the tokens of its `text` (split on `|` and whitespace, `*` stripped):
  speech.align_text gives one timed word per token, so the index `R1@3` of an anchor is the index
  of the token. A take whose `audio` is `ambient` or `mute` has no words.

It does not validate the whole edit: adlib.load_edit does that when the ad builds. What this
reader needs is checked strictly and refused with EditError, never guessed. Hooks (`hooks[]`)
replace the first takes with other durations; the scene is validated against the main version.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

from .issues import StrictJsonError, loads_strict, read_text

EDIT_SCHEMA = "clipforge.vertical-ad-edit"
EDIT_VERSIONS = (1, 2)
TAKE_ID = re.compile(r"^[A-Za-z0-9_-]{1,32}$")
TAKE_AUDIO = ("voice", "ambient", "mute")
# Caption placement defaults of the ad's overlay template (edit-json.md, "Posição e estilo da
# legenda"): centre y 1180, font 64 px.
CAPTION_Y = 1180
CAPTION_SIZE = 64
DEFAULT_DESTINATIONS = ("reels", "meta-ads", "tiktok", "shorts")


class EditError(ValueError):
    pass


@dataclass
class EditTake:
    id: str
    index: int
    frames: int
    audio: str
    words: list[str]
    start_frame: int = 0                 # output frame where the take starts (after the intro)
    caption_y: float = CAPTION_Y
    caption_size: float = CAPTION_SIZE
    caption_hidden: bool = False
    person_scales: tuple = ()            # scale of each layers[] entry with a matte: the room's cast, in order

    @property
    def has_words(self) -> bool:
        return bool(self.words)


@dataclass
class EditInfo:
    path: Path
    fps: int
    intro_frames: int
    takes: list[EditTake] = field(default_factory=list)
    destinations: tuple = DEFAULT_DESTINATIONS

    def take(self, take_id: str) -> EditTake | None:
        return next((k for k in self.takes if k.id == take_id), None)


def text_words(text: str) -> list[str]:
    """Tokens of a take text, as speech.parse_marked_text splits them ('*' keyword marks removed)."""
    return [raw.lstrip("*") for group in text.split("|") for raw in group.split()]


def _number(v, what: str) -> float:
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise EditError(f"{what} precisa ser número")
    return float(v)


def _caption(obj, what: str, base: tuple[float, float]) -> tuple[float, float, bool]:
    y, size = base
    if obj is None:
        return y, size, False
    if not isinstance(obj, dict):
        raise EditError(f"{what} precisa ser objeto")
    if obj.get("hide") is True:
        return y, size, True
    if "y" in obj:
        y = _number(obj["y"], f"{what}.y")
    if "size" in obj:
        size = _number(obj["size"], f"{what}.size")
    return y, size, False


def _person_scales(layers, what: str) -> tuple:
    """Scale of the take's layers that carry a cut-out person (the mapping of person/footage.py)."""
    if layers is None:
        return ()
    if not isinstance(layers, list) or not all(isinstance(ly, dict) for ly in layers):
        raise EditError(f"{what} precisa ser lista de objetos")
    return tuple(_number(ly.get("scale", 1.0), f"{what}[{i}].scale") for i, ly in enumerate(layers) if ly.get("matte"))


def parse_edit(data, path: Path) -> EditInfo:
    if not isinstance(data, dict):
        raise EditError("o edit.json precisa ser um objeto")
    if data.get("schema") != EDIT_SCHEMA:
        raise EditError(f"schema precisa ser {EDIT_SCHEMA!r}")
    version = data.get("version")
    if isinstance(version, bool) or version not in EDIT_VERSIONS:
        raise EditError(f"version {version!r} não suportada (1 ou 2)")
    fps = data.get("fps", 30)
    if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
        raise EditError("fps precisa ser inteiro positivo")
    intro = data.get("intro", {})
    if not isinstance(intro, dict):
        raise EditError("intro precisa ser objeto")
    intro_s = _number(intro.get("seconds", 0.0), "intro.seconds")
    if intro_s < 0:
        raise EditError("intro.seconds não pode ser negativo")
    dests = data.get("destinations")
    if dests is not None and (not isinstance(dests, list) or not all(isinstance(d, str) for d in dests)):
        raise EditError("destinations precisa ser lista de nomes")
    captions = data.get("captions", {})
    if not isinstance(captions, dict):
        raise EditError("captions precisa ser objeto")
    base_y, base_size, _ = _caption(captions.get("style"), "captions.style", (CAPTION_Y, CAPTION_SIZE))
    takes_raw = data.get("takes")
    if not isinstance(takes_raw, list) or not takes_raw:
        raise EditError("takes precisa ser lista não vazia")
    info = EditInfo(path=path, fps=fps, intro_frames=int(round(intro_s * fps)),
                    destinations=tuple(dests) if dests else DEFAULT_DESTINATIONS)
    seen = set()
    cursor = info.intro_frames
    for i, t in enumerate(takes_raw):
        if not isinstance(t, dict):
            raise EditError(f"takes[{i}] precisa ser objeto")
        tid = t.get("id")
        if not isinstance(tid, str) or not TAKE_ID.match(tid):
            raise EditError(f"takes[{i}].id inválido: {tid!r}")
        if tid in seen:
            raise EditError(f"id de take repetido: {tid}")
        seen.add(tid)
        start = _number(t.get("start"), f"take {tid} start")
        end = _number(t.get("end"), f"take {tid} end")
        if end <= start:
            raise EditError(f"take {tid}: end <= start")
        audio = t.get("audio", "voice")
        if audio not in TAKE_AUDIO:
            raise EditError(f"take {tid}: audio {audio!r} inválido")
        text = t.get("text", "")
        if not isinstance(text, str):
            raise EditError(f"take {tid}: text precisa ser texto")
        words = text_words(text) if audio == "voice" else []
        if audio != "voice" and text.strip():
            raise EditError(f"take {tid}: audio {audio!r} não tem fala, então text precisa ser vazio")
        frames = int(round((end - start) * fps))
        if frames <= 0:
            raise EditError(f"take {tid}: dura menos de um quadro")
        y, size, hidden = _caption(t.get("caption"), f"take {tid} caption", (base_y, base_size))
        info.takes.append(EditTake(id=tid, index=i, frames=frames, audio=audio, words=words,
                                   start_frame=cursor, caption_y=y, caption_size=size,
                                   caption_hidden=hidden or audio != "voice",
                                   person_scales=_person_scales(t.get("layers"), f"take {tid} layers")))
        cursor += frames
    return info


def load_edit(path: Path) -> EditInfo:
    try:
        text = read_text(path)
    except OSError as e:
        raise EditError(f"não foi possível ler {path}: {e}") from None
    try:
        data = loads_strict(text)
    except StrictJsonError as e:
        raise EditError(str(e)) from None
    return parse_edit(data, path)


def synthetic_words(path: Path) -> bool:
    """True for a words.json whose times were spaced from the text (`"synthetic": true`, written by
    `python -m scene3d.person words` and by the pilot): good to see a room before the voice exists, never the
    time authority. The approval and the delivery refuse it; the ad's build never writes the mark."""
    try:
        data = loads_strict(read_text(path))
    except (OSError, StrictJsonError) as e:
        raise EditError(f"words.json ilegível ({path}): {e}") from None
    mark = data.get("synthetic", False) if isinstance(data, dict) else False
    return mark is not False and not isinstance(mark, list)          # a list is a take called "synthetic"


def load_words(path: Path, edit: EditInfo) -> dict[str, list[float]]:
    """words.json of the ad's build ({take: [[text, start, end], ...]} in OUTPUT seconds) ->
    {take: [start of each word in seconds from the take start]}. The word count must match the
    take text: a mismatch means the words come from another revision of the edit."""
    try:
        data = loads_strict(read_text(path))
    except (OSError, StrictJsonError) as e:
        raise EditError(f"words.json ilegível ({path}): {e}") from None
    if not isinstance(data, dict):
        raise EditError("words.json precisa ser objeto {take: [[texto, início, fim], ...]}")
    out = {}
    for k in edit.takes:
        if not k.has_words:
            continue
        ws = data.get(k.id)
        if not isinstance(ws, list):
            raise EditError(f"words.json não tem as palavras do take {k.id}")
        if len(ws) != len(k.words):
            raise EditError(f"words.json: o take {k.id} tem {len(ws)} palavras e o text do edit "
                            f"tem {len(k.words)} (edit e words.json de revisões diferentes?)")
        take_out = k.start_frame / edit.fps
        starts = []
        for j, w in enumerate(ws):
            if not (isinstance(w, list) and len(w) >= 2 and isinstance(w[1], (int, float))
                    and not isinstance(w[1], bool)):
                raise EditError(f"words.json: palavra {j} do take {k.id} malformada")
            starts.append(float(w[1]) - take_out)
        out[k.id] = starts
    return out

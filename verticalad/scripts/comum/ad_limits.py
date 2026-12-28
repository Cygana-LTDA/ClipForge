"""How far each number and text of edit.json goes. A value past these is a slip (frames typed as seconds, a whole script in a title), and the app
has always refused it: here the build used to find out only in the render, or not at all. One table, with the numbers of
VerticalAdEditContract; `limits` in cases-edit.json says them to the tests of both sides.

Fields whose rule is more than a range (end card, caption style, redact, layers, grade, review, scenes) have it with that rule."""
from __future__ import annotations

from field_check import is_number

DAY = 86_400                     # seconds: no recording of an ad gets near it
_FRAME = {"scale": (0, 10), "cropX": (0, 20_000), "cropY": (0, 20_000), "face.*": (0, 4000)}
_COVER = {"output": 1000, "at": (0, DAY)}
_INTRO = {"seconds": (0, 60), "videoLead": (0, 60)}


def _under(place: str, fields: dict) -> dict:
    return {f"{place}.{name}": limit for name, limit in fields.items()}


_TAKE = {"id": 32, "start": (0, DAY), "end": (0, DAY), "zoom": (0, 4), "text": 2000, "keywords.*": 100, "source": 32,
         "picture.source": 32, "picture.start": (0, DAY), "picture.end": (0, DAY), "redact.*.keys.*.at": (0, DAY),
         "layers.*.source": 32, "layers.*.start": (0, DAY), "layers.*.matte": 1024, **_under("frame", _FRAME)}

# path -> greatest length of a text, or (least, greatest) of a number. `*` is any item of a list or of a map.
LIMITS = {
    "title": 300, "brand": 64, "language": 20, "hotwords": 2000, "source": 1000, "output": 1000, "fps": (1, 120),
    **_under("intro", _INTRO), **_under("frame", _FRAME), **_under("cover", _COVER),
    "sources.*.file": 1000, "sources.*.url": 2000, "sources.*.document": 1000,
    "sources.*.scroll.*.text": 500, "sources.*.targets.*.selector": 500, "sources.*.targets.*.text": 500,
    **_under("takes.*", _TAKE),
    "captions.maxWords": (1, 12), "captions.problemUntil": (0, DAY),
    "glitch.*.at": (0, DAY), "glitch.*.before": (0, 10), "glitch.*.after": (0, 10),
    "mix.lufs": (-60, 20), "mix.truePeak": (-60, 20), "mix.musicDb": (-60, 20), "mix.sfxDb": (-60, 20),
    "mix.duckThreshold": (0, 1), "mix.duckRatio": (1, 20),
    "music.file": 1000, "music.license": 1000, "music.bpm": (0, 400), "music.dropAt": (0, DAY), "music.dropOn": (0, DAY), "music.outroAt": (0, DAY),
    "music.ending.start": (0, DAY), "music.ending.at": (0, DAY), "music.ending.gainDb": (-60, 24),
    "music.ending.fadeOutAfter": (0, 600), "music.ending.fadeDur": (0, 60),
    "sfx.*.type": 40, "sfx.*.at": (0, DAY), "sfx.*.until": (0, DAY),
    "overlay.timeline": 1000, "overlay.html": 1000, "overlay.css": 1000, "overlay.data.*": 1000,
    "hooks.*.id": 32, "hooks.*.output": 1000, **_under("hooks.*.intro", _INTRO), **_under("hooks.*.cover", _COVER), **_under("hooks.*.takes.*", _TAKE),
}
ABOVE_THE_LEAST = {"scale", "zoom", "bpm", "duckThreshold"}          # zero itself is refused
WHOLE = {"fps", "maxWords"}


def _tree() -> dict:
    """LIMITS by step, so that the document is walked once and not once for each limit."""
    top: dict = {}
    for pattern, limit in LIMITS.items():
        *steps, last = pattern.split(".")
        inside = top
        for step in steps:
            inside = inside.setdefault(step, {})
        inside[last] = limit
    return top


_TREE = _tree()


def _values(node, tree: dict, path: str):
    """(path, name of the field, value, limit) of what the document has of the tree."""
    for step, inside in tree.items():
        if step == "*":
            found = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
        else:
            found = ((step, node[step]),) if isinstance(node, dict) and step in node else ()
        for name, value in found:
            here = f"{path}[{name}]" if isinstance(node, list) else f"{path}.{name}" if path else name
            if isinstance(inside, dict):
                yield from _values(value, inside, here)
            else:
                yield here, step, value, inside


def check(d: dict) -> None:
    """Raise ValueError on the first value out of its limits. Absent and null are whoever reads the field to judge, and so is a text where a
    number goes: an anchor («R1:word») is one."""
    for path, field, v, limit in _values(d, _TREE, ""):
        if isinstance(limit, int):
            if isinstance(v, str) and len(v) > limit:
                raise ValueError(f"edit.json {path} takes at most {limit} characters, got {len(v)}")
        elif is_number(v):
            least, most = limit
            if not least <= v <= most or v == least and field in ABOVE_THE_LEAST:
                raise ValueError(f"edit.json {path} must be {'>' if field in ABOVE_THE_LEAST else '>='} {least} and <= {most}, got {v!r}")
            if field in WHOLE and v != int(v):
                raise ValueError(f"edit.json {path} must be a whole number, got {v!r}")

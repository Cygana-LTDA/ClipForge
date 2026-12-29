"""One file per module. Each has MODULE, inputs(root) (the files whose change makes the export stale; one that does not
exist yet counts too) and export(root) -> Export. They read the catalogue the module already has and never write.
A new item of a module shows up by itself; only a new module needs a file here, listed in ALL.
CARDS is the module written in the cards, when it is not MODULE: an id is in the edit.json of videos already made, so it does not
follow the code to a new folder."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Export:
    items: list[dict] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)       # what this machine lacks: said, and not an error


# Channel `lotus` (canais/lotus.md) and the names its brands have in each module.
LOTUS_BRANDS = {"lotus": "Lotus", "pixel": "Pixel", "atomx": "AtomX", "shiva": "Shiva Labs", "shiva-labs": "Shiva Labs",
                "irisac": "IRISAC", "cygana": "Cygana"}


def channel(brand: str) -> str:
    return "lotus" if brand in LOTUS_BRANDS else brand


def tags(*values) -> list[str]:
    """Without the empty ones and without repetition, in the order given."""
    return list(dict.fromkeys(str(v) for v in values if v))


def one_owner(names: list[str]) -> str:
    """`owner` is one channel: something shared by two of them is known, but has no single answer."""
    channels = set(map(channel, names))
    return channels.pop() if len(channels) == 1 else ""


def approved(said: dict | None) -> dict | None:
    """The `aprovacao` of a card written in Portuguese, as the contract has it."""
    return {"words": said["palavras"], "date": said["data"], "where": said["onde"]} if said else None


def cards_module(exporter) -> str:
    return getattr(exporter, "CARDS", exporter.MODULE)


from . import animation, audio, brands, pixelstudio, scene3d, tracks, verticalad, voices  # noqa: E402  (they use the above)

ALL = (animation, scene3d, pixelstudio, audio, verticalad, tracks, voices, brands)

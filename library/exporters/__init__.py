"""One file per module. Each has MODULE, inputs(root) (the files whose change makes the export stale; one that does not
exist yet counts too) and export(root) -> Export. They read the catalogue the module already has and never write.
A new item of a module shows up by itself; only a new module needs a file here, listed in ALL."""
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


from . import animation, brands, pixelstudio, scene3d, tracks, verticalad, voices  # noqa: E402  (they use the above)

ALL = (animation, scene3d, pixelstudio, verticalad, tracks, voices, brands)

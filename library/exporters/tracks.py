"""The music: `clipforge.track-catalog` v1, kept by `music.py scan` next to the tracks, outside Git."""
from __future__ import annotations

import json
import os
from pathlib import Path

from ..contract import OWN_WORK, item
from ..paths import main_checkout, written
from . import Export, tags

MODULE = "tracks"
CATALOG = "Clips/_trilhas/catalogo.json"
# The API's own setting (VerticalAds:TrackCatalog) written as .NET reads it from the environment.
SETTING = "VerticalAds__TrackCatalog"


def _candidates(root: Path) -> list[Path]:
    chosen = os.environ.get(SETTING, "").strip()
    return [root / chosen] if chosen else list(dict.fromkeys([root / CATALOG, main_checkout(root) / CATALOG]))


def inputs(root: Path) -> list[Path]:
    return _candidates(root)


def _license(track: dict, folder: Path) -> str:
    """The note the track came with. A track without one, or whose note is gone, has no licence."""
    note = track.get("licenseNote")
    if not note or not (folder / note).is_file():
        return ""
    return f"gerada por código ({OWN_WORK}); nota {note}" if track.get("origin") == "generated" else f"nota {note}"


def _summary(track: dict) -> str:
    seconds, bpm = track.get("duration"), track.get("bpm")
    parts = [track.get("author") or "", f"{seconds:.0f} s" if seconds else "", f"{bpm:g} BPM" if bpm else "",
             {True: "sem Content ID", False: "com Content ID"}.get(track.get("contentIdFree"), "")]
    return " · ".join(p for p in parts if p)


def export(root: Path) -> Export:
    places = _candidates(root)
    path = next((p for p in places if p.is_file()), None)
    if path is None:
        return Export(notices=["catálogo de trilhas não encontrado nesta máquina; procurei em "
                               + " e em ".join(written(p, root) for p in places)])
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema") != "clipforge.track-catalog" or data.get("version") != 1:
        raise ValueError(f"{written(path, root)} não é clipforge.track-catalog v1")
    out = Export()
    for t in data["tracks"]:
        # The catalogue has no channel. Only a track the brand itself signs says whose it is.
        lotus = "lotus squad" in (t.get("author") or "").lower()
        out.items.append(item(MODULE, "track", t["id"], t.get("title") or t["id"], summary=_summary(t),
                              tags=tags(t.get("origin"), *(t.get("platforms") or [])), owner="lotus" if lotus else "",
                              license=_license(t, path.parent), source=written(path.parent / t["file"], root)))
    return out

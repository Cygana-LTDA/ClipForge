"""A kit already has its logo as a file, which the card shows. A brand only the engine knows has none here."""
from __future__ import annotations

from pathlib import Path

from ..exporters import brands as exporter
from . import Want

MODULE, BATCH = "brands", 1


def wants(root: Path) -> dict[str, Want]:
    return {c["id"]: Want(why="esta marca só tem cor e fonte no motor, e nenhum logotipo no repositório")
            for c in exporter.export(root).items if not c["preview"]}


def draw(root: Path, cards: list[str], out: Path):
    yield from ()

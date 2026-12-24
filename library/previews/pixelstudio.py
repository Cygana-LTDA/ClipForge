"""The studio's own command draws each item: `pixelstudio/comandos/imagens.py`."""
from __future__ import annotations

import sys
from pathlib import Path

from ..exporters.pixelstudio import KIND
from . import Want, lines, outcome

MODULE, BATCH = "pixelstudio", 40
OWN = {card: own for own, card in KIND.items()}


def _command(*args: str) -> list[str]:
    return [sys.executable, "comandos/imagens.py", *args]


def _card(name: str) -> str:
    kind, own = name.split("/")
    return f"{MODULE}/{KIND[kind]}/{own}"


def wants(root: Path) -> dict[str, Want]:
    return {_card(line["item"]): Want(why=line["why"]) if line.get("why") else Want(line["stamp"]) for line in lines(_command("--lista"), root, 60, cwd=root / "pixelstudio")}


def draw(root: Path, cards: list[str], out: Path):
    asked = [a for card in cards for a in ("--item", f"{OWN[card.split('/')[1]]}/{card.split('/')[2]}")]
    for line in lines(_command("--pasta", str(out), *asked), root, 60 + 15 * len(cards), cwd=root / "pixelstudio"):
        yield _card(line["item"]), outcome(line)

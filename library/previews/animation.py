"""The engine draws each entry inside an example, on the CPU: `npm run preview` (animation/scripts/preview.ts)."""
from __future__ import annotations

import shutil
from pathlib import Path

from ..exporters import animation as exporter
from . import Want, lines, outcome

MODULE, BATCH = "animation", 12


def _node(root: Path, *args: str) -> list[str]:
    node = shutil.which("node")
    if not node:
        raise RuntimeError("o Node não está nesta máquina")
    return [node, "scripts/preview.ts", *args]


def _cards(root: Path) -> dict[str, str]:
    """{entry as the engine names it: card id}."""
    return {card["id"].split("/", 2)[2]: card["id"] for card in exporter.export(root).items}


def wants(root: Path) -> dict[str, Want]:
    cards = _cards(root)
    if not cards:                                           # no manifest: the exporter already says how to build it
        return {}
    listed = {line["item"]: line for line in lines(_node(root, "--list"), root, 60, cwd=root / "animation")}
    absent = {"why": "o manifesto é de outro código; rode `npm run build` em animation/"}
    return {card: Want(why=line["why"]) if "why" in line else Want(line["stamp"])
            for name, card in cards.items() for line in [listed.get(name, absent)]}


def draw(root: Path, cards: list[str], out: Path):
    names = {card.split("/", 2)[2]: card for card in cards}
    asked = [a for name in names for a in ("--item", name)]
    for line in lines(_node(root, "--out", str(out), *asked), root, 120 + 30 * len(cards), cwd=root / "animation"):
        yield names.get(line["item"], line["item"]), outcome(line)

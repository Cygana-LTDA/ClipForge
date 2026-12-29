"""The library: every card as `python -m library` gives it, and the stamp and the pictures of who draws them (steps 2, 3, 5 and 8)."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys

from .tarefas import task

MODULES = ("animation", "brands", "pixelstudio", "scene3d", "tracks", "verticalad", "voices")
DRAWERS = ("animation", "brands", "pixelstudio", "scene3d", "verticalad")


def library(book, *command: str, ends: int = 0) -> str:
    # The catalogue of the tracks is outside Git and of the user: the one of the shared examples takes its place, with its licence note.
    folder = book.folder_of("trilhas")
    if not (folder / "catalogo.json").exists():
        shutil.copyfile(book.code.file("ad examples") / "catalogo-v1.json", folder / "catalogo.json")
        (folder / "kulakovka-party-pop-624646 - licença.txt").write_text("nota\n", encoding="utf-8")
    done = subprocess.run([sys.executable, "-m", "library", *command], cwd=book.code.root, capture_output=True, text=True, encoding="utf-8",
                          env=os.environ | {"VerticalAds__TrackCatalog": str(folder / "catalogo.json")})
    if done.returncode != ends:
        raise RuntimeError(f"library {' '.join(command)} saiu com {done.returncode}:\n{done.stdout[-1500:]}\n{done.stderr[-1500:]}")
    return done.stdout


@task("biblioteca/lista", seconds=4, mib=100)
def cards(book) -> None:
    """todas as fichas, um caso por módulo, e a ordem delas"""
    found = json.loads(library(book, "list", "--json"))
    if isinstance(found, dict):
        found = found["items"]
    strange = sorted({c["module"] for c in found} - set(MODULES))
    empty = [m for m in MODULES if not any(c["module"] == m for c in found)]
    if strange or empty:
        raise RuntimeError(f"módulos que não estão em MODULES: {strange}; módulos sem nenhuma ficha: {empty}")
    for module in MODULES:
        book.text(module, [c for c in found if c["module"] == module])
    book.text("ordem", [c["id"] for c in found])


@task("biblioteca/conferencia", seconds=4, mib=100)
def check(book) -> None:
    """o que `python -m library check` responde: reprova, porque o catálogo de trilhas do exemplo tem uma sem licença"""
    book.text("check", library(book, "check", ends=1))


@task("biblioteca/imagens", seconds=6, mib=750)
def stamps(book) -> None:
    """o carimbo da imagem de cada ficha: outro carimbo faz desenhar tudo de novo"""
    import importlib
    book("library_previews", "Want")
    for name in DRAWERS:
        wanted = importlib.import_module(f"library.previews.{name}").wants(book.code.root)
        if not wanted:
            raise RuntimeError(f"library/previews/{name}.py não quer nenhuma imagem; falta o manifesto da animação (npm run build)?")
        book.text(name, {card: {"stamp": want.stamp, "why": want.why} for card, want in wanted.items()})


@task("biblioteca/desenho", seconds=5, mib=400)
def drawn(book) -> None:
    """duas cenas e duas legendas do anúncio, desenhadas de verdade"""
    import importlib
    book("library_previews", "Want")
    drawer = importlib.import_module("library.previews.verticalad")
    wanted = drawer.wants(book.code.root)
    chosen = [next(c for c in sorted(wanted) if c.startswith(f"verticalad/{kind}/")) for kind in ("element", "caption")]
    chosen += [sorted(c for c in wanted if c.startswith(f"verticalad/{kind}/"))[-1] for kind in ("element", "caption")]
    made = dict(drawer.draw(book.code.root, chosen, book.folder_of("desenho")))
    if sorted(made) != sorted(chosen):
        raise RuntimeError(f"pedi {sorted(chosen)} e vieram {sorted(made)}")
    for card, picture in made.items():
        if isinstance(picture, str):
            raise RuntimeError(f"{card}: {picture}")
        book.png(card.removeprefix("verticalad/"), picture, "rgb24")

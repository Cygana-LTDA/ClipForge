"""python -m scene3d.lint SCENE.json [--words WORK/words.json] [--captions WORK/captions.json]
                           [--matte R1=PASTA] [--library FILE] [--json]

N0 da escada de prévias: valida o documento e projeta a câmera em todos os quadros. Imprime a
lista de checagens (o que o usuário recebe no N0) e os quadros escolhidos para as pranchas. Quando o
recorte da pessoa já existe na máquina, mede também se os pés dela caem na marca do chão.
Avisos não mudam o código de saída: 0 documento válido; 1 inválido; 2 catálogo ou --matte inválido.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from scene3d.library.catalog import LibraryError, load_library
from scene3d.person import MATTE_HELP
from scene3d.person.footage import env_overrides
from scene3d.preview import moments
from scene3d.preview.frames import board_rooms, hook_take_of, select_board_frames, select_piece_frames
from scene3d.validate.document import validate_file
from scene3d.validate.edit import EditError, load_words
from scene3d.validate.resolve import ResolveError

from .cutout import lint_cutouts
from .screens import lint_screens
from .geometry import lint_scene


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.lint", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene", type=Path)
    ap.add_argument("--words", type=Path, help="words.json do build do anúncio (eventos presos à palavra)")
    ap.add_argument("--library", type=Path, help="library.json (padrão: o do repositório)")
    ap.add_argument("--captions", type=Path, metavar="CAPTIONS.json",
                    help="grupos da legenda do build (padrão: o captions.json ao lado do --words)")
    ap.add_argument("--matte", action="append", metavar="TAKE=PASTA", help=MATTE_HELP)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    try:
        matte = env_overrides(a.matte)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    try:
        lib = load_library(a.library) if a.library else None
    except LibraryError as e:
        print(e, file=sys.stderr)
        return 2
    res = validate_file(a.scene, library=lib)
    if not res.valid:
        for i in res.issues:
            print(i.line())
        return 1
    scene = res.resolved
    board = piece = words = None
    try:
        words = load_words(a.words, scene.edit) if a.words else None
    except EditError as e:
        print(f"words.json: {e}", file=sys.stderr)
    report = lint_scene(scene, words)
    lint_cutouts(scene, report, matte)
    lint_screens(scene, report, a.scene)
    try:
        rooms = board_rooms(scene, words)
        try:
            moments.enrich(rooms, scene, words=a.words, captions=a.captions, overrides=matte,
                           log=lambda m: print(m, file=sys.stderr))
        except (ValueError, RuntimeError, OSError) as e:       # the boards refuse it; N0 lists the rest
            print(f"pranchas: {e}", file=sys.stderr)
        board = select_board_frames(rooms, scene.fps, hook_take_of(scene), scene.scene_start_frame)
        piece = select_piece_frames(rooms, scene.fps, scene.scene_start_frame)
    except (EditError, ResolveError) as e:
        print(f"pranchas: {e}", file=sys.stderr)
    if a.json:
        print(json.dumps({"checks": report.checks, "findings": [asdict(f) for f in report.findings],
                          "board": board, "piece": piece}, ensure_ascii=False, indent=1))
        return 0
    for line in report.lines():
        print(line)
    if board is not None:
        print("quadros das pranchas:")
        for b in board:
            print(f"  {b['board']} #{b['number']}: quadro {b['frame']} ({b['time']:.2f} s) - {b['reason']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""python -m scene3d.validate document SCENE.json [--library FILE]
python -m scene3d.validate render-input INPUT.json [--check-files]
python -m scene3d.validate plan SCENE.json --profile N3 (--frames 0,45 | --range 0:60) --out-dir DIR
                                [--words WORK/words.json] [--assets-root DIR] [--write INPUT.json]
                                [--library FILE]

document      valida o documento de cena contra o edit.json de timing.edit e o catálogo.
render-input  valida um input do construtor; --check-files refaz o SHA-256 dos arquivos.
plan          escreve o input do construtor para um perfil (N1..N7 ou draft, delivery, ...).
              Confere os assets locais e recusa se faltar algum; nunca baixa nada.

Saída: 0 válido; 1 inválido; 2 erro de uso.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scene3d.library.catalog import LibraryError, load_library

from .build_input import build_render_input
from .document import validate_file
from .issues import StrictJsonError, ValidationFailed, loads_strict, read_text
from .render_input import validate_render_input


def _ints(text: str) -> list[int]:
    return [int(x) for x in text.split(",") if x.strip()]


def _range(text: str) -> list[int]:
    a, b = text.split(":")
    return [int(a), int(b)]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.validate", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    d = sub.add_parser("document")
    d.add_argument("scene", type=Path)
    d.add_argument("--library", type=Path, help="library.json (padrão: o do repositório)")
    r = sub.add_parser("render-input")
    r.add_argument("input", type=Path)
    r.add_argument("--check-files", action="store_true")
    p = sub.add_parser("plan")
    p.add_argument("scene", type=Path)
    p.add_argument("--profile", required=True)
    p.add_argument("--frames", type=_ints)
    p.add_argument("--range", dest="range_", type=_range)
    p.add_argument("--out-dir", type=Path, required=True)
    p.add_argument("--words", type=Path)
    p.add_argument("--assets-root", type=Path)
    p.add_argument("--write", type=Path)
    p.add_argument("--library", type=Path, help="library.json (padrão: o do repositório)")
    a = ap.parse_args(argv)
    lib = None
    if getattr(a, "library", None):
        try:
            lib = load_library(a.library)
        except LibraryError as e:
            print(e, file=sys.stderr)
            return 2

    if a.cmd == "document":
        res = validate_file(a.scene, library=lib)
        for i in res.issues:
            print(i.line())
        if res.valid:
            s = res.resolved
            print(f"válido: {len(s.rooms)} sala(s), {s.total_frames} quadros ({s.total_frames / s.fps:.2f} s), "
                  f"takes {', '.join(s.covered_takes)}")
        return 0 if res.valid else 1
    if a.cmd == "render-input":
        try:
            data = loads_strict(read_text(a.input))
        except (OSError, StrictJsonError) as e:
            print(f"erro: {e}", file=sys.stderr)
            return 1
        issues = validate_render_input(data, check_files=a.check_files)
        for i in issues:
            print(i.line())
        bad = any(i.severity == "error" for i in issues)
        print("inválido" if bad else "válido")
        return 1 if bad else 0
    try:
        data = build_render_input(a.scene, a.profile, output_dir=a.out_dir, frames=a.frames, range_=a.range_,
                                  words_path=a.words, assets_root=a.assets_root, library=lib)
    except ValidationFailed as e:
        print(e, file=sys.stderr)
        return 1
    except ValueError as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if a.write:
        if a.write.exists():
            print(f"erro: {a.write} já existe; o input não é sobrescrito", file=sys.stderr)
            return 2
        a.write.write_text(text, encoding="utf-8", newline="\n")
        print(f"input gravado em {a.write}")
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())

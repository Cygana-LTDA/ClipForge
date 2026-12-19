"""python -m scene3d.sheet SCENE.json [--out PASTA] [--provisorio] [--library FILE]

Gera a ficha de gravação (docs/index.html#cenario-3d-ficha) do documento de cena: <cena>-ficha.html, <cena>-ficha.md e
<cena>-ficha.json em PASTA (padrão: a pasta do documento). Arquivos existentes são substituídos
(a ficha é derivada do documento). --provisorio marca as falas como texto ainda não aprovado.
Saída: 0 ok; 1 documento inválido; 2 erro de uso.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scene3d.library.catalog import LibraryError, load_library
from scene3d.validate.document import validate_file

from . import build_sheet, to_html, to_markdown


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.sheet", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("scene", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--provisorio", action="store_true")
    ap.add_argument("--library", type=Path)
    a = ap.parse_args(argv)
    try:
        lib = load_library(a.library) if a.library else None
    except LibraryError as e:
        print(e, file=sys.stderr)
        return 2
    res = validate_file(a.scene, library=lib)
    if not res.valid:
        for i in res.issues:
            print(i.line(), file=sys.stderr)
        return 1
    sheet = build_sheet(res.resolved, provisional=a.provisorio)
    out = a.out or a.scene.parent
    out.mkdir(parents=True, exist_ok=True)
    stem = a.scene.stem + "-ficha"
    (out / f"{stem}.html").write_text(to_html(sheet), encoding="utf-8")
    (out / f"{stem}.md").write_text(to_markdown(sheet), encoding="utf-8")
    (out / f"{stem}.json").write_text(json.dumps(sheet, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"ficha: {out / (stem + '.html')} e .md ({len(sheet['takes'])} take(s) com pessoa)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

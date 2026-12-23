"""What already exists to reuse, in every module (docs/index.html#biblioteca).

  python -m library search balcão                    in Portuguese, without caring about accent or plural
  python -m library list --kind track --owner lotus
  python -m library sheet folha.html balcão           the pictures that exist, and what still has none
  python -m library check                             ends in 1 when something is wrong"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .contract import KINDS
from .exporters import ALL
from .index import check, load
from .search import newest, search
from .sheet import page

LIMIT = 20


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m library", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    chosen = argparse.ArgumentParser(add_help=False)
    chosen.add_argument("--module", action="append", choices=[m.MODULE for m in ALL], help="só este módulo (repetível)")
    chosen.add_argument("--kind", action="append", choices=list(KINDS), help="só este tipo (repetível)")
    chosen.add_argument("--owner", action="append", help="só deste dono: um canal, livre ou usuario; \"\" é o que ninguém disse (repetível)")
    chosen.add_argument("--license", help="só licença que contém este texto")
    chosen.add_argument("--all-versions", action="store_true", help="também as versões antigas de cada item")
    listing = sub.add_parser("list", parents=[chosen], help="tudo o que existe")
    finding = sub.add_parser("search", parents=[chosen], help="procura por palavras")
    finding.add_argument("words", nargs="+", help="o que procurar, em português")
    finding.add_argument("--limit", type=int, default=LIMIT, help=f"quantos mostrar (padrão {LIMIT}; 0 = todos)")
    for p in (listing, finding):
        p.add_argument("--json", action="store_true", help="as fichas inteiras, para outro programa ler")
    drawing = sub.add_parser("sheet", parents=[chosen], help="página com as imagens que já existem")
    drawing.add_argument("out", type=Path, help="arquivo .html a criar (não sobrescreve)")
    drawing.add_argument("words", nargs="*", help="o que procurar; sem palavras, tudo o que passa nos filtros")
    sub.add_parser("check", help="ficha errada, id repetido, item sem licença, caminho que não existe")
    return ap


def _chosen(a, items: list[dict]) -> list[dict]:
    kept = [c for c in items if (not a.module or c["module"] in a.module) and (not a.kind or c["kind"] in a.kind)
            and (a.owner is None or c["owner"] in a.owner) and (not a.license or a.license.lower() in c["license"].lower())]
    return kept if a.all_versions else newest(kept)


def _line(card: dict) -> str:
    facts = [KINDS[card["kind"]], f"dono: {card['owner'] or 'não dito'}", f"licença: {card['license'] or 'não dita'}"]
    return f"{card['title']}\n  {card['id']}\n  {' · '.join(facts)}" + (f"\n  {card['summary']}" if card["summary"] else "")


def _aside(lines: list[str]) -> None:
    sys.stdout.flush()
    for text in lines:
        print(text, file=sys.stderr)


def _check(library) -> int:
    found = check(library)
    for what, where in found.items():
        print(f"{what} ({len(where)}):")
        print("\n".join(f"  {w}" for w in where))
    print(f"{len(library.cards)} fichas conferidas" + ("" if found else ", nada errado"))
    _aside([f"aviso: {n}" for n in library.notices])
    return 1 if found else 0


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")      # the Windows console does not know every accent
    parser = _parser()
    a = parser.parse_args(argv)
    if a.cmd == "sheet" and a.out.suffix.lower() not in (".html", ".htm"):
        parser.error("a folha é uma página: o arquivo termina em .html")
    if a.cmd == "sheet" and a.out.exists():
        parser.error(f"{a.out} já existe; escolha outro nome")
    library = load()
    if a.cmd == "check":
        return _check(library)
    cards, only, text = _chosen(a, library.items), "", " ".join(getattr(a, "words", []))
    if text:
        try:
            cards, only = search(cards, text)
        except ValueError as error:
            parser.error(str(error))
    lead = f"Nenhum item tem todas as palavras; estes têm «{only}»." if only else ""
    missing = [*library.notices, *(f"módulo que não pôde ser lido: {f}" for f in library.failures)]
    if a.cmd == "sheet":
        made, bare = page(cards, f"Biblioteca: {text}" if text else "Biblioteca", lead, missing)
        a.out.parent.mkdir(parents=True, exist_ok=True)
        with a.out.open("x", encoding="utf-8", newline="\n") as f:
            f.write(made)
        print(f"{a.out}: {len(cards)} itens, {len(bare)} ainda sem imagem")
        print("\n".join(f"  sem imagem: {i}" for i in bare))
        return 0
    shown = cards[:a.limit] if a.cmd == "search" and a.limit > 0 else cards
    if a.json:
        print(json.dumps(shown, ensure_ascii=False, indent=1))
    elif a.cmd == "list":
        print("\n".join(f"{c['id']}  {c['title']}" for c in shown))
    else:
        print("\n\n".join(map(_line, shown)) or f"nada encontrado para «{text}»")
    _aside([f"{len(shown)} de {len(cards)} itens", *([lead] if lead else []), *(f"aviso: {m}" for m in missing)])
    return 0


if __name__ == "__main__":
    sys.exit(main())

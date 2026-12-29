"""What already exists to reuse, in every module (docs/index.html#biblioteca).

  python -m library search balcão                    in Portuguese, without caring about accent or plural
  python -m library list --kind track --owner lotus
  python -m library sheet folha.html balcão           the pictures that exist, and what still has none
  python -m library previews --limit 20               makes the pictures that are missing or old
  python -m library check                             ends in 1 when something is wrong"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import previews
from .contract import KINDS
from .exporters import ALL, cards_module
from .index import check, load
from .paths import ROOT, resolve
from .search import newest, search
from .sheet import page

LIMIT = 20


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m library", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    chosen = argparse.ArgumentParser(add_help=False)
    chosen.add_argument("--module", action="append", choices=list(dict.fromkeys(map(cards_module, ALL))), help="só este módulo (repetível)")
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
    app = sub.add_parser("app", help="tudo o que a tela do ClipForge mostra, em JSON")
    app.add_argument("--search", default="", help="só os ids que a busca encontra, do melhor para o pior")
    making = sub.add_parser("previews", help="faz as imagens que faltam ou ficaram velhas")
    making.add_argument("--module", action="append", choices=[d.MODULE for d in previews.ALL], help="só este módulo (repetível)")
    making.add_argument("--item", action="append", help="só este id da biblioteca (repetível)")
    making.add_argument("--limit", type=int, default=0, help="quantas desenhar agora; o resto fica para a próxima vez (padrão: todas)")
    making.add_argument("--redo", action="store_true", help="desenha de novo até a que está em dia")
    making.add_argument("--dry-run", action="store_true", help="só diz o que falta, sem desenhar")
    making.add_argument("--ready", action="store_true", help="só aproveita as que outra cópia do projeto já fez, sem desenhar")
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


def _app(library, text: str) -> int:
    """What the API reads (LibraryCatalog.cs). ASCII, because the encoding of its pipe is the console's. `pictures` has the
    paths on this machine, for the API to serve the file; the screen never receives them."""
    cards = newest(library.items)
    if text:
        try:
            found, only = search(cards, text)
        except ValueError as error:
            print(json.dumps({"ids": [], "only": "", "notice": str(error)}))
            return 0
        print(json.dumps({"ids": [c["id"] for c in found], "only": only, "notice": ""}))
        return 0
    notices = [*library.notices, *(f"módulo que não pôde ser lido: {f}" for f in library.failures)]
    print(json.dumps({"kinds": KINDS, "items": [{**c, "preview": ""} for c in cards], "without": library.without, "notices": notices,
                      "pictures": {c["id"]: str(resolve(c["preview"])) for c in cards if c["preview"]}}))
    return 0


def _previews(a) -> int:
    """Ends in 1 when a picture that should exist was not made; what cannot have one here is said, and is no error."""
    drawers = [d for d in previews.ALL if not a.module or d.MODULE in a.module]
    done = previews.run(ROOT, drawers, ids=a.item, limit=a.limit, redo=a.redo, dry=a.dry_run, ready_only=a.ready,
                        log=lambda text: print(text, file=sys.stderr, flush=True))
    for title, items in (("não desenhou", done.failed), ("sem imagem", done.without)):
        for card, why in items.items():
            print(f"{title}: {card}: {why}")
    print(f"{done.kept} em dia, {len(done.drawn)} feitas agora, {len(done.without)} sem imagem, {len(done.failed)} com falha, {done.left} por fazer")
    return 1 if done.failed else 0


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
    if a.cmd == "previews":
        return _previews(a)
    library = load()
    if a.cmd == "check":
        return _check(library)
    if a.cmd == "app":
        return _app(library, a.search)
    cards, only, text = _chosen(a, library.items), "", " ".join(getattr(a, "words", []))
    if text:
        try:
            cards, only = search(cards, text)
        except ValueError as error:
            parser.error(str(error))
    lead = f"Nenhum item tem todas as palavras; estes têm «{only}»." if only else ""
    missing = [*library.notices, *(f"módulo que não pôde ser lido: {f}" for f in library.failures)]
    if a.cmd == "sheet":
        made, bare = page(cards, f"Biblioteca: {text}" if text else "Biblioteca", lead, missing, without=library.without)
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

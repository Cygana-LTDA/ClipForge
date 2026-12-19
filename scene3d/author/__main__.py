"""python -m scene3d.author new --edit EDIT.json --out cena/scene.json --brand pixel --look sala-servidor-fria
                             --room rack:sala-servidor:R1 [--room corredor:sala-servidor:1.5s ...]
                             [--cast R1=leon] [--rig static|dolly-lateral] [--title T] [--replace]
python -m scene3d.author event --document cena/scene.json --room rack --do flicker --target teto-fluorescente
                               (--word esbarra [--nth 2] | --at 1.2) [--duration 0.6]
python -m scene3d.author set --document cena/scene.json (--room rack | --global) --path /size
                             (--value '[3.8, 3.4, 2.8]' | --remove)
python -m scene3d.author diff A.json B.json
python -m scene3d.author revisions --document cena/scene.json
python -m scene3d.author attach --document cena/scene.json --edit EDIT.json [--source SALA] [--profile N6]

Autoria do documento de cena pela Skill clipforge-scene3d (docs/index.html#cenario-3d-anuncio): o usuário
nunca edita o JSON. Cada comando valida o resultado antes de gravar (erro = nada é gravado, com os
códigos do validador), guarda o conteúdo anterior em revisoes/<nome>.rNNN.json e mostra a diferença.

new: primeiro documento a partir do edit.json e das salas iniciais dos kits (scene3d/author/starters.py).
event: evento de luz preso a uma PALAVRA do take, achada pelo texto (sem acento, caixa nem pontuação).
set: uma mudança dentro de uma sala («comentário vira revisão»); --global para câmera, look e outros
     campos que mudam todos os takes. Nos itens de props, lights e cast, o caminho aceita o id ou o
     slot no lugar do índice (/props/mesa/at).
attach: a cena entra no edit.json como sources.<id>.kind "scene3d" (perfil N2, N6 ou N7) e cada take
        que ela cobre mostra o seu lugar na cena; o edit anterior fica em revisoes/.

Saída: 0 ok; 2 entrada inválida (nada gravado).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scene3d.validate.edit import EditError
from scene3d.validate.issues import StrictJsonError, ValidationFailed

from . import AuthorError, add_event, attach, check_edit, checked, new_document, read_json, set_field
from .revisions import diff, format_diff, revisions, write_revision


def _print_warnings(warnings) -> None:
    for w in warnings:
        print(w.line())


def _save(path: Path, before: dict | None, after: dict, warnings=()) -> None:
    kept = write_revision(path, after)
    for line in format_diff(diff(before or {}, after)):
        print(line)
    _print_warnings(warnings)
    print(f"gravado: {path}" + (f" (anterior em {kept})" if kept else ""))


def _value(text: str):
    try:
        return json.loads(text)
    except ValueError:
        raise AuthorError(f"--value precisa ser JSON (ex.: 3.8, \"texto\", [0, 1, 2]): {text!r}") from None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.author", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    n = sub.add_parser("new")
    n.add_argument("--edit", type=Path, required=True)
    n.add_argument("--out", type=Path, required=True)
    n.add_argument("--brand", required=True)
    n.add_argument("--look", required=True)
    n.add_argument("--room", action="append", required=True)
    n.add_argument("--cast", action="append", default=[], metavar="TAKE=SLOT")
    n.add_argument("--rig", default="static")
    n.add_argument("--title")
    n.add_argument("--replace", action="store_true")
    e = sub.add_parser("event")
    e.add_argument("--document", type=Path, required=True)
    e.add_argument("--room", required=True)
    e.add_argument("--do", required=True)
    e.add_argument("--target")
    e.add_argument("--word")
    e.add_argument("--nth", type=int)
    e.add_argument("--at", type=float)
    e.add_argument("--duration", type=float)
    s = sub.add_parser("set")
    s.add_argument("--document", type=Path, required=True)
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--room")
    g.add_argument("--global", dest="global_", action="store_true")
    s.add_argument("--path", required=True)
    v = s.add_mutually_exclusive_group(required=True)
    v.add_argument("--value")
    v.add_argument("--remove", action="store_true")
    d = sub.add_parser("diff")
    d.add_argument("a", type=Path)
    d.add_argument("b", type=Path)
    r = sub.add_parser("revisions")
    r.add_argument("--document", type=Path, required=True)
    a = sub.add_parser("attach")
    a.add_argument("--document", type=Path, required=True)
    a.add_argument("--edit", type=Path, required=True)
    a.add_argument("--source", default="SALA")
    a.add_argument("--profile", default="N6")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "new":
            if args.out.exists() and not args.replace:
                raise AuthorError(f"{args.out} já existe; use set/event para mudar uma sala, ou --replace "
                                  "(o atual vai para revisoes/)")
            cast = {}
            for c in args.cast:
                take, _, slot = c.partition("=")
                if not take or not slot:
                    raise AuthorError(f"--cast {c!r}: use TAKE=SLOT (ex.: R1=leon)")
                cast[take] = slot
            data = new_document(args.edit, args.out, brand=args.brand, look=args.look, rooms=args.room, cast=cast,
                                rig=args.rig, title=args.title)
            warnings = checked(data, args.out)
            before = read_json(args.out) if args.out.exists() else None
            _save(args.out, before, data, warnings)
        elif args.cmd == "event":
            before = read_json(args.document)
            data = add_event(before, args.document, args.room, args.do, target=args.target, word=args.word,
                             nth=args.nth, at=args.at, duration=args.duration)
            _save(args.document, before, data, checked(data, args.document))
        elif args.cmd == "set":
            before = read_json(args.document)
            value = None if args.remove else _value(args.value)
            data = set_field(before, args.path, value, room=None if args.global_ else args.room, remove=args.remove)
            _save(args.document, before, data, checked(data, args.document))
        elif args.cmd == "diff":
            for line in format_diff(diff(read_json(args.a), read_json(args.b))):
                print(line)
        elif args.cmd == "revisions":
            for p in revisions(args.document):
                print(p)
            print(f"{args.document} (atual)")
        elif args.cmd == "attach":
            before = read_json(args.edit)
            data, notes = attach(args.document, args.edit, source=args.source, profile=args.profile)
            check_edit(data, args.edit)
            for note in notes:
                print(f"nota: {note}")
            _save(args.edit, before, data)
    except ValidationFailed as e:
        print(e, file=sys.stderr)
        print("nada foi gravado", file=sys.stderr)
        return 2
    except (AuthorError, EditError, StrictJsonError, ValueError, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        print("nada foi gravado", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())

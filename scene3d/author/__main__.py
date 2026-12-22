"""python -m scene3d.author <comando> --help mostra as opções de cada comando.

  ls         lista cada objeto, luz e evento da sala, com id, posição, tamanho e quem aponta para ele
  new        primeiro documento, a partir do edit.json e das salas-base
  kits       tabela para escolher a sala pelo roteiro: para que cena serve, o que cabe, o que aparece ao fundo
  rooms      confere as salas-base que o new copia, com lugares e variantes
  prop       add | move | remove | rename de um objeto, pelo id
  light      add | move | remove | rename de uma luz, pelo id
  event      add (padrão) | remove de um evento de luz, preso a uma PALAVRA do take
  set        um campo de uma sala («comentário vira revisão») ou, com --global, da cena inteira
  apply      uma lista de operações por id numa revisão só, tudo ou nada
  layer      a camada da pessoa no edit.json do anúncio, com revisão e diferença
  attach     a cena entra no edit.json como fonte scene3d
  diff       diferença entre dois arquivos
  revisions  revisões guardadas de um documento

Autoria do documento de cena pela Skill clipforge-scene3d (docs/index.html#cenario-3d-autoria): o usuário
nunca edita o JSON. Cada comando valida o resultado antes de gravar (erro = nada é gravado, com os
códigos do validador), guarda o conteúdo anterior em revisoes/<nome>.rNNN.json e mostra a diferença.

Saída: 0 ok; 2 entrada inválida (nada gravado).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from scene3d.validate.edit import EditError
from scene3d.validate.issues import StrictJsonError, ValidationFailed, loads_strict, read_text

from . import (AuthorError, apply_ops, attach, check_edit, checked, compose_document, format_room, list_room, read_json,
               room_index, set_layer)
from .revisions import (diff, format_diff, format_origin, read_origin, revisions, write_origin, write_revision)

APPLY_HELP = """O arquivo é uma lista JSON de operações, aplicadas em ordem sobre uma cópia; o documento é validado uma
vez, no fim. Erro em qualquer uma: nada é gravado. Cada operação vale na sala de --room ou na do próprio "room".

  {"op": "test",   "path": "props/mesa/at", "value": [0.4, 0, -2.9]}   recusa o lote se a sala mudou
  {"op": "test",   "path": "props/caixa", "exists": false}
  {"op": "add",    "prop": {"id": "chaleira", "asset": "vintage_electric_kettle", "at": [0.3, 0.97, -1.1]}}
  {"op": "add",    "light": {"id": "abajur", "preset": "luz-de-tela", "at": [0.4, 1.0, -2.7]}}
  {"op": "add",    "event": {"do": "off", "target": "abajur", "word": "para"}}
  {"op": "move",   "prop": "mesa", "by": [-0.2, 0, 0], "rotation": 15}
  {"op": "rename", "prop": "mesa", "to": "bancada"}
  {"op": "remove", "prop": "rack", "cascade": true}
  {"op": "remove", "event": {"do": "flicker", "target": "rack"}}
  {"op": "set",    "path": "lights/teto/preset", "value": "luz-pratica-teto"}
  {"op": "unset",  "path": "props/mesa/rotation"}
  {"op": "set",    "global": true, "path": "camera/focal", "value": 28}"""


def _save(path: Path, before: dict | None, after: dict, warnings=(), notes=()) -> None:
    kept = write_revision(path, after)
    for line in format_diff(diff(before or {}, after)):
        print(line)
    for note in notes:
        print(f"nota: {note}")
    for w in warnings:
        print(w.line())
    print(f"gravado: {path}" + (f" (anterior em {kept})" if kept else ""))


def _json(text: str, what: str):
    try:
        return loads_strict(text)
    except StrictJsonError:
        raise AuthorError(f"{what} precisa ser JSON (ex.: 3.8, \"texto\", [0, 1, 2]): {text!r}") from None


def _given(args, *names) -> dict:
    """The options the user passed, by their contract name."""
    return {n: getattr(args, n) for n in names if getattr(args, n) is not None}


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m scene3d.author", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True, metavar="comando")

    def command(parent, name: str, text: str, epilog: str | None = None) -> argparse.ArgumentParser:
        return parent.add_parser(name, help=text, description=text, epilog=epilog,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)

    def document(p, room: bool = True) -> None:
        p.add_argument("--document", type=Path, required=True, metavar="SCENE.json", help="documento de cena")
        if room:
            p.add_argument("--room", required=True, metavar="SALA", help="id da sala")

    def place(p) -> None:
        p.add_argument("--rotation", type=float, metavar="GRAUS", help="giro em torno do eixo vertical, em graus")

    ls = command(sub, "ls", "Lista os objetos, luzes, eventos e pessoas de cada sala.")
    document(ls, room=False)
    ls.add_argument("--room", metavar="SALA", help="só esta sala (padrão: todas)")
    ls.add_argument("--json", action="store_true", help="saída em JSON")

    n = command(sub, "new", "Primeiro documento, a partir do edit.json e das salas iniciais dos kits.")
    n.add_argument("--edit", type=Path, required=True, metavar="EDIT.json", help="edit.json do anúncio (autoridade de tempo)")
    n.add_argument("--out", type=Path, required=True, metavar="SCENE.json", help="documento a gravar")
    n.add_argument("--brand", required=True, metavar="MARCA", help="marca do anúncio (pixel, shiva-labs, irisac, cygana, atomx)")
    n.add_argument("--look", required=True, metavar="VISUAL", help="escritorio-dia, escritorio-noite ou sala-servidor-fria")
    n.add_argument("--room", action="append", required=True, metavar="ID:KIT:TEMPO",
                   help="sala na ordem da cena; KIT é o kit (rack:sala-servidor:R1) ou @ e uma sala-base "
                        "(bancada:@minha-sala:R1, veja o comando rooms); TEMPO é o take ou segundos sem fala "
                        "(corredor:sala-servidor:1.5s); repita para cada sala")
    n.add_argument("--cast", action="append", default=[], metavar="TAKE=LUGAR",
                   help="a pessoa filmada neste take, na marca da sala inicial (ex.: R1=leon)")
    n.add_argument("--variant", action="append", default=[], metavar="CONJUNTO=OPÇÃO",
                   help="variante da sala-base (periodo=noite), nas salas que a têm; SALA/CONJUNTO=OPÇÃO escolhe uma sala")
    n.add_argument("--hero", action="append", default=[], metavar="LUGAR=OBJETO",
                   help="objeto do catálogo num lugar da sala-base (destaque=vintage_electric_kettle)")
    n.add_argument("--rig", default="static", metavar="CÂMERA", help="static (padrão) ou dolly-lateral")
    n.add_argument("--title", metavar="TÍTULO", help="título da peça")
    n.add_argument("--replace", action="store_true", help="substitui um documento que já existe (o atual vai para revisoes/)")

    rb = command(sub, "rooms", "Lista e confere as salas-base (scene3d/rooms), com lugares e variantes.")
    rb.add_argument("--file", type=Path, metavar="SALA.room.json", help="confere só este arquivo")

    kt = command(sub, "kits", "Tabela das salas-base para escolher pelo roteiro: cenas, o que cabe e o que aparece ao fundo.")
    kt.add_argument("--brand", metavar="MARCA", help="só as salas que servem a esta marca")
    kt.add_argument("--json", action="store_true", help="saída em JSON")

    for kind, noun, article in (("prop", "objeto", "um objeto"), ("light", "luz", "uma luz")):
        verbs = command(sub, kind, f"Põe, move, tira ou renomeia {article} de uma sala, pelo id."
                        ).add_subparsers(dest="verb", required=True, metavar="verbo")
        v = command(verbs, "add", f"Põe {article} na sala.")
        document(v)
        v.add_argument("--id", required=True, metavar="ID", help=f"id novo d{'o objeto' if kind == 'prop' else 'a luz'}, único na sala")
        if kind == "prop":
            what = v.add_mutually_exclusive_group(required=True)
            what.add_argument("--asset", metavar="ASSET", help="modelo do catálogo (scene3d/library/library.json)")
            what.add_argument("--procedural", metavar="TIPO", help="equipamento por código (registry.PROCEDURAL_PROPS)")
            v.add_argument("--at", metavar="[x,y,z]", help="centro da base, em metros (x direita, y altura, z câmera); "
                                                          "com --parent é o deslocamento a partir dele")
            place(v)
            v.add_argument("--scale", type=float, metavar="F", help="escala uniforme (padrão 1)")
            v.add_argument("--dims", metavar="[l,p,a]", help="largura, profundidade e altura em metros (balcao, bancada e caixa)")
            v.add_argument("--surface", metavar="ASSET", help="material do catálogo nesse móvel (balcao, bancada e caixa)")
            v.add_argument("--parent", metavar="ID", help="objeto que carrega este (precisa vir antes na lista)")
            v.add_argument("--slot", type=int, metavar="N", help="encaixe do parent: prateleira, ou a U de baixo no rack")
        else:
            v.add_argument("--preset", required=True, metavar="PRESET",
                           help="teto-fluorescente, luz-pratica-teto, luz-de-tela, janela-dia ou luz-de-lupa")
            v.add_argument("--at", metavar="[x,y,z]", help="posição em metros (sem ela, o lugar do kit)")
        v = command(verbs, "move", f"Move {article}: posição nova, deslocamento{' ou giro' if kind == 'prop' else ''}.")
        document(v)
        v.add_argument("--id", required=True, metavar="ID", help="id (ou o nome do asset ou preset, quando não há id)")
        where = v.add_mutually_exclusive_group(required=kind == "light")
        where.add_argument("--to", metavar="[x,y,z]", help="posição nova, em metros")
        where.add_argument("--by", metavar="[dx,dy,dz]", help="deslocamento, em metros")
        if kind == "prop":
            place(v)
        v = command(verbs, "remove", f"Tira {article}. Sem --cascade, recusa e lista o que mais sairia.")
        document(v)
        v.add_argument("--id", required=True, metavar="ID", help="id do que sai")
        v.add_argument("--cascade", action="store_true",
                       help="tira junto os filhos (parent) e os eventos que apontam para eles (target)")
        v = command(verbs, "rename", "Troca o id e leva junto os filhos e os eventos."
                    + (" Um equipamento por código muda de pixels: a semente dos detalhes usa o id." if kind == "prop" else ""))
        document(v)
        v.add_argument("--id", required=True, metavar="ID", help="id de hoje")
        v.add_argument("--to", required=True, metavar="ID", help="id novo")

    e = command(sub, "event", "Evento de luz de uma sala, preso a uma palavra do take (add, o padrão) ou tirado (remove).",
                "A palavra é procurada no text do take sem caixa, acento nem pontuação. O remove casa pelos campos "
                "passados\ne recusa quando mais de um evento serve (o ls mostra o índice).")
    e.add_argument("verb", nargs="?", choices=("add", "remove"), default="add", help="add (padrão) ou remove")
    document(e)
    e.add_argument("--do", metavar="AÇÃO", help="flicker, off, on (com --target) ou blackout")
    e.add_argument("--target", metavar="ID", help="id da luz ou do equipamento com LEDs")
    e.add_argument("--word", metavar="PALAVRA", help="palavra do take em que o evento cai")
    e.add_argument("--nth", type=int, metavar="N", help="qual repetição da palavra, a partir de 1")
    e.add_argument("--at", type=float, metavar="S", help="segundos desde o início da sala (só na sala sem fala)")
    e.add_argument("--duration", type=float, metavar="S", help="duração do efeito (padrão: a da ação)")
    e.add_argument("--index", type=int, metavar="N", help="remove: índice do evento no ls")

    s = command(sub, "set", "Muda ou tira um campo de uma sala, ou um campo global da cena.",
                "O caminho é um JSON Pointer; em props, lights e cast o id ou o slot servem no lugar do índice\n"
                "(props/mesa/at). A barra inicial é opcional.")
    document(s, room=False)
    g = s.add_mutually_exclusive_group(required=True)
    g.add_argument("--room", metavar="SALA", help="a mudança fica nesta sala")
    g.add_argument("--global", dest="global_", action="store_true", help="campo de fora das salas (câmera, look): muda todos os takes")
    s.add_argument("--path", required=True, metavar="CAMINHO", help="ex.: size, props/mesa/at, camera/focal")
    v = s.add_mutually_exclusive_group(required=True)
    v.add_argument("--value", metavar="JSON", help="valor novo em JSON: 3.8, \"texto\", [0, 1, 2]")
    v.add_argument("--remove", action="store_true", help="tira o campo")

    b = command(sub, "apply", "Aplica uma lista de operações por id numa revisão só, tudo ou nada.", APPLY_HELP)
    document(b, room=False)
    b.add_argument("--ops", type=Path, required=True, metavar="OPS.json", help="lista de operações")
    b.add_argument("--room", metavar="SALA", help="sala das operações que não dizem a sua")

    y = command(sub, "layer", "Muda a camada da pessoa de um take no edit.json (takes[].layers, edit v2).",
                "Sem --index, vale a única camada com recorte (matte) do take. O validador do anúncio confere o\n"
                "resultado antes de gravar, e o edit anterior fica em revisoes/.")
    y.add_argument("--edit", type=Path, required=True, metavar="EDIT.json", help="edit.json do anúncio")
    y.add_argument("--take", required=True, metavar="TAKE", help="id do take")
    y.add_argument("--index", type=int, metavar="N", help="posição da camada na lista, a partir de 0")
    y.add_argument("--add", action="store_true", help="camada nova no fim da lista (precisa de --source)")
    y.add_argument("--source", metavar="FONTE", help="fonte declarada em sources")
    y.add_argument("--start", type=float, metavar="S", help="segundo do arquivo em que a camada começa")
    y.add_argument("--matte", metavar="auto|PASTA", help="auto (o build recorta) ou a pasta de um matte.py --out")
    y.add_argument("--warmup", type=float, metavar="S", help="aquecimento do recorte, só com --matte auto")
    y.add_argument("--scale", type=float, metavar="F", help="escala da imagem de 1080 px de largura")
    y.add_argument("--x", type=int, metavar="PX", help="canto esquerdo da camada no quadro 1080x1920")
    y.add_argument("--y", type=int, metavar="PX", help="topo da camada no quadro 1080x1920")
    y.add_argument("--feather", metavar="JSON", help="pixels de borda suave: 40 ou {\"bottom\": 40}")
    y.add_argument("--alpha", metavar="[lo,hi]", help="níveis do recorte")
    y.add_argument("--unset", action="append", default=[], metavar="CAMPO", help="tira um campo da camada (volta ao padrão)")

    a = command(sub, "attach", "A cena entra no edit.json como fonte scene3d e cada take que ela cobre mostra o seu lugar nela.")
    document(a, room=False)
    a.add_argument("--edit", type=Path, required=True, metavar="EDIT.json", help="edit.json do anúncio (v2)")
    a.add_argument("--source", default="SALA", metavar="FONTE", help="id da fonte em sources (padrão SALA)")
    a.add_argument("--profile", default="N6", metavar="PERFIL", help="N2, N6 (padrão) ou N7 (entrega, só com a peça aprovada)")

    d = command(sub, "diff", "Diferença entre dois documentos ou revisões, pelo id.")
    d.add_argument("a", type=Path, metavar="A.json")
    d.add_argument("b", type=Path, metavar="B.json")
    r = command(sub, "revisions", "Revisões guardadas de um documento, da mais antiga à atual.")
    document(r, room=False)
    return ap


def _ops_of(args) -> list[dict]:
    """The operation behind one verb of the command line (ops.py)."""
    if args.cmd == "event":
        if args.verb == "remove":
            if args.duration is not None:
                raise AuthorError("event remove: --duration não escolhe evento; use --index")
            return [{"op": "remove", "event": _given(args, "do", "target", "word", "nth", "at", "index")}]
        if args.do is None or args.index is not None:
            raise AuthorError("event add precisa de --do (e --index é só do remove)")
        return [{"op": "add", "event": _given(args, "do", "target", "word", "nth", "at", "duration")}]
    if args.cmd == "set":
        op = {"op": "unset", "path": args.path} if args.remove else \
            {"op": "set", "path": args.path, "value": _json(args.value, "--value")}
        return [{**op, "global": True} if args.global_ else op]
    if args.verb == "add":
        item = _given(args, "id", *(("asset", "procedural") if args.cmd == "prop" else ("preset",)))
        if args.at is not None:
            item["at"] = _json(args.at, "--at")
        if args.cmd == "prop":
            item.update(_given(args, "rotation", "scale", "surface", "parent", "slot"))
            if args.dims is not None:
                item["dims"] = _json(args.dims, "--dims")
        return [{"op": "add", args.cmd: item}]
    op = {"op": args.verb, args.cmd: args.id}
    if args.verb == "move":
        op.update({k: _json(getattr(args, k), f"--{k}") for k in ("to", "by") if getattr(args, k) is not None})
        if getattr(args, "rotation", None) is not None:
            op["rotation"] = args.rotation
    elif args.verb == "rename":
        op["to"] = args.to
    elif args.cascade:
        op["cascade"] = True
    return [op]


def _rooms(file: Path | None) -> None:
    """Every base room with what `new` can choose in it; an invalid one is an error of the command."""
    from scene3d import rooms
    bad = []
    for path in [file] if file else [rooms.ROOMS_DIR / f"{n}{rooms.SUFFIX}" for n in rooms.names()]:
        data, issues = rooms.validate_file(path)
        if any(i.severity == "error" for i in issues):
            bad += issues
        else:
            sets = "; ".join(f"{s}: {', '.join(options)}" for s, options in data.get("variants", {}).items())
            print(f"@{data['id']}: kit {data['kit']}" + (f", marca {data['brand']}" if "brand" in data else "")
                  + (f"; lugares: {', '.join(data['places'])}" if data.get("places") else "") + (f"; {sets}" if sets else ""))
        for i in issues:
            print(f"  {i.line()}")
    if bad:
        raise ValidationFailed("sala-base", bad)


def _run(args) -> None:
    if args.cmd == "ls":
        from scene3d.library.catalog import load_library
        data = read_json(args.document)
        rooms = data["rooms"] if args.room is None else [data["rooms"][room_index(data, args.room)]]
        listing = [list_room(data, r, args.document, load_library()) for r in rooms]
        if args.json:
            print(json.dumps(listing, ensure_ascii=False, indent=1))
        else:
            print("\n".join(line for ls in listing for line in format_room(ls)))
    elif args.cmd == "new":
        if args.out.exists() and not args.replace:
            raise AuthorError(f"{args.out} já existe; use prop, light, event, set ou apply para mudar uma sala, ou "
                              "--replace (o atual vai para revisoes/)")
        cast = {}
        for c in args.cast:
            take, _, slot = c.partition("=")
            if not take or not slot:
                raise AuthorError(f"--cast {c!r}: use TAKE=LUGAR (ex.: R1=leon)")
            cast[take] = slot
        data, origins = compose_document(args.edit, args.out, brand=args.brand, look=args.look, rooms=args.room,
                                         cast=cast, rig=args.rig, title=args.title, variants=args.variant,
                                         heroes=args.hero)
        warnings = checked(data, args.out)
        before = read_json(args.out) if args.out.exists() else None
        _save(args.out, before, data, warnings)
        write_origin(args.out, origins)
        for o in origins:
            print(f"origem: {format_origin(o)}")
    elif args.cmd == "rooms":
        _rooms(args.file)
    elif args.cmd == "kits":
        from scene3d import rooms
        entries = [e for e in rooms.table() if args.brand is None or e["brand"] in (None, args.brand)]
        print(json.dumps(entries, ensure_ascii=False, indent=1) if args.json else "\n".join(rooms.format_table(entries)))
    elif args.cmd in ("prop", "light", "event", "set", "apply"):
        before = read_json(args.document)
        ops = loads_strict(read_text(args.ops)) if args.cmd == "apply" else _ops_of(args)
        data, notes = apply_ops(before, args.document, ops, room=args.room)
        _save(args.document, before, data, checked(data, args.document), notes)
    elif args.cmd == "layer":
        before = read_json(args.edit)
        changes = _given(args, "source", "start", "matte", "warmup", "scale", "x", "y")
        changes.update({k: _json(getattr(args, k), f"--{k}") for k in ("feather", "alpha") if getattr(args, k) is not None})
        data = set_layer(before, args.take, changes, index=args.index, add=args.add, unset=tuple(args.unset))
        check_edit(data, args.edit)
        _save(args.edit, before, data)
    elif args.cmd == "attach":
        before = read_json(args.edit)
        data, notes = attach(args.document, args.edit, source=args.source, profile=args.profile)
        check_edit(data, args.edit)
        _save(args.edit, before, data, notes=notes)
    elif args.cmd == "diff":
        print("\n".join(format_diff(diff(read_json(args.a), read_json(args.b)))))
    elif args.cmd == "revisions":
        for entry in read_origin(args.document):
            print(f"origem em {entry['at']}: " + "; ".join(format_origin(r) for r in entry["rooms"]))
        for p in revisions(args.document):
            print(p)
        print(f"{args.document} (atual)")


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    try:
        _run(args)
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

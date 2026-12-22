"""python -m scene3d.approval record --document SCENE.json --level N4 (--take R1 | --piece)
                                  --phrase "<o que o usuário disse, literalmente>"
                                  [--words WORDS.json] [--edit EDIT.json] [--matte R1=PASTA]
                                  [--approval ARQ.json] [--at 2026-12-16T18:03:00-03:00]
                                  [--render SAIDA.json]
python -m scene3d.approval status --document SCENE.json [--words ...] [--edit ...] [--matte ...] [--approval ...]
python -m scene3d.approval validate ARQ.json

record    acrescenta UMA aprovação ao arquivo (padrão <cena>.approval.json, ao lado do documento),
          com os hashes de agora. Só quando o usuário aprovou de verdade, com a frase literal dele:
          o agente nunca aprova por conta própria nem resume a frase. --piece aprova a peça
          inteira (N6), o que a entrega (N7) exige. --render confere o manifesto do render que o
          usuário viu: recusa prancha limpa (--clean-plate), outro nível e sala que já mudou.
status    mostra o que ainda vale: uma aprovação cai sozinha quando a sala, a gravação ou o take
          do edit mudam.
validate  confere o arquivo contra o contrato clipforge.scene3d-approval v1.

Aprovar não autoriza publicar. Saída: 0 ok; 1 inválido ou nada aprovado; 2 erro de uso.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime
from pathlib import Path

from scene3d.person import MATTE_HELP
from scene3d.validate.edit import synthetic_words
from scene3d.validate.issues import StrictJsonError, ValidationFailed, loads_strict, read_text

from . import contract, gate, hashes

RESULT_SCHEMA = "clipforge.scene3d-render-result"


def _write(path: Path, data: dict) -> None:
    issues = [i for i in contract.validate_approval(data) if i.severity == "error"]
    if issues:          # never write a file the validator would refuse
        raise contract.ApprovalError("\n".join(i.line() for i in issues))
    tmp = path.with_name(path.name + f".{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _now() -> str:
    return datetime.now().astimezone().replace(microsecond=0).isoformat()


def check_render(manifest: Path, level: str, wanted: list[dict]) -> None:
    """The render the user judged must be of this level and of the rooms as they are now, whole, and
    never a clean plate: its rooms lack the person's shadow, so nobody saw what the delivery shows."""
    try:
        m = loads_strict(read_text(Path(manifest)))
    except StrictJsonError as e:
        raise ValueError(f"{manifest}: {e}") from None
    if not isinstance(m, dict) or m.get("schema") != RESULT_SCHEMA:
        raise ValueError(f"{manifest}: não é um manifesto {RESULT_SCHEMA}")
    if m.get("cleanPlate"):
        raise ValueError(f"{manifest}: é uma prancha limpa (--clean-plate), sem a sombra da pessoa; "
                         "aprovação só com o render da peça")
    profile = m.get("profile") if isinstance(m.get("profile"), dict) else {}
    if profile.get("id") != level:
        raise ValueError(f"{manifest}: é do nível {profile.get('id')!r}, a aprovação é do {level}")
    rooms = {r["id"]: r.get("takeHash") for r in m.get("rooms") or [] if isinstance(r, dict) and "id" in r}
    stale = [c["room"] for c in wanted if rooms.get(c["room"]) != c["takeHash"]]
    shown = {x.get("room") for k in ("chunks", "frames") if isinstance(m.get(k), list) for x in m[k] if isinstance(x, dict)}
    unseen = [c["room"] for c in wanted if c["room"] not in shown]
    if unseen:
        raise ValueError(f"{manifest}: o render não mostra {', '.join(unseen)}")
    if stale:
        raise ValueError(f"{manifest}: a sala mudou depois deste render, ou ele é de outro recorte ({', '.join(stale)})")


def record(document: Path, level: str, phrase: str, *, take: str | None = None, piece: bool = False,
           words: Path | None = None, edit: Path | None = None, matte: dict | None = None,
           approval: Path | None = None, at: str | None = None, render: Path | None = None) -> dict:
    """Appends one approval and returns it. Refuses an empty phrase, an unknown take and a level the
    scope does not take; the file is validated before it is written."""
    if not phrase or not phrase.strip():
        raise ValueError("a aprovação precisa da frase literal do usuário")
    if words is not None and synthetic_words(words):
        raise ValueError(f"{words}: palavras sintéticas (synthetic: true) servem para ver a sala antes da voz; a "
                         "aprovação só vale com os tempos da fala ouvida (o words.json do build do anúncio)")
    cur = hashes.current(document, words=words, edit=edit, matte=matte)
    path = Path(approval) if approval else contract.default_path(document)
    data = contract.load_approval(path) if path.is_file() else contract.empty(document)
    when = at or _now()
    if piece:
        entry = {"scope": "piece", "level": level, "takes": list(cur.values()), "phrase": phrase, "at": when}
    else:
        room = next((c for c in cur.values() if c["take"] == take), None)
        if room is None:
            raise ValueError(f"nenhuma sala da cena usa o take {take!r}")
        entry = {"scope": "take", "room": room["room"], "take": take, "level": level,
                 "takeHash": room["takeHash"], "editTake": room["editTake"], "phrase": phrase, "at": when}
    if render is not None:
        check_render(render, level, entry["takes"] if piece else [entry])
    data["approvals"].append(entry)
    _write(path, data)
    return entry


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m scene3d.approval", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("record", "status"):
        p = sub.add_parser(name)
        p.add_argument("--document", type=Path, required=True)
        p.add_argument("--words", type=Path)
        p.add_argument("--edit", type=Path)
        p.add_argument("--matte", action="append", metavar="TAKE=PASTA", help=MATTE_HELP)
        p.add_argument("--approval", type=Path)
        if name == "record":
            p.add_argument("--level", required=True)
            g = p.add_mutually_exclusive_group(required=True)
            g.add_argument("--take")
            g.add_argument("--piece", action="store_true")
            p.add_argument("--phrase", required=True)
            p.add_argument("--at")
            p.add_argument("--render", type=Path)
    v = sub.add_parser("validate")
    v.add_argument("file", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "validate":
        try:
            issues = contract.validate_approval(Path(a.file).read_bytes())
        except OSError as e:
            print(f"erro: {e}", file=sys.stderr)
            return 2
        for i in issues:
            print(i.line())
        bad = any(i.severity == "error" for i in issues)
        print("inválido" if bad else "válido")
        return 1 if bad else 0
    from scene3d.person.footage import env_overrides
    try:
        matte = env_overrides(a.matte)
        if a.cmd == "record":
            e = record(a.document, a.level, a.phrase, take=a.take, piece=a.piece, words=a.words, edit=a.edit,
                       matte=matte, approval=a.approval, at=a.at, render=a.render)
            print(f"aprovação registrada: {e['scope']} {e.get('take') or 'peça'} no {e['level']} em {e['at']}")
            print("lembrete: aprovar não autoriza publicar")
            return 0
        cur = hashes.current(a.document, words=a.words, edit=a.edit, matte=matte)
        path = a.approval or contract.default_path(a.document)
        data = contract.load_approval(path) if Path(path).is_file() else contract.empty(a.document)
    except (ValueError, ValidationFailed, contract.ApprovalError, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    st = gate.status(data, cur)
    for room, entries in st["takes"].items():
        take = cur.get(room, {}).get("take")
        if not entries:
            print(f"{room} ({take}): sem aprovação")
            continue
        for e in entries:
            print(f"{room} ({take}): {e['level']} em {e['at']} {'VALE' if e['holds'] else 'CAIU (mudou depois)'}"
                  f" - «{e['phrase']}»")
    for p in st["pieces"]:
        print(f"peça N6 em {p['at']}: {'VALE' if p['holds'] else 'CAIU: ' + ', '.join(p['stale'])} - «{p['phrase']}»")
    print("entrega (N7): " + ("liberada pela aprovação da peça" if st["deliverable"] else "bloqueada"))
    return 0 if st["deliverable"] or any(e["holds"] for es in st["takes"].values() for e in es) else 1


if __name__ == "__main__":
    sys.exit(main())

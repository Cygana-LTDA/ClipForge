"""Base rooms with variants, `clipforge.scene3d-room` v1 (docs/index.html#cenario-3d-salas-base).

A base room is a file reviewed in Git (`scene3d/rooms/<id>.room.json`): kit, size, surfaces, props,
lights, the person's floor mark, named places for the object of the piece and variants. A scene never
points at it. `scene3d.author new` copies the resolved room into an ordinary `clipforge.scene3d-document`
v1, so changing a base later changes no existing scene, and its approvals keep holding.

A variant is a list of the operations of scene3d/author/ops.py. Options of different sets are applied in
the alphabetical order of the set names, whatever order the file or the command line uses, and two
chosen options that touch the same thing are an error: the result never depends on who came last.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from scene3d.author.ops import AuthorError, apply_room_ops, dependents, item_id
from scene3d.validate import registry as R
from scene3d.validate import document
from scene3d.validate.edit import EditInfo, EditTake
from scene3d.validate.issues import (Issue, Issues, StrictJsonError, ValidationFailed, loads_strict, pointer,
                                     read_text)

SCHEMA, VERSION = "clipforge.scene3d-room", 1
ROOMS_DIR = Path(__file__).resolve().parent
SUFFIX = ".room.json"

_TOP = {"schema", "version", "id", "brand", "note", "kit", "size", "surfaces", "props", "lights", "mark", "places",
        "variants"}
_REQUIRED = {"schema", "version", "id", "kit", "size", "surfaces", "mark"}
_PLACE = {"at", "rotation", "scale", "parent", "slot"}
# What a variant works on: the room itself. The kit is what the base IS, and take, cast and events
# belong to the piece.
_ROOM_KEYS = ("size", "surfaces", "props", "lights", "mark")
_ID = re.compile(R.ID_PATTERN)


@dataclass(frozen=True)
class RoomBase:
    data: dict
    sha256: str                      # of the content, not of the bytes: Git may change the line ends

    @property
    def id(self) -> str:
        return self.data["id"]

    @property
    def variants(self) -> dict:
        return self.data.get("variants", {})

    @property
    def places(self) -> dict:
        return self.data.get("places", {})


def content_sha256(data: dict) -> str:
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def names(folder: Path | None = None) -> list[str]:
    return sorted(p.name[:-len(SUFFIX)] for p in (folder or ROOMS_DIR).glob(f"*{SUFFIX}"))


def load(name: str, folder: Path | None = None) -> RoomBase:
    """A valid base room by its id; raises AuthorError when unknown and ValidationFailed when invalid."""
    path = (folder or ROOMS_DIR) / f"{name}{SUFFIX}"
    if not _ID.match(name) or not path.is_file():
        raise AuthorError(f"sala-base {name!r} não existe; há: {', '.join(names(folder)) or 'nenhuma'}")
    data, issues = validate_file(path)
    if any(i.severity == "error" for i in issues):
        raise ValidationFailed(f"sala-base {name}", issues)
    return RoomBase(data, content_sha256(data))


# ---------------------------------------------------------------- variants

def _touched(op: dict, room: dict) -> tuple[set, set]:
    """(paths written, paths relied on) by one operation. An item is ("props", id); its fields hang
    below it, so moving a lamp and changing its preset are two things, and removing it is all of it."""
    verb = op["op"]
    if verb in ("set", "unset", "test"):
        path = tuple(p.replace("~1", "/").replace("~0", "~") for p in op["path"].strip("/").split("/"))
        return (set(), {path}) if verb == "test" else ({path}, set())
    kind = "prop" if "prop" in op else "light"
    item = op[kind]["id"] if verb == "add" else op[kind]
    whole = (kind + "s", item)
    if verb == "move":
        return {whole + (k,) for k, given in (("at", "to" in op or "by" in op), ("rotation", "rotation" in op)) if given}, set()
    if verb == "rename":
        return {whole, (kind + "s", op["to"])}, set()
    if verb == "remove":
        props, _ = dependents(room, kind, item)
        return {whole, *(("props", p) for p in props)}, set()
    parent = op[kind].get("parent")
    return {whole}, {("props", parent, "id")} if parent else set()       # it needs the parent to exist, not to stay put


def _overlap(a: set, b: set) -> tuple | None:
    """A path of `a` inside one of `b`, or the other way round."""
    return next((min(x, y, key=len) for x in sorted(a) for y in sorted(b) if x[:len(y)] == y or y[:len(x)] == x), None)


def _option_touches(base: dict, ops: list) -> tuple[set, set]:
    writes, reads = set(), set()
    for op in ops:
        w, r = _touched(op, base)
        writes |= w
        reads |= r
    return writes, reads - writes


def conflicts(base: dict, chosen: dict) -> list[tuple[str, str, str]]:
    """[(set, other set, what both touch)] among the chosen options {set: option}."""
    touched = {s: _option_touches(base, base["variants"][s][o]) for s, o in chosen.items()}
    out = []
    order = sorted(chosen)
    for i, a in enumerate(order):
        for b in order[i + 1:]:
            (wa, ra), (wb, rb) = touched[a], touched[b]
            hit = _overlap(wa, wb) or _overlap(wa, rb) or _overlap(ra, wb)
            if hit:
                out.append((a, b, "/".join(hit)))
    return out


def _check_variant_op(op) -> None:
    if isinstance(op, dict) and "event" in op:
        raise AuthorError("evento de luz não entra em variante: ele cai numa palavra do take, que é da peça")
    if isinstance(op, dict) and "path" in op and isinstance(op["path"], str):
        parts = op["path"].strip("/").split("/")
        if parts[0] not in _ROOM_KEYS:
            raise AuthorError(f"{op['path']}: a variante muda só {', '.join(_ROOM_KEYS)}")
        if parts[0] in ("props", "lights") and (len(parts) < 2 or parts[1].isdigit()):
            raise AuthorError(f"{op['path']}: diga o objeto ou a luz pelo id, não pela posição nem a lista inteira")


def _apply(room: dict, ops: list) -> dict:
    for n, op in enumerate(ops):
        try:
            _check_variant_op(op)
        except AuthorError as e:
            raise AuthorError(f"operação {n}: {e}") from None
    return apply_room_ops(room, ops)[0]


def _bare(data: dict) -> dict:
    return copy.deepcopy({k: data[k] for k in _ROOM_KEYS if k in data})


def resolve(base: RoomBase, chosen: dict[str, str] | None = None, heroes: dict[str, str] | None = None) -> tuple[dict, list]:
    """(the room's fields for the document, the person's mark) with the options and the objects chosen.
    `heroes` maps a named place to a catalog asset or a procedural prop; the prop takes the place's name."""
    chosen, heroes = dict(chosen or {}), dict(heroes or {})
    for s, o in chosen.items():
        if s not in base.variants:
            raise AuthorError(f"a sala-base {base.id} não tem o conjunto {s!r} (tem: {', '.join(base.variants) or 'nenhum'})")
        if o not in base.variants[s]:
            raise AuthorError(f"{s}={o}: a opção não existe em {base.id} (há: {', '.join(base.variants[s])})")
    for a, b, what in conflicts(base.data, chosen):
        raise AuthorError(f"{a}={chosen[a]} e {b}={chosen[b]} mexem nos dois em {what}: escolha um, ou ajuste a sala "
                          "depois com scene3d.author")
    room = _bare(base.data)
    for s in sorted(chosen):
        try:
            room = _apply(room, base.variants[s][chosen[s]])
        except AuthorError as e:
            raise AuthorError(f"{base.id}, {s}={chosen[s]}: {e}") from None
    for place, what in heroes.items():
        if place not in base.places:
            raise AuthorError(f"a sala-base {base.id} não tem o lugar {place!r} (tem: {', '.join(base.places) or 'nenhum'})")
        kind = "procedural" if what in R.PROCEDURAL_PROPS else "asset"
        room = _apply(room, [{"op": "add", "prop": {"id": place, kind: what, **copy.deepcopy(base.places[place])}}])
    mark = room.pop("mark")
    return room, mark


# ---------------------------------------------------------------- validation

def _probe(data: dict, room: dict, library) -> list[Issue]:
    """The issues of the room inside a minimal document: the scene validator is the only judge of
    sizes, assets, licences, references and memory, so a base room can never drift from it."""
    from scene3d.author.starters import camera
    room = copy.deepcopy(room)
    mark = room.pop("mark", None)
    doc = {"schema": document.SCHEMA, "version": document.VERSION, "brand": data.get("brand", R.BRANDS[0]),
           "frame": dict(R.FRAME), "timing": {"edit": "edit.json"}, "look": {"preset": next(iter(R.LOOKS)), "seed": 0},
           "camera": camera("static"),
           "rooms": [{"id": "sala", "kit": data["kit"], "take": "T1", **room,
                      "cast": [{"slot": "pessoa", "take": "T1", "mode": "layer", "mark": mark}]}]}
    edit = EditInfo(path=Path("edit.json"), fps=R.FRAME["fps"], intro_frames=0,
                    takes=[EditTake(id="T1", index=0, frames=90, audio="mute", words=[])])
    out = []
    for i in document.validate_document(doc, edit=edit, library=library).issues:
        path = i.path.removeprefix("/rooms/0").replace("/cast/0/mark", "/mark")
        out.append(Issue(i.severity, i.code, path, i.message))
    return out


def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def validate_file(path: Path, library=None) -> tuple[dict | None, list[Issue]]:
    """(data, issues) of a base room file; its name must be `<id>.room.json`."""
    try:
        data = loads_strict(read_text(Path(path)))
    except StrictJsonError as e:
        return None, [Issue("error", e.code, "", str(e))]
    issues = validate(data, library)
    if isinstance(data, dict) and isinstance(data.get("id"), str) and Path(path).name != data["id"] + SUFFIX:
        issues.append(Issue("error", "id.file_mismatch", "/id", f"o arquivo precisa se chamar {data['id']}{SUFFIX}"))
    return data, issues


def validate(data, library=None) -> list[Issue]:
    iss = Issues()
    if not isinstance(data, dict):
        iss.error("type.invalid", "", "precisa ser objeto")
        return iss.items
    if data.get("schema") != SCHEMA:
        iss.error("schema.mismatch", "/schema", f"precisa ser {SCHEMA!r}")
        return iss.items
    if data.get("version") != VERSION or isinstance(data.get("version"), bool):
        iss.error("version.unsupported", "/version", f"versão suportada: {VERSION}")
        return iss.items
    for k in data:
        if k not in _TOP:
            iss.error("field.unknown", pointer(k), f"campo desconhecido {k!r}")
    for k in sorted(_REQUIRED - set(data)):
        iss.error("field.required", pointer(k), f"campo obrigatório {k!r}")
    if "id" in data and not (isinstance(data["id"], str) and _ID.match(data["id"])):
        iss.error("id.invalid", "/id", "minúsculas, dígitos e '-', até 32")
    if "brand" in data and data["brand"] not in R.BRANDS:
        iss.error("ref.brand_unknown", "/brand", f"{data['brand']!r} não é um de: {', '.join(R.BRANDS)}")
    if "note" in data and not isinstance(data["note"], str):
        iss.error("type.invalid", "/note", "precisa ser texto")
    for k in ("places", "variants"):
        if k in data and not isinstance(data[k], dict):
            iss.error("type.invalid", pointer(k), "precisa ser objeto")
    if not iss.ok:
        return iss.items
    base = _probe(data, _bare(data), library)
    iss.items += base
    if any(i.severity == "error" for i in base):
        return iss.items                     # every variant would repeat the same errors
    _check_places(data, iss)
    _check_variants(data, {i.trio() for i in base}, library, iss)
    return iss.items


def _check_places(data: dict, iss: Issues) -> None:
    used = {item_id(p) for p in data.get("props", [])}
    for name, place in data.get("places", {}).items():
        p = pointer("places", name)
        if not _ID.match(name):
            iss.error("id.invalid", p, "minúsculas, dígitos e '-', até 32")
        if name in used:
            iss.error("id.duplicate", p, "já existe um objeto com o nome do lugar")
        if not isinstance(place, dict):
            iss.error("type.invalid", p, "precisa ser objeto")
            continue
        for k in place:
            if k not in _PLACE:
                iss.error("field.unknown", p + pointer(k), f"campo desconhecido {k!r}")
        if "at" not in place and "parent" not in place:
            iss.error("field.required", p + "/at", "lugar sem parent precisa de 'at'")
        at = place.get("at", [0, 0, 0])
        if not (isinstance(at, list) and len(at) == 3 and all(_is_num(v) for v in at)):
            iss.error("type.invalid", p + "/at", "precisa ser [x, y, z] em metros")
        elif "at" in place and "parent" not in place and not document.inside_room(at, data["size"]):
            iss.error("room.position_out_of_bounds", p + "/at", "o lugar fica fora da sala")
        for k in ("rotation", "scale", "slot"):
            if k in place and not _is_num(place[k]):
                iss.error("type.invalid", p + pointer(k), "precisa ser número")
        if "parent" in place and place["parent"] not in used:
            iss.error("ref.parent_unknown", p + "/parent", f"a sala-base não tem o objeto {place['parent']!r}")


def _check_variants(data: dict, known: set, library, iss: Issues) -> None:
    touched = {}
    for s, options in data.get("variants", {}).items():
        p = pointer("variants", s)
        if not _ID.match(s):
            iss.error("id.invalid", p, "minúsculas, dígitos e '-', até 32")
        if not isinstance(options, dict) or not options:
            iss.error("type.invalid", p, "precisa ser objeto {opção: [operações]}, com pelo menos uma")
            continue
        for o, ops in options.items():
            q = p + pointer(o)
            if not _ID.match(o):
                iss.error("id.invalid", q, "minúsculas, dígitos e '-', até 32")
            if not isinstance(ops, list):
                iss.error("type.invalid", q, "precisa ser lista de operações")
                continue
            try:
                room = _apply(_bare(data), ops)
                touched.setdefault(s, {})[o] = _option_touches(data, ops)
            except (AuthorError, KeyError, TypeError) as e:
                iss.error("variant.operation", q, str(e))
                continue
            if "mark" not in room:
                iss.error("variant.room_invalid", q, "a variante tira a marca da pessoa")
                continue
            for i in _probe(data, room, library):
                if i.trio() in known:
                    continue                 # already said about the base
                # the room of the variant is not in the file: the path is the option, the detail is said
                report = iss.error if i.severity == "error" else iss.warning
                report("variant.room_invalid" if i.severity == "error" else i.code, q, f"{i.code} em {i.path}: {i.message}")
    order = sorted(touched)
    for n, a in enumerate(order):
        for b in order[n + 1:]:
            for oa, (wa, ra) in touched[a].items():
                for ob, (wb, rb) in touched[b].items():
                    hit = _overlap(wa, wb) or _overlap(wa, rb) or _overlap(ra, wb)
                    if hit:
                        iss.warning("variant.conflict", pointer("variants", b, ob),
                                    f"não combina com {a}={oa}: as duas mexem em {'/'.join(hit)}")

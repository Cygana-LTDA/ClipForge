"""Edits of a scene document by id (docs/index.html#cenario-3d-autoria).

One engine behind every command that changes a room: `set` and `event`, the verbs `prop`, `light`
and `event remove`, the batch `apply` and the variants of a base room. An operation is a closed
object, like the document itself: an unknown field is an error, never ignored.

    {"op": "add", "prop": {"id": "chaleira", "asset": "vintage_electric_kettle", "at": [0.3, 0.97, -1.1]}}
    {"op": "add", "light": {"id": "abajur", "preset": "luz-de-tela", "at": [0.4, 1.0, -2.7]}}
    {"op": "add", "event": {"do": "off", "target": "abajur", "word": "para", "nth": 1}}
    {"op": "remove", "prop": "rack", "cascade": true}          (also "light", or "event": {match})
    {"op": "move", "prop": "mesa", "by": [-0.2, 0, 0], "rotation": 15}      (or "to"; also "light")
    {"op": "rename", "prop": "mesa", "to": "bancada"}                       (also "light")
    {"op": "set", "path": "lights/teto/preset", "value": "luz-pratica-teto"}
    {"op": "unset", "path": "props/mesa/rotation"}
    {"op": "test", "path": "props/mesa/at", "value": [0.4, 0, -2.9]}        (or "exists": false)

In a document each operation says its "room" (or takes the default of the batch); set, unset and
test also take "global": true for the fields outside the rooms. The batch works on one copy and the
document is validated once at the end, so it is all or nothing, and an intermediate state may be
invalid (remove a table, then add another).

References never dangle in silence: `remove` without `cascade` refuses and lists what else would
go; with it, the children of the prop and the events that target anything removed go too, and the
notes and the difference show them.
"""
from __future__ import annotations

import copy
import json
import re
import unicodedata
from pathlib import Path

from scene3d.validate import registry as R
from scene3d.validate.edit import load_edit, text_words
from scene3d.validate.issues import loads_strict, read_text


class AuthorError(ValueError):
    pass


# Fields of each operation besides "op", "room" and "global".
OP_FIELDS = {
    "add": {"prop", "light", "event"},
    "remove": {"prop", "light", "event", "cascade"},
    "move": {"prop", "light", "to", "by", "rotation"},
    "rename": {"prop", "light", "to"},
    "set": {"path", "value"},
    "unset": {"path"},
    "test": {"path", "value", "exists"},
}
GLOBAL_OPS = ("set", "unset", "test")
_EVENT_MATCH = {"do", "target", "word", "nth", "at", "index"}
_MISSING = object()


# ---------------------------------------------------------------- finding things

def item_id(item) -> str | None:
    """The name of a prop, light or cast entry: its id, or what the validator uses when the document
    gives none (the asset, the procedural kind, the light preset; the slot of a cast entry)."""
    if not isinstance(item, dict):
        return None
    for k in ("id", "asset", "procedural", "preset", "slot"):
        if isinstance(item.get(k), str):
            return item[k]
    return None


def room_index(data: dict, room_id: str) -> int:
    for i, r in enumerate(data.get("rooms", [])):
        if r.get("id") == room_id:
            return i
    raise AuthorError(f"a cena não tem a sala {room_id!r} (salas: {', '.join(r.get('id', '?') for r in data.get('rooms', []))})")


def _find(room: dict, kind: str, name: str) -> int:
    items = room.get(kind + "s", [])
    for i, item in enumerate(items):
        if item_id(item) == name:
            return i
    known = ", ".join(str(item_id(x)) for x in items) or "nenhum"
    raise AuthorError(f"a sala não tem {'o objeto' if kind == 'prop' else 'a luz'} {name!r} (tem: {known})")


def _norm(word: str) -> str:
    w = unicodedata.normalize("NFKD", word)
    w = "".join(c for c in w if not unicodedata.combining(c)).lower()
    return re.sub(r"[^0-9a-z-]", "", w).strip("-")


def word_index(text: str, word: str, nth: int | None = None) -> int:
    """Index of `word` among the take text's tokens (the ad's words: speech.align_text gives one timed word
    per token), compared without case, accents or punctuation. Ambiguity is an error unless `nth`
    (1-based) picks the occurrence: an event must never fall on a guessed word."""
    tokens = text_words(text)
    want = _norm(word)
    hits = [i for i, t in enumerate(tokens) if _norm(t) == want]
    listing = ", ".join(f"{i}:{t}" for i, t in enumerate(tokens))
    if not hits:
        raise AuthorError(f"a palavra {word!r} não está no texto do take ({listing})")
    if nth is None:
        if len(hits) > 1:
            raise AuthorError(f"a palavra {word!r} aparece {len(hits)} vezes (índices {hits}); passe --nth")
        return hits[0]
    if not 1 <= nth <= len(hits):
        raise AuthorError(f"--nth {nth}: a palavra {word!r} aparece {len(hits)} vez(es)")
    return hits[nth - 1]


def take_text(data: dict, doc_path: Path, take: str) -> str:
    """The `text` of a take in the edit the document points to."""
    edit = load_edit((Path(doc_path).parent / data["timing"]["edit"]).resolve())
    if edit.take(take) is None:
        raise AuthorError(f"o edit não tem o take {take!r}")
    return next(t.get("text", "") for t in loads_strict(read_text(edit.path))["takes"] if t.get("id") == take)


def event_label(ev) -> str:
    """"off rack @R1:8" (word 8 of R1) or "blackout @2.0s": events have no id, so messages, `ls` and
    the difference name them by what they do."""
    at = ev.get("at")
    where = f"{at.get('take')}:{at.get('word')}" if isinstance(at, dict) else f"{at}s"
    return " ".join(str(x) for x in (ev.get("do"), ev.get("target")) if x) + f" @{where}"


# ---------------------------------------------------------------- JSON Pointer

def _parts(pointer) -> list[str]:
    if not isinstance(pointer, str):
        raise AuthorError(f"caminho inválido: {pointer!r}")
    parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer.strip("/").split("/") if p != ""]
    if not parts:
        raise AuthorError("o caminho não pode ser vazio")
    return parts


def _step(node, key: str):
    """One JSON Pointer step; in a list of objects a non-numeric key names an element by its id
    (item_id: props and lights without `id` answer by their implicit one, cast by slot)."""
    if isinstance(node, list):
        if key.isdigit():
            return int(key)
        for i, item in enumerate(node):
            if item_id(item) == key:
                return i
        raise AuthorError(f"nenhum item com id ou slot {key!r}")
    if isinstance(node, dict):
        return key
    raise AuthorError(f"{key!r}: o caminho atravessa um valor que não é objeto nem lista")


def _parent_of(root: dict, pointer: str):
    parts = _parts(pointer)
    node = root
    for p in parts[:-1]:
        k = _step(node, p)
        try:
            node = node[k]
        except (KeyError, IndexError):
            raise AuthorError(f"{pointer}: {p!r} não existe") from None
    return node, _step(node, parts[-1])


def _get(root: dict, pointer: str):
    """The value at `pointer`, or _MISSING."""
    try:
        node, last = _parent_of(root, pointer)
        return node[last]
    except (AuthorError, KeyError, IndexError):
        return _MISSING


def _set(root: dict, pointer: str, value=None, *, in_room: bool, remove: bool = False) -> None:
    head = _parts(pointer)[0]
    if in_room and head == "id":
        raise AuthorError("o id da sala não muda por set (o histórico e as aprovações usam o id)")
    if not in_room and head == "rooms":
        raise AuthorError("para mudar uma sala use --room <id>; o caminho fica dentro da sala")
    node, last = _parent_of(root, pointer)
    if remove:
        try:
            del node[last]
        except (KeyError, IndexError):
            raise AuthorError(f"{pointer}: nada a remover") from None
    elif isinstance(node, list) and last == len(node):
        node.append(value)
    else:
        if isinstance(node, list) and not 0 <= last < len(node):
            raise AuthorError(f"{pointer}: índice fora da lista")
        node[last] = value


# ---------------------------------------------------------------- the operations, on one room

def _the(op: dict, kinds: tuple) -> tuple[str, object]:
    given = [k for k in kinds if k in op]
    if len(given) != 1:
        raise AuthorError(f"{op['op']!r} precisa de um destes campos, só um: {', '.join(kinds)}")
    return given[0], op[given[0]]


def _is_vec3(v) -> bool:
    return isinstance(v, list) and len(v) == 3 and all(isinstance(x, (int, float)) and not isinstance(x, bool) for x in v)


def _drop_empty(room: dict, key: str) -> None:
    # adding and then removing gives back the same room (and the same take hash)
    if room.get(key) == []:
        del room[key]


def _anchor(ev: dict, room: dict, text_of) -> dict:
    """The event as the document stores it: a word given by its text becomes its index in the take."""
    if ("word" in ev) == ("at" in ev):
        raise AuthorError("o evento precisa de --word (palavra do take) ou de --at (segundos, sala sem fala)")
    if "word" in ev:
        take = room.get("take")
        if not take:
            raise AuthorError(f"a sala {room.get('id')!r} não tem take: use --at em segundos")
        at = {"take": take, "word": word_index(text_of(take), ev["word"], ev.get("nth"))}
    elif "nth" in ev:
        raise AuthorError("--nth escolhe a repetição de --word; com --at não vale")
    else:
        at = copy.deepcopy(ev["at"])
    return {"at": at, **{k: ev[k] for k in ("do", "target", "duration") if k in ev}}


def _op_add(room: dict, op: dict, text_of, notes: list) -> None:
    kind, item = _the(op, ("prop", "light", "event"))
    if not isinstance(item, dict):
        raise AuthorError(f"add {kind}: precisa ser um objeto")
    if kind == "event":
        unknown = set(item) - {"do", "target", "word", "nth", "at", "duration"}
        if unknown:
            raise AuthorError(f"add event: campo desconhecido {', '.join(sorted(unknown))}")
        room.setdefault("events", []).append(_anchor(item, room, text_of))
        return
    if not isinstance(item.get("id"), str):
        raise AuthorError(f"add {kind}: diga o id (os comandos por id e os eventos usam esse nome)")
    items = room.setdefault(kind + "s", [])
    if any(item_id(x) == item["id"] for x in items):
        raise AuthorError(f"a sala já tem {'um objeto' if kind == 'prop' else 'uma luz'} {item['id']!r}")
    items.append(copy.deepcopy(item))


def dependents(room: dict, kind: str, name: str) -> tuple[list[str], list[int]]:
    """What stops making sense without a prop or a light: (props hung on it, at any depth, in document
    order; indexes of the events that target it or one of them)."""
    gone = {name}
    children = []
    if kind == "prop":
        for p in room.get("props", []):         # a parent always comes before its children
            if p.get("parent") in gone and item_id(p) != name:
                gone.add(item_id(p))
                children.append(item_id(p))
    # a target names a light or a prop with LEDs; an id both share is refused by the validator
    events = [i for i, e in enumerate(room.get("events", [])) if e.get("target") in gone]
    return children, events


def _op_remove(room: dict, op: dict, text_of, notes: list) -> None:
    kind, name = _the(op, ("prop", "light", "event"))
    if kind == "event":
        if "cascade" in op:
            raise AuthorError("remove event: 'cascade' só vale para prop e light")
        i = find_event(room, name, text_of)
        notes.append(f"saiu o evento {event_label(room['events'][i])}")
        del room["events"][i]
        _drop_empty(room, "events")
        return
    i = _find(room, kind, name)
    children, events = dependents(room, kind, name)
    also = [f"o objeto {c}" for c in children] + [f"o evento {event_label(room['events'][j])}" for j in events]
    if also and op.get("cascade") is not True:
        raise AuthorError(f"{name!r} não sai sozinho; com --cascade sairiam também: {'; '.join(also)}")
    notes += [f"saiu com {name}: {what}" for what in also]
    if events:
        room["events"] = [e for j, e in enumerate(room["events"]) if j not in events]
        _drop_empty(room, "events")
    del room[kind + "s"][i]
    if children:
        room["props"] = [p for p in room["props"] if item_id(p) not in children]
    _drop_empty(room, kind + "s")


def find_event(room: dict, match, text_of) -> int:
    """Index of the one event that matches every given field; more than one is an error with the list."""
    if not isinstance(match, dict) or not match:
        raise AuthorError("diga qual evento: do, target, word, at ou index")
    unknown = set(match) - _EVENT_MATCH
    if unknown:
        raise AuthorError(f"remove event: campo desconhecido {', '.join(sorted(unknown))}")
    events = room.get("events", [])
    listing = "; ".join(f"{i}: {event_label(e)}" for i, e in enumerate(events)) or "nenhum"
    want = {k: match[k] for k in ("do", "target") if k in match}
    if "word" in match or "at" in match:
        want["at"] = _anchor({"do": "", **{k: match[k] for k in ("word", "nth", "at") if k in match}}, room, text_of)["at"]
    hits = [i for i, e in enumerate(events)
            if all(e.get(k) == v for k, v in want.items()) and match.get("index", i) == i]
    if len(hits) != 1:
        raise AuthorError(f"{'nenhum evento casa' if not hits else f'{len(hits)} eventos casam'} com o pedido "
                          f"(eventos da sala: {listing}); use index para escolher um")
    return hits[0]


def _op_move(room: dict, op: dict, text_of, notes: list) -> None:
    kind, name = _the(op, ("prop", "light"))
    item = room[kind + "s"][_find(room, kind, name)]
    if "to" in op and "by" in op:
        raise AuthorError("move: 'to' (posição) ou 'by' (deslocamento), um dos dois")
    if not {"to", "by", "rotation"} & set(op):
        raise AuthorError("move: diga 'to', 'by' ou 'rotation'")
    for k in ("to", "by"):
        if k in op and not _is_vec3(op[k]):
            raise AuthorError(f"move: {k!r} precisa ser [x, y, z] em metros")
    if "to" in op:
        item["at"] = list(op["to"])
    elif "by" in op:
        if "at" not in item and "parent" not in item:
            raise AuthorError(f"{name!r} não tem posição ('at') para deslocar; use 'to'")
        # a child without `at` sits on its parent's origin or slot: offset zero. 6 decimals keep
        # 0.4 - 0.2 from being written as 0.20000000000000001
        item["at"] = [round(a + b, 6) for a, b in zip(item.get("at", [0.0, 0.0, 0.0]), op["by"])]
    if "rotation" in op:
        if kind == "light":
            raise AuthorError("uma luz não tem rotação")
        item["rotation"] = op["rotation"]


def _op_rename(room: dict, op: dict, text_of, notes: list) -> None:
    kind, name = _the(op, ("prop", "light"))
    new = op.get("to")
    if not isinstance(new, str) or not new:
        raise AuthorError("rename: 'to' é o id novo")
    items = room.get(kind + "s", [])
    i = _find(room, kind, name)
    if any(item_id(x) == new for x in items):
        raise AuthorError(f"a sala já tem {'um objeto' if kind == 'prop' else 'uma luz'} {new!r}")
    # `id` first, as every document writes it; an item without id gains one
    items[i] = {"id": new, **{k: v for k, v in items[i].items() if k != "id"}}
    if kind == "prop":
        for p in items:
            if p.get("parent") == name:
                p["parent"] = new
        if "procedural" in items[i]:
            # equipment.prop_key: the seed of the equipment's details (cables, LEDs, labels) uses the id
            notes.append(f"{new}: equipamento por código, os detalhes sorteados (cabos, LEDs, etiquetas) mudam com o id")
    for e in room.get("events", []):
        if e.get("target") == name:
            e["target"] = new


def _op_test(root: dict, op: dict) -> None:
    if ("value" in op) == ("exists" in op):
        raise AuthorError("test: 'value' (igual a) ou 'exists' (true ou false), um dos dois")
    got = _get(root, op.get("path"))
    if "exists" in op:
        if (got is not _MISSING) is not op["exists"]:
            raise AuthorError(f"test: {op['path']} {'não existe' if op['exists'] else 'já existe'}")
    elif got is _MISSING:
        raise AuthorError(f"test: {op['path']} não existe")
    elif got != op["value"]:
        raise AuthorError(f"test: {op['path']} é {json.dumps(got, ensure_ascii=False)}, "
                          f"e o lote supõe {json.dumps(op['value'], ensure_ascii=False)}")


_ROOM_OPS = {"add": _op_add, "remove": _op_remove, "move": _op_move, "rename": _op_rename}


def check_op(op) -> None:
    """The closed shape of one operation."""
    if not isinstance(op, dict) or op.get("op") not in OP_FIELDS:
        raise AuthorError(f"operação inválida {json.dumps(op, ensure_ascii=False)}: 'op' é um de {', '.join(OP_FIELDS)}")
    unknown = set(op) - OP_FIELDS[op["op"]] - {"op", "room", "global"}
    if unknown:
        raise AuthorError(f"{op['op']}: campo desconhecido {', '.join(sorted(unknown))}")
    if "cascade" in op and not isinstance(op["cascade"], bool) or "exists" in op and not isinstance(op["exists"], bool):
        raise AuthorError(f"{op['op']}: 'cascade' e 'exists' são true ou false")
    if op["op"] == "set" and "value" not in op:
        raise AuthorError("set: falta 'value' (para tirar um campo use unset)")


def apply_to(root: dict, op: dict, *, in_room: bool, text_of, notes: list) -> None:
    """One checked operation, in place, on a room (or on the document, for the global fields)."""
    verb = op["op"]
    if verb == "test":
        _op_test(root, op)
    elif verb in ("set", "unset"):
        parts = _parts(op.get("path"))
        if in_room and len(parts) == 3 and parts[0] in ("props", "lights") and parts[2] == "id":
            raise AuthorError("para mudar o id use rename (ele leva junto os filhos e os eventos)")
        _set(root, op["path"], copy.deepcopy(op.get("value")), in_room=in_room, remove=verb == "unset")
    else:
        _ROOM_OPS[verb](root, op, text_of, notes)


def apply_room_ops(room: dict, ops: list, *, text_of=None) -> tuple[dict, list[str]]:
    """A copy of one room with `ops` applied (the variants of a base room, which has no take yet)."""
    def no_text(take):
        raise AuthorError("evento por palavra precisa de um take")
    out, notes = copy.deepcopy(room), []
    for n, op in enumerate(ops):
        try:
            check_op(op)
            if "room" in op or "global" in op:
                raise AuthorError("aqui a operação já é da própria sala: sem 'room' nem 'global'")
            apply_to(out, op, in_room=True, text_of=text_of or no_text, notes=notes)
        except AuthorError as e:
            raise AuthorError(f"operação {n} ({_verb(op)}): {e}") from None
    return out, notes


def _verb(op) -> str:
    return str(op.get("op")) if isinstance(op, dict) else "?"


def apply_ops(data: dict, doc_path: Path, ops: list, *, room: str | None = None) -> tuple[dict, list[str]]:
    """A copy of the document with every operation applied in order, plus the notes for the user.
    `room` is the room of the operations that name none. Nothing is validated here: the caller
    validates the result once (author.checked)."""
    if not isinstance(ops, list) or not ops:
        raise AuthorError("o lote é uma lista JSON não vazia de operações")
    out, notes = copy.deepcopy(data), []
    for n, op in enumerate(ops):
        try:
            check_op(op)
            if "global" in op:
                if op["global"] is not True or op["op"] not in GLOBAL_OPS or "room" in op:
                    raise AuthorError(f"'global' é true, sem 'room', e só em {', '.join(GLOBAL_OPS)}")
                apply_to(out, op, in_room=False, text_of=None, notes=notes)
                continue
            rid = op.get("room", room)
            if rid is None:
                raise AuthorError("falta a sala: 'room' na operação ou --room no comando")
            apply_to(out["rooms"][room_index(out, rid)], op, in_room=True,
                     text_of=lambda take: take_text(out, doc_path, take), notes=notes)
        except AuthorError as e:
            raise AuthorError(str(e) if len(ops) == 1 else f"operação {n} ({_verb(op)}): {e}") from None
    return out, notes


# ---------------------------------------------------------------- the two edits that predate the batch

def add_event(data: dict, doc_path: Path, room_id: str, do: str, *, target: str | None = None,
              word: str | None = None, nth: int | None = None, at: float | None = None,
              duration: float | None = None) -> dict:
    """A copy of `data` with one more event in `room_id`: at a word of the room's take (by its text) or at
    `at` seconds from the room start (only for a room without speech)."""
    ev = {"do": do, "target": target, "word": word, "nth": nth, "at": at, "duration": duration}
    op = {"op": "add", "event": {k: v for k, v in ev.items() if v is not None}}
    return apply_ops(data, doc_path, [op], room=room_id)[0]


def set_field(data: dict, pointer: str, value=None, *, room: str | None = None, remove: bool = False) -> dict:
    """A copy of `data` with `pointer` (JSON Pointer, e.g. "/size" or "/props/mesa/at") set to `value`
    or removed. With `room` the pointer is inside that room: the change stays in its take, which is
    the rule of «comentário vira revisão». Without it the pointer is global (camera, look...): it
    changes every take, so the CLI asks for --global explicitly."""
    out = copy.deepcopy(data)
    root = out["rooms"][room_index(out, room)] if room is not None else out
    _set(root, pointer, value, in_room=room is not None, remove=remove)
    return out


# ---------------------------------------------------------------- listing

def list_room(data: dict, room: dict, doc_path: Path, library) -> dict:
    """What `author ls` shows of a room: every item with its id, kind, world position, size and who
    points to it. Reads an invalid document too (that is when the listing helps most): what cannot
    be placed keeps the position as written."""
    from scene3d.lint import boxes
    props, lights, events = room.get("props", []), room.get("lights", []), room.get("events", [])
    try:
        placed = {pl.index: pl for pl in boxes.placements(room, library)}
    except (AttributeError, KeyError, TypeError, ValueError):
        placed = {}
    tokens = []
    if isinstance(room.get("take"), str):
        try:
            tokens = text_words(take_text(data, doc_path, room["take"]))
        except (AuthorError, ValueError, KeyError, OSError):
            pass

    def pointed_by(name: str, kind: str) -> list[str]:
        out = [f"objeto {item_id(p)}" for p in props if kind == "prop" and p.get("parent") == name]
        return out + [f"evento {i} ({event_label(e)})" for i, e in enumerate(events) if e.get("target") == name]

    out = {"room": room.get("id"), "kit": room.get("kit"), "size": room.get("size"), "take": room.get("take"),
           "duration": room.get("duration"), "props": [], "lights": [], "events": [], "cast": room.get("cast", [])}
    for j, p in enumerate(props):
        pl = placed.get(j)
        row = {"id": item_id(p), "explicitId": "id" in p, "kind": p.get("asset") or p.get("procedural"),
               "source": "asset" if "asset" in p else "procedural",
               "at": [round(v, 3) for v in pl.at] if pl else p.get("at"),
               "rotation": round(pl.rotation, 3) if pl else p.get("rotation", 0),
               "size": [round(v * pl.scale, 3) for v in pl.size] if pl else None,
               "parent": p.get("parent"), "slot": p.get("slot"), "pointedBy": pointed_by(item_id(p), "prop")}
        out["props"].append(row)
    for lt in lights:
        out["lights"].append({"id": item_id(lt), "preset": lt.get("preset"), "at": lt.get("at"),
                              "pointedBy": pointed_by(item_id(lt), "light")})
    for i, e in enumerate(events):
        at = e.get("at")
        wi = at.get("word") if isinstance(at, dict) else None
        word = tokens[wi] if isinstance(wi, int) and 0 <= wi < len(tokens) else None
        out["events"].append({"index": i, "event": event_label(e), "word": word, "duration": e.get("duration")})
    return out


def format_room(ls: dict) -> list[str]:
    when = f"take {ls['take']}" if ls["take"] else f"{ls['duration']} s sem fala"
    out = [f"sala {ls['room']}: kit {ls['kit']}, {ls['size']} m [largura, profundidade, altura], {when}"]

    def rows(title: str, table: list[list[str]]) -> None:
        out.append(f"  {title} ({len(table)})")
        widths = [max(len(r[c]) for r in table) for c in range(len(table[0]) - 1)] if table else []
        for r in table:
            out.append(("    " + "  ".join(v.ljust(w) for v, w in zip(r, widths)) + "  " + r[-1]).rstrip())

    def refs(row) -> str:
        return ("<- " + "; ".join(row["pointedBy"])) if row["pointedBy"] else ""

    rows("objetos: id, tipo, posição do centro da base, rotação, tamanho, quem aponta", [
        [p["id"] or "?", f"{'código' if p['source'] == 'procedural' else 'catálogo'}:{p['kind']}"
         + ("" if p["explicitId"] else " (sem id)"),
         str(p["at"]) + (f" em {p['parent']}" + (f" slot {p['slot']}" if p["slot"] else "") if p["parent"] else ""),
         f"{p['rotation']:g}°" if isinstance(p["rotation"], (int, float)) else str(p["rotation"]),
         " x ".join(f"{v:g}" for v in p["size"]) + " m" if p["size"] else "?", refs(p)] for p in ls["props"]])
    rows("luzes: id, preset, posição, quem aponta", [
        [lt["id"] or "?", str(lt["preset"]), str(lt["at"]) if lt["at"] else "lugar do kit", refs(lt)] for lt in ls["lights"]])
    rows("eventos: índice, o que faz, palavra", [
        [str(e["index"]), e["event"], (f"«{e['word']}»" if e["word"] else "")
         + (f" por {e['duration']} s" if e["duration"] else "")] for e in ls["events"]])
    rows("pessoas: lugar, modo, marca, altura", [
        [str(c.get("slot")), str(c.get("mode")), str(c.get("mark")),
         f"{c['height']} m" if "height" in c else f"{R.TYPICAL_PERSON_HEIGHT_M} m (típica)"] for c in ls["cast"]])
    return out

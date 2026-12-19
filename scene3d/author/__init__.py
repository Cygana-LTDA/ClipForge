"""Authoring of a scene document by the Skill clipforge-scene3d (F5, docs/index.html#cenario-3d-anuncio).

The document is data the agent writes (docs/index.html#cenario-3d-regras); these helpers keep it
consistent so that the user never edits JSON by hand:

- new_document: a first document from the edit.json (the time authority) and the kit starters
  (starters.py): rooms bound to takes, timing, look, camera and the person's place for every take
  with a recording;
- add_event: a light event anchored to a WORD OF THE TAKE, found by its text in the take's `text`
  (the index the ad's words.json will time), never a second typed by hand;
- set_field: one change inside one room (or, explicitly, a global field), the unit of «comentário
  vira revisão»;
- attach: the scene as a `sources.<id>.kind "scene3d"` of the edit, each covered take showing its
  own place in the scene.

Every result is validated (scene3d/validate) before it is written, and refused with the validator's
issues when invalid: nothing is repaired silently (AGENTS.md). Writes keep the previous content as a
numbered revision (revisions.py).
"""
from __future__ import annotations

import copy
import json
import os
import re
import unicodedata
from pathlib import Path

from scene3d.validate import registry as R
from scene3d.validate.document import SCHEMA, VERSION, validate_document
from scene3d.validate.edit import EditError, load_edit, text_words
from scene3d.validate.issues import ValidationFailed, loads_strict, read_text

from . import starters

ROOM_SPEC = re.compile(r"^(?P<id>[^:]+):(?P<kit>[^:]+):(?P<time>[^:]+)$")


class AuthorError(ValueError):
    pass


def read_json(path: Path) -> dict:
    return loads_strict(read_text(Path(path)))


def relative(target: Path, start_dir: Path) -> str:
    """`target` relative to `start_dir`, with forward slashes (the document is shared across machines)."""
    return Path(os.path.relpath(Path(target).resolve(), Path(start_dir).resolve())).as_posix()


def checked(data: dict, doc_path: Path) -> list:
    """Validates `data` as it would be read at `doc_path`; raises ValidationFailed on any error and
    returns the warnings (shown to the user, never hidden)."""
    res = validate_document(data, doc_path=Path(doc_path))
    if not res.valid:
        raise ValidationFailed("documento de cena", res.issues)
    return [i for i in res.issues if i.severity != "error"]


# ---------------------------------------------------------------- new

def parse_room(spec: str) -> dict:
    """"rack:sala-servidor:R1" (room bound to take R1) or "corredor:sala-servidor:1.5s" (a room without
    speech lasting 1.5 s)."""
    m = ROOM_SPEC.match(spec.strip())
    if not m:
        raise AuthorError(f"sala {spec!r}: use id:kit:TAKE ou id:kit:SEGUNDOSs (ex.: rack:sala-servidor:R1)")
    t = m["time"]
    if re.fullmatch(r"\d+(\.\d+)?s", t):
        return {"id": m["id"], "kit": m["kit"], "duration": float(t[:-1])}
    return {"id": m["id"], "kit": m["kit"], "take": t}


def new_document(edit_path: Path, out_path: Path, *, brand: str, look: str, rooms: list[str],
                 cast: dict[str, str] | None = None, rig: str = "static", title: str | None = None,
                 seed: int = starters.SEED) -> dict:
    """The first document of a piece. `rooms` in scene order (parse_room); `cast` maps a take to the
    slot of the person filmed in it (the take's first layer with a matte in the edit is her image)."""
    edit = load_edit(Path(edit_path).resolve())
    specs = [parse_room(s) for s in rooms]
    if not specs:
        raise AuthorError("a cena precisa de pelo menos uma sala (--room)")
    order = {k.id: k.index for k in edit.takes}
    bound = [s["take"] for s in specs if "take" in s]
    for t in bound:
        if t not in order:
            raise AuthorError(f"o edit não tem o take {t!r} (takes: {', '.join(order)})")
    if not bound:
        raise AuthorError("pelo menos uma sala acompanha um take do edit (a cena começa no primeiro deles)")
    first, last = min(order[t] for t in bound), max(order[t] for t in bound)
    covered = [k.id for k in edit.takes[first:last + 1]]
    cast = dict(cast or {})
    for t in cast:
        if t not in bound:
            raise AuthorError(f"--cast {t}: nenhuma sala acompanha o take {t}")
    out_rooms = []
    for s in specs:
        r = {"id": s["id"], "kit": s["kit"]}
        base = starters.room(s["kit"])
        r["size"] = base.pop("size")
        if "take" in s:
            r["take"] = s["take"]
        else:
            r["duration"] = s["duration"]
        r.update(base)
        if s.get("take") in cast:
            r["cast"] = [{"slot": cast[s["take"]], "take": s["take"], "mode": "layer", "mark": starters.mark(s["kit"])}]
        out_rooms.append(r)
    data = {"schema": SCHEMA, "version": VERSION, "brand": brand}
    if title:
        data["title"] = title
    data.update({
        "frame": dict(R.FRAME),
        "timing": {"edit": relative(edit_path, Path(out_path).parent), "takes": covered},
        "look": {"preset": look, "seed": seed, **({"environment": starters.LOOK_ENVIRONMENT[look]}
                                                 if look in starters.LOOK_ENVIRONMENT else {})},
        "camera": starters.camera(rig),
        "rooms": out_rooms,
    })
    return data


# ---------------------------------------------------------------- rooms and events

def room_index(data: dict, room_id: str) -> int:
    for i, r in enumerate(data.get("rooms", [])):
        if r.get("id") == room_id:
            return i
    raise AuthorError(f"a cena não tem a sala {room_id!r} (salas: {', '.join(r.get('id', '?') for r in data.get('rooms', []))})")


def _norm(word: str) -> str:
    w = unicodedata.normalize("NFKD", word)
    w = "".join(c for c in w if not unicodedata.combining(c)).lower()
    return re.sub(r"[^0-9a-z-]", "", w).strip("-")


def word_index(text: str, word: str, nth: int | None = None) -> int:
    """Index of `word` among the take text's tokens (the ad's words: adlib.align_text gives one timed word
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


def add_event(data: dict, doc_path: Path, room_id: str, do: str, *, target: str | None = None,
              word: str | None = None, nth: int | None = None, at: float | None = None,
              duration: float | None = None) -> dict:
    """A copy of `data` with one more event in `room_id`: at a word of the room's take (by its text) or at
    `at` seconds from the room start (only for a room without speech)."""
    out = copy.deepcopy(data)
    room = out["rooms"][room_index(out, room_id)]
    if (word is None) == (at is None):
        raise AuthorError("o evento precisa de --word (palavra do take) ou de --at (segundos, sala sem fala)")
    if word is not None:
        take = room.get("take")
        if not take:
            raise AuthorError(f"a sala {room_id!r} não tem take: use --at em segundos")
        edit = load_edit((Path(doc_path).parent / out["timing"]["edit"]).resolve())
        k = edit.take(take)
        if k is None:
            raise AuthorError(f"o edit não tem o take {take!r}")
        text = next(t.get("text", "") for t in read_json(edit.path)["takes"] if t.get("id") == take)
        anchor = {"take": take, "word": word_index(text, word, nth)}
    else:
        anchor = at
    ev = {"at": anchor, "do": do}
    if target is not None:
        ev["target"] = target
    if duration is not None:
        ev["duration"] = duration
    room.setdefault("events", []).append(ev)
    return out


# ---------------------------------------------------------------- set

def _step(node, key: str):
    """One JSON Pointer step; in a list of objects a non-numeric key names an element by id (props,
    lights) or slot (cast)."""
    if isinstance(node, list):
        if key.isdigit():
            return int(key)
        for i, item in enumerate(node):
            if isinstance(item, dict) and key in (item.get("id"), item.get("slot")):
                return i
        raise AuthorError(f"nenhum item com id ou slot {key!r}")
    if isinstance(node, dict):
        return key
    raise AuthorError(f"{key!r}: o caminho atravessa um valor que não é objeto nem lista")


def set_field(data: dict, pointer: str, value=None, *, room: str | None = None, remove: bool = False) -> dict:
    """A copy of `data` with `pointer` (JSON Pointer, e.g. "/size" or "/props/mesa/at") set to `value`
    or removed. With `room` the pointer is inside that room: the change stays in its take, which is
    the rule of «comentário vira revisão». Without it the pointer is global (camera, look...): it
    changes every take, so the CLI asks for --global explicitly."""
    out = copy.deepcopy(data)
    node = out["rooms"][room_index(out, room)] if room is not None else out
    parts = [p.replace("~1", "/").replace("~0", "~") for p in pointer.strip("/").split("/") if p != ""]
    if not parts:
        raise AuthorError("o caminho não pode ser vazio")
    if room is not None and parts[0] == "id":
        raise AuthorError("o id da sala não muda por set (o histórico e as aprovações usam o id)")
    if room is None and parts[0] == "rooms":
        raise AuthorError("para mudar uma sala use --room <id>; o caminho fica dentro da sala")
    for p in parts[:-1]:
        k = _step(node, p)
        try:
            node = node[k]
        except (KeyError, IndexError):
            raise AuthorError(f"{pointer}: {p!r} não existe") from None
    last = _step(node, parts[-1]) if isinstance(node, list) else parts[-1]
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
    return out


# ---------------------------------------------------------------- attach to the ad

def attach(doc_path: Path, edit_path: Path, *, source: str = "SALA", profile: str = "N6") -> tuple[dict, list[str]]:
    """The edit.json with the scene as `sources.<source>` of kind "scene3d" and every take the scene
    covers showing its own place in it (`picture.start` = the take's start in the scene, full frame:
    `frame` scale 1, crop 0). Returns (new edit data, notes). The scene must validate against the
    edit as it is; a previous source of the same id (the F2 hand-declared video) is replaced."""
    doc_path, edit_path = Path(doc_path).resolve(), Path(edit_path).resolve()
    res = validate_document(read_text(doc_path), doc_path=doc_path, edit=load_edit(edit_path))
    if not res.valid:
        raise ValidationFailed("documento de cena", res.issues)
    scene = res.resolved
    edit = read_json(edit_path)
    if edit.get("version") != 2:
        raise AuthorError("a fonte scene3d existe só no edit v2 (migrate_edit.py gera a v2)")
    notes = []
    if (doc_path.parent / read_json(doc_path)["timing"]["edit"]).resolve() != edit_path:
        # allowed (a copy of the workspace), but said: the build times the scene by the edit that shows it
        notes.append(f"o timing.edit da cena aponta para outro arquivo; o build usa {edit_path}")
    sources = edit.setdefault("sources", {})
    if source in sources and sources[source].get("kind") != "scene3d":
        notes.append(f"sources.{source} substituída: era {json.dumps(sources[source], ensure_ascii=False)}")
    sources[source] = {"kind": "scene3d", "document": relative(doc_path, edit_path.parent), "profile": profile}
    starts = {k.id: k.start_frame - scene.scene_start_frame for k in scene.edit.takes if k.id in scene.covered_takes}
    for t in edit.get("takes", []):
        if t.get("id") not in starts:
            continue
        if t.get("source") == source:
            raise AuthorError(f"take {t['id']}: a fonte do som do take não pode ser a sala")
        t["picture"] = {"source": source, "start": round(starts[t["id"]] / scene.fps, 6)}
        fr = dict(t.get("frame") or {})
        fr.update({"scale": 1.0, "cropX": 0, "cropY": 0})
        t["frame"] = fr
    return edit, notes


def check_edit(edit: dict, edit_path: Path) -> None:
    """The ad's own validator on the attached edit (adlib.load_edit), written to a temporary file next
    to the real one so relative paths resolve the same way."""
    from scene3d.person import adlink
    adlib = adlink.adlib()
    tmp = Path(edit_path).with_name(f".{Path(edit_path).stem}.attach-check.json")
    try:
        tmp.write_text(json.dumps(edit, ensure_ascii=False), encoding="utf-8")
        adlib.load_edit(tmp)
    finally:
        tmp.unlink(missing_ok=True)


__all__ = ["AuthorError", "EditError", "add_event", "attach", "check_edit", "checked", "new_document", "parse_room",
           "read_json", "set_field", "word_index"]

"""Authoring of a scene document by the Skill clipforge-scene3d (F5, docs/index.html#cenario-3d-autoria).

The document is data the agent writes (docs/index.html#cenario-3d-regras); these helpers keep it
consistent so that the user never edits JSON by hand:

- new_document: a first document from the edit.json (the time authority), the base rooms
  (scene3d/rooms, with their variants) and the starters (starters.py): rooms bound to takes, timing, look, camera and the person's place for every take
  with a recording;
- ops.py: the edits by id (add, remove with cascade, move, rename, set, test), one by one or as a
  batch that is a single revision; add_event anchors a light event to a WORD OF THE TAKE, found by
  its text (the index the ad's words.json will time), never a second typed by hand;
- set_layer: the person's layer in the edit.json, with the same revisions and difference;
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
from pathlib import Path

from scene3d.validate import registry as R
from scene3d.validate.document import SCHEMA, VERSION, validate_document
from scene3d.validate.edit import EditError, load_edit
from scene3d.validate.issues import ValidationFailed, loads_strict, read_text

from . import starters
from .ops import (AuthorError, add_event, apply_ops, format_room, list_room, room_index, set_field, take_text,
                  word_index)

ROOM_SPEC = re.compile(r"^(?P<id>[^:]+):(?P<kit>[^:]+):(?P<time>[^:]+)$")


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
    speech lasting 1.5 s). "bancada:@minha-sala:R1" names a base room; a kit alone is the base room with
    the kit's own name."""
    m = ROOM_SPEC.match(spec.strip())
    if not m:
        raise AuthorError(f"sala {spec!r}: use id:kit:TAKE, id:@sala-base:TAKE ou SEGUNDOSs no lugar do take "
                          "(ex.: rack:sala-servidor:R1)")
    t = m["time"]
    room = {"id": m["id"], "base": m["kit"].removeprefix("@"), "named": m["kit"].startswith("@")}
    if re.fullmatch(r"\d+(\.\d+)?s", t):
        return {**room, "duration": float(t[:-1])}
    return {**room, "take": t}


def _choices(items: list[str], option: str, bases: dict, has) -> dict[str, dict[str, str]]:
    """{room id: {name: value}} of the repeated "NAME=VALUE" or "ROOM/NAME=VALUE" options. Without the
    room, it goes to every room whose base has that name (`has(base, name)`)."""
    out: dict = {r: {} for r in bases}
    for text in items:
        left, _, value = text.partition("=")
        room, slash, name = left.rpartition("/")
        if not name or not value:
            raise AuthorError(f"{option} {text!r}: use NOME=VALOR ou SALA/NOME=VALOR")
        if slash and room not in bases:
            raise AuthorError(f"{option} {text!r}: a cena não tem a sala {room!r}")
        rooms = [room] if slash else [r for r, b in bases.items() if has(b, name)]
        if not rooms:
            known = "; ".join(f"{r}: {', '.join(b.variants if option == '--variant' else b.places) or 'nada'}" for r, b in bases.items())
            raise AuthorError(f"{option} {text!r}: nenhuma sala-base tem {name!r} ({known})")
        if option == "--hero" and len(rooms) > 1:
            raise AuthorError(f"{option} {text!r}: {', '.join(rooms)} têm esse lugar; diga qual, com SALA/{name}={value}")
        for r in rooms:
            if name in out[r]:
                raise AuthorError(f"{option} {text!r}: {name!r} repetido na sala {r}")
            out[r][name] = value
    return out


def new_document(edit_path: Path, out_path: Path, *, brand: str, look: str, rooms: list[str],
                 cast: dict[str, str] | None = None, rig: str = "static", title: str | None = None,
                 seed: int = starters.SEED, variants: list[str] | None = None, heroes: list[str] | None = None) -> dict:
    """compose_document() without the origin of the rooms."""
    return compose_document(edit_path, out_path, brand=brand, look=look, rooms=rooms, cast=cast, rig=rig, title=title,
                            seed=seed, variants=variants, heroes=heroes)[0]


def compose_document(edit_path: Path, out_path: Path, *, brand: str, look: str, rooms: list[str],
                     cast: dict[str, str] | None = None, rig: str = "static", title: str | None = None,
                     seed: int = starters.SEED, variants: list[str] | None = None,
                     heroes: list[str] | None = None) -> tuple[dict, list[dict]]:
    """(the first document of a piece, where each room came from: base, SHA-256, variants and places).
    `variants` and `heroes` are the command's options ("periodo=noite", "destaque=vintage_electric_kettle").
    `rooms` in scene order (parse_room); `cast` maps a take to the slot of the person filmed in it
    (the take's first layer with a matte in the edit is their image)."""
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
    from scene3d import rooms as room_bases            # it validates with the document and applies with ops.py
    bases = {}
    for s in specs:
        if s["id"] in bases:
            raise AuthorError(f"sala repetida: {s['id']}")
        if not s["named"] and s["base"] not in room_bases.names():
            raise AuthorError(f"o kit {s['base']!r} não tem sala inicial; há: {', '.join(room_bases.names())}")
        base = bases[s["id"]] = room_bases.load(s["base"])
        if base.data.get("brand", brand) != brand:
            raise AuthorError(f"a sala-base {base.id} é da marca {base.data['brand']}, e o documento é de {brand}")
    options = _choices(variants or [], "--variant", bases, lambda b, n: n in b.variants)
    objects = _choices(heroes or [], "--hero", bases, lambda b, n: n in b.places)
    out_rooms, origins = [], []
    for s in specs:
        room_base = bases[s["id"]]
        base, mark = room_bases.resolve(room_base, options[s["id"]], objects[s["id"]])
        origins.append({"room": s["id"], "base": room_base.id, "sha256": room_base.sha256,
                        "variants": dict(sorted(options[s["id"]].items())), "places": objects[s["id"]]})
        r = {"id": s["id"], "kit": room_base.data["kit"]}
        r["size"] = base.pop("size")
        if "take" in s:
            r["take"] = s["take"]
        else:
            r["duration"] = s["duration"]
        r.update(base)
        if s.get("take") in cast:
            r["cast"] = [{"slot": cast[s["take"]], "take": s["take"], "mode": "layer", "mark": mark,
                          "relight": True}]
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
    return data, origins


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


# ---------------------------------------------------------------- the person's layer in the edit

LAYER_FIELDS = ("source", "start", "matte", "warmup", "scale", "x", "y", "feather", "alpha")


def set_layer(edit: dict, take_id: str, changes: dict, *, index: int | None = None, add: bool = False,
              unset: tuple = ()) -> dict:
    """A copy of the edit with one layer of a take (`takes[].layers`, clipforge.vertical-ad-edit v2)
    changed, or added. Without `index` it is the person's layer: the only one with a matte (or the only
    layer). Only the contract's own fields; the values are checked by the ad's validator (check_edit)."""
    if edit.get("version") != 2:
        raise AuthorError("takes[].layers existe só no edit v2 (migrate_edit.py gera a v2)")
    unknown = sorted((set(changes) | set(unset)) - set(LAYER_FIELDS))
    if unknown:
        raise AuthorError(f"campo de camada desconhecido: {', '.join(unknown)} (existem: {', '.join(LAYER_FIELDS)})")
    if not changes and not unset:
        raise AuthorError("diga o que muda na camada")
    if set(changes) & set(unset):
        raise AuthorError("o mesmo campo em --unset e com valor novo")
    out = copy.deepcopy(edit)
    take = next((t for t in out.get("takes", []) if t.get("id") == take_id), None)
    if take is None:
        raise AuthorError(f"o edit não tem o take {take_id!r} (takes: {', '.join(str(t.get('id')) for t in out.get('takes', []))})")
    layers = take.get("layers") or []
    if add:
        if index is not None or unset:
            raise AuthorError("a camada nova entra no fim da lista: sem --index nem --unset")
        if "source" not in changes:
            raise AuthorError("camada nova precisa de source (uma fonte declarada em sources)")
        take["layers"] = [*layers, {k: changes[k] for k in LAYER_FIELDS if k in changes}]
        return out
    if index is None:
        hits = [i for i, ly in enumerate(layers) if "matte" in ly] or list(range(len(layers)))
        if len(hits) != 1:
            listing = "; ".join(f"{i}: {ly.get('source')}{' com matte' if 'matte' in ly else ''}" for i, ly in enumerate(layers))
            raise AuthorError(f"o take {take_id} tem {len(hits)} camadas possíveis ({listing or 'nenhuma camada'}): "
                              + ("escolha com --index" if hits else "crie uma com --add"))
        index = hits[0]
    if not 0 <= index < len(layers):
        raise AuthorError(f"o take {take_id} tem {len(layers)} camada(s); --index {index} não existe")
    for k in unset:
        if k not in layers[index]:
            raise AuthorError(f"a camada {index} do take {take_id} não tem {k!r}")
        del layers[index][k]
    layers[index].update(changes)
    return out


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


__all__ = ["AuthorError", "EditError", "add_event", "apply_ops", "attach", "check_edit", "checked", "format_room",
           "list_room", "new_document", "parse_room", "read_json", "room_index", "set_field", "set_layer", "take_text",
           "word_index"]

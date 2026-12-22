"""The current hashes of each room of a scene: what an approval binds (contract.py).

`takeHash` is computed exactly as the render command computes it for the builder input: the
room's take hash (scene3d/validate/resolve.py) with the recorded person's material when the take
has a recording (scene3d/person/footage.py). `editTake` hashes the take object of the edit.json,
plus the contact shadow of the document when it is on: the ad draws it over the room, so it is not in the
take hash, and turning it on after an approval changes what was approved.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

from scene3d.validate import moves
from scene3d.validate.document import validate_file
from scene3d.validate.edit import EditError, load_edit, load_words
from scene3d.validate.issues import ValidationFailed, canonical_json, loads_strict, read_text
from scene3d.validate.resolve import take_hash


def edit_take_hash(edit_path: Path, take_id: str | None, room: dict | None = None) -> str:
    """SHA-256 of the canonical JSON of the take object as written in the edit (null for a room
    without speech). Any change of the take in the edit (times, text, caption, layers) changes it.
    `room` is the room of the document: without a contact shadow or `relight` it changes nothing, and the approvals
    given before the field existed keep holding."""
    obj = None
    if take_id is not None:
        data = loads_strict(read_text(Path(edit_path)))
        obj = next((t for t in data.get("takes", []) if isinstance(t, dict) and t.get("id") == take_id), None)
        if obj is None:
            raise ValueError(f"o edit não tem o take {take_id}")
    contact = [p.get("contactShadow", False) for p in (room or {}).get("cast", [])]
    if any(contact):
        obj = {"take": obj, "contactShadow": contact}
    # the person darkens with the room (docs/index.html#cenario-3d-luz-pessoa): another picture, same room
    relight = [p.get("relight", False) for p in (room or {}).get("cast", [])]
    if any(relight):
        obj = {"take": obj, "relight": relight}
    return hashlib.sha256(canonical_json(obj)).hexdigest()


def current(document: Path, *, words: Path | None = None, edit: Path | None = None, matte: dict | None = None,
            library=None) -> dict:
    """{room id: {"room", "take", "takeHash", "editTake"}} in scene order."""
    ed = None
    if edit is not None:
        try:
            ed = load_edit(Path(edit).resolve())
        except EditError as e:
            raise ValueError(f"edit.json inválido: {e}") from None
    res = validate_file(Path(document), edit=ed, library=library)
    if not res.valid:
        raise ValidationFailed("documento de cena", res.issues)
    scene = res.resolved
    w = load_words(Path(words), scene.edit) if words is not None else None
    people: dict = {}
    if moves.holds_layer(scene.data["camera"]):
        from scene3d.person.footage import materials_by_room
        people, _ = materials_by_room(scene, matte)
    from scene3d.render.screens import materials
    screens = materials(scene, Path(document))
    out = {}
    for r in scene.rooms:
        out[r.id] = {"room": r.id, "take": r.take, "takeHash": take_hash(
            scene, r, w, people.get(r.id), [m for m, _ in screens.get(r.id, [])]),
                     "editTake": edit_take_hash(scene.edit.path, r.take, r.data)}
    return out


def from_render_input(data: dict) -> dict:
    """The same, from a builder input (the render command's own hashes, used by the N7 gate)."""
    rooms = {r["id"]: r for r in loads_strict(read_text(Path(data["document"]["path"])))["rooms"]}
    return {r["id"]: {"room": r["id"], "take": r["take"], "takeHash": r["takeHash"],
                      "editTake": edit_take_hash(Path(data["edit"]["path"]), r["take"], rooms.get(r["id"]))}
            for r in data["rooms"]}

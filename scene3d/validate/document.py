"""Validator of `clipforge.scene3d-document` v1 (docs/index.html#cenario-3d-documento).

The scene document is data written by the author (Claude, through the future Skill) and read by
the `bpy` builder; it is never code (section 4). Everything here blocks the render when wrong:

- closed schema: an unknown field is an error at its JSON Pointer, never ignored (fields.py);
- references: brand, kit, look, light preset, asset (and its kind), take of the edit.json and word
  index of that take;
- licence: every asset used has a licence in catalog.ACCEPTED_LICENSES (CC0, and CC BY with its credit);
- time: a room bound to a take lasts that take (the edit is the authority, section 5); only a
  room without speech carries `duration`; the rooms add up to the covered takes within one frame,
  and a room bound to a take starts where that take starts (timing.py);
- video memory: the 2k-equivalent textures and the triangles of each room stay within
  registry.ROOM_BUDGET (error above `error`, warning above `warning`) (assets.py).

There is no render engine in the document: the engine belongs to the render profile. The coordinates
and what a valid document becomes are in scene.py; each part of a room has its own file (room.py).
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from scene3d.library.catalog import Library, LibraryError, load_library
from . import front, moves
from . import registry as R
from .assets import asset_ref
from .camera import check_camera, check_dolly_path
from .edit import EditInfo
from .fields import Checker, is_integer
from .issues import Issues, StrictJsonError, loads_strict, pointer, read_text
from .room import RoomContext, check_room
from .scene import ResolvedRoom, ResolvedScene
from .timing import check_timing, lay_rooms

SCHEMA = "clipforge.scene3d-document"
VERSION = 1

_TOP = {"schema", "version", "brand", "title", "frame", "timing", "look", "camera", "rooms"}
_TOP_REQUIRED = {"schema", "version", "brand", "frame", "timing", "look", "camera", "rooms"}


@dataclass
class DocumentResult:
    issues: list
    resolved: ResolvedScene | None

    @property
    def valid(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)


def validate_document(source, *, doc_path: Path | None = None, edit: EditInfo | None = None,
                      library: Library | None = None) -> DocumentResult:
    """Validate a scene document given as JSON text, bytes or an already parsed object.

    `edit` and `library` may be passed by the caller (tests, render-input builder); otherwise the
    edit comes from `timing.edit` relative to `doc_path`'s folder and the library is the
    repository catalog. Returns every issue found (not only the first)."""
    c = Checker()
    if isinstance(source, (bytes, bytearray)):
        source = bytes(source).decode("utf-8-sig")
    if isinstance(source, str):
        try:
            source = loads_strict(source)
        except StrictJsonError as e:
            c.iss.error(e.code, "", str(e))
            return DocumentResult(c.iss.items, None)
    return DocumentResult(c.iss.items, _resolve(c, source, doc_path, edit, library))


def _resolve(c: Checker, data, doc_path: Path | None, edit: EditInfo | None, library: Library | None) -> ResolvedScene | None:
    """The scene of a parsed document, or None with the reasons in `c`. The rooms are only laid in time when
    every field is right, and the rules of the whole scene only run on a scene laid in time."""
    iss = c.iss
    if not _check_header(c, data):
        return None
    if library is None:
        try:
            library = load_library()
        except LibraryError as e:
            iss.error("library.invalid", "", str(e))
            return None
    time = check_timing(c, data, edit, doc_path)
    environment = _check_look(c, library, data)
    check_camera(c, data)
    rooms = _check_rooms(c, RoomContext(library, time, environment), data)
    if not iss.ok or time.edit is None or len(rooms) != len(data["rooms"]):
        return None
    total = lay_rooms(iss, rooms, time)
    if not iss.ok:
        return None
    scene = ResolvedScene(data=data, fps=time.edit.fps, total_frames=total, covered_takes=list(time.covered),
                          scene_start_frame=time.edit.take(time.covered[0]).start_frame, rooms=rooms,
                          edit=time.edit, library=library)
    if not (check_dolly_path(iss, scene)
            and moves.check_rooms(iss, data["camera"], [(r.index, r.id, r.data["size"]) for r in rooms])
            and _check_brand_text(iss, scene) and front.check_scene(iss, scene)):
        return None
    _warn_boxes(iss, scene)
    _warn_credit(iss, scene)
    return scene


def _check_header(c: Checker, data) -> bool:
    """The closed top level, the version, the brand, the title and the fixed frame. False when nothing else
    of the document can be read: it is not an object, or it is of another contract or version."""
    iss = c.iss
    if not c.fields(data, _TOP, _TOP_REQUIRED, ""):
        return False
    if data.get("schema") != SCHEMA and "schema" in data:
        iss.error("schema.mismatch", "/schema", f"precisa ser {SCHEMA!r}")
        return False
    if "version" in data and (not is_integer(data["version"]) or data["version"] != VERSION):
        iss.error("version.unsupported", "/version", f"versão suportada: {VERSION}")
        return False
    c.enum(data, "brand", "", R.BRANDS, code="ref.brand_unknown")
    if "title" in data and (not isinstance(data["title"], str) or len(data["title"]) > 200):
        iss.error("type.invalid", "/title", "texto de até 200 caracteres")
    # frame: fixed 1080x1920 at 30 fps (decision of 16/12/2026)
    frame = data.get("frame")
    if "frame" in data and c.fields(frame, set(R.FRAME), set(R.FRAME), "/frame"):
        for k, want in R.FRAME.items():
            if k in frame and (not is_integer(frame[k]) or frame[k] != want):
                iss.error("value.invalid", pointer("frame", k), f"o quadro é fixo em 1080x1920 a 30 fps ({k} = {want})")
    return True


def _check_look(c: Checker, library: Library, data: dict) -> str | None:
    """`look`; returns the asset of its environment."""
    look = data.get("look")
    if "look" not in data or not c.fields(look, {"preset", "seed", "environment"}, {"preset", "seed"}, "/look"):
        return None
    c.enum(look, "preset", "/look", R.LOOKS, code="ref.look_unknown")
    c.number(look, "seed", "/look", 0, R.SEED_MAX, integer=True)
    return asset_ref(c, library, look["environment"], "/look/environment", "hdri") if "environment" in look else None


def _check_rooms(c: Checker, scene: RoomContext, data: dict) -> list[ResolvedRoom]:
    """The rooms with nothing wrong in them."""
    if "rooms" not in data:
        return []
    raw = data["rooms"]
    if not isinstance(raw, list) or not raw:
        c.iss.error("type.invalid", "/rooms", "lista não vazia de salas")
        return []
    if len(raw) > R.MAX_ROOMS:
        c.iss.error("value.out_of_range", "/rooms", f"no máximo {R.MAX_ROOMS} salas")
    rooms = [check_room(c, scene, room, i) for i, room in enumerate(raw)]
    return [r for r in rooms if r is not None]


# ---------------------------------------------------------------- rules of the whole scene

def _warn_credit(iss: Issues, scene: ResolvedScene) -> None:
    """A CC BY asset in the scene: a warning, never an error, because the user's rule for new scenes is CC0 or
    an object of ours and the scenes made before it stay valid (docs/index.html#cenario-3d-catalogo)."""
    from scene3d.library.credits import CREDIT_MESSAGE, credit_uses
    for path, _, _, asset in credit_uses(scene):
        iss.warning("asset.credit_required", path, f"{asset.id!r} ({asset.license_id}): {CREDIT_MESSAGE}")


def _warn_boxes(iss: Issues, scene: ResolvedScene) -> None:
    """The box of every prop against the room, the other props and the person (scene3d.lint.collision,
    docs/index.html#cenario-3d-lint). Warnings, never errors: `at` is the only position the contract
    refuses, a box is not the object, and crossing a wall outside the frame is a legitimate choice."""
    from scene3d.lint import collision, dolly          # lazy: scene3d.lint imports this package
    paths = dolly.scene_paths(scene)
    for room in scene.rooms:
        for f in collision.room_findings(scene, room, paths):
            iss.warning(f.code, pointer("rooms", f.room_index, "props", f.prop_index),
                        f"{f.prop!r}: {collision.MESSAGES[f.code]} ({f.detail})")


def _check_brand_text(iss: Issues, scene: ResolvedScene) -> bool:
    """Hard rule of the module (no legible third-party brand, docs/index.html#cenario-3d-regras): a
    catalog model whose `text` is a brand never shows its largest glyph above
    registry.TEXT_MAX_GLYPH_PX in any frame (scene3d.lint.text). Other text is the N0 lint's
    warning. The fix is the author's: move the prop away, turn it or drop it."""
    from scene3d.lint import text          # lazy: scene3d.lint imports this package
    ok = True
    for run in text.text_runs(scene):
        if not run.brand:
            continue
        ok = False
        iss.error("prop.brand_legible", pointer("rooms", run.room_index, "props", run.prop_index),
                  f"{run.prop!r} ({run.asset}) tem marca de terceiros e a maior letra chega a {run.px:.2f} px "
                  f"nos quadros {run.first}-{run.last} da cena (limite {R.TEXT_MAX_GLYPH_PX:g} px): afaste o "
                  "objeto da câmera, gire o lado do texto para longe ou tire-o da sala"
                  + ("" if run.faced else f"; {text.ROTATION_IGNORED}"))
    return ok


def validate_file(path: Path, *, edit: EditInfo | None = None, library: Library | None = None) -> DocumentResult:
    path = Path(path)
    try:
        text = read_text(path)
    except OSError as e:
        iss = Issues()
        iss.error("document.unreadable", "", f"não foi possível ler {path}: {e}")
        return DocumentResult(iss.items, None)
    return validate_document(text, doc_path=path, edit=edit, library=library)

"""Validator of `clipforge.scene3d-document` v1 (docs/index.html#cenario-3d-documento).

The scene document is data written by the author (Claude, through the future Skill) and read by
the `bpy` builder; it is never code (section 4). Everything here blocks the render when wrong:

- closed schema: an unknown field is an error at its JSON Pointer, never ignored;
- references: brand, kit, look, light preset, asset (and its kind), take of the edit.json and word
  index of that take;
- licence: every asset used has a licence in catalog.ACCEPTED_LICENSES (CC0, and CC BY with its credit);
- time: a room bound to a take lasts that take (the edit is the authority, section 5); only a
  room without speech carries `duration`; the rooms add up to the covered takes within one frame,
  and a room bound to a take starts where that take starts;
- video memory: the 2k-equivalent textures and the triangles of each room stay within
  registry.ROOM_BUDGET (error above `error`, warning above `warning`).

There is no render engine in the document: the engine belongs to the render profile.

Coordinates (metres, Y up): x to the right, y up from the floor, z towards
the camera. A room spans x in [-width/2, width/2], y in [0, height], z in [-depth, 0]; z = 0 is
its open fourth wall. Props, lights and cast marks are in the room's own frame.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path, PureWindowsPath, PurePosixPath

from scene3d.library.catalog import Library, LibraryError, license_message, load_library
from scene3d.library.imagesize import TEXTURE_2K_PIXELS
from . import front, moves, parametric, screen
from . import registry as R
from .edit import EditError, EditInfo, load_edit
from .issues import Issues, StrictJsonError, loads_strict, pointer, read_text

SCHEMA = "clipforge.scene3d-document"
VERSION = 1

_TOP = {"schema", "version", "brand", "title", "frame", "timing", "look", "camera", "rooms"}
_TOP_REQUIRED = {"schema", "version", "brand", "frame", "timing", "look", "camera", "rooms"}
_ROOM = {"id", "kit", "seed", "size", "take", "duration", "surfaces", "props", "lights", "events", "cast"}
_ROOM_REQUIRED = {"id", "kit", "size"}
_PROP = {"id", "asset", "procedural", "at", "rotation", "scale", "parent", "slot", "screen", "dims", "surface",
         "front"}
_LIGHT = {"id", "preset", "at"}
_EVENT = {"at", "do", "target", "duration"}
_CAST = {"slot", "take", "mode", "mark", "height", "contactShadow", "relight", "recordedWidth"}

ID_RE = re.compile(R.ID_PATTERN)
SLOT_RE = re.compile(R.SLOT_PATTERN)
ASSET_RE = re.compile(R.ASSET_ID_PATTERN)


# ---------------------------------------------------------------- resolved scene

@dataclass
class ResolvedEvent:
    index: int
    do: str
    target: str | None
    seconds: float | None          # relative to the room start, when given in seconds
    word: tuple[str, int] | None   # (take, word index), when anchored to a word
    duration: float | None


@dataclass
class ResolvedRoom:
    index: int
    id: str
    take: str | None
    start_frame: int               # relative to the scene start (first covered take)
    frames: int
    events: list[ResolvedEvent] = field(default_factory=list)
    assets: list[str] = field(default_factory=list)
    budget: dict = field(default_factory=dict)    # {"texture2k", "triangles"} (registry.ROOM_BUDGET)
    data: dict = field(default_factory=dict)

    @property
    def end_frame(self) -> int:
        return self.start_frame + self.frames


@dataclass
class ResolvedScene:
    data: dict
    fps: int
    total_frames: int
    covered_takes: list[str]
    scene_start_frame: int          # output frame of the ad where the scene starts
    rooms: list[ResolvedRoom]
    edit: EditInfo
    library: Library

    def room_of_take(self, take_id: str) -> ResolvedRoom | None:
        return next((r for r in self.rooms if r.take == take_id), None)


@dataclass
class DocumentResult:
    issues: list
    resolved: ResolvedScene | None

    @property
    def valid(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)


# ---------------------------------------------------------------- small checks

def _is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


class _Checker:
    def __init__(self):
        self.iss = Issues()

    def fields(self, obj, allowed, required, path) -> bool:
        if not isinstance(obj, dict):
            self.iss.error("type.invalid", path, "precisa ser objeto")
            return False
        for k in obj:
            if k not in allowed:
                self.iss.error("field.unknown", path + pointer(k), f"campo desconhecido {k!r}")
        for k in sorted(required):
            if k not in obj:
                self.iss.error("field.required", path + pointer(k), f"campo obrigatório {k!r}")
        return True

    def number(self, obj, key, path, lo, hi, required=True, integer=False) -> float | None:
        if key not in obj:
            return None
        v = obj[key]
        p = path + pointer(key)
        if not (_is_int(v) if integer else _is_num(v)):
            self.iss.error("type.invalid", p, "precisa ser inteiro" if integer else "precisa ser número")
            return None
        if v < lo or v > hi:
            self.iss.error("value.out_of_range", p, f"fora da faixa [{lo}, {hi}]: {v}")
            return None
        return float(v) if not integer else v

    def vec3(self, obj, key, path) -> list[float] | None:
        if key not in obj:
            return None
        v = obj[key]
        p = path + pointer(key)
        if not (isinstance(v, list) and len(v) == 3 and all(_is_num(x) for x in v)):
            self.iss.error("type.invalid", p, "precisa ser [x, y, z] em metros")
            return None
        return [float(x) for x in v]

    def enum(self, obj, key, path, allowed, code="value.invalid") -> str | None:
        if key not in obj:
            return None
        v = obj[key]
        if v not in allowed or not isinstance(v, str):
            self.iss.error(code, path + pointer(key), f"{v!r} não é um de: {', '.join(allowed)}")
            return None
        return v


def inside_room(p: list[float], size: list[float], eps: float = 1e-6) -> bool:
    w, d, h = size
    return (-w / 2 - eps <= p[0] <= w / 2 + eps and -eps <= p[1] <= h + eps and -d - eps <= p[2] <= eps)


def _edit_relative_path(v) -> bool:
    if not isinstance(v, str) or not v.endswith(".json"):
        return False
    return not (PureWindowsPath(v).is_absolute() or PurePosixPath(v).is_absolute() or PureWindowsPath(v).drive)


# ---------------------------------------------------------------- validator

def validate_document(source, *, doc_path: Path | None = None, edit: EditInfo | None = None,
                      library: Library | None = None) -> DocumentResult:
    """Validate a scene document given as JSON text, bytes or an already parsed object.

    `edit` and `library` may be passed by the caller (tests, render-input builder); otherwise the
    edit comes from `timing.edit` relative to `doc_path`'s folder and the library is the
    repository catalog. Returns every issue found (not only the first)."""
    c = _Checker()
    iss = c.iss
    if isinstance(source, (bytes, bytearray)):
        source = bytes(source).decode("utf-8-sig")
    if isinstance(source, str):
        try:
            data = loads_strict(source)
        except StrictJsonError as e:
            iss.error(e.code, "", str(e))
            return DocumentResult(iss.items, None)
    else:
        data = source

    if not c.fields(data, _TOP, _TOP_REQUIRED, ""):
        return DocumentResult(iss.items, None)
    if data.get("schema") != SCHEMA and "schema" in data:
        iss.error("schema.mismatch", "/schema", f"precisa ser {SCHEMA!r}")
        return DocumentResult(iss.items, None)
    if "version" in data and (not _is_int(data["version"]) or data["version"] != VERSION):
        iss.error("version.unsupported", "/version", f"versão suportada: {VERSION}")
        return DocumentResult(iss.items, None)
    if "brand" in data:
        c.enum(data, "brand", "", R.BRANDS, code="ref.brand_unknown")
    if "title" in data and (not isinstance(data["title"], str) or len(data["title"]) > 200):
        iss.error("type.invalid", "/title", "texto de até 200 caracteres")

    # frame: fixed 1080x1920 at 30 fps (decision of 16/12/2026)
    frame = data.get("frame")
    if "frame" in data and c.fields(frame, {"width", "height", "fps"}, {"width", "height", "fps"}, "/frame"):
        for k, want in R.FRAME.items():
            if k in frame and (not _is_int(frame[k]) or frame[k] != want):
                iss.error("value.invalid", pointer("frame", k), f"o quadro é fixo em 1080x1920 a 30 fps ({k} = {want})")

    # library
    if library is None:
        try:
            library = load_library()
        except LibraryError as e:
            iss.error("library.invalid", "", str(e))
            return DocumentResult(iss.items, None)

    # timing and the edit
    timing = data.get("timing")
    covered: list = []
    if "timing" in data and c.fields(timing, {"edit", "takes"}, {"edit"}, "/timing"):
        if "edit" in timing and not _edit_relative_path(timing["edit"]):
            iss.error("value.invalid", "/timing/edit", "caminho relativo de um .json (o edit.json do anúncio)")
        elif edit is None and "edit" in timing:
            if doc_path is None:
                iss.error("edit.unreadable", "/timing/edit", "sem o caminho do documento, o edit.json não pode ser lido")
            else:
                try:
                    edit = load_edit((Path(doc_path).parent / timing["edit"]).resolve())
                except EditError as e:
                    iss.error("edit.invalid", "/timing/edit", f"edit.json inválido: {e}")
        if edit is not None and edit.fps != R.FRAME["fps"]:
            iss.error("edit.invalid", "/timing/edit", f"o edit roda a {edit.fps} fps; o cenário é a {R.FRAME['fps']} fps")
        if edit is not None:
            covered = [k.id for k in edit.takes]
            if "takes" in timing:
                tk = timing["takes"]
                if not (isinstance(tk, list) and tk and all(isinstance(x, str) for x in tk)):
                    iss.error("type.invalid", "/timing/takes", "lista não vazia de ids de take")
                else:
                    unknown = [x for x in tk if edit.take(x) is None]
                    for j, x in enumerate(tk):
                        if x in unknown:
                            iss.error("ref.take_unknown", pointer("timing", "takes", j), f"o edit não tem o take {x!r}")
                    if not unknown:
                        idx = [edit.take(x).index for x in tk]
                        if idx != list(range(idx[0], idx[0] + len(idx))):
                            iss.error("timing.takes_not_contiguous", "/timing/takes",
                                      "os takes cobertos precisam ser seguidos e na ordem do edit")
                        else:
                            covered = list(tk)

    # look
    look = data.get("look")
    env_asset = None
    if "look" in data and c.fields(look, {"preset", "seed", "environment"}, {"preset", "seed"}, "/look"):
        c.enum(look, "preset", "/look", R.LOOKS, code="ref.look_unknown")
        c.number(look, "seed", "/look", 0, R.SEED_MAX, integer=True)
        if "environment" in look:
            env_asset = _asset_ref(c, library, look["environment"], "/look/environment", "hdri")

    # camera
    camera = data.get("camera")
    if "camera" in data and isinstance(camera, dict):
        rig = camera.get("rig")
        if rig not in R.RIGS:
            if "rig" not in camera:
                iss.error("field.required", "/camera/rig", "campo obrigatório 'rig'")
            else:
                iss.error("ref.rig_unknown", "/camera/rig", f"{rig!r} não é um de: {', '.join(R.RIGS)}")
        else:
            spec = R.RIGS[rig]
            c.fields(camera, {"rig", *spec["required"], *spec["optional"]}, set(spec["required"]), "/camera")
            if not spec["available"]:
                # A registered rig whose builder and lint do not exist yet (registry.RIGS): refused here,
                # before any input or queue turn, with the same code the builder uses (builder/run.py).
                # Every rig is available since F3; the check stays for the next rigs (docs/pendencias.md) and is
                # covered by a unit test with a registered rig, since no fixture can name one today.
                ready = ", ".join(r for r, sp in R.RIGS.items() if sp["available"])
                iss.error("camera.rig_not_available", "/camera/rig",
                          f"o rig {rig!r} entra na {spec.get('phase', 'próxima fase')} e ainda não tem construtor "
                          f"nem lint; use um de: {ready}")
            c.number(camera, "height", "/camera", *R.CAMERA_HEIGHT_RANGE_M)
            c.number(camera, "focal", "/camera", *R.FOCAL_RANGE_MM)
            c.number(camera, "distance", "/camera", *R.CAMERA_DISTANCE_RANGE_M)
            c.number(camera, "x", "/camera", -20.0, 20.0)
            c.number(camera, "tilt", "/camera", *R.CAMERA_TILT_RANGE_DEG)
            c.enum(camera, "speed", "/camera", R.CAMERA_SPEEDS)
            c.enum(camera, "hiddenCut", "/camera", R.HIDDEN_CUTS)
            if rig == "dolly-lateral":
                # F3: the dolly camera stands outside the rooms, in front of their open fourth
                # walls, so the partition can come forward and end in the pillar (scene3d.lint.dolly)
                d = camera.get("distance")
                if _is_num(d) and R.CAMERA_DISTANCE_RANGE_M[0] <= d < R.DOLLY["minDistance"]:
                    iss.error("value.out_of_range", "/camera/distance",
                              f"no deslize lateral a câmera fica fora das salas: distance >= {R.DOLLY['minDistance']} m")
                c.number(camera, "inset", "/camera", *R.DOLLY["insetRange"])
                c.number(camera, "pillarWidth", "/camera", *R.DOLLY["pillarWidthRange"])
            moves.check_fields(c, camera)
    elif "camera" in data:
        iss.error("type.invalid", "/camera", "precisa ser objeto")

    # rooms
    rooms_raw = data.get("rooms")
    resolved_rooms: list[ResolvedRoom] = []
    if "rooms" in data:
        if not isinstance(rooms_raw, list) or not rooms_raw:
            iss.error("type.invalid", "/rooms", "lista não vazia de salas")
            rooms_raw = []
        elif len(rooms_raw) > R.MAX_ROOMS:
            iss.error("value.out_of_range", "/rooms", f"no máximo {R.MAX_ROOMS} salas")
        room_ids: set = set()
        bound_takes: dict = {}
        for i, room in enumerate(rooms_raw if isinstance(rooms_raw, list) else []):
            rr = _room(c, library, edit, covered, room, i, room_ids, bound_takes, env_asset)
            if rr is not None:
                resolved_rooms.append(rr)

    if not iss.ok or edit is None or len(resolved_rooms) != len(rooms_raw or []):
        return DocumentResult(iss.items, None)

    # ---- time: rooms laid one after the other from the first covered take
    covered_takes = [edit.take(x) for x in covered]
    t = 0
    for r in resolved_rooms:
        r.start_frame = t
        t += r.frames
    offsets = {}
    acc = 0
    for k in covered_takes:
        offsets[k.id] = acc
        acc += k.frames
    for r in resolved_rooms:
        if r.take is not None and abs(r.start_frame - offsets[r.take]) > 1:
            iss.error("timing.room_misaligned", pointer("rooms", r.index),
                      f"a sala {r.id!r} começa no quadro {r.start_frame} da cena, mas o take {r.take} "
                      f"começa no quadro {offsets[r.take]}: confira a ordem e as salas sem fala")
    if abs(t - acc) > 1:
        iss.error("timing.total_mismatch", "/rooms",
                  f"as salas somam {t} quadros ({t / edit.fps:.3f} s) e os takes cobertos "
                  f"({', '.join(covered)}) somam {acc} ({acc / edit.fps:.3f} s); tolerância de 1 quadro")
    if not iss.ok:
        return DocumentResult(iss.items, None)
    scene = ResolvedScene(data=data, fps=edit.fps, total_frames=t, covered_takes=list(covered),
                          scene_start_frame=covered_takes[0].start_frame, rooms=resolved_rooms,
                          edit=edit, library=library)
    if data["camera"]["rig"] == "dolly-lateral" and not _check_dolly(iss, scene):
        return DocumentResult(iss.items, None)
    if not moves.check_rooms(iss, data["camera"], [(r.index, r.id, r.data["size"]) for r in scene.rooms]):
        return DocumentResult(iss.items, None)
    if not _check_brand_text(iss, scene):
        return DocumentResult(iss.items, None)
    if not front.check_scene(iss, scene):
        return DocumentResult(iss.items, None)
    _warn_boxes(iss, scene)
    _warn_credit(iss, scene)
    return DocumentResult(iss.items, scene)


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
    from scene3d.lint import collision, dolly          # lazy: scene3d.lint imports this module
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
    from scene3d.lint import text          # lazy: scene3d.lint imports this module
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


def _check_dolly(iss: Issues, scene: ResolvedScene) -> bool:
    """Hard rules of the lateral dolly (F3, docs/index.html#cenario-3d-pilastra), on the projection of every frame:

    - more than one room needs the pillar: without it, the frames near a cut would show the
      neighbour room, which neither the render (one room per Blender session) nor the take hash
      covers (scene3d.lint.dolly);
    - the camera path of a room must move left to right (a room narrower than twice the inset
      has no path);
    - the pillar covers every cut for at least registry.PILLAR_MIN_COVER_FRAMES frames in a row,
      with registry.PILLAR_MIN_SIDE_FRAMES on each side of it (numbers and reason in the registry).
    Never repaired: the message says what to change (pillarWidth, the room width or the take)."""
    from scene3d.lint import dolly        # lazy: scene3d.lint imports this module
    camera = scene.data["camera"]
    paths = dolly.layout(camera, [(r.id, r.data["size"], r.frames) for r in scene.rooms])
    if len(paths) > 1 and camera.get("hiddenCut") != "pillar":
        iss.error("camera.hidden_cut_required", "/camera/hiddenCut",
                  "várias salas no deslize precisam da pilastra (hiddenCut: pillar): sem ela os quadros "
                  "perto do corte mostrariam a sala vizinha, que o render do take não monta")
        return False
    ok = True
    for pth, r in zip(paths, scene.rooms):
        if pth.x1 <= pth.x0:
            iss.error("camera.path_invalid", pointer("rooms", r.index, "size"),
                      f"a sala {r.id!r} tem {pth.size[0]:g} m de largura: com inset de "
                      f"{dolly.params(camera)['inset']:g} m o deslize não anda (diminua camera.inset)")
            ok = False
    if not ok:
        return False
    for cut in dolly.cuts(camera, paths):
        if (cut.cover >= R.PILLAR_MIN_COVER_FRAMES and cut.cover_before >= R.PILLAR_MIN_SIDE_FRAMES
                and cut.cover_after >= R.PILLAR_MIN_SIDE_FRAMES):
            continue
        fps = scene.fps
        iss.error("camera.pillar_short", pointer("rooms", cut.index + 1),
                  f"a pilastra entre {cut.left!r} e {cut.right!r} cobre {cut.cover_before} quadro(s) antes do "
                  f"corte e {cut.cover_after} depois; a regra pede {R.PILLAR_MIN_COVER_FRAMES} seguidos, "
                  f"{R.PILLAR_MIN_SIDE_FRAMES} de cada lado (câmera a {cut.speed_before * fps:.2f} e "
                  f"{cut.speed_after * fps:.2f} m/s). Alargue camera.pillarWidth, estreite as salas ou "
                  "alongue os takes")
        ok = False
    return ok


def _asset_ref(c: _Checker, library: Library, aid, path: str, kind: str | tuple) -> str | None:
    kinds = (kind,) if isinstance(kind, str) else kind
    if not isinstance(aid, str) or not ASSET_RE.match(aid):
        c.iss.error("id.invalid", path, "id de asset inválido")
        return None
    asset = library.get(aid)
    if asset is None:
        c.iss.error("ref.asset_unknown", path, f"o catálogo não tem o asset {aid!r}")
        return None
    if asset.kind not in kinds:
        c.iss.error("asset.kind_mismatch", path, f"{aid!r} é {asset.kind}; aqui vale {' ou '.join(kinds)}")
        return None
    if not asset.license_accepted:
        c.iss.error("asset.license_not_accepted", path, license_message(aid, asset.license_id))
        return None
    return aid


def _room(c: _Checker, library: Library, edit: EditInfo | None, covered: list, room, i: int,
          room_ids: set, bound_takes: dict, env_asset: str | None) -> ResolvedRoom | None:
    iss = c.iss
    p = pointer("rooms", i)
    n_before = len(iss.errors)
    if not c.fields(room, _ROOM, _ROOM_REQUIRED, p):
        return None
    rid = room.get("id")
    if not isinstance(rid, str) or not ID_RE.match(rid):
        iss.error("id.invalid", p + "/id", "id de sala: minúsculas, dígitos e '-', até 32")
    elif rid in room_ids:
        iss.error("id.duplicate", p + "/id", f"sala repetida {rid!r}")
    else:
        room_ids.add(rid)
    kit = c.enum(room, "kit", p, tuple(R.KITS), code="ref.kit_unknown")
    c.number(room, "seed", p, 0, R.SEED_MAX, integer=True)      # of what is drawn at random (builder/plan.draw_key)
    size = c.vec3(room, "size", p)
    if size and kit:
        lo, hi = R.KITS[kit]["size"]["min"], R.KITS[kit]["size"]["max"]
        if any(not (lo[j] <= size[j] <= hi[j]) for j in range(3)):
            iss.error("value.out_of_range", p + "/size", f"o kit {kit!r} aceita de {lo} a {hi} (largura, profundidade, altura)")
            size = None

    # time: take XOR duration
    take = room.get("take")
    frames = None
    if "take" in room and "duration" in room:
        iss.error("room.take_and_duration", p,
                  "a sala com take dura o take (o edit é a autoridade de tempo); duration é só da sala sem fala")
    elif "take" in room:
        if not isinstance(take, str):
            iss.error("type.invalid", p + "/take", "id de take do edit.json")
            take = None
        elif edit is not None:
            k = edit.take(take)
            if k is None:
                iss.error("ref.take_unknown", p + "/take", f"o edit não tem o take {take!r}")
                take = None
            elif take not in covered:
                iss.error("room.take_not_covered", p + "/take", f"o take {take!r} está fora de timing.takes")
                take = None
            elif take in bound_takes:
                iss.error("room.take_duplicate", p + "/take", f"o take {take!r} já é da sala {bound_takes[take]!r}")
                take = None
            else:
                bound_takes[take] = rid
                frames = k.frames
    elif "duration" in room:
        d = c.number(room, "duration", p, *R.DURATION_RANGE_S)
        if d is not None:
            frames = int(round(d * R.FRAME["fps"]))
        take = None
    else:
        iss.error("room.timing_missing", p, "a sala precisa de take (sala com fala) ou duration (sala sem fala)")
    duration_s = frames / R.FRAME["fps"] if frames else None

    assets: list[str] = [env_asset] if env_asset else []
    # surfaces
    if "surfaces" in room and c.fields(room["surfaces"], set(R.SURFACES), set(), p + "/surfaces"):
        for s in R.SURFACES:
            if s in room["surfaces"]:
                a = _asset_ref(c, library, room["surfaces"][s], p + f"/surfaces/{s}", "material")
                if a and a not in assets:
                    assets.append(a)

    # props: a catalog model (`asset`) or equipment modelled by code (`procedural`, registry
    # PROCEDURAL_PROPS), exactly one of them
    prop_ids: dict = {}                  # id -> ("asset", asset id) or ("procedural", kind)
    prop_assets: list[str] = []          # one entry per instance: triangles count per instance
    procedural: list[str] = []           # one entry per procedural instance, likewise
    rack_units: dict = {}                # rack id -> {U: child id} (units already taken)
    led_props: set = set()               # procedural props an event may target (registry `leds`)
    props = room.get("props", [])
    if "props" in room and (not isinstance(props, list) or len(props) > R.MAX_PROPS):
        iss.error("type.invalid", p + "/props", f"lista de até {R.MAX_PROPS} objetos")
        props = []
    for j, prop in enumerate(props):
        pp = p + f"/props/{j}"
        if not c.fields(prop, _PROP, set(), pp):
            continue
        if ("asset" in prop) == ("procedural" in prop):
            iss.error("prop.asset_or_procedural", pp, "o objeto precisa de 'asset' (catálogo) ou 'procedural' "
                                                      "(equipamento por código), um dos dois")
        a = _asset_ref(c, library, prop.get("asset"), pp + "/asset", "model") if "asset" in prop else None
        if a:
            prop_assets.append(a)
        if a and a not in assets:
            assets.append(a)
        kind = c.enum(prop, "procedural", pp, tuple(R.PROCEDURAL_PROPS), code="ref.procedural_unknown")
        if kind:
            procedural.append(kind)
        screen.check(c, prop, kind, pp)
        surface = parametric.check(c, prop, kind, pp, lambda v, path: _asset_ref(c, library, v, path, "material"))
        if surface and surface not in assets:
            assets.append(surface)
        front.check(c, prop, kind, a, pp)
        pid = prop.get("id", prop.get("asset", prop.get("procedural")))
        if "id" in prop and (not isinstance(pid, str) or not ASSET_RE.match(pid)):
            iss.error("id.invalid", pp + "/id", "id de objeto inválido")
        elif isinstance(pid, str) and pid in prop_ids:
            iss.error("id.duplicate", pp + ("/id" if "id" in prop else "/asset" if "asset" in prop else "/procedural"),
                      f"objeto repetido {pid!r} na sala; dê um id a cada cópia")
        at = c.vec3(prop, "at", pp)
        c.number(prop, "rotation", pp, -360.0, 360.0)
        c.number(prop, "scale", pp, 0.1, 10.0)
        # `parent` hangs the prop on an earlier prop of the room: `at` is then an offset from the
        # parent's origin (default [0, 0, 0]) and `slot` picks one of the parent's slots (shelves
        # of a catalog asset, rack units of a procedural rack). Without parent, `at` is required
        # and the prop must stand inside the room.
        parent = prop.get("parent")
        if "parent" in prop and (not isinstance(parent, str) or parent not in prop_ids):
            iss.error("ref.parent_unknown", pp + "/parent", f"{parent!r} não é um objeto declarado antes nesta sala")
            parent = None
        pref = prop_ids.get(parent) if parent is not None else None
        parent_spec = R.PROCEDURAL_PROPS.get(pref[1]) if pref and pref[0] == "procedural" else None
        spec = R.PROCEDURAL_PROPS.get(kind) if kind else None
        parent_is_rack = bool(parent_spec and parent_spec.get("slots"))
        if spec is not None and spec["mount"] == "rack-cabling" and not (pref and parent_is_rack):
            iss.error("prop.mount_mismatch", pp + "/parent", f"{kind!r} vai dentro de um rack: parent precisa ser um rack")
        if parent_is_rack and not (spec is not None and spec["mount"] in ("rack", "rack-cabling")):
            iss.error("prop.mount_mismatch", pp + "/parent",
                      f"só equipamento de rack entra no rack {parent!r} "
                      f"({'um modelo do catálogo' if 'asset' in prop else repr(kind)} não é)")
        if "slot" in prop:
            if "parent" not in prop:
                iss.error("prop.slot_without_parent", pp + "/slot", "slot só existe dentro de um parent")
            elif pref is not None:
                if pref[0] == "asset":
                    passet = library.get(pref[1])
                    slots = passet.slots if passet else None
                else:
                    slots = parent_spec.get("slots") if parent_spec else None
                if spec is not None and spec["mount"] == "rack-cabling":
                    iss.error("prop.mount_mismatch", pp + "/slot", f"{kind!r} acompanha o rack inteiro e não tem slot")
                elif not slots:
                    iss.error("prop.parent_has_no_slots", pp + "/slot", f"o asset de {parent!r} não declara encaixes no catálogo")
                else:
                    slot = c.number(prop, "slot", pp, 1, slots, integer=True)
                    if slot is not None and parent_is_rack and spec is not None and spec["mount"] == "rack":
                        units = range(slot, slot + spec["units"])
                        taken = rack_units.setdefault(parent, {})
                        if units[-1] > slots:
                            iss.error("prop.slot_overflow", pp + "/slot",
                                      f"{kind!r} ocupa {spec['units']}U a partir da U{slot}; o rack vai até a U{slots}")
                        elif any(u in taken for u in units):
                            other = next(taken[u] for u in units if u in taken)
                            iss.error("prop.slot_overlap", pp + "/slot", f"a U{slot} do rack {parent!r} já é de {other!r}")
                        else:
                            taken.update({u: pid for u in units})
        elif parent_is_rack and spec is not None and spec["mount"] == "rack":
            iss.error("field.required", pp + "/slot", f"equipamento no rack {parent!r} precisa de slot (a U de baixo)")
        if "parent" not in prop and "at" not in prop:
            iss.error("field.required", pp + "/at", "objeto sem parent precisa de 'at'")
        if at and "parent" not in prop and size and not inside_room(at, size):
            iss.error("room.position_out_of_bounds", pp + "/at", f"{at} fica fora da sala {size}")
        if isinstance(pid, str) and isinstance(prop.get("asset"), str):
            prop_ids.setdefault(pid, ("asset", prop["asset"]))
        elif isinstance(pid, str) and kind:
            prop_ids.setdefault(pid, ("procedural", kind))
            if spec["leds"]:
                led_props.add(pid)

    # lights
    light_ids: set = set()
    lights = room.get("lights", [])
    if "lights" in room and (not isinstance(lights, list) or len(lights) > R.MAX_LIGHTS):
        iss.error("type.invalid", p + "/lights", f"lista de até {R.MAX_LIGHTS} luzes")
        lights = []
    for j, light in enumerate(lights):
        lp = p + f"/lights/{j}"
        if not c.fields(light, _LIGHT, {"preset"}, lp):
            continue
        preset = c.enum(light, "preset", lp, R.LIGHT_PRESETS, code="ref.light_unknown")
        lid = light.get("id", preset)
        if "id" in light and (not isinstance(lid, str) or not ID_RE.match(lid)):
            iss.error("id.invalid", lp + "/id", "id de luz inválido")
        elif lid is not None and lid in light_ids:
            iss.error("id.duplicate", lp + ("/id" if "id" in light else "/preset"),
                      f"luz repetida {lid!r}; dê um id a cada luz do mesmo preset")
        elif lid is not None:
            light_ids.add(lid)
        at = c.vec3(light, "at", lp)
        if at and size and not inside_room(at, size):
            iss.error("room.position_out_of_bounds", lp + "/at", f"{at} fica fora da sala {size}")

    # events
    events: list[ResolvedEvent] = []
    evs = room.get("events", [])
    if "events" in room and (not isinstance(evs, list) or len(evs) > R.MAX_EVENTS):
        iss.error("type.invalid", p + "/events", f"lista de até {R.MAX_EVENTS} eventos")
        evs = []
    for j, ev in enumerate(evs):
        ep = p + f"/events/{j}"
        if not c.fields(ev, _EVENT, {"at", "do"}, ep):
            continue
        do = c.enum(ev, "do", ep, tuple(R.EVENT_ACTIONS), code="ref.action_unknown")
        target = ev.get("target")
        if do:
            needs = R.EVENT_ACTIONS[do]["target"]
            if needs and "target" not in ev:
                iss.error("field.required", ep + "/target", f"{do!r} precisa de target (id de uma luz da sala)")
            elif not needs and "target" in ev:
                iss.error("field.unknown", ep + "/target", f"{do!r} vale para o quadro inteiro e não tem target")
            elif needs and isinstance(target, str) and target in light_ids and target in led_props:
                iss.error("ref.target_ambiguous", ep + "/target",
                          f"{target!r} é uma luz e um equipamento com LEDs; dê ids diferentes")
            elif needs and (not isinstance(target, str) or (target not in light_ids and target not in led_props)):
                # a target is a light of the room or a procedural prop with LEDs (its LEDs and
                # those of the units mounted in it)
                names = sorted(light_ids | led_props)
                iss.error("ref.target_unknown", ep + "/target",
                          f"{target!r} não é uma luz nem um equipamento com LEDs desta sala ({', '.join(names) or 'nenhum'})")
        dur = c.number(ev, "duration", ep, 0.04, 60.0)
        if dur is None and do and "duration" not in ev:
            dur = R.EVENT_ACTIONS[do]["duration"]
        at = ev.get("at")
        seconds = word = None
        if _is_num(at):
            if at < 0 or (duration_s is not None and at >= duration_s):
                iss.error("event.out_of_room", ep + "/at", f"{at} s fica fora da sala (0 a {duration_s} s)")
            else:
                seconds = float(at)
        elif isinstance(at, dict):
            if c.fields(at, {"take", "word"}, {"take", "word"}, ep + "/at"):
                wt, wi = at.get("take"), at.get("word")
                if wt != take or take is None:
                    iss.error("event.take_mismatch", ep + "/at/take",
                              f"o evento ancora no take da própria sala ({take!r}); {wt!r} não serve")
                elif not _is_int(wi):
                    iss.error("type.invalid", ep + "/at/word", "índice da palavra, inteiro a partir de 0")
                elif edit is not None:
                    k = edit.take(wt)
                    if not k.has_words:
                        iss.error("ref.take_without_words", ep + "/at/take", f"o take {wt} não tem fala (audio {k.audio})")
                    elif not (0 <= wi < len(k.words)):
                        iss.error("ref.word_out_of_range", ep + "/at/word",
                                  f"o take {wt} tem {len(k.words)} palavras (índices 0 a {len(k.words) - 1})")
                    else:
                        word = (wt, wi)
        else:
            iss.error("type.invalid", ep + "/at", "segundos desde o início da sala ou {take, word}")
        if seconds is not None and dur is not None and duration_s is not None and seconds + dur > duration_s + 1e-9:
            iss.error("event.out_of_room", ep + "/duration", f"o evento passa do fim da sala ({duration_s} s)")
        if do and (seconds is not None or word is not None):
            events.append(ResolvedEvent(j, do, target if R.EVENT_ACTIONS[do]["target"] else None, seconds, word, dur))

    # cast
    cast = room.get("cast", [])
    if "cast" in room and (not isinstance(cast, list) or len(cast) > R.MAX_CAST):
        iss.error("type.invalid", p + "/cast", f"lista de até {R.MAX_CAST} pessoas")
        cast = []
    slots_seen: set = set()
    for j, person in enumerate(cast):
        cp = p + f"/cast/{j}"
        if not c.fields(person, _CAST, {"slot", "take", "mode", "mark"}, cp):
            continue
        slot = person.get("slot")
        if not isinstance(slot, str) or not SLOT_RE.match(slot):
            iss.error("id.invalid", cp + "/slot", "nome do lugar: minúsculas, dígitos, '_' e '-'")
        elif slot in slots_seen:
            iss.error("id.duplicate", cp + "/slot", f"lugar repetido {slot!r}")
        else:
            slots_seen.add(slot)
        c.enum(person, "mode", cp, R.CAST_MODES)
        if "take" in person:
            if take is None and "duration" in room:
                iss.error("cast.room_without_take", cp + "/take", "a imagem da pessoa vem de um take; a sala sem fala não tem take")
            elif person["take"] != take:
                iss.error("cast.take_mismatch", cp + "/take", f"a pessoa vem do take da sala ({take!r})")
        mark = c.vec3(person, "mark", cp)
        if mark and size and not inside_room(mark, size):
            iss.error("room.position_out_of_bounds", cp + "/mark", f"{mark} fica fora da sala {size}")
        c.number(person, "height", cp, *R.PERSON_HEIGHT_RANGE_M)
        _check_contact(c, person, cp)
        _check_relight(c, person, cp)
        _check_recorded_width(c, person, cp)

    if len(iss.errors) > n_before or frames is None:
        return None
    budget = room_budget(library, kit, assets, prop_assets, procedural,
                         [q["procedural"] for _, _, q, _ in screen.screens_of(room)])
    if not _check_budget(iss, p, rid, budget):
        return None
    return ResolvedRoom(index=i, id=rid, take=take, start_frame=0, frames=frames, events=events,
                        assets=assets, budget=budget, data=room)


def _check_contact(c: _Checker, person: dict, cp: str) -> None:
    """`contactShadow`: true, false or {strength, direction}. The same rule as the ad's
    contact_shadow.settings, which draws it (a test compares them): this package imports no numpy."""
    value = person.get("contactShadow")
    if "contactShadow" not in person or isinstance(value, bool):
        pass
    elif isinstance(value, dict):
        p = cp + "/contactShadow"
        c.fields(value, {"strength", "direction"}, set(), p)
        c.number(value, "strength", p, 0, 1)
        way = value.get("direction", [0, 0])
        if not (isinstance(way, list) and len(way) == 2 and all(_is_num(v) and -1 <= v <= 1 for v in way)):
            c.iss.error("value.invalid", p + "/direction", "precisa ser [x, y], de -1 a 1 (direita e para a câmera)")
    else:
        c.iss.error("type.invalid", cp + "/contactShadow", "precisa ser true, false ou {strength, direction}")
    if value not in (None, False) and person.get("mode") == "card":
        c.iss.error("cast.contact_needs_layer", cp + "/contactShadow",
                    "a sombra de contato é da pessoa em camada; no cartão a sombra já é da sala")


def _check_relight(c: _Checker, person: dict, cp: str) -> None:
    """`relight`: true or false. The room stays the same, so the field is not in the take hash; the approval
    covers it (scene3d/approval/hashes.py)."""
    if "relight" in person and not isinstance(person["relight"], bool):
        c.iss.error("type.invalid", cp + "/relight", "precisa ser true ou false")
    elif person.get("relight") and person.get("mode") == "card":
        c.iss.error("cast.relight_needs_layer", cp + "/relight",
                    "acompanhar a luz da sala é da pessoa em camada; tire relight ou use mode layer")


def _check_recorded_width(c: _Checker, person: dict, cp: str) -> None:
    """`recordedWidth`: px of the recording as filmed, written by `scene3d.person fit` for the N0's
    `person.enlarged`. It changes no pixel: neither the take hash nor the approval covers it."""
    if "recordedWidth" not in person:
        return
    low, high = R.RECORDED_WIDTH_RANGE_PX
    value = person["recordedWidth"]
    if isinstance(value, bool) or not isinstance(value, int):
        c.iss.error("type.invalid", cp + "/recordedWidth", "precisa ser um número inteiro de px")
    elif not low <= value <= high:
        c.iss.error("value.out_of_range", cp + "/recordedWidth", f"precisa ficar entre {low} e {high} px")
    elif person.get("mode") == "card":
        c.iss.error("cast.recorded_width_needs_layer", cp + "/recordedWidth",
                    "a largura da gravação serve ao aviso da pessoa em camada; tire recordedWidth ou use mode layer")


def room_budget(library: Library, kit: str, assets: list[str], prop_assets: list[str],
                procedural: list[str] = (), screens: list[str] = ()) -> dict:
    """Video-memory budget of a room in F0's units: textures of the DISTINCT assets (an instance
    shares its images) and triangles of EVERY prop instance (catalog and procedural) plus the kit's
    own geometry. Procedural props are shader-only: no texture memory, except the frame of the video on
    each live screen (`screens`: the kind of the prop that carries it), one image at a time."""
    tex = sum(library.get(a).texture_2k for a in assets)
    tex += sum(w * h for w, h in map(screen.frame_size, screens)) / TEXTURE_2K_PIXELS
    tri = (sum(library.get(a).triangles for a in prop_assets) + sum(R.PROCEDURAL_PROPS[k]["triangles"] for k in procedural)
           + R.KITS[kit]["triangles"])
    return {"texture2k": round(tex, 4), "triangles": tri}


def _check_budget(iss: Issues, p: str, rid: str, budget: dict) -> bool:
    over = {k: budget[k] > R.ROOM_BUDGET[k]["error"] for k in R.ROOM_BUDGET}
    near = {k: budget[k] > R.ROOM_BUDGET[k]["warning"] for k in R.ROOM_BUDGET}
    if not any(near.values()):
        return True
    forecast = ", ".join(f"{e} ~{R.vram_forecast_mib(e, budget['texture2k'], budget['triangles'])} MiB"
                         for e in ("cycles", "eevee"))
    what = (f"a sala {rid!r} soma {budget['texture2k']:g} equivalentes 2k de textura e "
            f"{budget['triangles'] / 1e6:.2f} M de triângulos (VRAM prevista: {forecast})")
    limits = (f"{R.ROOM_BUDGET['texture2k']['error']} equivalentes e "
              f"{R.ROOM_BUDGET['triangles']['error'] / 1e6:g} M de triângulos")
    if any(over.values()):
        iss.error("budget.vram_exceeded", p, f"{what}; o limite por sala é {limits}")
        return False
    iss.warning("budget.vram_near_limit", p,
                f"{what}; perto do limite de {limits}: prefira normal e rugosidade em 8 bits a EXR")
    return True


def validate_file(path: Path, *, edit: EditInfo | None = None, library: Library | None = None) -> DocumentResult:
    path = Path(path)
    try:
        text = read_text(path)
    except OSError as e:
        iss = Issues()
        iss.error("document.unreadable", "", f"não foi possível ler {path}: {e}")
        return DocumentResult(iss.items, None)
    return validate_document(text, doc_path=path, edit=edit, library=library)

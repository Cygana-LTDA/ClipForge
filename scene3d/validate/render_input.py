"""`clipforge.scene3d-render-input` v1: the input of the `bpy` builder
(docs/index.html#cenario-3d-render-input).

Written by build_input.build_render_input() from a VALID scene document and read by the builder
(`blender -b --factory-startup -P scene3d/builder/main.py -- --input <file>`, second half of F1).
It carries what the builder must not decide by itself:

- the profile (N1..N7; N0 never reaches Blender) with its engine, samples, resolution and fixed
  `--threads`, copied from registry.PROFILES; a value that differs from the table is refused, so
  a profile always means the same pixels and the same cache keys;
- `frames` (chosen frames) or `range` ([first, end), end exclusive) in scene frames, by profile;
- the pinned Blender and builder versions;
- the resolved takes (frames from the edit.json) and rooms (start, frames, events in frames,
  take hash);
- every asset file the scene uses, with its absolute path and SHA-256 (the builder re-hashes them
  before loading: the cache trusts these hashes);
- the document, edit, words and asset catalog (`library`) files with their SHA-256, and the output
  folder. The builder reads the document and the catalog from these paths (the catalog carries
  each model's scale and size, each material's tile and the slots) after re-hashing them.

The builder never downloads. This file is the validator; the recorded people and the live screens of
an input are in input_media.py.
"""
from __future__ import annotations

import re
from pathlib import Path, PureWindowsPath, PurePosixPath

from scene3d.library.catalog import ACCEPTED_LICENSES, FILE_ROLES, license_message
from scene3d.library.fetch import sha256_file
from . import registry as R
from .fields import Checker, is_integer
from .input_media import check_people, check_screens
from .issues import pointer

SCHEMA = "clipforge.scene3d-render-input"
VERSION = 1
SHA256 = re.compile(r"^[0-9a-f]{64}$")

_TOP = {"schema", "version", "document", "edit", "words", "library", "profile", "seed", "blender", "builder",
        "fps", "totalFrames", "sceneStartFrame", "takes", "rooms", "assets", "output", "people", "screens",
        "masks", "probes"}
# `people` and `screens` (optional, additive): input_media.py.
# `masks` (optional, additive): ids of the rooms whose occlusion mask (props[].front, builder/mask.py) this
# session draws besides its frames. The render command asks for them in a Workbench session of their own.
# `probes` (optional, additive): ids of the rooms whose light on the people this session measures
# (cast[].relight, builder/probe.py), on the room without them: such an input has no `people`.
_TOP_REQUIRED = _TOP - {"words", "people", "screens", "masks", "probes"}
_FILE = {"path", "sha256"}
_PROFILE_FIXED = ("engine", "samples", "threads", "width", "height")
_TAKE = {"id", "startFrame", "frames"}
_ROOM = {"id", "take", "startFrame", "frames", "takeHash", "events"}
_EVENT = {"do", "target", "frame", "frames"}
_ASSET = {"id", "kind", "license", "files"}
_ASSET_FILE = {"path", "role", "sha256", "bytes"}


def _abs_path(v) -> bool:
    return isinstance(v, str) and (PureWindowsPath(v).is_absolute() or PurePosixPath(v).is_absolute())


class InputChecker(Checker):
    """The checks of a field this contract repeats. A number has one code here whatever is wrong with it
    (value.invalid, with the range), unlike the document's: a program wrote it, not an author."""

    def __init__(self, check_files: bool):
        super().__init__()
        self.check_files = check_files

    def integer(self, obj, key, path, lo, hi=None) -> int | None:
        v = obj.get(key)
        if key not in obj:
            return None
        if not is_integer(v) or v < lo or (hi is not None and v > hi):
            self.iss.error("value.invalid", path + pointer(key),
                           f"inteiro de {lo}" + (f" a {hi}" if hi is not None else " em diante"))
            return None
        return v

    def sha256(self, obj, key, path) -> bool:
        ok = isinstance(obj.get(key), str) and SHA256.match(obj[key]) is not None
        if not ok:
            self.iss.error("value.invalid", path + pointer(key), "SHA-256 em hexadecimal minúsculo")
        return ok

    def abs_path(self, obj, key, path) -> bool:
        ok = _abs_path(obj.get(key))
        if not ok:
            self.iss.error("value.invalid", path + pointer(key), "caminho absoluto")
        return ok

    def file_ref(self, obj, path) -> None:
        """{path, sha256}; with check_files the file is hashed again."""
        if not self.fields(obj, _FILE, _FILE, path):
            return
        placed, hashed = self.abs_path(obj, "path", path), self.sha256(obj, "sha256", path)
        if not (self.check_files and placed and hashed):
            return
        p = Path(obj["path"])
        if not p.is_file():
            self.iss.error("file.missing", path + "/path", f"arquivo ausente: {p} (asset: python -m scene3d.library fetch --download)")
        elif sha256_file(p) != obj["sha256"]:
            self.iss.error("file.hash_mismatch", path + "/sha256", f"{p} mudou depois que o input foi escrito")


def validate_render_input(data, *, check_files: bool = False) -> list:
    """Every issue of a render input. With check_files, the document, edit, words and asset files
    are re-hashed: a file that changed after the input was written invalidates it."""
    c = InputChecker(check_files)
    iss = c.iss
    if not c.fields(data, _TOP, _TOP_REQUIRED, ""):
        return iss.items
    if data.get("schema") != SCHEMA:
        iss.error("schema.mismatch", "/schema", f"precisa ser {SCHEMA!r}")
        return iss.items
    if not is_integer(data.get("version")) or data.get("version") != VERSION:
        iss.error("version.unsupported", "/version", f"versão suportada: {VERSION}")
        return iss.items
    for k in ("document", "edit", "words", "library"):
        if k in data:
            c.file_ref(data[k], "/" + k)
    _check_pinned(c, data, "blender", R.BLENDER_VERSION, "o Blender é fixado em {pinned}")
    _check_pinned(c, data, "builder", R.BUILDER_VERSION, "input escrito para o construtor {written!r}; o atual é {pinned}")
    if "fps" in data and data["fps"] != R.FRAME["fps"]:
        iss.error("value.invalid", "/fps", f"o cenário é a {R.FRAME['fps']} fps")
    c.integer(data, "seed", "", 0, R.SEED_MAX)
    total = c.integer(data, "totalFrames", "", 1)
    c.integer(data, "sceneStartFrame", "", 0)
    if _is_object(c, data, "output") and c.fields(data["output"], {"dir"}, {"dir"}, "/output"):
        c.abs_path(data["output"], "dir", "/output")
    rooms = _check_timeline(c, data, total)
    if _is_object(c, data, "profile"):
        _check_profile(c, data["profile"], total, rooms)
    _check_room_sessions(c, data, rooms)
    _check_assets(c, data)
    check_people(c, data, rooms)
    check_screens(c, data, rooms)
    return iss.items


def _is_object(c: InputChecker, data: dict, key: str) -> bool:
    """Whether data[key] is an object to look into; an absent one was already reported as required."""
    if key in data and not isinstance(data[key], dict):
        c.iss.error("type.invalid", "/" + key, "precisa ser objeto")
    return isinstance(data.get(key), dict)


def _check_pinned(c: InputChecker, data: dict, key: str, pinned: str, message: str) -> None:
    if _is_object(c, data, key) and c.fields(data[key], {"version"}, {"version"}, "/" + key):
        written = data[key].get("version")
        if written != pinned:
            c.iss.error(f"{key}.version_mismatch", f"/{key}/version", message.format(written=written, pinned=pinned))


# ---------------------------------------------------------------- takes and rooms, in frames

def _check_timeline(c: InputChecker, data: dict, total: int | None) -> dict:
    """The takes and the rooms, each contiguous from frame 0 and adding up to the scene. Returns
    {room id: (first scene frame, frames)}, what the rest of the input refers to."""
    take_ids, take_sum = _check_takes(c, data)
    rooms, room_sum = _check_rooms(c, data, take_ids)
    if total is not None and room_sum is not None and room_sum != total:
        c.iss.error("timing.total_mismatch", "/totalFrames", f"as salas somam {room_sum} quadros")
    if total is not None and take_sum is not None and abs(take_sum - total) > 1:
        c.iss.error("timing.total_mismatch", "/takes", f"os takes somam {take_sum} quadros e a cena {total}; tolerância de 1")
    return rooms


def _check_stretch(c: InputChecker, item: dict, path: str, cursor: int) -> tuple[int, int]:
    """(first frame, frames) of a take or a room, 0 where it is wrong; it starts where the one before ended."""
    first = c.integer(item, "startFrame", path, 0)
    frames = c.integer(item, "frames", path, 1)
    if first is not None and first != cursor:
        c.iss.error("timing.not_contiguous", path + "/startFrame", f"esperado {cursor}")
    return first or 0, frames or 0


def _check_takes(c: InputChecker, data: dict) -> tuple[set, int | None]:
    """(ids, sum of their frames); the sum is None without a list to add."""
    takes = data.get("takes")
    if not isinstance(takes, list) or not takes:
        c.iss.error("type.invalid", "/takes", "lista não vazia")
        return set(), None
    ids: set = set()
    cursor = 0
    for i, t in enumerate(takes):
        p = pointer("takes", i)
        if not c.fields(t, _TAKE, _TAKE, p):
            continue
        if not isinstance(t.get("id"), str) or t["id"] in ids:
            c.iss.error("id.invalid", p + "/id", "id de take único")
        else:
            ids.add(t["id"])
        cursor += _check_stretch(c, t, p, cursor)[1]
    return ids, cursor


def _check_rooms(c: InputChecker, data: dict, take_ids: set) -> tuple[dict, int | None]:
    rooms = data.get("rooms")
    if not isinstance(rooms, list) or not rooms:
        c.iss.error("type.invalid", "/rooms", "lista não vazia")
        return {}, None
    stretches: dict = {}
    cursor = 0
    for i, r in enumerate(rooms):
        p = pointer("rooms", i)
        if not c.fields(r, _ROOM, _ROOM, p):
            continue
        if not isinstance(r.get("id"), str) or r["id"] in stretches:
            c.iss.error("id.invalid", p + "/id", "id de sala único")
        if r.get("take") is not None and r.get("take") not in take_ids:
            c.iss.error("ref.take_unknown", p + "/take", "take fora de takes[]")
        first, frames = _check_stretch(c, r, p, cursor)
        cursor += frames
        if isinstance(r.get("id"), str):
            stretches[r["id"]] = (first, frames)
        c.sha256(r, "takeHash", p)
        _check_events(c, r, p, frames)
    return stretches, cursor


def _check_events(c: InputChecker, room: dict, path: str, room_frames: int) -> None:
    """The events of a room, in its own frames; `room_frames` is 0 when the room's length is wrong."""
    events = room.get("events")
    if not isinstance(events, list):
        c.iss.error("type.invalid", path + "/events", "lista")
        return
    for j, ev in enumerate(events):
        p = path + f"/events/{j}"
        if not c.fields(ev, _EVENT, _EVENT, p):
            continue
        if ev.get("do") not in R.EVENT_ACTIONS:
            c.iss.error("ref.action_unknown", p + "/do", f"ação desconhecida {ev.get('do')!r}")
        if ev.get("target") is not None and not isinstance(ev.get("target"), str):
            c.iss.error("type.invalid", p + "/target", "id de luz ou null")
        first = c.integer(ev, "frame", p, 0, (room_frames - 1) if room_frames else None)
        if ev.get("frames") is not None:
            frames = c.integer(ev, "frames", p, 1)
            if first is not None and frames is not None and room_frames and first + frames > room_frames:
                c.iss.error("event.out_of_room", p + "/frames", "o evento passa do fim da sala")


# ---------------------------------------------------------------- profile

def _check_profile(c: InputChecker, prof: dict, total: int | None, rooms: dict) -> None:
    pid = prof.get("id")
    spec = R.PROFILES.get(pid) if isinstance(pid, str) else None
    if spec is None:
        c.iss.error("profile.unknown", "/profile/id", f"perfil canônico: {', '.join(R.PROFILES)}")
        return
    if spec["engine"] is None:
        c.iss.error("profile.not_rendered", "/profile/id", f"{pid} roda sem Blender (python -m scene3d.lint)")
        return
    allowed = {"id", *_PROFILE_FIXED, spec["select"]}
    c.fields(prof, allowed, allowed, "/profile")
    for k in _PROFILE_FIXED:
        if k in prof and prof[k] != spec[k]:
            c.iss.error("profile.mismatch", f"/profile/{k}",
                        f"{pid} usa {k} = {spec[k]!r} (registry.PROFILES); o perfil não se ajusta por input")
    if spec["select"] == "frames" and "frames" in prof:
        _check_chosen_frames(c, prof, total, rooms)
    if spec["select"] == "range" and "range" in prof:
        _check_range(c, prof, total)


def _check_chosen_frames(c: InputChecker, prof: dict, total: int | None, rooms: dict) -> None:
    p, chosen, spec = "/profile/frames", prof["frames"], R.PROFILES[prof["id"]]
    if not (isinstance(chosen, list) and chosen and all(is_integer(x) for x in chosen)):
        c.iss.error("type.invalid", p, "lista não vazia de quadros")
    elif chosen != sorted(set(chosen)):
        c.iss.error("value.invalid", p, "quadros em ordem crescente, sem repetição")
    elif total is not None and (chosen[0] < 0 or chosen[-1] >= total):
        c.iss.error("value.out_of_range", p, f"quadros de 0 a {total - 1}")
    elif spec.get("perTake"):
        for rid, (first, frames) in rooms.items():
            k = sum(1 for x in chosen if first <= x < first + frames)
            if k > spec["maxFrames"]:
                c.iss.error("value.out_of_range", p,
                            f"{prof['id']}: no máximo {spec['maxFrames']} quadros por take; a sala {rid} tem {k}")


def _check_range(c: InputChecker, prof: dict, total: int | None) -> None:
    p, chosen, most = "/profile/range", prof["range"], R.PROFILES[prof["id"]].get("maxFrames")
    if not (isinstance(chosen, list) and len(chosen) == 2 and all(is_integer(x) for x in chosen)):
        c.iss.error("type.invalid", p, "[primeiro, fim) em quadros da cena")
    elif not (0 <= chosen[0] < chosen[1] <= (total if total is not None else chosen[1])):
        c.iss.error("value.out_of_range", p, f"0 <= primeiro < fim <= {total}")
    elif most and chosen[1] - chosen[0] > most:
        c.iss.error("value.out_of_range", p, f"{prof['id']}: no máximo {most} quadros ({most / R.FRAME['fps']:.0f} s)")


# ---------------------------------------------------------------- masks, probes and assets

def _check_room_sessions(c: InputChecker, data: dict, rooms: dict) -> None:
    """`masks` and `probes`: ids of rooms, and the kind of session each of them asks for."""
    prof = data.get("profile")
    for field, rule, refused in (
            ("masks", "a máscara sai de uma sessão do Workbench, separada do render da sala",
             isinstance(prof, dict) and prof.get("engine") != "workbench"),
            ("probes", "a luz é medida na sala sem as pessoas: tire people", "people" in data)):
        if field not in data:
            continue
        ids = data[field]
        if not (isinstance(ids, list) and ids and all(isinstance(m, str) for m in ids) and len(set(ids)) == len(ids)):
            c.iss.error("type.invalid", "/" + field, "lista não vazia de ids de sala, sem repetição (sem nenhuma, omita o campo)")
        else:
            for i, m in enumerate(ids):
                if m not in rooms:
                    c.iss.error("ref.room_unknown", pointer(field, i), f"{m!r} não é uma sala de rooms[]")
        if refused:
            c.iss.error("value.invalid", "/" + field, rule)


def _check_assets(c: InputChecker, data: dict) -> None:
    assets = data.get("assets")
    if not isinstance(assets, list):
        c.iss.error("type.invalid", "/assets", "lista")
        return
    for i, a in enumerate(assets):
        p = pointer("assets", i)
        if not c.fields(a, _ASSET, _ASSET, p):
            continue
        if a.get("license") not in ACCEPTED_LICENSES:
            c.iss.error("asset.license_not_accepted", p + "/license", license_message(a.get("id"), a.get("license")))
        files = a.get("files")
        if not isinstance(files, list) or not files:
            c.iss.error("type.invalid", p + "/files", "lista não vazia")
            continue
        for j, f in enumerate(files):
            fp = p + f"/files/{j}"
            if not c.fields(f, _ASSET_FILE, _ASSET_FILE, fp):
                continue
            if f.get("role") not in FILE_ROLES:
                c.iss.error("value.invalid", fp + "/role", f"papel do arquivo: {', '.join(FILE_ROLES)}")
            if not is_integer(f.get("bytes")) or f["bytes"] <= 0:
                c.iss.error("value.invalid", fp + "/bytes", "inteiro positivo")
            c.file_ref({"path": f.get("path"), "sha256": f.get("sha256")}, fp)

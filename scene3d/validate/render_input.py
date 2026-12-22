"""`clipforge.scene3d-render-input` v1: the input of the `bpy` builder
(docs/index.html#cenario-3d-render-input).

Written by build_render_input() from a VALID scene document and read by the builder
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

The builder never downloads: a missing or different asset stops build_render_input with the
fetch command to run.
"""
from __future__ import annotations

import re
from pathlib import Path, PureWindowsPath, PurePosixPath

from scene3d.library.catalog import (ACCEPTED_LICENSES, FILE_ROLES, Library, default_assets_root, license_message,
                                     load_library)
from scene3d.library.fetch import sha256_file
from . import registry as R
from .document import validate_file
from .edit import EditError, load_edit, load_words
from .issues import Issues, ValidationFailed, pointer
from .resolve import ResolveError, event_frames, take_hash

SCHEMA = "clipforge.scene3d-render-input"
VERSION = 1
SHA256 = re.compile(r"^[0-9a-f]{64}$")

_TOP = {"schema", "version", "document", "edit", "words", "library", "profile", "seed", "blender", "builder",
        "fps", "totalFrames", "sceneStartFrame", "takes", "rooms", "assets", "output", "people", "screens",
        "masks", "probes"}
# `people` (F2, optional and additive: an input without it reads as in F1): the filmed person of a
# cast entry that has a recording, {"room", "slot", "mode", "material", "sequence"}. `material` is
# what of the recording decides pixels (scene3d/person/footage.material) and enters the room's
# take hash; `sequence` is the `clipforge.scene3d-person` manifest of the PNGs the builder loads.
# `screens` (optional and additive too): one entry per prop with a live screen, {"room", "prop",
# "material", "sequence"}: `material` (scene3d/render/screens.materials) enters the take hash and
# `sequence` is the `clipforge.scene3d-screen` manifest of the PNGs the builder loads.
# `masks` (optional, additive): ids of the rooms whose occlusion mask (props[].front, builder/mask.py) this
# session draws besides its frames. The render command asks for them in a Workbench session of their own.
# `probes` (optional, additive): ids of the rooms whose light on the people this session measures
# (cast[].relight, builder/probe.py), on the room without them: such an input has no `people`.
_TOP_REQUIRED = _TOP - {"words", "people", "screens", "masks", "probes"}
_SCREEN = {"room", "prop", "material", "sequence"}
_SCREEN_MATERIAL = {"prop", "video", "start", "end", "frames", "size"}
_PERSON = {"room", "slot", "mode", "material", "sequence"}
_PERSON_MATERIAL = {"slot", "mode", "fgr", "pha", "base", "pad", "lead", "frames", "size", "shown", "x", "y",
                    "alpha", "plane"}
# `follow` (optional): the depth of the soles at each frame, for the shadow plane of a layer with
# contactShadow (scene3d/person/stance.py). Absent, the plane stands still on the mark, as always.
_FOLLOW = {"eye", "rows", "scale"}
_FILE = {"path", "sha256"}
_PROFILE_BASE = {"id", "engine", "samples", "threads", "width", "height"}
_TAKE = {"id", "startFrame", "frames"}
_ROOM = {"id", "take", "startFrame", "frames", "takeHash", "events"}
_EVENT = {"do", "target", "frame", "frames"}
_ASSET = {"id", "kind", "license", "files"}
_ASSET_FILE = {"path", "role", "sha256", "bytes"}


def _follow_problem(follow: dict, frames) -> str | None:
    number = lambda v, low, high: isinstance(v, (int, float)) and not isinstance(v, bool) and low <= v <= high
    eye, rows, scale = follow["eye"], follow["rows"], follow["scale"]
    if not (isinstance(eye, list) and len(eye) == 3 and all(number(v, -1000, 1000) for v in eye)):
        return "eye: a câmera, [x, y, z]"
    if not (isinstance(rows, list) and len(rows) >= 2 and all(
            isinstance(r, list) and len(r) == 2 and number(r[0], 0, 1) and number(r[1], 0.5, 2) for r in rows)):
        return "rows: [[fração da altura, escala], ...], escala de 0,5 a 2"
    if rows[0][0] != 0 or rows[-1][0] != 1 or any(a[0] >= b[0] for a, b in zip(rows, rows[1:])):
        return "rows: frações crescentes, de 0 a 1"
    if not (isinstance(scale, list) and len(scale) == frames and all(number(v, 0.5, 2) for v in scale)):
        return "scale: um número de 0,5 a 2 por quadro do take"
    return None


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _abs_path(v) -> bool:
    return isinstance(v, str) and (PureWindowsPath(v).is_absolute() or PurePosixPath(v).is_absolute())


# ---------------------------------------------------------------- builder of the input

def profile_block(profile_name: str, frames: list | None = None, range_: list | None = None) -> dict:
    pid = R.canonical_profile(profile_name)
    if pid is None:
        raise ValueError(f"perfil desconhecido {profile_name!r}; use {', '.join(R.PROFILES)} ou "
                         f"{', '.join(R.PROFILE_ALIASES)}")
    spec = R.PROFILES[pid]
    if spec["engine"] is None:
        raise ValueError(f"{pid} ({spec['label']}) roda sem Blender: use python -m scene3d.lint")
    block = {"id": pid, **{k: spec[k] for k in ("engine", "samples", "threads", "width", "height")}}
    if spec["select"] == "frames":
        if frames is None or range_ is not None:
            raise ValueError(f"{pid} renderiza quadros escolhidos: passe frames (e não range)")
        block["frames"] = list(frames)
    else:
        if frames is not None:
            raise ValueError(f"{pid} renderiza um intervalo: passe range (e não frames)")
        if range_ is not None:
            block["range"] = list(range_)
    return block


def build_render_input(doc_path: Path, profile: str, *, output_dir: Path, frames: list | None = None,
                       range_: list | None = None, words_path: Path | None = None,
                       assets_root: Path | None = None, library: Library | None = None,
                       check_files: bool = True, edit_path: Path | None = None, people=None, screens=None,
                       room_budgets: dict | None = None) -> dict:
    """`edit_path` replaces the document's `timing.edit` (the render command's --edit); without it
    the edit comes from the document. `library` defaults to the repository catalog. `people`, when
    given, is a callable(resolved scene) -> the input's `people[]` entries (the render command
    resolves the recordings and prepares their PNG sequences, scene3d/render/pipeline.py).
    `screens`, likewise, gives the `screens[]` entries; by default the videos of the live screens are
    extracted to the render cache (scene3d/render/screens.input_entries).
    `room_budgets`, when given, is filled with {room id: {"texture2k", "triangles"}} from the
    validation (registry.ROOM_BUDGET units): the render command's declaration to the machine
    scheduler (registry.scheduler_declaration). It is not part of the input contract."""
    doc_path = Path(doc_path).resolve()
    if library is None:
        library = load_library()
    if library.path is None:
        # the builder re-reads the catalog from the input's path and re-hashes it
        raise ValueError("o catálogo precisa vir de um arquivo (load_library): o construtor relê o library.json")
    edit = None
    if edit_path is not None:
        try:
            edit = load_edit(Path(edit_path).resolve())
        except EditError as e:
            raise ValueError(f"edit.json inválido: {e}") from None
    res = validate_file(doc_path, library=library, edit=edit)
    if not res.valid:
        raise ValidationFailed("documento de cena", res.issues)
    scene = res.resolved
    prof = profile_block(profile, frames, range_)
    if R.PROFILES[prof["id"]]["select"] == "range" and "range" not in prof:
        prof["range"] = [0, scene.total_frames]         # the whole scene (N2, N6, N7)
    words = None
    if words_path is not None:
        try:
            words = load_words(Path(words_path), scene.edit)
        except EditError as e:
            raise ValueError(str(e)) from None
    root = Path(assets_root) if assets_root else default_assets_root()
    people_entries = list(people(scene)) if people is not None else []
    if screens is None:
        from scene3d.render.screens import input_entries      # lazy: scene3d.render imports this module
        screens = lambda s: input_entries(s, doc_path, log=lambda _: None)      # noqa: E731
    screen_entries = list(screens(scene))
    rooms, used = [], []
    for r in scene.rooms:
        try:
            evs = event_frames(scene, r, words)
            th = take_hash(scene, r, words, [p["material"] for p in people_entries if p["room"] == r.id],
                           [s["material"] for s in screen_entries if s["room"] == r.id])
        except ResolveError as e:
            raise ValueError(str(e)) from None
        if room_budgets is not None and r.budget:
            room_budgets[r.id] = dict(r.budget)
        rooms.append({"id": r.id, "take": r.take, "startFrame": r.start_frame, "frames": r.frames,
                      "takeHash": th, "events": [{k: e[k] for k in ("do", "target", "frame", "frames")} for e in evs]})
        used += [a for a in r.assets if a not in used]
    assets = []
    for aid in used:
        a = scene.library.get(aid)
        files = []
        for f in a.files:
            p = (root / Path(*f.path.split("/"))).resolve()
            files.append({"path": str(p), "role": f.role, "sha256": f.sha256, "bytes": f.bytes})
        assets.append({"id": aid, "kind": a.kind, "license": a.license_id, "files": files})
    offset = 0
    takes = []
    for tid in scene.covered_takes:
        k = scene.edit.take(tid)
        takes.append({"id": tid, "startFrame": offset, "frames": k.frames})
        offset += k.frames
    data = {
        "schema": SCHEMA, "version": VERSION,
        "document": {"path": str(doc_path), "sha256": sha256_file(doc_path)},
        "edit": {"path": str(scene.edit.path), "sha256": sha256_file(scene.edit.path)},
        "library": {"path": str(Path(library.path).resolve()), "sha256": sha256_file(Path(library.path))},
        "profile": prof,
        "seed": scene.data["look"]["seed"],
        "blender": {"version": R.BLENDER_VERSION},
        "builder": {"version": R.BUILDER_VERSION},
        "fps": scene.fps,
        "totalFrames": scene.total_frames,
        "sceneStartFrame": scene.scene_start_frame,
        "takes": takes,
        "rooms": rooms,
        "assets": assets,
        "output": {"dir": str(Path(output_dir).resolve())},
    }
    if words_path is not None:
        wp = Path(words_path).resolve()
        data["words"] = {"path": str(wp), "sha256": sha256_file(wp)}
    if people_entries:
        data["people"] = people_entries
    if screen_entries:
        data["screens"] = screen_entries
    issues = validate_render_input(data, check_files=check_files)
    if any(i.severity == "error" for i in issues):
        raise ValidationFailed("input do construtor", issues)
    return data


# ---------------------------------------------------------------- validator

def validate_render_input(data, *, check_files: bool = False) -> list:
    """Every issue of a render input. With check_files, the document, edit, words and asset files
    are re-hashed: a file that changed after the input was written invalidates it."""
    iss = Issues()

    def fields(obj, allowed, required, path) -> bool:
        if not isinstance(obj, dict):
            iss.error("type.invalid", path, "precisa ser objeto")
            return False
        for k in obj:
            if k not in allowed:
                iss.error("field.unknown", path + pointer(k), f"campo desconhecido {k!r}")
        for k in sorted(required):
            if k not in obj:
                iss.error("field.required", path + pointer(k), f"campo obrigatório {k!r}")
        return True

    def int_field(obj, key, path, lo, hi=None) -> int | None:
        v = obj.get(key)
        if key not in obj:
            return None
        if not _is_int(v) or v < lo or (hi is not None and v > hi):
            iss.error("value.invalid", path + pointer(key), f"inteiro de {lo}" + (f" a {hi}" if hi is not None else " em diante"))
            return None
        return v

    def file_ref(obj, path):
        if fields(obj, _FILE, _FILE, path):
            if not _abs_path(obj.get("path")):
                iss.error("value.invalid", path + "/path", "caminho absoluto")
            if not isinstance(obj.get("sha256"), str) or not SHA256.match(obj["sha256"]):
                iss.error("value.invalid", path + "/sha256", "SHA-256 em hexadecimal minúsculo")
            elif check_files and _abs_path(obj.get("path")):
                p = Path(obj["path"])
                if not p.is_file():
                    iss.error("file.missing", path + "/path", f"arquivo ausente: {p} (asset: python -m scene3d.library fetch --download)")
                elif sha256_file(p) != obj["sha256"]:
                    iss.error("file.hash_mismatch", path + "/sha256", f"{p} mudou depois que o input foi escrito")

    if not fields(data, _TOP, _TOP_REQUIRED, ""):
        return iss.items
    if data.get("schema") != SCHEMA:
        iss.error("schema.mismatch", "/schema", f"precisa ser {SCHEMA!r}")
        return iss.items
    if not _is_int(data.get("version")) or data.get("version") != VERSION:
        iss.error("version.unsupported", "/version", f"versão suportada: {VERSION}")
        return iss.items
    for k in ("document", "edit", "words", "library"):
        if k in data:
            file_ref(data[k], "/" + k)
    if isinstance(data.get("blender"), dict) and fields(data["blender"], {"version"}, {"version"}, "/blender") \
            and data["blender"].get("version") != R.BLENDER_VERSION:
        iss.error("blender.version_mismatch", "/blender/version", f"o Blender é fixado em {R.BLENDER_VERSION}")
    elif not isinstance(data.get("blender"), dict) and "blender" in data:
        iss.error("type.invalid", "/blender", "precisa ser objeto")
    if isinstance(data.get("builder"), dict) and fields(data["builder"], {"version"}, {"version"}, "/builder") \
            and data["builder"].get("version") != R.BUILDER_VERSION:
        iss.error("builder.version_mismatch", "/builder/version",
                  f"input escrito para o construtor {data['builder'].get('version')!r}; o atual é {R.BUILDER_VERSION}")
    elif not isinstance(data.get("builder"), dict) and "builder" in data:
        iss.error("type.invalid", "/builder", "precisa ser objeto")
    if "fps" in data and data["fps"] != R.FRAME["fps"]:
        iss.error("value.invalid", "/fps", f"o cenário é a {R.FRAME['fps']} fps")
    int_field(data, "seed", "", 0, R.SEED_MAX)
    total = int_field(data, "totalFrames", "", 1)
    int_field(data, "sceneStartFrame", "", 0)
    if isinstance(data.get("output"), dict):
        if fields(data["output"], {"dir"}, {"dir"}, "/output") and not _abs_path(data["output"].get("dir")):
            iss.error("value.invalid", "/output/dir", "caminho absoluto")
    elif "output" in data:
        iss.error("type.invalid", "/output", "precisa ser objeto")

    # takes
    take_ids = set()
    takes = data.get("takes")
    take_sum = 0
    if not isinstance(takes, list) or not takes:
        iss.error("type.invalid", "/takes", "lista não vazia")
        takes = []
    for i, t in enumerate(takes):
        p = pointer("takes", i)
        if not fields(t, _TAKE, _TAKE, p):
            continue
        if not isinstance(t.get("id"), str) or t["id"] in take_ids:
            iss.error("id.invalid", p + "/id", "id de take único")
        else:
            take_ids.add(t["id"])
        sf = int_field(t, "startFrame", p, 0)
        n = int_field(t, "frames", p, 1)
        if sf is not None and sf != take_sum:
            iss.error("timing.not_contiguous", p + "/startFrame", f"esperado {take_sum}")
        take_sum += n or 0

    # rooms
    rooms = data.get("rooms")
    room_frames: dict = {}
    cursor = 0
    if not isinstance(rooms, list) or not rooms:
        iss.error("type.invalid", "/rooms", "lista não vazia")
        rooms = []
    for i, r in enumerate(rooms):
        p = pointer("rooms", i)
        if not fields(r, _ROOM, _ROOM, p):
            continue
        if not isinstance(r.get("id"), str) or r["id"] in room_frames:
            iss.error("id.invalid", p + "/id", "id de sala único")
        if r.get("take") is not None and r.get("take") not in take_ids:
            iss.error("ref.take_unknown", p + "/take", "take fora de takes[]")
        sf = int_field(r, "startFrame", p, 0)
        n = int_field(r, "frames", p, 1)
        if sf is not None and sf != cursor:
            iss.error("timing.not_contiguous", p + "/startFrame", f"esperado {cursor}")
        cursor += n or 0
        if isinstance(r.get("id"), str):
            room_frames[r["id"]] = (sf or 0, n or 0)
        if not isinstance(r.get("takeHash"), str) or not SHA256.match(r["takeHash"]):
            iss.error("value.invalid", p + "/takeHash", "SHA-256 em hexadecimal minúsculo")
        evs = r.get("events")
        if not isinstance(evs, list):
            iss.error("type.invalid", p + "/events", "lista")
            continue
        for j, ev in enumerate(evs):
            ep = p + f"/events/{j}"
            if not fields(ev, _EVENT, _EVENT, ep):
                continue
            if ev.get("do") not in R.EVENT_ACTIONS:
                iss.error("ref.action_unknown", ep + "/do", f"ação desconhecida {ev.get('do')!r}")
            if ev.get("target") is not None and not isinstance(ev.get("target"), str):
                iss.error("type.invalid", ep + "/target", "id de luz ou null")
            f0 = int_field(ev, "frame", ep, 0, (n - 1) if n else None)
            if ev.get("frames") is not None:
                fn = int_field(ev, "frames", ep, 1)
                if f0 is not None and fn is not None and n and f0 + fn > n:
                    iss.error("event.out_of_room", ep + "/frames", "o evento passa do fim da sala")
    if total is not None and rooms and cursor != total:
        iss.error("timing.total_mismatch", "/totalFrames", f"as salas somam {cursor} quadros")
    if total is not None and takes and abs(take_sum - total) > 1:
        iss.error("timing.total_mismatch", "/takes", f"os takes somam {take_sum} quadros e a cena {total}; tolerância de 1")

    # profile
    prof = data.get("profile")
    if isinstance(prof, dict):
        pid = prof.get("id")
        spec = R.PROFILES.get(pid) if isinstance(pid, str) else None
        if spec is None:
            iss.error("profile.unknown", "/profile/id", f"perfil canônico: {', '.join(R.PROFILES)}")
        elif spec["engine"] is None:
            iss.error("profile.not_rendered", "/profile/id", f"{pid} roda sem Blender (python -m scene3d.lint)")
        else:
            sel = spec["select"]
            fields(prof, _PROFILE_BASE | {sel}, _PROFILE_BASE | {sel}, "/profile")
            for k in ("engine", "samples", "threads", "width", "height"):
                if k in prof and prof[k] != spec[k]:
                    iss.error("profile.mismatch", f"/profile/{k}",
                              f"{pid} usa {k} = {spec[k]!r} (registry.PROFILES); o perfil não se ajusta por input")
            if sel == "frames" and "frames" in prof:
                fr = prof["frames"]
                if not (isinstance(fr, list) and fr and all(_is_int(x) for x in fr)):
                    iss.error("type.invalid", "/profile/frames", "lista não vazia de quadros")
                elif fr != sorted(set(fr)):
                    iss.error("value.invalid", "/profile/frames", "quadros em ordem crescente, sem repetição")
                elif total is not None and (fr[0] < 0 or fr[-1] >= total):
                    iss.error("value.out_of_range", "/profile/frames", f"quadros de 0 a {total - 1}")
                elif spec.get("perTake") and room_frames:
                    for rid, (s, n) in room_frames.items():
                        k = sum(1 for x in fr if s <= x < s + n)
                        if k > spec["maxFrames"]:
                            iss.error("value.out_of_range", "/profile/frames",
                                      f"{pid}: no máximo {spec['maxFrames']} quadros por take; a sala {rid} tem {k}")
            if sel == "range" and "range" in prof:
                rg = prof["range"]
                if not (isinstance(rg, list) and len(rg) == 2 and all(_is_int(x) for x in rg)):
                    iss.error("type.invalid", "/profile/range", "[primeiro, fim) em quadros da cena")
                elif not (0 <= rg[0] < rg[1] <= (total if total is not None else rg[1])):
                    iss.error("value.out_of_range", "/profile/range", f"0 <= primeiro < fim <= {total}")
                elif spec.get("maxFrames") and rg[1] - rg[0] > spec["maxFrames"]:
                    iss.error("value.out_of_range", "/profile/range",
                              f"{pid}: no máximo {spec['maxFrames']} quadros ({spec['maxFrames'] / R.FRAME['fps']:.0f} s)")
    elif "profile" in data:
        iss.error("type.invalid", "/profile", "precisa ser objeto")

    for field, rule, refused in (
            ("masks", "a máscara sai de uma sessão do Workbench, separada do render da sala",
             isinstance(prof, dict) and prof.get("engine") != "workbench"),
            ("probes", "a luz é medida na sala sem as pessoas: tire people", "people" in data)):
        if field not in data:
            continue
        ids = data[field]
        if not (isinstance(ids, list) and ids and all(isinstance(m, str) for m in ids) and len(set(ids)) == len(ids)):
            iss.error("type.invalid", "/" + field, "lista não vazia de ids de sala, sem repetição (sem nenhuma, omita o campo)")
        else:
            for i, m in enumerate(ids):
                if m not in room_frames:
                    iss.error("ref.room_unknown", pointer(field, i), f"{m!r} não é uma sala de rooms[]")
        if refused:
            iss.error("value.invalid", "/" + field, rule)

    # assets
    assets = data.get("assets")
    if not isinstance(assets, list):
        iss.error("type.invalid", "/assets", "lista")
        assets = []
    for i, a in enumerate(assets):
        p = pointer("assets", i)
        if not fields(a, _ASSET, _ASSET, p):
            continue
        if a.get("license") not in ACCEPTED_LICENSES:
            iss.error("asset.license_not_accepted", p + "/license", license_message(a.get("id"), a.get("license")))
        files = a.get("files")
        if not isinstance(files, list) or not files:
            iss.error("type.invalid", p + "/files", "lista não vazia")
            continue
        for j, f in enumerate(files):
            fp = p + f"/files/{j}"
            if not fields(f, _ASSET_FILE, _ASSET_FILE, fp):
                continue
            if f.get("role") not in FILE_ROLES:
                iss.error("value.invalid", fp + "/role", f"papel do arquivo: {', '.join(FILE_ROLES)}")
            if not _is_int(f.get("bytes")) or f["bytes"] <= 0:
                iss.error("value.invalid", fp + "/bytes", "inteiro positivo")
            file_ref({"path": f.get("path"), "sha256": f.get("sha256")}, fp)

    # people (F2): one entry per cast slot of a room, with the room's take hash covering it
    if "people" in data:
        people = data["people"]
        if not isinstance(people, list) or not people:
            iss.error("type.invalid", "/people", "lista não vazia (sem pessoa gravada, omita o campo)")
            people = []
        seen = set()
        for i, p in enumerate(people):
            pp = pointer("people", i)
            if not fields(p, _PERSON, _PERSON, pp):
                continue
            if p.get("room") not in room_frames:
                iss.error("ref.room_unknown", pp + "/room", f"{p.get('room')!r} não é uma sala de rooms[]")
            if (p.get("room"), p.get("slot")) in seen:
                iss.error("id.duplicate", pp + "/slot", "a mesma pessoa duas vezes na sala")
            seen.add((p.get("room"), p.get("slot")))
            if p.get("mode") not in R.CAST_MODES:
                iss.error("value.invalid", pp + "/mode", f"modo: {', '.join(R.CAST_MODES)}")
            m = p.get("material")
            if fields(m, _PERSON_MATERIAL | {"follow"}, _PERSON_MATERIAL, pp + "/material"):
                if m.get("slot") != p.get("slot") or m.get("mode") != p.get("mode"):
                    iss.error("value.invalid", pp + "/material", "slot e mode do material diferem da pessoa")
                for k in ("fgr", "pha"):
                    if not isinstance(m.get(k), str) or not SHA256.match(m[k]):
                        iss.error("value.invalid", pp + f"/material/{k}", "SHA-256 em hexadecimal minúsculo")
                plane = m.get("plane")
                if not (isinstance(plane, list) and len(plane) == 4 and all(
                        isinstance(c, list) and len(c) == 3 and all(isinstance(v, (int, float)) and not isinstance(v, bool)
                                                                   for v in c) for c in plane)):
                    iss.error("type.invalid", pp + "/material/plane", "quatro cantos [x, y, z]")
                if not _is_int(m.get("frames")) or (p.get("room") in room_frames and m["frames"] != room_frames[p["room"]][1]):
                    iss.error("value.invalid", pp + "/material/frames", "os quadros do take da sala")
                if "follow" in m and fields(m["follow"], _FOLLOW, _FOLLOW, pp + "/material/follow"):
                    wrong = _follow_problem(m["follow"], m.get("frames")) or (
                        "só no modo layer" if m.get("mode") != "layer" else None)
                    if wrong:
                        iss.error("value.invalid", pp + "/material/follow", wrong)
            file_ref(p.get("sequence"), pp + "/sequence")

    # screens: one entry per prop of a room with a live screen
    if "screens" in data:
        screens = data["screens"]
        if not isinstance(screens, list) or not screens:
            iss.error("type.invalid", "/screens", "lista não vazia (sem tela viva, omita o campo)")
            screens = []
        seen = set()
        for i, s in enumerate(screens):
            sp = pointer("screens", i)
            if not fields(s, _SCREEN, _SCREEN, sp):
                continue
            room, prop = s.get("room"), s.get("prop")
            if not isinstance(room, str) or room not in room_frames:
                iss.error("ref.room_unknown", sp + "/room", f"{room!r} não é uma sala de rooms[]")
                continue
            if not isinstance(prop, str) or (room, prop) in seen:
                iss.error("id.duplicate", sp + "/prop", "id de objeto, uma vez por sala")
                continue
            seen.add((room, prop))
            m = s.get("material")
            if fields(m, _SCREEN_MATERIAL, _SCREEN_MATERIAL, sp + "/material"):
                if m.get("prop") != prop:
                    iss.error("value.invalid", sp + "/material/prop", "o material é de outro objeto")
                if not isinstance(m.get("video"), str) or not SHA256.match(m["video"]):
                    iss.error("value.invalid", sp + "/material/video", "SHA-256 em hexadecimal minúsculo")
                if not _is_int(m.get("frames")) or m["frames"] != room_frames[room][1]:
                    iss.error("value.invalid", sp + "/material/frames", "os quadros da sala")
                for k in ("start", "end"):
                    v = m.get(k)
                    if not (k == "end" and v is None) and (isinstance(v, bool) or not isinstance(v, (int, float)) or v < 0):
                        iss.error("value.invalid", sp + f"/material/{k}", "segundos do vídeo, a partir de 0")
                if not (isinstance(m.get("size"), list) and len(m["size"]) == 2 and all(_is_int(v) and v > 0 for v in m["size"])):
                    iss.error("type.invalid", sp + "/material/size", "[largura, altura] em px")
            file_ref(s.get("sequence"), sp + "/sequence")
    return iss.items

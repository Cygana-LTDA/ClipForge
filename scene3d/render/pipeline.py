"""The render command: validate, resolve, write the builder input, queue, run Blender, encode, hash
(docs/index.html#cenario-3d-render).

Two shapes, by the profile's `select` (validate/registry.py):

- frames (N1 sketch, N3 look, N4 proof): the chosen frames come out as PNG. Every frame has a
  cache key (resolve.frame_cache_key: take hash + profile + pinned versions + frame inside the
  take); frames already in the cache are not rendered again, and the rest render in ONE Blender
  session (opening Blender and compiling shaders can cost more than a cheap preview).
- range (N2 animatic, N5 segment, N6 draft, N7 delivery): the range is cut into one CHUNK PER TAKE
  (the part of the range inside each room). Each chunk is its own MP4, saved in the cache under a
  key (take hash + profile + versions + frames inside the take + encoder) with a manifest carrying
  its SHA-256 and the pixel hash of every frame. The missing chunks render in Blender sessions of
  one or more consecutive takes (F3, render/sessions.py: joined only when reopening Blender would
  cost too much next to the work). A crash or a cancel loses only the session in progress, and
  the next run resumes from the chunks on disk (docs/index.html#cenario-3d-memoria). The chunks are then
  joined by stream copy into the final MP4; the N2 animatic gets the takes' sound (render/audio.py)
  and every range output gets the flash check (render/flashcheck.py) in its manifest.

Queue: a preview (`queue: short`) is one short job for the whole run; a long render takes one
turn per chunk (queue.py). Cached work never waits in the queue.

Safety of partial files: everything Blender and FFmpeg write goes to `<out>/.partial/<run id>/`,
which is removed on success, failure, timeout and Ctrl+C alike. A file reaches the cache or the
output folder only by os.replace of a complete copy that passed its check (PNG size and pixel hash;
MP4 through ffprobe), so a reader never sees half a file. The cache entry's manifest is written
after its file and its SHA-256 is checked on every reuse: a file that does not match is rendered
again, never trusted.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
import shutil
import time
import uuid
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from scene3d.builder import plan
from scene3d.builder.impl import CAST_MODES, DEFERRED
from scene3d.library.catalog import Library, load_library
from scene3d.library.credits import credit_entries, write_credits
from scene3d.library.imagesize import image_info
from scene3d.validate import moves
from scene3d.validate import registry as R
from scene3d.validate.build_input import build_render_input, profile_block
from scene3d.validate.issues import ValidationFailed, canonical_json, loads_strict, read_text
from scene3d.validate.render_input import validate_render_input
from scene3d.validate.resolve import frame_cache_key, profile_for_key

from . import audio, encode, flashcheck, images, masks, queue, relight, screens
from . import sessions as sessions_mod
from .blender import Blender, BlenderError
from .timings import Timings
from .tools import cache_root

RESULT_SCHEMA = "clipforge.scene3d-render-result"
RESULT_VERSION = 1
CHUNK_KEY_SCHEMA = "scene3d-chunk-key/1"


class RenderError(RuntimeError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


@dataclass
class Request:
    document: Path
    profile: str
    out_dir: Path | None = None
    frames: list[int] | None = None
    range_: list[int] | None = None
    words: Path | None = None
    edit: Path | None = None
    library: Library | None = None
    assets_root: Path | None = None
    queue: bool = True
    cache: bool = True
    timeout: float | None = None
    encoder: str = "auto"
    log: object = field(default=print, repr=False)
    # F2: --matte TAKE=folder (scene3d.person.footage.env_overrides) and the approval file of the
    # delivery gate (default <document>.approval.json, scene3d/approval)
    matte: dict | None = None
    approval: Path | None = None
    # F3: `takes` limits a range profile to these takes (consecutive in the scene), so after a
    # comment on one take only that take renders and is saved again (the others come from the
    # cache when the whole piece is assembled); `audio` False renders the N2 animatic without the
    # takes' sound (render/audio.py), for edits whose raw files are not on this machine.
    takes: list[str] | None = None
    audio: bool = True
    # The room without the filmed person's shadow (`--clean-plate`): a plate for compositing by hand
    # or for judging the room alone. Never a delivery, an approval basis or a source of the ad.
    clean_plate: bool = False


# Range profiles whose MP4 carries the takes' sound (F3, render/audio.py): the N2 animatic.
AUDIO_PROFILES = ("N2",)


# ---------------------------------------------------------------- small helpers


def _write_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_name(path.name + f".{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def _copy_atomic(src: Path, dst: Path) -> None:
    """Complete copy under a temporary name, then os.replace: readers see the old file or the new
    one, never half of it (works across drives, unlike a rename)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_name(dst.name + f".{uuid.uuid4().hex[:8]}.tmp")
    try:
        shutil.copyfile(src, tmp)
        os.replace(tmp, dst)
    finally:
        tmp.unlink(missing_ok=True)


def timeout_for(engine: str, frames: int, forecast: float = 0.0) -> float:
    """Process timeout of one Blender session (registry.SECONDS_PER_FRAME etc.). `forecast`, measured
    on this machine (render/timings.py), only raises it: a room slower than F0's is not a hung Blender."""
    return max(R.SESSION_SECONDS + frames * R.SECONDS_PER_FRAME[engine], forecast) * R.TIMEOUT_FACTOR


def chunk_key(take_hash: str, profile: dict, first_in_take: int, end_in_take: int, encoder: str, klass: str) -> str:
    material = {"schema": CHUNK_KEY_SCHEMA, "take": take_hash, "profile": profile_for_key(profile),
                "blender": R.BLENDER_VERSION, "builder": R.BUILDER_VERSION, "frames": [first_in_take, end_in_take],
                "encoder": encoder, "encode": klass}
    return hashlib.sha256(canonical_json(material)).hexdigest()


def refuse_deferred(scene_data: dict) -> None:
    """The builder lacks the card mode until F2/F4: refuse before queueing, not inside Blender."""
    for room in scene_data.get("rooms", []):
        for person in room.get("cast", []):
            if person.get("mode") not in CAST_MODES:
                raise RenderError("cast.mode_not_available",
                                  f"sala {room.get('id')!r}: o modo {person.get('mode')!r} ainda não renderiza "
                                  f"({DEFERRED.get(('cast', person.get('mode')), 'sem fase')})")


def people_resolver(req: Request, log):
    """The render input's people[] (F2): for each cast entry, its recording from the ad's edit
    (scene3d/person/footage.py) and the PNG sequence the builder loads (person/sequence.py). A
    layer without a recording renders the room without the shadow, and says so; a card without one,
    or a card with a moving camera, is refused here, before the queue."""
    def resolve(scene) -> list:
        from scene3d.builder.impl import cast_refusal
        from scene3d.library.fetch import sha256_file
        from scene3d.person import footage, sequence
        rig = scene.data["camera"]["rig"]
        entries = []
        for cf in footage.cast_footage(scene, req.matte):
            for note in cf.notes:
                log(f"aviso pessoa {cf.slot} ({cf.take}): {note}")
            known = len(cf.notes)
            refusal = cast_refusal(cf.mode, rig, cf.footage is not None)
            if refusal:
                raise RenderError(refusal[0], f"sala {cf.room!r}, {cf.slot}: {refusal[1]}"
                                  + (f" ({cf.reason})" if cf.reason else ""))
            if cf.footage is None:
                log(f"pessoa {cf.slot} ({cf.take}): sem recorte, a sala sai sem a sombra dela ({cf.reason})")
                continue
            if not moves.holds_layer(scene.data["camera"]):
                log(f"pessoa {cf.slot} ({cf.take}): a sombra da camada só existe com a câmera parada ou no push-in")
                continue
            m = footage.material(cf, scene.data["camera"])
            for note in cf.notes[known:]:               # why the shadow could not follow her feet
                log(f"aviso pessoa {cf.slot} ({cf.take}): {note}")
            manifest = sequence.prepare(m, cf.footage, cf.mode, log=log)
            entries.append({"room": cf.room, "slot": cf.slot, "mode": cf.mode, "material": m,
                            "sequence": {"path": str(manifest.resolve()), "sha256": sha256_file(manifest)}})
        return entries
    return resolve


def _cached(entry_png: Path, entry_json: Path) -> dict | None:
    """A cache entry whose file still has the SHA-256 its manifest recorded, else None."""
    try:
        meta = json.loads(entry_json.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not entry_png.is_file() or images.file_hash(entry_png) != meta.get("sha256"):
        return None
    return meta


# ---------------------------------------------------------------- one Blender session


def run_unit(data: dict, unit_profile: dict, blender: Blender, work: Path, timeout: float | None, log,
             forecast: float = 0.0) -> tuple[list, dict]:
    """One builder session for `unit_profile` (frames or range narrowed from the input's). Returns
    (frames, result): the rendered frames [{"frame", "room", "path", "pixelSha256", "seconds"}],
    checked against what was asked (the builder's output is untrusted), and its result.json."""
    unit = copy.deepcopy(data)
    unit["profile"] = unit_profile
    unit["output"]["dir"] = str(work / "frames")
    issues = [i for i in validate_render_input(unit) if i.severity == "error"]
    if issues:
        raise RenderError("input.invalid", "input do pedaço inválido: " + "; ".join(i.line() for i in issues))
    (work / "frames").mkdir(parents=True, exist_ok=True)
    input_path = work / "input.json"
    _write_json_atomic(input_path, unit)
    expected = list(unit_profile["frames"]) if "frames" in unit_profile else list(range(*unit_profile["range"]))
    engine = unit_profile["engine"]
    limit = timeout if timeout is not None else timeout_for(engine, len(expected), forecast)
    t0 = time.monotonic()

    def on_event(ev):
        if ev.get("event") == "frame":
            log(f"  quadro {ev.get('frame')} ({ev.get('room')}): {ev.get('seconds')} s")

    try:
        code = blender.run(input_path, unit_profile["threads"], limit, work / "blender.log", on_event)
    except BlenderError as e:
        raise RenderError(e.code, str(e)) from None
    result_path = work / "frames" / "result.json"
    try:
        result = loads_strict(read_text(result_path))
    except Exception:
        raise RenderError("builder.no_result", f"o construtor saiu com {code} sem result.json válido "
                                               f"(log: {work / 'blender.log'})") from None
    if code != 0 or not result.get("ok"):
        err = result.get("error") or {}
        raise RenderError(str(err.get("code", "builder.failed")),
                          f"construtor (saída {code}): {err.get('message', '?')} (log: {work / 'blender.log'})")
    got = [f.get("frame") for f in result.get("frames", []) if isinstance(f, dict)]
    if got != expected:
        raise RenderError("builder.frames_mismatch", f"o construtor devolveu os quadros {got[:8]}..., esperado {expected[:8]}...")
    out = []
    w, h = unit_profile["width"], unit_profile["height"]
    for f in result["frames"]:
        path = work / "frames" / plan.frame_name(f["frame"])
        if not path.is_file():
            raise RenderError("builder.frame_missing", f"quadro {f['frame']} sem arquivo")
        iw, ih, _ = image_info(path)
        if (iw, ih) != (w, h):
            raise RenderError("builder.frame_size", f"quadro {f['frame']} tem {iw}x{ih}; o perfil pede {w}x{h}")
        out.append({"frame": f["frame"], "room": f.get("room"), "path": path, "seconds": f.get("seconds"),
                    "blackout": f.get("blackout") is True})
    if "range" in unit_profile:
        hashes = images.sequence_pixel_hashes(work / "frames", expected[0], len(expected), w, h)
    else:
        hashes = [images.pixel_hash(f["path"]) for f in out]
    for f, hsh in zip(out, hashes):
        f["pixelSha256"] = hsh
    log(f"  sessão do Blender: {time.monotonic() - t0:.1f} s, {len(out)} quadro(s)")
    return out, result


# ---------------------------------------------------------------- the command


def render(req: Request, blender: Blender | None = None) -> dict:
    log = req.log or (lambda *_: None)
    doc = Path(req.document).resolve()
    if req.clean_plate:
        _refuse_clean_plate(req, doc)
    out = Path(req.out_dir).resolve() if req.out_dir else doc.parent / "render"
    out.mkdir(parents=True, exist_ok=True)
    budgets: dict = {}
    data = build_render_input(doc, req.profile, output_dir=out / ".partial", frames=req.frames, range_=req.range_,
                              words_path=req.words, assets_root=req.assets_root, library=req.library,
                              check_files=True, edit_path=req.edit, people=None if req.clean_plate else people_resolver(req, log),
                              screens=lambda scene: screens.input_entries(scene, doc, log),
                              room_budgets=budgets)
    refuse_deferred(loads_strict(read_text(doc)))
    pid = data["profile"]["id"]
    if req.takes:
        # F3 "salvar só o take alterado": the range of the listed takes (render/sessions.py)
        if R.PROFILES[pid]["select"] != "range" or req.range_ is not None:
            raise ValueError("--takes vale para os perfis de intervalo (N2, N5, N6, N7) e substitui --range")
        data["profile"]["range"] = sessions_mod.range_of_takes(data["rooms"], req.takes)
        issues = [i for i in validate_render_input(data) if i.severity == "error"]
        if issues:
            raise ValidationFailed("input do construtor", issues)
    if pid == "N7":
        # the delivery runs only on the takes the user approved (docs/index.html#cenario-3d-aprovacao)
        from scene3d.approval.gate import delivery_refusal
        refusal = delivery_refusal(doc, data, req.approval)
        if refusal:
            raise RenderError(*refusal)
    spec = R.PROFILES[pid]
    stem = f"{doc.stem}-{pid}"
    if spec["select"] == "range" and data["profile"]["range"] != [0, data["totalFrames"]]:
        stem += "-{}-{}".format(*data["profile"]["range"])
    if req.clean_plate:
        # its own name: the plate never replaces the piece's render nor is found in its place
        stem += "-clean-plate"
        log("prancha limpa: a sala sai sem a sombra da pessoa; não serve para aprovação, entrega nem anúncio")
    _write_json_atomic(out / f"{stem}.input.json", data)
    blender = blender or Blender()
    run_dir = out / ".partial" / uuid.uuid4().hex[:12]
    cache = cache_root() if req.cache else None
    t0 = time.monotonic()
    try:
        lights = _relight(req, data, doc, out, run_dir, cache, blender, log, budgets)
        mask_files = _render_masks(data, doc, stem, out, run_dir, cache, blender, log, req, budgets)
        if spec["select"] == "frames":
            body = _render_frames(req, data, stem, out, run_dir, cache, blender, log, budgets)
        else:
            body = _render_range(req, data, stem, out, run_dir, cache, blender, log, budgets)
    finally:
        shutil.rmtree(run_dir, ignore_errors=True)
        try:
            (out / ".partial").rmdir()       # only when empty (another run may be using it)
        except OSError:
            pass
    manifest = {"schema": RESULT_SCHEMA, "version": RESULT_VERSION, "document": data["document"],
                "profile": data["profile"], "blender": data["blender"], "builder": data["builder"],
                "rooms": [{"id": r["id"], "take": r["take"], "takeHash": r["takeHash"]} for r in data["rooms"]],
                "seconds": round(time.monotonic() - t0, 3), **body}
    if req.clean_plate:
        manifest["cleanPlate"] = True        # additive: absent in every other render
    if mask_files:
        manifest["masks"] = mask_files       # additive: only a scene with props[].front has it
    if lights:
        manifest["relight"] = lights         # additive: only a scene with cast[].relight has it
    _note_credits(req, data, manifest, out / f"{stem}.creditos.txt", log)
    _write_json_atomic(out / f"{stem}.json", manifest)
    return manifest


def _refuse_clean_plate(req: Request, doc: Path) -> None:
    """What a clean plate cannot be: the delivery, a render of a recording (--matte), or a room whose
    person is a card (the card IS in the room's picture, so there is no plate without her)."""
    if R.canonical_profile(req.profile) == "N7":
        raise ValueError("--clean-plate não vale para a entrega (N7): a sala aprovada tem a sombra da pessoa")
    if req.matte:
        raise ValueError("--clean-plate e --matte se contradizem: a prancha limpa não usa recorte")
    rooms = loads_strict(read_text(doc)).get("rooms")
    for room in rooms if isinstance(rooms, list) else []:
        cast = room.get("cast") if isinstance(room, dict) else None
        if any(isinstance(p, dict) and p.get("mode") == "card" for p in (cast if isinstance(cast, list) else [])):
            raise ValueError(f"--clean-plate só vale para a pessoa em camada; a sala {room.get('id')!r} usa o cartão")


def _note_credits(req: Request, data: dict, manifest: dict, path: Path, log) -> None:
    """CC BY assets (decision of the user, 19/12/2026): `credits` in the manifest, only when the scene
    uses one (a manifest without CC BY is unchanged), and `<stem>.creditos.txt` next to it, ready for the
    post's description. A stale file of this same output is removed when the scene no longer needs it,
    so the folder never shows a credit the video does not. N7, the delivery, says it out loud."""
    library = req.library or load_library(Path(data["library"]["path"]))
    entries = credit_entries(library, [a["id"] for a in data["assets"]])
    if not entries:
        path.unlink(missing_ok=True)
        return
    manifest["credits"] = entries
    write_credits(path, entries)
    names = ", ".join(e["asset"] for e in entries)
    if data["profile"]["id"] == "N7":
        log(f"! crédito pendente: a entrega usa {len(entries)} asset(s) CC BY ({names}); cole {path} "
            "na descrição do post")
    else:
        log(f"créditos CC BY ({names}) em {path}")


def _declare(prof: dict, budgets: dict, rooms: list[str], log) -> dict | None:
    """The scheduler declaration of the rooms this run renders (queue.declaration), logged once. A room
    without a known budget makes it None: the table row's ceiling, the safe reading."""
    if not rooms or any(r not in budgets for r in rooms):
        return None
    declare = queue.declaration(prof, [budgets[r] for r in dict.fromkeys(rooms)])
    if declare:
        log(f"  agendador: declara {declare['ramMiB']} MiB de RAM e {declare['vramMiB']} MiB de VRAM "
            f"(orçamento de {', '.join(dict.fromkeys(rooms))})")
    return declare


def _forecast(times: Timings, sessions: list[dict], log) -> float:
    """Forecast of the Blender sessions of this run ({room: frames} each), logged with its source."""
    total = sum(times.session_seconds(s) for s in sessions)
    log(f"  previsão: {total:.0f} s de render ({times.source({room for s in sessions for room in s})})")
    return total


def _relight(req: Request, data: dict, doc: Path, out: Path, run_dir: Path, cache: Path | None, blender, log,
             budgets: dict) -> list[dict]:
    """`relight[]` of the manifest: how lit each person with cast[].relight is in every frame of the rooms
    this run shows (render/relight.py)."""
    document = loads_strict(read_text(doc))
    shown = masks.rendered_rooms(data)
    rooms = {r["id"]: r for r in data["rooms"]}
    wanted = [r for r in document["rooms"] if r["id"] in shown and relight.people(r)]
    if req.clean_plate or not wanted:
        return []
    look, estimate = document["look"]["preset"], data["profile"]["id"] not in relight.MEASURED
    found = {}                                               # room id: (source, key or None, {slot: gains})
    for r in wanted:
        known = relight.without_blender(r, rooms[r["id"]], data["seed"], look, estimate)
        if known is not None:
            found[r["id"]] = (known[0], None, {p["slot"]: known[1] for p in relight.people(r)})
    measure = [r for r in wanted if r["id"] not in found]
    if measure:
        # the room without the recording: its shadow would darken the column, and its hash is not the
        # recording's, so a new take of the same speech finds the measure in the cache
        unit = build_render_input(doc, "N3", output_dir=out / ".partial", words_path=req.words,
                                  frames=sorted(rooms[r["id"]]["startFrame"] for r in measure),
                                  assets_root=req.assets_root, library=req.library, check_files=True, edit_path=req.edit,
                                  screens=lambda scene: screens.input_entries(scene, doc, log))
        keys = {r["id"]: relight.key(r["takeHash"]) for r in unit["rooms"]}
        for r in measure:
            slots = {p["slot"] for p in relight.people(r)}
            entry = _read_measure(cache, keys[r["id"]]) if cache is not None else None
            if entry is not None and slots <= set(entry):
                found[r["id"]] = ("probe", keys[r["id"]], {s: relight.unpack(entry[s]["gains"]) for s in slots})
        missing = [r for r in measure if r["id"] not in found]
        if missing:
            ids = [r["id"] for r in missing]
            unit["profile"]["frames"] = sorted(rooms[i]["startFrame"] for i in ids)
            unit["probes"] = ids
            log(f"luz da sala na pessoa: {', '.join(ids)}")
            cycles = profile_block("N4", frames=unit["profile"]["frames"][:1])      # the measure is made in Cycles
            work = run_dir / "light-session"
            with queue.short_turn(f"scene3d luz {doc.stem}", queue.kind_for(cycles), req.queue,
                                  declare=_declare(cycles, budgets, ids, log), memory_label="light"):
                _, session = run_unit(unit, unit["profile"], blender, work, req.timeout, log)
            made = {f.get("room"): f.get("probe") for f in session.get("rooms", []) if isinstance(f, dict)}
            for r in missing:
                probe = made.get(r["id"]) if isinstance(made.get(r["id"]), dict) else {}
                try:
                    gains = {p["slot"]: relight.check((probe.get(p["slot"]) or {}).get("gains"), rooms[r["id"]]["frames"])
                             for p in relight.people(r)}
                except relight.RelightError as e:
                    raise RenderError(e.code, f"sala {r['id']!r}: {e}") from None
                if cache is not None:
                    (cache / "relight").mkdir(parents=True, exist_ok=True)
                    _write_json_atomic(cache / "relight" / f"{keys[r['id']]}.json", {
                        s: {"gains": relight.pack(g), "light": probe[s].get("light")} for s, g in gains.items()})
                found[r["id"]] = ("probe", keys[r["id"]], gains)
            shutil.rmtree(work, ignore_errors=True)
    return [{"room": r["id"], "take": rooms[r["id"]]["take"], "slot": p["slot"], "startFrame": rooms[r["id"]]["startFrame"],
             "source": found[r["id"]][0],
             **({"key": found[r["id"]][1]} if found[r["id"]][1] else {}),
             "gains": relight.pack(found[r["id"]][2][p["slot"]])} for r in wanted for p in relight.people(r)]


def _read_measure(cache: Path, key: str) -> dict | None:
    try:
        return loads_strict(read_text(cache / "relight" / f"{key}.json"))
    except Exception:                       # absent or unreadable: measured again
        return None


def _render_masks(data: dict, doc: Path, stem: str, out: Path, run_dir: Path, cache: Path | None, blender, log,
                  req: Request, budgets: dict) -> list[dict]:
    """The occlusion masks of the rooms this run shows (render/masks.py), before the room itself: a mask
    that fails must not cost a long render first."""
    if data["profile"]["id"] not in masks.PROFILES or req.clean_plate:
        return []
    shown = masks.rendered_rooms(data)
    wanted = [r for r in masks.rooms_with_front(loads_strict(read_text(doc))) if r in shown]
    rooms = {r["id"]: r for r in data["rooms"]}
    folder = (cache / "masks") if cache is not None else (run_dir / "masks")
    have = {}
    for rid in wanted:
        png = folder / f"{masks.key(rooms[rid]['takeHash'])}.png"
        have[rid] = (png, _cached(png, png.with_suffix(".json")) if cache is not None else None)
    missing = [rid for rid, (_, meta) in have.items() if meta is None]
    if missing:
        unit = masks.session_input(data, missing)
        log(f"máscara do móvel da frente: {', '.join(missing)}")
        work = run_dir / "mask-session"
        with queue.short_turn(f"scene3d máscara {doc.stem}", queue.kind_for(unit["profile"]), req.queue,
                              declare=_declare(unit["profile"], budgets, missing, log), memory_label="mask"):
            run_unit(unit, unit["profile"], blender, work, req.timeout, log)
        for rid in missing:
            made = work / "frames" / plan.mask_name(rid)
            try:
                share = masks.check(made, rid)
            except masks.MaskError as e:
                raise RenderError(e.code, str(e)) from None
            png = have[rid][0]
            _copy_atomic(made, png)
            meta = {"key": png.stem, "sha256": images.file_hash(png), "room": rid, "share": round(share, 4)}
            _write_json_atomic(png.with_suffix(".json"), meta)
            have[rid] = (png, meta)
        shutil.rmtree(work, ignore_errors=True)
    out_list = []
    for rid in wanted:
        png, meta = have[rid]
        dst = out / f"{stem}-mascara-{rid}.png"
        _copy_atomic(png, dst)
        out_list.append({"room": rid, "take": rooms[rid]["take"], "file": str(dst), "key": meta["key"],
                         "sha256": meta["sha256"], "share": meta["share"], "cached": rid not in missing})
    return out_list


def _render_frames(req, data, stem, out, run_dir, cache, blender, log, budgets: dict | None = None) -> dict:
    prof = data["profile"]
    rooms = {r["id"]: r for r in data["rooms"]}
    plan_items = [(sf, item["room"], k) for item in plan.work_frames(data) for sf, k in item["frames"]]
    keys = {sf: frame_cache_key(rooms[room]["takeHash"], prof, k) for sf, room, k in plan_items}
    have: dict[int, dict] = {}
    if cache is not None:
        for sf, key in keys.items():
            meta = _cached(cache / "frames" / f"{key}.png", cache / "frames" / f"{key}.json")
            if meta:
                have[sf] = {"frame": sf, "path": cache / "frames" / f"{key}.png", "pixelSha256": meta["pixelSha256"],
                            "cached": True}
    missing = [sf for sf, _, _ in plan_items if sf not in have]
    session = None
    if missing:
        unit_profile = {**prof, "frames": missing}
        log(f"{prof['id']}: {len(missing)} quadro(s) a renderizar, {len(have)} no cache")
        declare = _declare(prof, budgets or {}, [room for sf, room, _ in plan_items if sf in missing], log)
        times = Timings(cache, prof, budgets or {})
        counts = Counter(room for sf, room, _ in plan_items if sf in missing)
        forecast = _forecast(times, [counts], log)
        with queue.short_turn(f"scene3d {prof['id']} {Path(data['document']['path']).stem}", queue.kind_for(prof),
                              req.queue, declare=declare):
            t0 = time.monotonic()
            frames, session = run_unit(data, unit_profile, blender, run_dir, req.timeout, log, forecast)
            times.record(frames, time.monotonic() - t0)
        for f in frames:
            meta = {"key": keys[f["frame"]], "sha256": images.file_hash(f["path"]), "pixelSha256": f["pixelSha256"],
                    "profile": prof["id"], "frame": f["frame"], "room": f["room"]}
            if cache is not None:
                dst = cache / "frames" / f"{keys[f['frame']]}.png"
                _copy_atomic(f["path"], dst)
                _write_json_atomic(dst.with_suffix(".json"), meta)
            have[f["frame"]] = {"frame": f["frame"], "path": f["path"], "pixelSha256": f["pixelSha256"],
                                "cached": False, "seconds": f["seconds"]}
    folder = out / stem
    listing = []
    for sf, room, k in plan_items:
        f = have[sf]
        dst = folder / plan.frame_name(sf)
        _copy_atomic(f["path"], dst)
        listing.append({"frame": sf, "room": room, "frameInTake": k, "file": str(dst), "key": keys[sf],
                        "sha256": images.file_hash(dst), "pixelSha256": f["pixelSha256"], "cached": f["cached"],
                        **({"seconds": f["seconds"]} if "seconds" in f else {})})
    return {"frames": listing, "session": _session_facts(session)}


def _session_facts(result: dict | None) -> dict | None:
    if not result:
        return None
    rooms = []
    for r in result.get("rooms", []):
        if not isinstance(r, dict):
            continue
        facts = {k: r.get(k) for k in ("room", "engine", "triangles", "texture2k", "buildSeconds", "importedSizes")}
        # procedural props: the triangles Blender measured next to the registry bound (additive,
        # only when the room has them, so a manifest of a room without them is unchanged)
        procedural = [{k: p.get(k) for k in ("id", "procedural", "triangles", "trianglesBudget", "leds")}
                      for p in r.get("props") or [] if isinstance(p, dict) and "procedural" in p]
        if procedural:
            facts["procedural"] = procedural
        rooms.append(facts)
    return {"gpu": result.get("gpu"), "rooms": rooms}


def _render_range(req, data, stem, out, run_dir, cache, blender, log, budgets: dict | None = None) -> dict:
    prof = data["profile"]
    spec = R.PROFILES[prof["id"]]
    klass = spec["encode"]
    first, end = prof["range"]
    encoder = (encode.choose_encoder(klass, prof["width"], prof["height"], prof["threads"])
               if req.encoder == "auto" else req.encoder)
    chunks = []
    for r in data["rooms"]:
        a, b = max(first, r["startFrame"]), min(end, r["startFrame"] + r["frames"])
        if a < b:
            key = chunk_key(r["takeHash"], prof, a - r["startFrame"], b - r["startFrame"], encoder, klass)
            chunks.append({"room": r["id"], "take": r["take"], "range": [a, b], "key": key})
    chunk_dir = (cache / "chunks") if cache is not None else (run_dir / "chunks")
    chunk_dir.mkdir(parents=True, exist_ok=True)
    for c in chunks:
        c["mp4"] = chunk_dir / f"{c['key']}.mp4"
        c["meta"] = _cached(c["mp4"], c["mp4"].with_suffix(".json")) if cache is not None else None
    todo = [c for c in chunks if c["meta"] is None]
    # F3: one Blender session may render several consecutive takes (render/sessions.py); the cache
    # stays one chunk per take, so a changed room still re-renders only its own take
    times = Timings(cache, prof, budgets or {})
    groups = sessions_mod.group_sessions(todo, prof["engine"], times.frame_seconds)
    log(f"{prof['id']}: {len(chunks)} pedaço(s) por take, {len(chunks) - len(todo)} no cache, "
        f"{len(groups)} sessão(ões) do Blender, encoder {encoder}")
    desc = f"scene3d {prof['id']} {Path(data['document']['path']).stem}"
    sessions = []
    long = spec["queue"] == "long"
    # F3.5: the seat between sessions carries the remaining time, weighed by each session's frames
    frames = [g[-1]["range"][1] - g[0]["range"][0] for g in groups]
    declare = _declare(prof, budgets or {}, [c["room"] for c in todo], log) if todo else None
    counts = [sessions_mod.room_frames(g) for g in groups]
    estimate = _forecast(times, counts, log) if groups else 0.0
    turns = queue.LongTurns(desc, len(groups), queue.kind_for(prof), enabled=req.queue and long, frames=frames,
                            estimate_s=estimate, declare=declare)
    short = queue.short_turn(desc, queue.kind_for(prof), req.queue and not long and bool(todo), declare=declare)
    try:
        with short:
            for group, count in zip(groups, counts):
                with turns.chunk(sessions_mod.session_name(group)):
                    work = run_dir / group[0]["key"][:16]
                    span = [group[0]["range"][0], group[-1]["range"][1]]
                    t_session = time.monotonic()
                    frames, session = run_unit(data, {**prof, "range": span}, blender, work, req.timeout, log,
                                               times.session_seconds(count))
                    sessions.append(_session_facts(session))
                    by_frame = {f["frame"]: f for f in frames}
                    for c in group:
                        t_enc = time.monotonic()
                        encode.encode_sequence(work / "frames", c["range"][0], c["range"][1] - c["range"][0], klass,
                                               encoder, prof["threads"], prof["width"], prof["height"], c["mp4"])
                        c["meta"] = {"key": c["key"], "sha256": images.file_hash(c["mp4"]), "encoder": encoder,
                                     "encode": klass, "profile": prof["id"], "room": c["room"], "take": c["take"],
                                     "range": c["range"], "encodeSeconds": round(time.monotonic() - t_enc, 3),
                                     "frames": [{"frame": k, "pixelSha256": by_frame[k]["pixelSha256"]}
                                                for k in range(*c["range"])]}
                        _write_json_atomic(c["mp4"].with_suffix(".json"), c["meta"])
                    times.record(frames, time.monotonic() - t_session)
                    shutil.rmtree(work, ignore_errors=True)
    finally:
        turns.close()
    final = out / f"{stem}.mp4"
    total = end - first
    if len(chunks) == 1:
        _copy_atomic(chunks[0]["mp4"], final)
    else:
        encode.concat([c["mp4"] for c in chunks], final, prof["width"], prof["height"], total)
    extra = {}
    if prof["id"] in AUDIO_PROFILES and req.audio:
        try:
            segs = audio.segments(data["rooms"], audio.take_sources(Path(data["edit"]["path"])), first, end, data["fps"])
            audio.mux(final, segs, prof["width"], prof["height"], total)
        except audio.AudioError as e:
            final.unlink(missing_ok=True)
            raise RenderError(e.code, str(e)) from None
        extra["audio"] = {"source": "edit.json", "segments": [
            {"room": s["room"], "take": s["take"], "seconds": round(s["seconds"], 6), "start": round(s["start"], 6),
             "file": None if s["file"] is None else str(s["file"]), "audio": s["audio"]} for s in segs]}
        log(f"  áudio do N2: {sum(1 for s in segs if s['file'])} take(s) com som, "
            f"{sum(1 for s in segs if not s['file'])} em silêncio")
    # F3: flash rule (WCAG 2.3.1, scene3d.lint.flash) on every frame the user will see
    extra["flash"] = flashcheck.check_mp4(final, total, first, data["fps"])
    if not extra["flash"]["ok"]:
        w = extra["flash"]["worst"]
        log(f"  aviso flash.too_many: {w['flashes']:g} flashes em 1 s a partir do quadro {w['frame']} da cena "
            f"(limite {extra['flash']['maxPerSecond']})")
    rendered = [c["take"] or c["room"] for c in todo]
    if rendered:
        log(f"  refeitos: {', '.join(rendered)}; do cache: "
            f"{', '.join(c['take'] or c['room'] for c in chunks if c not in todo) or 'nenhum'}")
    return {"mp4": str(final), "sha256": images.file_hash(final), "encoder": encoder, "frames": total,
            "chunks": [{"room": c["room"], "take": c["take"], "range": c["range"], "key": c["key"],
                        "sha256": c["meta"]["sha256"], "cached": c not in todo,
                        "frames": c["meta"]["frames"]} for c in chunks],
            "queueWaits": turns.waits, "sessions": sessions,
            "blenderSessions": [[c["take"] or c["room"] for c in g] for g in groups], **extra}

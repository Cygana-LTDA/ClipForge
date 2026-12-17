"""The render command: validate, resolve, write the builder input, queue, run Blender, encode, hash
(docs/modulo-cenario-3d.md, 7.6, 7.9 and 7.10).

Two shapes, by the profile's `select` (validate/registry.py):

- frames (N1 sketch, N3 look, N4 proof): the chosen frames come out as PNG. Every frame has a
  cache key (resolve.frame_cache_key: take hash + profile + pinned versions + frame inside the
  take); frames already in the cache are not rendered again, and the rest render in ONE Blender
  session (opening Blender and compiling shaders can cost more than a cheap preview).
- range (N2 animatic, N5 segment, N6 draft, N7 delivery): the range is cut into one CHUNK PER TAKE
  (the part of the range inside each room). Each chunk is its own Blender session and its own MP4,
  saved in the cache under a key (take hash + profile + versions + frames inside the take +
  encoder) with a manifest carrying its SHA-256 and the pixel hash of every frame. A crash or a
  cancel loses only the chunk in progress, and the next run resumes from the chunks on disk
  (section 7.10, safeguard 4). The chunks are then joined by stream copy into the final MP4.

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
from dataclasses import dataclass, field
from pathlib import Path

from scene3d.builder import plan
from scene3d.builder.impl import CAST_MODES, DEFERRED
from scene3d.library.catalog import Library
from scene3d.library.imagesize import image_info
from scene3d.validate import registry as R
from scene3d.validate.issues import canonical_json, loads_strict, read_text
from scene3d.validate.render_input import build_render_input, validate_render_input
from scene3d.validate.resolve import frame_cache_key, profile_for_key

from . import encode, images, queue
from .blender import Blender, BlenderError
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


def timeout_for(engine: str, frames: int) -> float:
    """Process timeout of one Blender session (registry.SECONDS_PER_FRAME etc.)."""
    return (R.SESSION_SECONDS + frames * R.SECONDS_PER_FRAME[engine]) * R.TIMEOUT_FACTOR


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


def run_unit(data: dict, unit_profile: dict, blender: Blender, work: Path, timeout: float | None, log) -> tuple[list, dict]:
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
    limit = timeout if timeout is not None else timeout_for(engine, len(expected))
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
        out.append({"frame": f["frame"], "room": f.get("room"), "path": path, "seconds": f.get("seconds")})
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
    out = Path(req.out_dir).resolve() if req.out_dir else doc.parent / "render"
    out.mkdir(parents=True, exist_ok=True)
    data = build_render_input(doc, req.profile, output_dir=out / ".partial", frames=req.frames, range_=req.range_,
                              words_path=req.words, assets_root=req.assets_root, library=req.library,
                              check_files=True, edit_path=req.edit)
    refuse_deferred(loads_strict(read_text(doc)))
    pid = data["profile"]["id"]
    spec = R.PROFILES[pid]
    stem = f"{doc.stem}-{pid}"
    if spec["select"] == "range" and data["profile"]["range"] != [0, data["totalFrames"]]:
        stem += "-{}-{}".format(*data["profile"]["range"])
    _write_json_atomic(out / f"{stem}.input.json", data)
    blender = blender or Blender()
    run_dir = out / ".partial" / uuid.uuid4().hex[:12]
    cache = cache_root() if req.cache else None
    t0 = time.monotonic()
    try:
        if spec["select"] == "frames":
            body = _render_frames(req, data, stem, out, run_dir, cache, blender, log)
        else:
            body = _render_range(req, data, stem, out, run_dir, cache, blender, log)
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
    _write_json_atomic(out / f"{stem}.json", manifest)
    return manifest


def _render_frames(req, data, stem, out, run_dir, cache, blender, log) -> dict:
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
        with queue.short_turn(f"scene3d {prof['id']} {Path(data['document']['path']).stem}", queue.kind_for(prof),
                              req.queue):
            frames, session = run_unit(data, unit_profile, blender, run_dir, req.timeout, log)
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
    return {"gpu": result.get("gpu"), "rooms": [{k: r.get(k) for k in ("room", "engine", "triangles", "texture2k",
                                                                        "buildSeconds", "importedSizes")}
                                                for r in result.get("rooms", []) if isinstance(r, dict)]}


def _render_range(req, data, stem, out, run_dir, cache, blender, log) -> dict:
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
    log(f"{prof['id']}: {len(chunks)} pedaço(s) por take, {len(chunks) - len(todo)} no cache, encoder {encoder}")
    desc = f"scene3d {prof['id']} {Path(data['document']['path']).stem}"
    sessions = []
    long = spec["queue"] == "long"
    turns = queue.LongTurns(desc, len(todo), queue.kind_for(prof), enabled=req.queue and long)
    short = queue.short_turn(desc, queue.kind_for(prof), req.queue and not long and bool(todo))
    try:
        with short:
            for c in todo:
                with turns.chunk(f"take {c['take'] or c['room']}"):
                    work = run_dir / c["key"][:16]
                    frames, session = run_unit(data, {**prof, "range": c["range"]}, blender, work, req.timeout, log)
                    sessions.append(_session_facts(session))
                    t_enc = time.monotonic()
                    encode.encode_sequence(work / "frames", c["range"][0], c["range"][1] - c["range"][0], klass,
                                           encoder, prof["threads"], prof["width"], prof["height"], c["mp4"])
                    c["meta"] = {"key": c["key"], "sha256": images.file_hash(c["mp4"]), "encoder": encoder,
                                 "encode": klass, "profile": prof["id"], "room": c["room"], "take": c["take"],
                                 "range": c["range"], "encodeSeconds": round(time.monotonic() - t_enc, 3),
                                 "frames": [{"frame": f["frame"], "pixelSha256": f["pixelSha256"]} for f in frames]}
                    _write_json_atomic(c["mp4"].with_suffix(".json"), c["meta"])
                    shutil.rmtree(work, ignore_errors=True)
    finally:
        turns.close()
    final = out / f"{stem}.mp4"
    total = end - first
    if len(chunks) == 1:
        _copy_atomic(chunks[0]["mp4"], final)
    else:
        encode.concat([c["mp4"] for c in chunks], final, prof["width"], prof["height"], total)
    return {"mp4": str(final), "sha256": images.file_hash(final), "encoder": encoder, "frames": total,
            "chunks": [{"room": c["room"], "take": c["take"], "range": c["range"], "key": c["key"],
                        "sha256": c["meta"]["sha256"], "cached": c not in todo,
                        "frames": c["meta"]["frames"]} for c in chunks],
            "queueWaits": turns.waits, "sessions": sessions}

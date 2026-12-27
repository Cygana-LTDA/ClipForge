"""Writes the builder's input (`clipforge.scene3d-render-input` v1, render_input.py) from a VALID scene document.

It fills what the builder must not decide by itself: the profile as registry.PROFILES has it, the takes and
rooms in frames, the take hashes and every file with its absolute path and SHA-256. It never downloads: a
missing or different asset stops it with the fetch command to run.
"""
from __future__ import annotations

from pathlib import Path

from scene3d.library.catalog import Library, default_assets_root, load_library
from scene3d.library.fetch import sha256_file
from . import registry as R
from .document import validate_file
from .edit import EditError, load_edit, load_words
from .issues import ValidationFailed
from .render_input import SCHEMA, VERSION, validate_render_input
from .resolve import ResolveError, event_frames, take_hash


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

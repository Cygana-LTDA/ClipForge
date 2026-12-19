"""Resolution of a validated scene: event frames, take hashes and cache keys.

Take hash (docs/index.html#cenario-3d-render-input): what decides the pixels of one room, hashed
with issues.canonical_json. It covers

- the room as written, without what does not change its pixels: the room id, its `take`/`duration`
  (replaced by the resolved frame count) and, in layer mode, the person's footage (a cast entry in
  `layer` keeps only `mode`, `mark` and `height`: the person is composed later by the ad, so
  changing the caption or the recorded take does not re-render the room);
- the events resolved to frames of the room (a word anchor moves when the edit or its words move);
- the layout offset of the room in the camera move (0 with the static camera; with the lateral
  dolly of F3 the size of a room shifts the following ones, so the offset must enter the hash);
- the global fields the room uses: brand, frame, look and camera;
- the SHA-256 of every file of every asset the room shows.

Frame cache key: take hash + render profile (engine, samples, threads, resolution) + pinned
Blender and builder versions + the frame index INSIDE the take. Using the index inside the take
keeps a take's cache valid when an earlier take changes length under the static camera.
"""
from __future__ import annotations

import hashlib

from . import registry as R
from .document import ResolvedRoom, ResolvedScene
from .issues import canonical_json

TAKE_HASH_SCHEMA = "scene3d-take-hash/1"
FRAME_KEY_SCHEMA = "scene3d-frame-key/1"


class ResolveError(ValueError):
    pass


def event_frames(scene: ResolvedScene, room: ResolvedRoom, words: dict | None) -> list[dict]:
    """Events of a room in frames from the room start: [{"index", "do", "target", "frame",
    "frames"}], ordered as written. `frames` is None for an event that lasts until the room ends
    or the next event of the same light. A word anchor needs `words` (edit.load_words): without
    it the frame is unknown and resolving refuses instead of guessing."""
    fps = scene.fps
    out = []
    for ev in room.events:
        if ev.word is not None:
            take, wi = ev.word
            if words is None or take not in words:
                raise ResolveError(f"sala {room.id!r}, evento {ev.index}: ancorado na palavra {wi} do take "
                                   f"{take}; passe o words.json do build do anúncio")
            seconds = words[take][wi]
        else:
            seconds = ev.seconds
        frame = int(round(seconds * fps))
        if not 0 <= frame < room.frames:
            raise ResolveError(f"sala {room.id!r}, evento {ev.index}: cai no quadro {frame}, fora da sala "
                               f"(0 a {room.frames - 1})")
        n = None if ev.duration is None else max(1, int(round(ev.duration * fps)))
        if n is not None and frame + n > room.frames:
            raise ResolveError(f"sala {room.id!r}, evento {ev.index}: termina depois do fim da sala")
        out.append({"index": ev.index, "do": ev.do, "target": ev.target, "frame": frame, "frames": n})
    return out


def layout_offset(scene: ResolvedScene, room: ResolvedRoom) -> float:
    """Where the room sits in the camera move. The static camera frames each room on its own (0);
    the lateral dolly (F3) lays the rooms side by side, so the offset is the scene x of the room's
    centre: the widths (and pillars) of every room before it (scene3d.lint.dolly.layout)."""
    rig = scene.data["camera"]["rig"]
    if rig == "static":
        return 0.0
    if rig == "dolly-lateral":
        from scene3d.lint.dolly import scene_paths     # lazy: scene3d.lint imports this package
        return round(scene_paths(scene)[room.id].offset, 6)
    raise ResolveError(f"o rig {rig!r} não tem layout")


def _dolly_material(scene: ResolvedScene, room: ResolvedRoom) -> dict | None:
    """The room's piece of the camera move (F3): where the path starts and ends, its easing, which
    sides have a pillar, and the registry numbers of the pillar (a change there re-renders every
    dolly take). None for the static camera, whose hash keeps the F1 material."""
    if scene.data["camera"]["rig"] != "dolly-lateral":
        return None
    from scene3d.lint.dolly import params, scene_paths
    p = params(scene.data["camera"])
    return {**scene_paths(scene)[room.id].material(),
            "pillar": {k: p[k] for k in ("clearance", "pillarHeight", "pillarColor")}}


def _room_for_hash(room: dict) -> dict:
    out = {k: v for k, v in room.items() if k not in ("id", "take", "duration", "events")}
    if "cast" in out:
        cast = []
        for person in out["cast"]:
            if person.get("mode") == "layer":
                cast.append({k: person[k] for k in ("mode", "mark", "height") if k in person})
            else:
                cast.append(person)
        out["cast"] = cast
    return out


def take_hash_material(scene: ResolvedScene, room: ResolvedRoom, words: dict | None,
                       people: list | None = None) -> dict:
    """`people`: the room's person materials (scene3d/person/footage.material: matte SHA-256, frame
    mapping, alpha levels, layer rectangle and plane). Since F2 the layer mode casts the person's
    shadow from her alpha and the card shows her, so the recording decides pixels of the room and
    must enter the hash. Only when present: a room without a recording (or without a person) keeps
    the F1 hash, and its cache entries stay valid."""
    d = scene.data
    material = {
        "schema": TAKE_HASH_SCHEMA,
        "room": _room_for_hash(room.data),
        "frames": room.frames,
        "events": [{k: e[k] for k in ("do", "target", "frame", "frames")} for e in event_frames(scene, room, words)],
        "layoutOffset": layout_offset(scene, room),
        "globals": {"brand": d["brand"], "frame": d["frame"], "look": d["look"], "camera": d["camera"]},
        "assets": {a: scene.library.get(a).sha256s for a in sorted(room.assets)},
    }
    draw = {a: _asset_draw(scene.library.get(a)) for a in sorted(room.assets)
            if scene.library.get(a).nodes or scene.library.get(a).exclude or scene.library.get(a).maps}
    if draw:
        material["assetDraw"] = draw
    if people:
        material["people"] = sorted(people, key=lambda p: p["slot"])
    dolly = _dolly_material(scene, room)
    if dolly is not None:
        material["dolly"] = dolly
    return material


def _asset_draw(asset) -> dict:
    """What the builder reads from the catalog entry of an asset with `nodes` (the parts kept),
    `exclude` (the parts dropped) or maps (which file feeds which input, and the tile of the UVs)
    beyond the file hashes. Only for those assets, so every room made of the earlier assets keeps
    its hash and its cache; a change of `nodes`, `exclude`, `map` or `tile` of one of them changes
    the pixels and must change the key."""
    out: dict = {}
    if asset.nodes:
        out["nodes"] = list(asset.nodes)
    if asset.exclude:
        out["exclude"] = list(asset.exclude)
    if asset.maps:
        out["maps"] = {m: f.sha256 for m, f in sorted(asset.maps.items())}
        out["tile"] = asset.tile
    return out


def take_hash(scene: ResolvedScene, room: ResolvedRoom, words: dict | None = None,
              people: list | None = None) -> str:
    return hashlib.sha256(canonical_json(take_hash_material(scene, room, words, people))).hexdigest()


def profile_for_key(profile: dict) -> dict:
    """The profile fields that change pixels or bytes (the frame selection is not one of them)."""
    return {k: profile[k] for k in ("id", "engine", "samples", "threads", "width", "height")}


def frame_cache_key(take_hash_hex: str, profile: dict, frame_in_take: int,
                    blender_version: str = R.BLENDER_VERSION, builder_version: str = R.BUILDER_VERSION) -> str:
    if not (isinstance(frame_in_take, int) and not isinstance(frame_in_take, bool) and frame_in_take >= 0):
        raise ValueError("frame_in_take precisa ser inteiro >= 0")
    material = {"schema": FRAME_KEY_SCHEMA, "take": take_hash_hex, "profile": profile_for_key(profile),
                "blender": blender_version, "builder": builder_version, "frame": frame_in_take}
    return hashlib.sha256(canonical_json(material)).hexdigest()


def room_at(scene: ResolvedScene, frame: int) -> tuple[ResolvedRoom, int]:
    """(room, frame inside it) of a scene frame."""
    for r in scene.rooms:
        if r.start_frame <= frame < r.end_frame:
            return r, frame - r.start_frame
    raise ResolveError(f"quadro {frame} fora da cena (0 a {scene.total_frames - 1})")


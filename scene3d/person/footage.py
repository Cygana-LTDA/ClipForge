"""Which cut-out recording belongs to each cast entry, and the data of it that decides pixels.

A cast entry (`rooms[].cast[]` of the scene document) points at the take of its room. The person's
image lives in the ad's edit.json as that take's `layers[]` entry with a `matte` (references/
edit-json-fontes.md of the clipforge-vertical-ad Skill, «Camadas (`layers`)»): a matte.py --out folder, or `"auto"` (the ad's shared cache). The layer geometry is
read through layer_plan.layer_plans (scene3d/person/adlink.py), exactly as the ad composes it:

- `shown` and (x, y): the composed rectangle in output pixels;
- the matte frame of room frame k: base + max(0, k + lead - pad), where `lead` is the intro lead of
  the first take (its plate starts before the take) and `pad` the frames the layer holds still
  before its file starts (layer_plan.LayerPlan: tpad clone);
- `alpha`: the layer's levels [lo, hi], applied to the alpha the same way (lut).
The `feather` mask does not enter the render on purpose: it only softens the edges where the person
leaves the phone's frame, and the shadow of those edges is not worth a second copy of the ad's mask
code. Its px per edge are kept in the footage only for the matte check (scene3d/checks/matte.py).

Mapping cast -> layer: the take's layers WITH a matte, in order, are the cast entries of the room
bound to that take, in order (one person per layer). An override (`--matte R1=<folder>`) replaces
the matte of the first such layer of that take, for a matte made outside the edit.

Nothing here runs the RVM: an `"auto"` layer is found only when the ad already left its matte in
the shared cache (like the ad's capface/layer_matte); when there is none, the reason names the mattes
of the same interval made with another model. Without footage the layer mode renders the
room without the shadow (and says so); the card mode cannot render and the caller refuses it.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass, field, replace
from pathlib import Path

from scene3d.validate import moves

from . import adlink, placement

_SHA: dict = {}


def file_sha256(path: Path) -> str:
    """SHA-256 of a file, memoized per (path, size, mtime) inside the process (fgr/pha are tens of MB
    and the same take is hashed by the render input, the approval and the boards)."""
    path = Path(path).resolve()
    st = path.stat()
    key = (str(path), st.st_size, st.st_mtime_ns)
    if key not in _SHA:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for block in iter(lambda: f.read(1 << 20), b""):
                h.update(block)
        _SHA[key] = h.hexdigest()
    return _SHA[key]


@dataclass
class Footage:
    take: str
    layer: int                     # index in takes[].layers
    fgr: Path
    pha: Path
    base: int                      # matte frame at plate frame `pad`
    pad: int
    lead: int
    frames: int                    # frames of the take (room frames)
    size: tuple[int, int]          # matte frame size (normalized, 1080 wide)
    shown: tuple[int, int]         # composed size in output pixels
    x: int
    y: int
    alpha: tuple[int, int] | None
    origin: str                    # "folder", "cache" or "override"
    feather: dict | None = None    # px per edge of the matte frame (layer_plan.feather_edges); not in material()
    zoom: list | None = None       # push-in: how much she grows per room frame (moves.layer_zoom); not in
                                   # material(), whose plane is the one of the document's camera
    source: Path | None = None     # the recording as filmed (the layer's source in the edit); not in material()

    def index(self, k: int) -> int:
        """Matte frame shown at room frame k (0 = the first frame of the take)."""
        return self.base + max(0, k + self.lead - self.pad)


@dataclass
class CastFootage:
    room: str
    slot: str
    mode: str
    take: str | None
    mark: list
    height: float | None
    footage: Footage | None = None
    reason: str | None = None              # why there is no footage
    notes: list[str] = field(default_factory=list)
    contact: bool = False                  # cast[].contactShadow on: the shadow follows the soles (stance.py)


def _lead_frames(ed, k) -> int:
    first = ed.takes[0] if ed.takes else None
    return int(round(ed.lead * ed.fps)) if first is not None and first.id == k.id else 0


def _with_hint(reason: str, matte, plan) -> str:
    hint = matte.other_mattes_hint(plan.src, plan.seek, plan.frames, plan.fps)
    return f"{reason}; {hint}" if hint else reason


def take_footage(edit_path: Path, take_id: str, override: Path | None = None) -> tuple[list[Footage], list[str], str | None]:
    """(footage of each matte layer of the take, notes, reason when nothing can be read)."""
    adlib = adlink.adlib()
    try:
        ed = adlib.load_edit(Path(edit_path))
    except BaseException as e:          # adlib reports a bad edit with SystemExit or ValueError
        if isinstance(e, KeyboardInterrupt):
            raise
        return [], [], f"o anúncio recusa o edit.json ({type(e).__name__}: {e})"
    try:
        k = ed.take(take_id)
    except KeyError:
        return [], [], f"o edit não tem o take {take_id}"
    notes = []
    fr = k.frame or {}
    if (abs(float(fr.get("scale", 1.0)) - 1.0) > 1e-9 or int(fr.get("cropX", 0)) != 0
            or int(fr.get("cropY", 0)) != 0):
        notes.append(f"o take {take_id} tem frame {{scale {fr.get('scale')}, cropX {fr.get('cropX')}, "
                     f"cropY {fr.get('cropY')}}}: o render da sala é reenquadrado e a sombra deixa de bater com "
                     "a camada; use \"frame\": {\"scale\": 1.0, \"cropX\": 0, \"cropY\": 0} no take")
    if not k.picture:
        notes.append(f"o take {take_id} não tem takes[].picture: a sala não aparece por baixo da pessoa")
    matte_layers = [i for i, layer in enumerate(k.layers or []) if layer.get("matte")]
    if not matte_layers:
        return [], notes, f"o take {take_id} não tem camada com matte (takes[].layers[].matte)"
    origin = {i: ("folder" if k.layers[i]["matte"] != "auto" else "cache") for i in matte_layers}
    if override is not None:
        i = matte_layers[0]
        k.layers[i] = {**k.layers[i], "matte": str(Path(override).resolve())}
        origin[i] = "override"
    layers = adlink.layer_plan()
    matte = adlink.matte()
    media_cache = adlink.media_cache()
    lead = _lead_frames(ed, k)
    try:
        plans = {p.i: p for p in layers.layer_plans(ed, k, k.frames + lead, lead)}
    except (OSError, ValueError) as e:
        return [], notes, f"camada do take {take_id}: {e}"
    out = []
    missing = []
    for i in matte_layers:
        p = plans[i]
        if p.folder:
            fgr, pha, base = Path(p.folder["fgr"]), Path(p.folder["pha"]), int(p.offset)
        else:
            try:
                _, key = p.identity(k)
            except matte.ModelUnknown as e:
                missing.append(f"layers[{i}]: {e}")
                continue
            except matte.ModelMissing:
                missing.append(_with_hint(f"layers[{i}]: modelo do RVM ausente e sem recorte pronto", matte, p))
                continue
            hit = matte.cached_matte(media_cache.source_id(p.src), key)
            if not hit:
                missing.append(_with_hint(f"layers[{i}]: \"auto\" sem recorte no cache (rode o build do anúncio ou "
                                          "passe --matte)", matte, p))
                continue
            fgr, pha, base = Path(hit["fgr"]), Path(hit["pha"]), 0
        lv = p.layer.get("alpha")
        out.append(Footage(take=take_id, layer=i, fgr=fgr, pha=pha, base=base, pad=int(p.pad), lead=lead,
                           frames=int(k.frames), size=(int(p.size[0]), int(p.size[1])),
                           shown=(int(p.shown[0]), int(p.shown[1])), x=int(p.layer["x"]), y=int(p.layer["y"]),
                           alpha=(int(lv[0]), int(lv[1])) if lv else None, origin=origin[i],
                           feather=layers.feather_edges(p.layer, p.size, p.shown), source=Path(p.src)))
    return out, notes, ("; ".join(missing) if missing and not out else None)


def cast_footage(scene, overrides: dict | None = None) -> list[CastFootage]:
    """Every cast entry of the scene with its footage (or the reason it has none)."""
    overrides = {k: Path(v) for k, v in (overrides or {}).items()}
    edit_path = Path(scene.edit.path)
    out = []
    cache: dict = {}
    for room in scene.rooms:
        cast = room.data.get("cast", [])
        if not cast:
            continue
        if room.take is not None and room.take not in cache:
            cache[room.take] = take_footage(edit_path, room.take, overrides.get(room.take))
        found, notes, reason = cache.get(room.take, ([], [], "sala sem take"))
        for j, person in enumerate(cast):
            cf = CastFootage(room=room.id, slot=person["slot"], mode=person["mode"], take=room.take,
                             mark=list(person["mark"]), height=person.get("height"), notes=list(notes),
                             contact=person["mode"] == "layer" and person.get("contactShadow") not in (None, False))
            if j < len(found):
                cf.footage = found[j]
                if scene.data["camera"]["rig"] == "push-in" and cf.mode == "layer":
                    cf.footage = replace(found[j], zoom=moves.layer_zoom(scene.data["camera"], cf.mark, room.frames))
            else:
                cf.reason = reason or f"o take {room.take} tem {len(found)} camada(s) com matte para {len(cast)} pessoa(s)"
            out.append(cf)
    return out


def material(cf: CastFootage, camera: dict) -> dict | None:
    """What of the person decides the room's pixels (enters the take hash, scene3d/validate/resolve.py):
    the matte files by SHA-256, the frame mapping, the alpha levels, the layer rectangle and the
    plane built from it. With contactShadow, `follow` moves that plane to the soles of each frame
    (stance.py); the key is absent otherwise, so no other hash changes. None without footage (the room
    then renders without the person)."""
    f = cf.footage
    if f is None:
        return None
    plane = placement.layer_plane(camera, cf.mark, f.shown, f.x, f.y)
    follow = None
    if cf.contact:
        from . import stance                # it reads Footage from here
        follow, note = stance.follow(f, camera, cf.mark)
        if note and note not in cf.notes:
            cf.notes.append(note)
    return {"slot": cf.slot, "mode": cf.mode, "fgr": file_sha256(f.fgr), "pha": file_sha256(f.pha),
            "base": f.base, "pad": f.pad, "lead": f.lead, "frames": f.frames, "size": list(f.size),
            "shown": list(f.shown), "x": f.x, "y": f.y, "alpha": list(f.alpha) if f.alpha else None,
            "plane": plane, **({"follow": follow} if follow else {})}


def materials_by_room(scene, overrides: dict | None = None) -> tuple[dict, list[CastFootage]]:
    """({room id: [material, ...]} of the rooms whose people have footage, all cast entries)."""
    people = cast_footage(scene, overrides)
    by_room: dict = {}
    for cf in people:
        m = material(cf, scene.data["camera"]) if cf.footage is not None and moves.holds_layer(scene.data["camera"]) else None
        if m is not None:
            by_room.setdefault(cf.room, []).append(m)
    return by_room, people


def env_overrides(pairs: list[str] | None) -> dict:
    """['R1=C:/x/matte', ...] -> {'R1': Path} (the CLI's --matte)."""
    out = {}
    for text in pairs or []:
        if "=" not in text:
            raise ValueError(f"--matte {text!r}: use TAKE=pasta (a pasta do matte.py --out)")
        take, folder = text.split("=", 1)
        p = Path(folder)
        if not (p / "matte.json").is_file():
            raise ValueError(f"--matte {text!r}: {p} não tem matte.json")
        out[take.strip()] = p
    return out


def sha_cache_clear() -> None:
    _SHA.clear()

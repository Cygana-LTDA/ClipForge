"""One builder session inside Blender: validate, build each room, render its frames, report.

Protocol with scene3d/render (the caller treats all of it as untrusted process output):
- stdout lines `SCENE3D {json}`: {"event": "frame", "frame", "room", "seconds", "file"} per frame;
- `<output.dir>/result.json`, written atomically at the end: ok, error code and message, the
  frames, per-room facts (engine settings, measured triangles and 2k equivalents, imported
  sizes), the GPU platform and the timing marks;
- exit code 0 (ok), 2 (refused input), 3 (failure while building or rendering).

Order of the checks (docs/index.html#cenario-3d-regras): the input is validated with
the files re-hashed (document, edit, words, catalog and every asset file) before anything is
loaded; the document is validated again against that edit and catalog, and each room's take hash
recomputed must equal the input's, so the pixels always belong to the hashes the cache and the
approvals trust.
"""
from __future__ import annotations

import json
import math
import os
import sys
import time
import traceback
from pathlib import Path

import bpy

from scene3d.library.catalog import load_library
from scene3d.lint import dolly
from scene3d.validate import registry as R
from scene3d.validate.document import validate_file
from scene3d.validate import front, moves
from scene3d.validate.edit import load_edit, load_words
from scene3d.validate.issues import StrictJsonError, loads_strict, read_text
from scene3d.validate.render_input import validate_render_input
from scene3d.validate.resolve import take_hash
from scene3d.validate.parametric import prop_size
from scene3d.validate.screen import screens_of

from . import assets, camera, engines, equipment, impl, kits, lights, looks, mask, pillar, plan, probe, procedural
from . import screen as live_screen

GPU_NAME_ENV = "CLIPFORGE_SCENE3D_GPU_NAME"
DEFAULT_GPU_NAME = "RX 9060 XT"
# How far the shell goes past the open fourth wall behind the camera (kits.py, "Shell").
APRON_BEHIND_CAMERA_M = 1.0


class Refused(Exception):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(message)


def emit(event: dict) -> None:
    print("SCENE3D " + json.dumps(event, ensure_ascii=False), flush=True)


def _write_json_atomic(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, path)


def load_input(path: Path) -> dict:
    try:
        data = loads_strict(read_text(path))
    except (OSError, StrictJsonError) as e:
        raise Refused("input.unreadable", f"input ilegível: {e}") from None
    errors = [i for i in validate_render_input(data, check_files=True) if i.severity == "error"]
    if errors:
        raise Refused("input.invalid", "input inválido:\n" + "\n".join("  " + i.line() for i in errors))
    if not bpy.app.version_string.startswith(R.BLENDER_VERSION + " ") and bpy.app.version_string != R.BLENDER_VERSION:
        raise Refused("blender.version_mismatch", f"este Blender é {bpy.app.version_string}; o input pede {R.BLENDER_VERSION}")
    return data


def resolve_scene(data: dict):
    library = load_library(Path(data["library"]["path"]))
    edit = load_edit(Path(data["edit"]["path"]))
    res = validate_file(Path(data["document"]["path"]), edit=edit, library=library)
    if not res.valid:
        raise Refused("document.invalid", "documento inválido:\n" + "\n".join(
            "  " + i.line() for i in res.issues if i.severity == "error"))
    words = load_words(Path(data["words"]["path"]), edit) if "words" in data else None
    scene = res.resolved
    by_id = {r["id"]: r for r in data["rooms"]}
    for room in scene.rooms:
        # F2: the room's recorded people (input people[]) are part of its take hash
        people = [p["material"] for p in data.get("people", []) if p["room"] == room.id]
        # and so are the videos of its live screens (input screens[])
        screens = [s["material"] for s in data.get("screens", []) if s["room"] == room.id]
        if {s["prop"] for s in screens} != {pid for _, pid, _, _ in screens_of(room.data)}:
            raise Refused("screen.missing", f"sala {room.id!r}: o input não traz os vídeos das telas (screens[]) que "
                                            "o documento pede: refaça o input")
        if by_id.get(room.id, {}).get("takeHash") != take_hash(scene, room, words, people, screens):
            raise Refused("input.take_hash_mismatch", f"o hash do take da sala {room.id!r} não bate com o documento "
                                                      "e os assets: refaça o input")
    rig = scene.data["camera"]["rig"]
    if rig not in camera.RIGS:
        raise Refused("camera.rig_not_available", f"o construtor não tem o rig {rig!r} ({impl.DEFERRED.get(('rig', rig))})")
    for room in scene.rooms:
        for person in room.data.get("cast", []):
            if person["mode"] not in impl.CAST_MODES:
                raise Refused("cast.mode_not_available",
                              f"sala {room.id!r}: o modo {person['mode']!r} ainda não existe no construtor "
                              f"({impl.DEFERRED.get(('cast', person['mode']))})")
            refusal = impl.cast_refusal(person["mode"], rig, any(
                p["room"] == room.id and p["slot"] == person["slot"] for p in data.get("people", [])))
            if refusal:
                raise Refused(*refusal)
    return scene, library


def _shelves(room, library) -> list:
    """Props whose asset has slots, with the slots the document already fills (kits fill the rest)."""
    out = []
    props = room.data.get("props", [])
    for p in props:
        if "procedural" in p:          # racks take equipment, not the kit's boxes and binders
            continue
        a = library.get(p["asset"])
        if "parent" in p or not a.slots:
            continue
        pid = p.get("id", p["asset"])
        occupied = {q["slot"] for q in props if q.get("parent") == pid and "slot" in q}
        out.append({"at": [float(v) for v in p["at"]], "rotation": float(p.get("rotation", 0.0)),
                    "scale": float(p.get("scale", 1.0)), "size": list(a.size), "first": list(a.slot_first),
                    "step": list(a.slot_step), "count": a.slots, "occupied": occupied})
    return out


def _footprints(room, library) -> list:
    out = []
    for p in room.data.get("props", []):
        if "parent" in p:
            continue
        size = prop_size(p) if "procedural" in p else library.get(p["asset"]).size
        out.append(plan.footprint(p["at"], size, float(p.get("rotation", 0.0)), float(p.get("scale", 1.0))))
    for person in room.data.get("cast", []):
        x, _, z = person["mark"]
        out.append((x - 0.45, z - 0.45, x + 0.45, z + 0.45))
    return out


def build_room(data: dict, scene, library, room, asset_entries: dict, gpu_name: str) -> tuple[dict, dict]:
    """Empty scene -> the room ready to render; returns (facts, {light id: Light})."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene_bl = bpy.context.scene
    profile = data["profile"]
    doc = scene.data
    facts: dict = {"room": room.id}
    facts["engine"] = engines.ENGINES[profile["engine"]](scene_bl, profile, data["seed"], gpu_name)
    collection = scene_bl.collection
    rd = room.data
    w, d, h = rd["size"]
    cam = doc["camera"]
    apron = max(0.5, float(cam["distance"]) + APRON_BEHIND_CAMERA_M)
    seed = int(doc["look"]["seed"])
    draw = plan.draw_key(rd, room.id)
    ctx = kits.Room(rd["kit"], (w, d, h), collection, seed, draw, apron, _footprints(room, library),
                    _shelves(room, library))
    # F3: on the lateral dolly the side walls facing a neighbour stop at the pillar face, so the
    # camera can slide past the room's edge (builder/pillar.py, scene3d.lint.dolly)
    path = dolly.scene_paths(scene).get(room.id)
    if path is not None:
        ctx.apron_sides = pillar.apron_sides(cam, path, apron)
    # F2: the recorded people of this room (builder/person.py reads them by cast slot)
    ctx.people = {p["slot"]: p for p in data.get("people", []) if p["room"] == room.id}
    ctx.engine = profile["engine"]

    # surfaces: catalog materials (copied per surface inside kits.shell)
    loaded_mats: dict = {}

    def catalog_material(aid):
        if aid not in loaded_mats:
            loaded_mats[aid] = assets.load_material(library.get(aid), asset_entries[aid])
        return loaded_mats[aid]
    surfaces = {s: (catalog_material(aid), library.get(aid).tile) for s, aid in rd.get("surfaces", {}).items()}
    facts["kit"] = kits.KITS[rd["kit"]](ctx, surfaces)
    # `surface` of the parametric props: one copy per material, with its own dust and without the wear of
    # the room's surfaces (which reads the distance to the walls)
    prop_mats = {}
    for aid in dict.fromkeys(q["surface"] for q in rd.get("props", []) if "surface" in q):
        prop_mats[aid] = procedural.surface_material(f"{room.id}-surface-{aid}", catalog_material(aid), seed)
    for m in loaded_mats.values():
        bpy.data.materials.remove(m)       # only the copies render

    # props: catalog models and procedural equipment, children placed from their parent
    # (plan.child_transform; a rack slot puts the unit's ears on the rack's rails)
    models = assets.Models(collection)
    placed: dict = {}
    roots: dict = {}
    facts["props"] = []
    room_in = next(r for r in data["rooms"] if r["id"] == room.id)
    _, black = plan.light_levels([e for e in room_in["events"] if e["do"] in plan.FRAME_ACTIONS], [],
                                 room_in["frames"], data["seed"], room.id)
    bank = procedural.LedBank(room.id, room_in["frames"], data["seed"], black)
    eq_mats = procedural.Materials(room.id, seed)
    by_id = {_prop_id(q): q for q in rd.get("props", [])}
    targets = {e.get("target") for e in rd.get("events", [])}
    screens = {s["prop"]: s for s in data.get("screens", []) if s["room"] == room.id}
    live: list = []
    for j, p in enumerate(rd.get("props", [])):
        pid = _prop_id(p)
        rot = float(p.get("rotation", 0.0))
        scale = float(p.get("scale", 1.0))
        if "parent" in p:
            par_at, par_rot, par_scale = placed[p["parent"]]
            parent = by_id[p["parent"]]
            if "slot" not in p:
                slot = (0.0, 0.0, 0.0)
            elif "procedural" in parent:
                slot = equipment.rack_slot_offset(R.PROCEDURAL_PROPS[p["procedural"]]["size"], int(p["slot"]))
            else:
                parent_asset = library.get(parent["asset"])
                slot = plan.slot_offset(parent_asset.slot_first, parent_asset.slot_step, int(p["slot"]))
            at, rot = plan.child_transform(par_at, par_rot, par_scale, p.get("at", (0.0, 0.0, 0.0)), slot, rot)
        else:
            at = tuple(float(v) for v in p["at"])
        if "procedural" in p:
            kind = p["procedural"]
            mesh = equipment.generate(kind, equipment.prop_key(seed, draw, pid), _equipment_context(p, by_id, seed, draw))
            chain = tuple(q for q in _ancestry(pid, by_id) if q in targets)
            own = {}
            if "screen" in p and profile["engine"] != "workbench":     # the Workbench draws no texture
                live.append(live_screen.LiveScreen(f"{room.id}-{pid}-screen", screens[pid], float(
                    p["screen"].get("brightness", R.SCREEN["brightness"]))))
                own["screen"] = (live[-1].material, None)
            if "surface" in p:
                own.update({k: (prop_mats[p["surface"]], library.get(p["surface"]).tile) for k in equipment.SURFACE_KEYS})
            root = procedural.build(ctx, f"prop-{j}-{pid}", mesh, eq_mats, bank, chain, own)
            root.scale = (scale,) * 3
            root.data.calc_loop_triangles()
            # what Blender will render, next to the registry bound the validator counted (the E2E
            # compares them; the pure-Python count is test_equipment's)
            facts["props"].append({"id": pid, "procedural": kind, "at": list(at), "rotation": rot,
                                   "triangles": len(root.data.loop_triangles),
                                   "trianglesBudget": R.PROCEDURAL_PROPS[kind]["triangles"],
                                   "leds": len(mesh.led_colors)})
        else:
            a = library.get(p["asset"])
            root = models.place(a, asset_entries[a.id], f"prop-{j}-{pid}")
            root.scale = (a.scale * scale,) * 3
            facts["props"].append({"id": pid, "asset": a.id, "at": list(at), "rotation": rot})
        root.location = plan.to_blender(at)
        root.rotation_euler = (0.0, 0.0, math.radians(rot))
        placed[pid] = (at, rot, scale)
        roots[pid] = root
    facts["importedSizes"] = {aid: [round(v, 4) for v in m[1]] for aid, m in models.loaded.items()}

    # look and lights
    env = doc["look"].get("environment")
    hdri = assets.load_hdri(library.get(env), asset_entries[env]) if env else None
    facts["look"] = looks.apply(scene_bl, doc["look"]["preset"], hdri)
    rig = Rig()
    rig.leds = bank
    rig.screens = live
    rig.roots = roots
    # an event on a procedural prop with LEDs reaches them through the light rig (LedGroup)
    for pid, q in by_id.items():
        if "procedural" in q and R.PROCEDURAL_PROPS[q["procedural"]]["leds"] and pid in targets:
            rig[pid] = procedural.LedGroup(bank, pid)
    for light in rd.get("lights", []):
        lid = light.get("id", light["preset"])
        k = looks.kelvin(doc["look"]["preset"], light["preset"])
        rig[lid] = lights.PRESETS[light["preset"]](ctx, lid, light.get("at"), k)
        rig[lid].scale(looks.power(doc["look"]["preset"], light["preset"]))
    camera.RIGS[cam["rig"]](scene_bl, cam, profile["width"], profile["height"], path=path)
    if path is not None:
        facts["pillars"] = pillar.build(ctx, cam, path)
        facts["dolly"] = path.material()
    for person in rd.get("cast", []):
        impl.CAST_MODES[person["mode"]](ctx, person)
    facts.update(ctx.facts)
    bpy.context.view_layer.update()
    facts["triangles"] = _triangles(scene_bl)
    facts["texture2k"] = _texture_2k()
    return facts, rig


class Rig(dict):
    """{light or LED-prop id: object with set_level(level)} plus the room's LED bank (`leds`) and its
    live screens (`screens`, builder/screen.py) and the root object of each prop (`roots`)."""
    leds = None
    screens = ()
    roots: dict = {}


def _prop_id(p: dict) -> str:
    return p.get("id", p.get("asset", p.get("procedural")))


def _ancestry(pid: str, by_id: dict) -> list[str]:
    """[root, ..., pid] along the parents."""
    out = [pid]
    while "parent" in by_id[out[-1]]:
        out.append(by_id[out[-1]]["parent"])
    return list(reversed(out))


def _equipment_context(p: dict, by_id: dict, seed: int, room_id: str) -> dict:
    """What a procedural prop reads from the document besides its own key: the rack cabling gets the
    units mounted in its rack (kind, slot, key) and whether the rack's door is open; a parametric prop,
    its size and whether a catalog material covers it."""
    if "dims" in R.PROCEDURAL_PROPS[p["procedural"]]:
        return {"dims": prop_size(p), "surface": "surface" in p}
    if p["procedural"] != "cabos-rack":
        return {}
    rack_id = p["parent"]
    children = [(q["procedural"], int(q["slot"]), equipment.prop_key(seed, room_id, qid))
                for qid, q in by_id.items() if q.get("parent") == rack_id and "procedural" in q and "slot" in q]
    return {"children": children, "doorOpen": by_id[rack_id]["procedural"] == "rack-19-aberto"}


def _triangles(scene_bl) -> int:
    """Triangles the renderer will see (evaluated meshes: curves with bevel, bevelled boxes)."""
    total = 0
    dg = bpy.context.evaluated_depsgraph_get()
    for obj in scene_bl.objects:
        if obj.type not in ("MESH", "CURVE"):
            continue
        ev = obj.evaluated_get(dg)
        mesh = ev.to_mesh()
        if mesh is not None:
            mesh.calc_loop_triangles()
            total += len(mesh.loop_triangles)
            ev.to_mesh_clear()
    return total


def _texture_2k() -> float:
    total = 0.0
    for img in bpy.data.images:
        if img.users and img.source == "FILE" and img.size[0]:
            total += img.size[0] * img.size[1] / 2048 ** 2 * (4 if img.is_float else 1)
    return round(total, 4)


def frame_setup(data: dict, scene, room, rig: dict):
    """What changes per frame besides the light levels (F3), as a callable(k) run before frame k
    renders: the moving camera's position (the same path the N0 lint projects), the frame of each live
    screen and, in Workbench,
    the view exposure that stands in for the lamps (plan.workbench_exposure: Workbench ignores the
    scene's lights, and the N2 animatic is where the user judges the light event on its word)."""
    scene_bl = bpy.context.scene
    cam = scene.data["camera"]
    path = dolly.scene_paths(scene).get(room.id)
    room_in = next(r for r in data["rooms"] if r["id"] == room.id)
    look = scene.data["look"]["preset"]
    factor = None
    if data["profile"]["engine"] == "workbench":
        levels, _ = plan.light_levels(room_in["events"], list(rig), room_in["frames"], data["seed"], room_in["id"])
        weights = {lt.get("id", lt["preset"]): plan.PRESET_WATTS[lt["preset"]] * looks.power(look, lt["preset"])
                   for lt in room.data.get("lights", [])}
        base = looks.LOOKS[look]["exposure"]
        factor = lambda k: plan.workbench_exposure(base, plan.light_factor(levels, weights, k))  # noqa: E731

    leds = getattr(rig, "leds", None)

    def before(k: int) -> None:
        if leds is not None:
            leds.set_frame(k)
        if path is not None:
            camera.place(scene_bl.camera, cam, path, k)
        elif moves.is_move(cam):
            camera.place_move(scene_bl.camera, cam, k, room_in["frames"])
        for screen in getattr(rig, "screens", ()):
            screen.load(k)
        if factor is not None:
            scene_bl.view_settings.exposure = factor(k)
    return before


def render_frames(data: dict, item: dict, rig: dict, room_in: dict, out: Path, frames_done: list,
                  before=None) -> None:
    scene_bl = bpy.context.scene
    levels, black = plan.light_levels(room_in["events"], list(rig), room_in["frames"], data["seed"], room_in["id"])
    for scene_frame, k in item["frames"]:
        path = out / plan.frame_name(scene_frame)
        t0 = time.perf_counter()
        scene_bl.frame_set(k)
        if before is not None:
            before(k)
        if k in black:
            # blackout: an exact black frame through the same PNG settings, never a render
            img = bpy.data.images.new("blackout", data["profile"]["width"], data["profile"]["height"])
            img.generated_color = (0.0, 0.0, 0.0, 1.0)
            img.save_render(str(path), scene=scene_bl)
            bpy.data.images.remove(img)
        else:
            for lid, light in rig.items():
                light.set_level(levels[lid][k])
            scene_bl.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
        seconds = time.perf_counter() - t0
        frames_done.append({"frame": scene_frame, "room": room_in["id"], "frameInRoom": k,
                            "seconds": round(seconds, 4), "file": path.name, "blackout": k in black})
        emit({"event": "frame", "frame": scene_frame, "room": room_in["id"], "seconds": round(seconds, 4),
              "file": path.name})


def main(input_path: str) -> int:
    t_start = time.time()
    result: dict = {"ok": False, "blender": bpy.app.version_string, "builder": R.BUILDER_VERSION,
                    "tStart": t_start, "frames": [], "rooms": []}
    out = None
    code = 3
    try:
        data = load_input(Path(input_path))
        out = Path(data["output"]["dir"])
        out.mkdir(parents=True, exist_ok=True)
        result["profile"] = data["profile"]["id"]
        scene, library = resolve_scene(data)
        asset_entries = {a["id"]: a for a in data["assets"]}
        gpu_name = os.environ.get(GPU_NAME_ENV) or DEFAULT_GPU_NAME
        result["tValidated"] = time.time()
        rooms_in = {r["id"]: r for r in data["rooms"]}
        for item in plan.work_frames(data):
            room = next(r for r in scene.rooms if r.id == item["room"])
            t0 = time.time()
            facts, rig = build_room(data, scene, library, room, asset_entries, gpu_name)
            facts["buildSeconds"] = round(time.time() - t0, 3)
            emit({"event": "room", "room": room.id, "buildSeconds": facts["buildSeconds"]})
            render_frames(data, item, rig, rooms_in[room.id], out, result["frames"],
                          before=frame_setup(data, scene, room, rig))
            if room.id in data.get("masks", []):
                facts["mask"] = {"file": plan.mask_name(room.id), **mask.render(
                    bpy.context.scene, rig.roots, front.front_props(room.data), out / plan.mask_name(room.id))}
            if room.id in data.get("probes", []):
                facts["probe"] = {p["slot"]: probe.measure(
                    bpy.context.scene, rig, rooms_in[room.id], p["mark"], float(p.get("height", R.TYPICAL_PERSON_HEIGHT_M)),
                    data["seed"], gpu_name, out) for p in room.data["cast"] if p.get("relight")}
            result["rooms"].append(facts)
        result["gpu"] = engines.gpu_platform()
        result["ok"] = True
        code = 0
    except Refused as e:
        result.update(error={"code": e.code, "message": str(e)})
        code = 2
    except Exception as e:      # noqa: BLE001 - every failure must reach result.json
        result.update(error={"code": "builder.failed", "message": f"{type(e).__name__}: {e}",
                             "trace": traceback.format_exc()})
        code = 3
    result["tEnd"] = time.time()
    if not result["ok"]:
        print(result["error"]["message"], file=sys.stderr, flush=True)
    target = out if out is not None else Path(input_path).parent
    try:
        target.mkdir(parents=True, exist_ok=True)
        _write_json_atomic(target / "result.json", result)
    except OSError as e:
        print(f"result.json não gravado: {e}", file=sys.stderr, flush=True)
        code = code or 3
    return code

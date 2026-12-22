"""Pure-Python half of the builder: coordinates, the frames of the work, light levels per frame and
the wear-and-use layout of a kit. Runs in Blender's Python (3.13) and in the venv (3.12) alike, so
it uses only the standard library, and every random choice comes from a seeded random.Random:
`random.Random(int)` yields the same sequence on every CPython version, which keeps the room the
same on every render of the same input (docs/index.html#cenario-3d-determinismo).

Coordinates. The scene document is Y up (x right, y up from the floor, z towards the camera; a room
spans x in [-w/2, w/2], y in [0, h], z in [-d, 0], z = 0 being the open fourth wall). Blender is
Z up. The builder maps a document point (x, y, z) to Blender (x, -z, y): the camera looks along
Blender +Y, and a glTF model (whose +Z is its front, glTF being Y up like the document) faces the
camera at rotation 0. A document rotation of θ degrees about +y is a Blender rotation of θ about +Z.
"""
from __future__ import annotations

import hashlib
import math
import random

# ---------------------------------------------------------------- coordinates


def to_blender(p) -> tuple[float, float, float]:
    """Document point or vector (Y up) -> Blender (Z up)."""
    return (float(p[0]), -float(p[2]), float(p[1]))


def rotate_y(v, degrees: float) -> tuple[float, float, float]:
    """Rotation of a document vector about +y (right-hand rule), the axis of `rotation`."""
    t = math.radians(degrees)
    c, s = math.cos(t), math.sin(t)
    return (v[0] * c + v[2] * s, v[1], -v[0] * s + v[2] * c)


def child_transform(parent_at, parent_rotation: float, parent_scale: float, offset, slot_offset,
                    rotation: float) -> tuple[tuple[float, float, float], float]:
    """World position and rotation (document axes) of a prop hung on a parent prop.

    `offset` (the child's `at`, default [0, 0, 0]) and the slot offset are in the parent's frame
    and scale with the parent's prop `scale`; the catalog's own `scale` is already in the slot
    numbers (metres after scale). Blender parenting is not used on purpose: the parent's root
    carries the catalog scale (0.1 for steel_frame_shelves_01), which a child would inherit."""
    local = tuple((offset[k] + slot_offset[k]) * parent_scale for k in range(3))
    world = rotate_y(local, parent_rotation)
    return tuple(parent_at[k] + world[k] for k in range(3)), parent_rotation + rotation


def slot_offset(first, step, slot: int) -> tuple[float, float, float]:
    """Offset of slot `slot` (1-based) from the catalog's first slot and step."""
    return tuple(first[k] + step[k] * (slot - 1) for k in range(3))


def footprint(at, size, rotation: float, scale: float = 1.0) -> tuple[float, float, float, float]:
    """Floor box (x0, z0, x1, z1) of a prop of catalog size [w, d, h] at `at` rotated about +y."""
    w, d = size[0] * scale, size[1] * scale
    c, s = abs(math.cos(math.radians(rotation))), abs(math.sin(math.radians(rotation)))
    hw, hd = (w * c + d * s) / 2, (w * s + d * c) / 2
    return (at[0] - hw, at[2] - hd, at[0] + hw, at[2] + hd)


def _overlaps(a, b, margin: float = 0.0) -> bool:
    return a[0] - margin < b[2] and b[0] - margin < a[2] and a[1] - margin < b[3] and b[1] - margin < a[3]


# ---------------------------------------------------------------- the frames of the work


def work_frames(data: dict) -> list[dict]:
    """[{"room": id, "frames": [(scene frame, frame in room), ...]}] of a render input, in room
    order, only rooms with at least one frame. `frames` profiles render the chosen frames, range
    profiles [first, end) of the scene."""
    prof = data["profile"]
    wanted = list(prof["frames"]) if "frames" in prof else list(range(*prof["range"]))
    out = []
    for room in data["rooms"]:
        s, n = room["startFrame"], room["frames"]
        mine = [(f, f - s) for f in wanted if s <= f < s + n]
        if mine:
            out.append({"room": room["id"], "frames": mine})
    return out


def frame_name(scene_frame: int) -> str:
    """PNG name of a scene frame; FFmpeg reads the sequence as f%06d.png."""
    return f"f{scene_frame:06d}.png"


# ---------------------------------------------------------------- colour


def kelvin_rgb(kelvin: float) -> tuple[float, float, float]:
    """Linear RGB (max channel 1) of a black body, Tanner Helland's fit of the CIE data, converted
    from sRGB to linear. Engine independent, unlike Blender's light temperature, so EEVEE and
    Cycles get the same colour and the result does not depend on a Blender default."""
    t = kelvin / 100.0
    if t <= 66:
        r = 255.0
        g = 99.4708025861 * math.log(t) - 161.1195681661
        b = 0.0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307
    else:
        r = 329.698727446 * (t - 60) ** -0.1332047592
        g = 288.1221695283 * (t - 60) ** -0.0755148492
        b = 255.0
    srgb = [min(255.0, max(0.0, c)) / 255.0 for c in (r, g, b)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb]
    top = max(lin)
    return tuple(round(c / top, 6) for c in lin)


# ---------------------------------------------------------------- light events


def mask_name(room_id: str) -> str:
    """File of a room's occlusion mask (builder/mask.py) in the session's folder."""
    return f"mask-{room_id}.png"


def seeded(*parts) -> random.Random:
    """random.Random seeded from a stable hash of `parts` (never Python's salted hash())."""
    digest = hashlib.sha256("\x1f".join(str(p) for p in parts).encode("utf-8")).digest()
    return random.Random(int.from_bytes(digest[:8], "big"))


def draw_key(room: dict, room_id: str) -> str:
    """The room's part of the key of everything drawn at random in it: the kit's clutter and the details of
    the equipment. `rooms[].seed` keeps the same clutter in every scene that shows the room; without it
    the key is the room id, as it always was, so an older document keeps its pixels. The flicker and the
    LEDs stay on the room id: they belong to the piece."""
    return str(room.get("seed", room_id))


# Levels of a failing fluorescent tube: short drops (1 to 3 frames, nearly off or half lit) with
# the tube back on between them. The first frame of a flicker is always a deep drop so the event
# lands on its word, and the tube recovers to the light's state after it.
#
# Since F3 the drops start at least FLICKER_MIN_SPACING frames apart. The F1 pattern drew a level
# per frame at random, which in a room lit by one tube is a dozen flashes per second: the flash rule
# ported from the animation engine (scene3d.lint.flash, WCAG 2.3.1: at most 3 flashes in any
# second) failed every flicker. A drop is one flash (down, then up); 11 frames apart, any 30 frames
# hold at most 3 drops, so one flicker alone never breaks the rule at 30 fps. Two events close
# together still can, and the lint and the render's flash check say so.
FLICKER_LEVELS = (0.04, 0.35, 1.0)
FLICKER_MIN_SPACING = 11
FLICKER_DROP_FRAMES = (1, 3)


def flicker_pattern(frames: int, *key) -> list[float]:
    rng = seeded("flicker", *key)
    out = [FLICKER_LEVELS[2]] * frames
    f = 0
    while f < frames:
        level = FLICKER_LEVELS[0] if f == 0 or rng.random() < 0.6 else FLICKER_LEVELS[1]
        for j in range(f, min(frames, f + rng.randint(*FLICKER_DROP_FRAMES))):
            out[j] = level
        f += FLICKER_MIN_SPACING + rng.randint(0, 4)
    return out


def _off(row, f, end, key):
    row[f:end] = [0.0] * (end - f)


def _on(row, f, end, key):
    row[f:end] = [1.0] * (end - f)


def _flicker(row, f, end, key):
    row[f:end] = flicker_pattern(end - f, *key)


# What each registry.EVENT_ACTIONS entry does to the light's row of levels; `blackout` has no
# light and cuts the whole frame (light_levels). test_builder keeps these keys equal to the registry.
LIGHT_ACTIONS = {"off": _off, "on": _on, "flicker": _flicker}
FRAME_ACTIONS = ("blackout",)


def light_levels(events: list[dict], light_ids: list[str], room_frames: int, seed: int, room_id: str
                 ) -> tuple[dict[str, list[float]], set[int]]:
    """Per-frame level (0..1, multiplying the preset's power) of every light of a room, and the
    frames cut to black, from the input's events (frames relative to the room).

    Applied in frame order (ties: as written): `off` without `frames` lasts until an `on` of the
    same light or the room end; `on` restores 1 from its frame on; `flicker` replaces the levels
    of its frames with flicker_pattern(); `blackout` cuts the whole frame (no target)."""
    levels = {lid: [1.0] * room_frames for lid in light_ids}
    black: set[int] = set()
    order = sorted(range(len(events)), key=lambda i: (events[i]["frame"], i))
    for i in order:
        ev = events[i]
        f, n, do, target = ev["frame"], ev.get("frames"), ev["do"], ev.get("target")
        end = room_frames if n is None else min(room_frames, f + n)
        if do in FRAME_ACTIONS:
            black.update(range(f, end))
            continue
        if do not in LIGHT_ACTIONS:
            raise ValueError(f"ação de evento desconhecida {do!r}")
        if target not in levels:
            raise ValueError(f"evento {do!r} aponta para a luz {target!r}, que a sala não tem")
        LIGHT_ACTIONS[do](levels[target], f, end, (seed, room_id, i))
    return levels, black


# Base power of each light preset in watts (lights.py builds them with these numbers; F0's two
# 220 W tubes for the ceiling fitting). Also the weight of each light in light_factor().
PRESET_WATTS = {"teto-fluorescente": 220.0, "luz-pratica-teto": 80.0, "luz-de-tela": 18.0, "janela-dia": 400.0,
                "luz-de-lupa": 6.0}
# Share of a room's brightness that does not come from its lights (the look's world through the
# open fourth wall, bounces). A planning figure for the Workbench animatic and the N0 flash
# forecast, not a measurement: it keeps a room with every light off from reading as pure black.
AMBIENT_SHARE = 0.1


def light_factor(levels: dict[str, list[float]], weights: dict[str, float], k: int) -> float:
    """How bright frame k of a room is next to the room with every light at 1: AMBIENT_SHARE plus
    the rest split by the lights' weights (watts x the look's power). 1.0 for a room without
    lights, whose events can only be blackouts."""
    total = sum(weights.values())
    if total <= 0:
        return 1.0
    lit = sum(weights[lid] * levels[lid][k] for lid in weights) / total
    return AMBIENT_SHARE + (1.0 - AMBIENT_SHARE) * lit


def workbench_exposure(base_exposure: float, factor: float) -> float:
    """Exposure of a Workbench frame (N1, N2) that shows the light events. Workbench draws with
    its studio light and ignores the scene's lamps, so without this the animatic (N2, made to
    judge "the light event on the right word", docs/index.html#cenario-3d-escada) would show nothing. The view
    exposure follows the room's light_factor, down to -6 stops; EEVEE and Cycles light the room
    with the real lamps instead."""
    return base_exposure + math.log2(max(factor, 1.0 / 64.0))


# ---------------------------------------------------------------- wear and use


def wear_layout(kit: str, size, footprints: list, seed: int, room_id: str, shelves: list | None = None) -> dict:
    """Where the kit's signs of use go (section 9: a clean, empty room reads as a scale model).

    `size` is the room [w, d, h]; `footprints` the floor boxes (x0, z0, x1, z1) of the props and of
    the cast marks, which the clutter avoids. Returns plain data for kits.py:

    - outlets: [(wall, u, y)] wall plates (wall in left/right/back; u along the wall: x on the
      back wall, z on the side walls);
    - boxes: [(x, z, w, d, h, rotation, y)] cardboard boxes, a small stack in a free corner, one
      of them pushed a little out of line;
    - cables: [[(x, z), ...]] loose cables on the floor, from a prop (or a wall) to an outlet;
    - and per kit: `tray` (ceiling cable tray), `conduit` (back-wall conduit with a box),
      `tape` (worn floor tape), `ac` (wall split unit), `detector`, `board` (cork board with
      papers), `bin`, `paper` (a sheet on the floor), `switch` (light switch plate);
    - shelf_items: [(x, y, z, w, d, h, rotation)] boxes and folders on the free levels of the
      props with slots (`shelves`: [{"at", "rotation", "scale", "size", "first", "step",
      "count", "occupied"}]), so a shelf is not a showroom shelf: some levels full, some empty,
      one box pushed askew.
    """
    w, d, h = (float(v) for v in size)
    rng = seeded("wear", kit, seed, room_id, w, d, h)
    hw = w / 2
    out: dict = {"outlets": [], "boxes": [], "cables": []}

    def free(box, margin=0.1) -> bool:
        return not any(_overlaps(box, f, margin) for f in footprints)

    # wall outlets at 0.3 m, where no prop stands against the wall
    for wall in ("back", "left", "right"):
        span = (-hw + 0.4, hw - 0.4) if wall == "back" else (-d + 0.4, -0.6)
        if span[1] - span[0] < 0.3:
            continue
        for _ in range(4):
            u = rng.uniform(*span)
            box = ((u - 0.1, -d, u + 0.1, -d + 0.15) if wall == "back"
                   else (-hw, u - 0.1, -hw + 0.15, u + 0.1) if wall == "left" else (hw - 0.15, u - 0.1, hw, u + 0.1))
            if free(box, 0.05):
                out["outlets"].append((wall, round(u, 4), 0.3))
                break

    # a stack of boxes in the free back corner (or along a side wall)
    corners = [(-hw + 0.35, -d + 0.35, -1), (hw - 0.35, -d + 0.35, 1), (-hw + 0.35, -d * 0.45, -1), (hw - 0.35, -d * 0.45, 1)]
    rng.shuffle(corners)
    for cx, cz, side in corners:
        area = (cx - 0.35, cz - 0.35, cx + 0.35, cz + 0.35)
        if not free(area, 0.05):
            continue
        n = rng.randint(2, 4)
        y = 0.0
        for k in range(n):
            bw, bd, bh = rng.uniform(0.35, 0.55), rng.uniform(0.28, 0.42), rng.uniform(0.22, 0.38)
            if k == 0 or k == n - 1 and n > 2:
                # the bottom box sits on the floor; the last of a tall stack goes beside it
                y = 0.0
                dx = 0.0 if k == 0 else -side * rng.uniform(0.35, 0.45)
            else:
                y += out["boxes"][-1][4]
                dx = rng.uniform(-0.04, 0.04)
            rot = rng.uniform(-6, 6) if k else rng.uniform(-3, 3)
            if k == n - 1:
                rot += rng.choice((-1, 1)) * rng.uniform(10, 25)      # the one out of line
            out["boxes"].append((round(cx + dx, 4), round(cz + rng.uniform(-0.04, 0.04), 4),
                                 round(bw, 4), round(bd, 4), round(bh, 4), round(rot, 3), round(y, 4)))
        break

    # loose cables: from the front of a prop footprint (or a back-wall point) to the nearest outlet
    starts = [((f[0] + f[2]) / 2, f[3] + 0.05) for f in footprints if f[1] < -0.3]
    targets = [((-d + 0.02) if wall == "back" else u, wall, u) for wall, u, _ in out["outlets"]]
    n_cables = 2 if kit == "sala-servidor" else 1
    for k in range(min(n_cables, len(targets))):
        sx, sz = starts[k % len(starts)] if starts else (rng.uniform(-hw + 0.5, hw - 0.5), -d + 0.6)
        _, wall, u = targets[k]
        ex, ez = ((u, -d + 0.03) if wall == "back" else (-hw + 0.03, u) if wall == "left" else (hw - 0.03, u))
        pts = []
        steps = 7
        for i in range(steps + 1):
            t = i / steps
            sag = math.sin(math.pi * t) * rng.uniform(0.08, 0.25) * (1 if k % 2 else -1)
            px = sx + (ex - sx) * t + sag * 0.7
            pz = sz + (ez - sz) * t + sag * 0.5
            pts.append((round(max(-hw + 0.02, min(hw - 0.02, px)), 4), round(max(-d + 0.02, min(-0.02, pz)), 4)))
        out["cables"].append(pts)

    out["shelf_items"] = []
    for sh in shelves or []:
        width, depth = sh["size"][0] * sh["scale"], sh["size"][1] * sh["scale"]
        for slot in range(1, sh["count"] + 1):
            if slot in sh["occupied"] or rng.random() < 0.3:
                continue
            level = slot_offset(sh["first"], sh["step"], slot)
            if level[1] * sh["scale"] > 1.9:          # out of reach: a real shelf top stays bare
                continue
            x = -width / 2 + 0.04
            while True:
                bw = rng.uniform(0.18, 0.42)
                if x + bw > width / 2 - 0.03:
                    break
                bd = rng.uniform(0.22, max(0.23, depth - 0.06))
                bh = rng.uniform(0.12, min(0.4, sh["step"][1] * sh["scale"] - 0.08))
                rot = rng.uniform(-4, 4) + (rng.choice((-1, 1)) * rng.uniform(8, 18) if rng.random() < 0.15 else 0)
                local = (x + bw / 2, level[1] * sh["scale"], rng.uniform(-0.03, 0.03))
                world, wrot = child_transform(sh["at"], sh["rotation"], 1.0, local, (0.0, 0.0, 0.0), rot)
                out["shelf_items"].append(tuple(round(v, 4) for v in (*world, bw, bd, bh, wrot)))
                x += bw + rng.uniform(0.02, 0.12)

    if kit == "sala-servidor":
        tray_z = round(-d * rng.uniform(0.3, 0.45), 4)
        out["tray"] = {"z": tray_z, "y": round(h - 0.28, 4), "width": 0.3}
        cx = rng.uniform(-hw + 0.3, hw - 0.3)
        for _ in range(6):
            cx = rng.uniform(-hw + 0.3, hw - 0.3)
            if free((cx - 0.15, -d, cx + 0.15, -d + 0.3), 0.0):
                break
        out["conduit"] = {"x": round(cx, 4), "boxY": 1.45, "topY": round(h - 0.12, 4)}
        tz = -d + min(1.1, d * 0.45)
        out["tape"] = {"z": round(tz, 4), "x0": round(-hw + 0.25, 4), "x1": round(hw - 0.25, 4), "width": 0.05}
        side = rng.choice(("left", "right"))
        if d >= 1.6 and h >= 2.5:
            out["ac"] = {"wall": side, "z": round(-d * rng.uniform(0.35, 0.6), 4), "y": round(h - 0.42, 4)}
        out["detector"] = {"x": round(rng.uniform(-hw * 0.3, hw * 0.3), 4), "z": round(-d * 0.55, 4)}
    else:
        for _ in range(6):
            bx = rng.uniform(-hw + 0.6, hw - 0.6) if w > 1.4 else 0.0
            if free((bx - 0.45, -d, bx + 0.45, -d + 0.25), 0.0) or _ == 5:
                break
        out["board"] = {"x": round(bx, 4), "y": 1.45, "papers": [
            (round(rng.uniform(-0.33, 0.33), 4), round(rng.uniform(-0.2, 0.2), 4), round(rng.uniform(-8, 8), 3),
             rng.choice(((0.21, 0.297), (0.148, 0.21), (0.076, 0.076)))) for _ in range(rng.randint(3, 5))]}
        for _ in range(8):
            bx, bz = rng.uniform(-hw + 0.25, hw - 0.25), rng.uniform(-d + 0.25, -d * 0.4)
            if free((bx - 0.17, bz - 0.17, bx + 0.17, bz + 0.17), 0.05):
                out["bin"] = {"x": round(bx, 4), "z": round(bz, 4)}
                break
        for _ in range(8):
            px, pz = rng.uniform(-hw + 0.4, hw - 0.4), rng.uniform(-d + 0.4, -d * 0.35)
            if free((px - 0.15, pz - 0.15, px + 0.15, pz + 0.15), 0.0):
                out["paper"] = {"x": round(px, 4), "z": round(pz, 4), "rotation": round(rng.uniform(0, 360), 3)}
                break
        out["switch"] = {"wall": rng.choice(("left", "right")), "z": round(-min(0.5, d * 0.2), 4), "y": 1.1}
    return out

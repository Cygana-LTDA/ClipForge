"""Position rules of a base room (`position`, docs/index.html#cenario-3d-regras-posicao): where a prop goes,
said the way a person would say it, and turned into the ordinary `at` and `rotation` of the document.

    {"id": "painel", "procedural": "painel-ferramentas", "position": {"against_wall": "back", "along": 0.5, "height": 1.2}}
    {"id": "lupa", "procedural": "lupa-anel-luz", "position": {"on_surface": "bancada", "offset": [0.3, -0.1]}, "rotation": 10}
    {"id": "banco", "asset": "metal_stool_03", "at": [1.1, 0, -1.9], "position": {"facing": "bancada", "clear_of_mark": 0.6}}

- against_wall: "back", "left" or "right", the prop's back to the wall. `along` is the centre's coordinate
  on the wall (x on the back one, z on the side ones), `height` the base's height, `gap` the metres left;
- on_surface: an earlier prop. It becomes the `parent`, so both move together later; `offset` [x, z] goes
  from the centre of its top, in its own axes, and `height` is needed when the top is not known;
- facing: "mark" (the person) or an earlier prop: the front turns to it;
- clear_of_mark: the least distance, in metres, from the person's floor mark to the prop. A prop on the floor
  or against a wall slides away from the mark until it has it; one on a surface is refused.

The prop's own `rotation`, if any, adds to what the rule gives. A light takes `on_surface` alone.

There is no search and no draw: each prop is placed once, in the order of the file, by a formula, and a
place that does not work is an error with the measure, never a quiet second try. What "works" means is
the box warnings of scene3d/lint/collision.py, with its tolerances: in a prop placed by rule they are
errors. A scene never carries a rule: scene3d.author new writes the numbers.
"""
from __future__ import annotations

import copy
import math

from scene3d.author.ops import AuthorError, item_id
from scene3d.lint import boxes, collision
from scene3d.validate import registry as R
from scene3d.validate.fields import is_number, unknown_fields
from scene3d.validate.props import repeated

FIELDS = {"against_wall", "along", "height", "gap", "on_surface", "offset", "facing", "clear_of_mark"}
LIGHT_FIELDS = {"on_surface", "offset", "height"}
WALLS = {"back": 0.0, "left": 90.0, "right": -90.0}       # rotation that puts the back to the wall
WALL_GAP_M = 0.01
MAX_CLEAR_M = 5.0


class PositionError(AuthorError):
    def __init__(self, code: str, where: str, message: str):
        self.code, self.where = code, where
        super().__init__(message)


def _num(v) -> bool:
    # finite too: the place is worked out from it here, before any validator sees the numbers it gives
    return is_number(v) and math.isfinite(v)


def _check(item: dict, where: str, allowed: set) -> dict:
    """The closed shape of one rule."""
    rule = item["position"]

    def bad(code, message, field=""):
        raise PositionError(code, f"{where}/position{field}", f"{item_id(item)}: {message}")
    if not isinstance(rule, dict) or not rule:
        bad("type.invalid", "position precisa ser um objeto com a regra")
    for k, message in unknown_fields(rule, allowed):       # stops at the first; the field goes in the path unescaped
        bad("field.unknown", message, f"/{k}")
    wall, surface = "against_wall" in rule, "on_surface" in rule
    if wall and surface:
        bad("position.conflict", "against_wall ou on_surface, um dos dois")
    if wall and "facing" in rule:
        bad("position.conflict", "against_wall já vira a frente para a sala: tire facing")
    if wall and rule["against_wall"] not in WALLS:
        bad("value.invalid", f"against_wall é um de: {', '.join(WALLS)}", "/against_wall")
    if wall and "along" not in rule:
        bad("field.required", "against_wall precisa de along (x na parede do fundo, z nas laterais)", "/along")
    for k, owner in (("along", wall), ("gap", wall), ("offset", surface), ("height", wall or surface)):
        if k in rule and not owner:
            bad("position.conflict", f"{k} não vale sem a parede ou a superfície", f"/{k}")
    for k in ("along", "height", "gap", "clear_of_mark"):
        if k in rule and not _num(rule[k]):
            bad("type.invalid", f"{k} precisa ser número", f"/{k}")
    if not 0 <= rule.get("clear_of_mark", 0) <= MAX_CLEAR_M:
        bad("value.out_of_range", f"clear_of_mark vai de 0 a {MAX_CLEAR_M} m", "/clear_of_mark")
    offset = rule.get("offset", [0.0, 0.0])
    if not (isinstance(offset, list) and len(offset) == 2 and all(_num(v) for v in offset)):
        bad("type.invalid", "offset precisa ser [x, z] em metros", "/offset")
    if wall or surface:
        for k in ("at", "parent", "slot"):
            if k in item:
                bad("position.conflict", f"a regra já dá o lugar: tire {k}")
    elif "at" not in item or "parent" in item:
        bad("position.conflict", "facing e clear_of_mark sozinhos precisam de um objeto com 'at' e sem parent")
    if "rotation" in item and not _num(item["rotation"]):
        raise PositionError("type.invalid", f"{where}/rotation", f"{item_id(item)}: rotation precisa ser número")
    return rule


def _r(v: float, digits: int = 4) -> float:
    return round(v, digits) + 0.0                        # + 0.0: never writes -0.0


def _turn(degrees: float) -> float:
    return _r((degrees + 180.0) % 360.0 - 180.0, 2)


def surface_top(prop: dict, pl: boxes.Placement, rule: dict) -> float | None:
    """Height of the support's top above its base: as the rule says, or as the registry promises."""
    if "height" in rule:
        return float(rule["height"])
    flat = pl.kind is not None and R.PROCEDURAL_PROPS[pl.kind].get("flatTop")
    return pl.size[2] * pl.scale if flat else None


def _solids(pl: boxes.Placement) -> list[boxes.Placement]:
    """The parts of a prop that are not air: its box, or the registry's `solids` ([centre x, base y, centre
    z], [w, d, h]) for a kind that is mostly empty."""
    parts = R.PROCEDURAL_PROPS[pl.kind].get("solids") if pl.kind else None
    if not parts:
        return [pl]
    from scene3d.builder import plan
    out = []
    for at, size in parts:
        x, y, z = plan.rotate_y(tuple(v * pl.scale for v in at), pl.rotation)
        out.append(boxes.Placement(pl.index, pl.id, None, (pl.at[0] + x, pl.at[1] + y, pl.at[2] + z), pl.rotation,
                                   pl.scale, tuple(size)))
    return out


def overlap(a: boxes.Placement, b: boxes.Placement) -> float:
    """How far the solid parts of two props go into each other (collision.penetration)."""
    return max(collision.penetration(p, q) for p in _solids(a) for q in _solids(b))


def _facing(at, target) -> float:
    dx, dz = target[0] - at[0], target[2] - at[2]
    return math.degrees(math.atan2(dx, dz)) if math.hypot(dx, dz) > 1e-6 else 0.0


def _slide(at: list, direction: tuple, ok) -> list | None:
    """`at` moved along `direction` the least, to the centimetre, that satisfies `ok`. A step at a time and
    not a formula: the box may be turned, and the distance to a corner has no simple inverse."""
    for n in range(int(MAX_CLEAR_M * 200) + 1):
        moved = [_r(at[0] + direction[0] * n * 0.01), at[1], _r(at[2] + direction[1] * n * 0.01)]
        if ok(moved):
            return moved
    return None


def _place(room: dict, done: list, item: dict, rule: dict, where: str, library) -> dict:
    """The prop without its rule, given the ones already placed."""
    name, mark, (w, d, _) = item_id(item), room["mark"], room["size"]
    out = {k: v for k, v in item.items() if k != "position"}
    placed = {pl.id: pl for pl in boxes.placements({"props": done}, library)}
    size, scale = boxes.prop_size(item, library), float(item.get("scale", 1.0))
    extra = float(item.get("rotation", 0.0))

    def earlier(field: str) -> boxes.Placement:
        if rule[field] not in placed:
            raise PositionError("position.ref_unknown", f"{where}/position/{field}",
                                f"{name}: {rule[field]!r} não é um objeto declarado antes nesta sala")
        return placed[rule[field]]

    def at_least(at, rotation) -> bool:
        pl = boxes.Placement(0, name, None, tuple(at), rotation, scale, size)
        return collision.person_distance(pl, mark) >= rule.get("clear_of_mark", 0.0) - 1e-6

    too_close = f"{name}: não há lugar a {rule.get('clear_of_mark', 0)} m da marca da pessoa"
    if "on_surface" in rule:
        base = earlier("on_surface")
        support = next(p for p in done if item_id(p) == base.id)
        top = surface_top(support, base, rule)
        if top is None:
            raise PositionError("position.top_unknown", f"{where}/position/height",
                                f"{name}: a altura do tampo de {base.id!r} não é conhecida: diga em height")
        ox, oz = rule.get("offset", [0.0, 0.0])
        out["parent"], out["at"] = base.id, [_r(ox / base.scale), _r(top / base.scale), _r(oz / base.scale)]
        world = boxes.placements({"props": [*done, {**out, "rotation": 0.0}]}, library)[-1]
        if "facing" in rule:
            target = mark if rule["facing"] == "mark" else earlier("facing").at
            extra += _facing(world.at, target) - base.rotation
        if _turn(extra):
            out["rotation"] = _turn(extra)
        elif "rotation" in out:
            del out["rotation"]
        pl = boxes.placements({"props": [*done, out]}, library)[-1]
        for x, _, z in (collision._local(base, c) for c in boxes.corners(pl)):
            over = max(abs(x) - base.size[0] * base.scale / 2, abs(z) - base.size[1] * base.scale / 2)
            if over > collision.OVERLAP_TOLERANCE_M:
                raise PositionError("position.off_surface", f"{where}/position",
                                    f"{name}: passa {over * 100:.0f} cm da borda de {base.id!r}")
        if not at_least(pl.at, pl.rotation):
            raise PositionError("position.on_mark", f"{where}/position/clear_of_mark", too_close)
        return out

    if "against_wall" in rule:
        wall = rule["against_wall"]
        rotation = _turn(WALLS[wall] + extra)
        # half the box across the wall, with the extra turn
        t = math.radians(extra)
        half = (size[0] * abs(math.sin(t)) + size[1] * abs(math.cos(t))) * scale / 2 + rule.get("gap", WALL_GAP_M)
        along, y = float(rule["along"]), float(rule.get("height", 0.0))
        at = {"back": [along, y, -d + half], "left": [-w / 2 + half, y, along], "right": [w / 2 - half, y, along]}[wall]
        near = mark[0] if wall == "back" else mark[2]
        way = 1.0 if along >= near else -1.0
        direction = (way, 0.0) if wall == "back" else (0.0, way)
    else:
        at = [float(v) for v in item["at"]]
        rotation = _turn(extra)
        dx, dz = at[0] - mark[0], at[2] - mark[2]
        length = math.hypot(dx, dz)
        direction = (dx / length, dz / length) if length > 1e-6 else (1.0, 0.0)

    def turned(p) -> float:
        if "facing" not in rule:
            return rotation
        target = mark if rule["facing"] == "mark" else earlier("facing").at
        return _turn(_facing(p, target) + extra)
    moved = _slide([_r(v) for v in at], direction, lambda p: at_least(p, turned(p)))
    if moved is None:
        raise PositionError("position.on_mark", f"{where}/position/clear_of_mark", too_close)
    out["at"], out["rotation"] = moved, turned(moved)
    if not out["rotation"]:
        del out["rotation"]
    return out


def _verify(room: dict, ruled: dict, library) -> None:
    """The box checks of the N0 on every prop a rule placed, now against the whole room."""
    pls = boxes.placements(room, library)
    by_id = {pl.id: pl for pl in pls}

    def line(pl):
        out = {pl.id}
        while pl.parent is not None:
            pl = by_id[pl.parent]
            out.add(pl.id)
        return out
    for pl in pls:
        if pl.id not in ruled:
            continue
        where = f"{ruled[pl.id]}/position"
        for wall, depth, _ in collision.wall_crossings(pl, room["size"]):
            raise PositionError("position.out_of_room", where, f"{pl.id}: {wall}, {depth * 100:.0f} cm para fora")
        on_floor = pl.at[1] < room["mark"][1] + R.TYPICAL_PERSON_HEIGHT_M
        if not collision._flat(pl) and on_floor and collision.person_distance(pl, room["mark"]) < collision.PERSON_RADIUS_M:
            raise PositionError("position.on_mark", where, f"{pl.id}: ocupa o lugar da pessoa")
        for other in pls:
            # children of one support are compared here, unlike in the N0: two things on one bench may collide
            if other.id == pl.id or collision._flat(pl) or collision._flat(other) or pl.id in line(other) or other.id in line(pl):
                continue
            depth = overlap(pl, other)
            if depth > collision.OVERLAP_TOLERANCE_M:
                raise PositionError("position.overlap", where, f"{pl.id}: entra {depth * 100:.0f} cm em {other.id!r}")


def has_rules(room: dict) -> bool:
    return any(isinstance(i, dict) and "position" in i for k in ("props", "lights") for i in room.get(k, []) or [])


def resolve(room: dict, library) -> dict:
    """A copy of a base room (with its `mark`) without any rule. A room without rules comes back as it is."""
    if not has_rules(room):
        return room
    room = copy.deepcopy(room)
    done, ruled = [], {}
    names = []                      # a list: a broken id may not be hashable, and its error is the scene validator's
    for i, item in enumerate(room.get("props", [])):
        # The rules find a prop by its name, before the scene validator refuses a repeated one. With two of a
        # name, a prop could end up its own support and `_verify` would go round for ever. Different names
        # cannot make a circle: a support always comes earlier in the file.
        name = boxes.prop_id(item) if isinstance(item, dict) else None
        if name is not None and name in names:
            raise PositionError("id.duplicate", *repeated(item, f"/props/{i}"))
        names.append(name)
        if "position" in item:
            where = f"/props/{i}"
            rule = _check(item, where, FIELDS)
            ruled[item_id(item)] = where
            item = _place(room, done, item, rule, where, library)
        done.append(item)
    if done:
        room["props"] = done
    placed = {pl.id: pl for pl in boxes.placements(room, library)}
    for i, light in enumerate(room.get("lights", [])):
        if "position" not in light:
            continue
        where = f"/lights/{i}"
        rule = _check(light, where, LIGHT_FIELDS)
        base = placed.get(rule.get("on_surface"))
        if base is None:
            raise PositionError("position.ref_unknown", f"{where}/position/on_surface",
                                f"{item_id(light)}: a luz precisa de on_surface com um objeto da sala")
        from scene3d.builder import plan
        ox, oz = rule.get("offset", [0.0, 0.0])
        # `height` of a light is above the top, and the top must be one the registry knows
        top = surface_top({}, base, {})
        if top is None:
            raise PositionError("position.top_unknown", f"{where}/position/on_surface", f"{item_id(light)}: {base.id!r} não tem tampo conhecido")
        x, y, z = plan.rotate_y((ox, top + float(rule.get("height", 0.0)), oz), base.rotation)
        room["lights"][i] = {**{k: v for k, v in light.items() if k != "position"},
                             "at": [_r(base.at[0] + x), _r(base.at[1] + y), _r(base.at[2] + z)]}
    _verify(room, ruled, library)
    return room

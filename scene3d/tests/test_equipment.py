"""Procedural props (builder/equipment.py) without Blender: every registry entry has a generator,
the triangle budget the validator counts is honest, the geometry and the LEDs are deterministic,
and blinking LEDs never break the flash rule."""
import math

import pytest

from scene3d.builder import equipment as E
from scene3d.builder import impl, plan
from scene3d.lint import flash
from scene3d.validate import registry as R

SEEDS = range(120)
# The fullest rack the cabling can see: more used patch-panel ports than MAX_CORDS, so the cord
# cap is reached and the count is near its bound.
FULL_RACK = {"doorOpen": True,
             "children": [("patch-panel-24", 30 + i, (i, "r", f"pp{i}")) for i in range(4)]
             + [("switch-48", 20 + i, (i, "r", f"sw{i}")) for i in range(3)]}


def _context(kind):
    if "dims" in R.PROCEDURAL_PROPS[kind]:        # parametric: the budget holds at the largest size
        return {"dims": R.PROCEDURAL_PROPS[kind]["dims"]["max"]}
    return FULL_RACK if kind == "cabos-rack" else {}


def test_every_procedural_prop_has_a_generator():
    assert set(impl.PROCEDURAL_PROPS) == set(R.PROCEDURAL_PROPS) == set(E.GENERATORS)
    for kind, spec in R.PROCEDURAL_PROPS.items():
        assert spec["mount"] in R.PROCEDURAL_MOUNTS, kind
        assert len(spec["size"]) == 3 and all(v > 0 for v in spec["size"]), kind
        assert ("units" in spec) == (spec["mount"] == "rack"), kind
        if spec["mount"] == "rack":
            assert spec["size"][2] == pytest.approx(spec["units"] * E.U), kind


@pytest.mark.parametrize("kind", sorted(R.PROCEDURAL_PROPS))
def test_triangle_budget_is_honest(kind):
    """The registry number is an upper bound of the real geometry over many seeds, and not padded:
    within 15% of the worst count seen (25% for the cabling, whose labels are random)."""
    counts = [E.generate(kind, (s, "rack", kind), _context(kind)).triangles for s in SEEDS]
    budget = R.PROCEDURAL_PROPS[kind]["triangles"]
    assert max(counts) <= budget, (kind, max(counts), budget)
    floor = 0.75 if kind == "cabos-rack" else 0.85
    assert max(counts) >= floor * budget, (kind, max(counts), budget)


def test_cabling_bound_holds_for_the_worst_cords():
    """The cabling bound is analytic: MAX_CORDS cords with a plug at each end and a hand label of the
    longest code, MAX_LOOSE hanging ends and MAX_FLOOR floor runs with their plug."""
    tube = lambda n: (n - 1) * E.CORD_SIDES * 2                          # noqa: E731
    label = 12 + 2 * max(E.glyph_segments(c + d) for c in "ABCSVP" for d in map(str, range(1, 49)))
    worst = (E.MAX_CORDS * (tube(E.CORD_SAMPLES) + 48 + label) + E.MAX_LOOSE * (tube(E.CORD_SAMPLES) + 48)
             + E.MAX_FLOOR * (tube(E.FLOOR_SAMPLES) + 20))
    assert worst <= R.PROCEDURAL_PROPS["cabos-rack"]["triangles"]


def test_budget_enters_the_room(context):
    from scene3d.validate.document import room_budget
    lib = context["library"]
    b = room_budget(lib, "sala-servidor", [], [], ["rack-19", "servidor-1u", "servidor-1u"])
    assert b["triangles"] == R.KITS["sala-servidor"]["triangles"] + 1900 + 2 * 110
    assert b["texture2k"] == 0


@pytest.mark.parametrize("kind", sorted(R.PROCEDURAL_PROPS))
def test_geometry_is_deterministic(kind):
    a = E.generate(kind, (7, "rack", "x"), _context(kind))
    b = E.generate(kind, (7, "rack", "x"), _context(kind))
    assert a.verts == b.verts and a.faces == b.faces and a.mats == b.mats and a.led_colors == b.led_colors
    assert len(a.uvs) == len(a.faces) == len(a.smooth)
    assert all(len(uv) == len(f) for uv, f in zip(a.uvs, a.faces))
    assert all(len(f) >= 3 and max(f) < len(a.verts) for f in a.faces)


def test_the_seed_moves_the_mess():
    a = E.generate("cabos-rack", (7, "rack", "cabos"), FULL_RACK)
    b = E.generate("cabos-rack", (8, "rack", "cabos"), FULL_RACK)
    assert a.verts != b.verts


def test_box_faces_point_outwards():
    m = E.Mesh()
    E.box(m, (1.0, 2.0, 3.0), (0.4, 0.6, 0.8), "x")
    for f in m.faces:
        p = [m.verts[i] for i in f]
        n = E._cross(E._sub(p[1], p[0]), E._sub(p[2], p[0]))
        centre = tuple(sum(q[k] for q in p) / 4 for k in range(3))
        assert E._dot(n, E._sub(centre, (1.0, 2.0, 3.0))) > 0


def test_tube_faces_point_outwards():
    m = E.Mesh()
    pts = E.catmull_rom([(0, 0, 0), (0.5, 0.2, 0.1), (1, 0, 0.3)], 12)
    E.tube(m, pts, 0.01, "x")
    for f in m.faces[:20]:
        p = [m.verts[i] for i in f]
        n = E._cross(E._sub(p[1], p[0]), E._sub(p[2], p[0]))
        centre = tuple(sum(q[k] for q in p) / 4 for k in range(3))
        axis = min(pts, key=lambda q: math.dist(q, centre))
        assert E._dot(n, E._sub(centre, axis)) > 0


def test_rack_slot_puts_the_ears_on_the_rails():
    for kind in ("servidor-1u", "patch-panel-24", "switch-48"):
        size = R.PROCEDURAL_PROPS[kind]["size"]
        x, y, z = E.rack_slot_offset(size, 5)
        assert y == pytest.approx(E.RACK["plinth"] + 4 * E.U)
        # the child's front face (its local Blender y = -d/2) lands on the rack's ears plane
        assert -z - size[1] / 2 == pytest.approx(E.rack_ear_y())
    # the top unit of a full rack ends under the rack's top panel
    top = E.RACK["plinth"] + E.RACK["units"] * E.U
    assert top <= E.RACK["height"] - E.RACK["top"] + 1e-9


def test_labels_only_use_known_glyphs():
    # every text a generator may write is drawn (a missing glyph would raise KeyError above), and
    # the hand-written text of the room is fictitious: no brand, only codes and warnings
    for text in ("NÃO DESLIGAR", "NÃO MEXER", "RACK 01", "TI - SALA 2", "SALA 2", "UPS 2", "NB-02", "SRV9"):
        assert E.glyph_segments(text) > 0


# ---------------------------------------------------------------- LEDs


@pytest.mark.parametrize("channel", E.LED_CHANNELS)
def test_led_levels_are_deterministic_and_hold(channel):
    a = E.led_levels(channel, 600, 7, "rack")
    assert a == E.led_levels(channel, 600, 7, "rack")
    assert set(a) <= {0.0, 1.0}
    changes = [k for k in range(1, len(a)) if a[k] != a[k - 1]]
    gaps = [b - c for b, c in zip(changes[1:], changes)]
    assert all(g >= E.LED_MIN_HOLD for g in gaps), channel
    if channel.startswith("act"):
        assert a != E.led_levels(channel, 600, 8, "rack")       # the seed moves the blinking
        assert 0.3 < sum(a) / len(a) < 0.9


def test_blackout_turns_the_leds_off():
    for channel in E.LED_CHANNELS:
        levels = E.led_levels(channel, 90, 7, "rack", black=range(30, 45))
        assert levels[30:45] == [0.0] * 15


@pytest.mark.parametrize("channel", E.LED_CHANNELS)
def test_blinking_leds_never_break_the_flash_rule(channel):
    """Worst case: the LED fills the whole frame, at full white against black (a far bigger change
    than a 3 mm LED in a 40 px block). Its holds keep it within 3 flashes per second."""
    for seed in range(40):
        det = flash.FlashDetector(30)
        for k, level in enumerate(E.led_levels(channel, 300, seed, "rack")):
            det.add(k, [level * 0.9])
        assert det.too_many() is None, (channel, seed, det.worst_window())


def test_rack_of_blinking_leds_in_the_frame_is_no_flash():
    """The real case: every LED of a full rack blinking at once, projected in the engine's block grid
    (40 px blocks of the 1080 px frame) at the pilot's distance. An LED covers a sliver of one block,
    so no 10-degree field changes enough: the flash rule stays quiet."""
    meshes = [E.generate("switch-48", (s, "rack", f"sw{s}")) for s in range(4)] + \
             [E.generate("servidor-2u", (s, "rack", f"srv{s}")) for s in range(4)]
    leds = [(m.led_colors[i], m.mats[i][4:], m.faces[i], m) for m in meshes for i in m.led_colors]
    rows = {ch: E.led_levels(ch, 300, 7, "rack") for ch in E.LED_CHANNELS}
    # a 0.5 m wide rack face across ~300 px of 1080: 600 px per metre; area of each LED in a block
    px_per_m = 600.0
    block_px = flash.BLOCK_LAYOUT_PX
    cols, rows_n = flash.GRID_WIDTH // flash.BLOCK, flash.GRID_HEIGHT // flash.BLOCK
    det = flash.FlashDetector(30)
    base = 0.05
    for k in range(300):
        grid = [base] * (cols * rows_n)
        for n, (color, channel, face, m) in enumerate(leds):
            p = [m.verts[i] for i in face]
            area = abs(p[1][0] - p[0][0]) * abs(p[2][2] - p[1][2]) * px_per_m ** 2
            share = area / block_px ** 2
            block = (n * 7) % (cols * rows_n)          # spread over the grid, several per block
            grid[block] += share * rows[channel][k]
        det.add(k, grid, cols, rows_n)
    assert det.too_many() is None


def test_events_reach_led_targets():
    """An event on a procedural prop resolves like a light (the builder's LedGroup), and the lights'
    brightness ignores it (weight 0: LEDs light nothing)."""
    events = [{"do": "off", "target": "rack", "frame": 3, "frames": None}]
    levels, black = plan.light_levels(events, ["teto", "rack"], 10, 7, "r")
    assert levels["rack"][:3] == [1.0] * 3 and levels["rack"][3:] == [0.0] * 7
    assert plan.light_factor(levels, {"teto": 220.0}, 5) == 1.0

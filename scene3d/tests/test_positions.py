"""Position rules of a base room (scene3d/rooms/positions.py): each one is a formula with one answer, the
result is an ordinary document, and what does not fit is an error with the measure, never a second try."""
import copy
import math
import threading

import pytest

from scene3d import rooms
from scene3d.library.catalog import load_library
from scene3d.lint import boxes, collision
from scene3d.rooms import positions
from scene3d.rooms.positions import PositionError


@pytest.fixture(scope="module")
def library():
    return load_library()


def _room(*props, lights=(), mark=(-0.5, 0.0, -1.2)) -> dict:
    return {"kit": "escritorio-pequeno", "size": [3.6, 3.4, 2.7], "mark": list(mark), "props": [copy.deepcopy(p) for p in props],
            "lights": list(lights)}


BENCH = {"id": "bancada", "procedural": "bancada", "dims": [1.8, 0.7, 0.9], "position": {"against_wall": "back", "along": 0.6}}
CASE = {"id": "gabinete", "procedural": "gabinete-aberto"}


def _solve(room, library):
    out = positions.resolve(room, library)
    assert not positions.has_rules(out)
    return {pl.id: pl for pl in boxes.placements(out, library)}, out


def _fails(room, library) -> str:
    with pytest.raises(PositionError) as e:
        positions.resolve(room, library)
    return e.value.code


def test_a_room_without_rules_comes_back_as_it_is(library):
    room = _room({"id": "bancada", "procedural": "bancada", "at": [0.6, 0.0, -3.0]})
    assert positions.resolve(room, library) is room


@pytest.mark.parametrize("wall, along, rotation, at", [
    ("back", 0.6, 0.0, (0.6, 0.0, -3.4 + 0.35 + 0.01)),
    ("right", -2.3, -90.0, (1.8 - 0.35 - 0.01, 0.0, -2.3)),
    ("left", -2.3, 90.0, (-1.8 + 0.35 + 0.01, 0.0, -2.3)),
])
def test_against_wall_puts_the_back_to_the_wall(library, wall, along, rotation, at):
    room = _room({**BENCH, "position": {"against_wall": wall, "along": along}})
    pl = _solve(room, library)[0]["bancada"]
    assert pl.rotation == rotation and pl.at == pytest.approx(at, abs=1e-4)
    # and no corner is behind the wall, also with an extra turn
    turned = _solve(_room({**BENCH, "rotation": 7, "position": {"against_wall": wall, "along": along}}), library)[0]["bancada"]
    assert turned.rotation == rotation + 7
    assert not collision.wall_crossings(turned, room["size"])


def test_on_surface_stands_on_the_top_and_follows_the_bench(library):
    child = {**CASE, "rotation": -12, "position": {"on_surface": "bancada", "offset": [-0.5, 0.02]}}
    for wall, along in (("back", 0.6), ("right", -2.3)):
        placed, out = _solve(_room({**BENCH, "position": {"against_wall": wall, "along": along}}, child), library)
        assert out["props"][1] == {**CASE, "parent": "bancada", "at": [-0.5, 0.9, 0.02], "rotation": -12.0}
        assert placed["gabinete"].at[1] == pytest.approx(placed["bancada"].top)


def test_on_surface_of_a_scaled_support_keeps_the_offset_in_metres(library):
    placed, _ = _solve(_room({**BENCH, "scale": 1.1}, {**CASE, "position": {"on_surface": "bancada", "offset": [-0.5, 0.0]}}), library)
    a, b = placed["bancada"], placed["gabinete"]
    assert b.at[1] == pytest.approx(a.top, abs=1e-3) and a.at[0] - b.at[0] == pytest.approx(0.5, abs=1e-3)


def test_facing_turns_the_front_to_the_target(library):
    stool = {"id": "banco", "asset": "metal_stool_03", "at": [1.2, 0.0, -1.4], "position": {"facing": "bancada"}}
    placed, _ = _solve(_room(BENCH, stool), library)
    a, b = placed["banco"], placed["bancada"]
    t = math.radians(a.rotation)
    d = (b.at[0] - a.at[0], b.at[2] - a.at[2])
    assert (math.sin(t), math.cos(t)) == pytest.approx([v / math.hypot(*d) for v in d], abs=1e-3)
    # on a turned support the answer is still in the room's axes
    room = _room({**BENCH, "position": {"against_wall": "right", "along": -2.3}},
                 {**CASE, "position": {"on_surface": "bancada", "facing": "mark"}})
    pl = _solve(room, library)[0]["gabinete"]
    d = (room["mark"][0] - pl.at[0], room["mark"][2] - pl.at[2])
    t = math.radians(pl.rotation)
    assert (math.sin(t), math.cos(t)) == pytest.approx([v / math.hypot(*d) for v in d], abs=1e-3)


def test_clear_of_mark_slides_along_the_wall_and_only_as_much_as_needed(library):
    rule = {"against_wall": "right", "along": -1.9, "clear_of_mark": 0.6}
    room = _room({**BENCH, "position": rule}, mark=(0.6, 0.0, -1.2))
    pl = _solve(room, library)[0]["bancada"]
    distance = collision.person_distance(pl, room["mark"])
    assert pl.at[0] == pytest.approx(1.44) and pl.at[2] < -1.9          # along the wall, away from the person
    assert 0.6 <= distance + 1e-6 < 0.62
    far = _solve(_room({**BENCH, "position": {**rule, "clear_of_mark": 0.1}}, mark=(0.6, 0.0, -1.2)), library)[0]["bancada"]
    assert far.at[2] == -1.9                                            # already clear: it stays where it was asked


def test_a_light_goes_over_a_surface(library):
    light = {"id": "luz", "preset": "luz-de-lupa", "position": {"on_surface": "bancada", "offset": [0.2, 0.1], "height": 0.4}}
    _, out = _solve(_room({**BENCH, "position": {"against_wall": "right", "along": -2.3}}, lights=[light]), library)
    # the bench is turned -90: its right (+x) is the room's +z, its front (+z) the room's -x
    assert out["lights"] == [{"id": "luz", "preset": "luz-de-lupa", "at": pytest.approx([1.34, 1.3, -2.1], abs=1e-3)}]


@pytest.mark.parametrize("change, code", [
    ({"offset": [0.8, 0.0]}, "position.off_surface"),
    ({"on_surface": "mesa"}, "position.ref_unknown"),
    ({"clear_of_mark": 3.0}, "position.on_mark"),
    ({"against_wall": "back"}, "position.conflict"),
    ({"along": 0.1}, "position.conflict"),
    ({"near": "mark"}, "field.unknown"),
    ({"offset": [0.1]}, "type.invalid"),
    ({"clear_of_mark": -1}, "value.out_of_range"),
])
def test_what_does_not_work_is_an_error(library, change, code):
    assert _fails(_room(BENCH, {**CASE, "position": {"on_surface": "bancada", **change}}), library) == code


def test_two_things_in_one_place_are_an_error_even_on_the_same_bench(library):
    a = {**CASE, "position": {"on_surface": "bancada", "offset": [-0.5, 0.0]}}
    b = {"id": "manta", "procedural": "manta-trabalho", "position": {"on_surface": "bancada", "offset": [-0.2, 0.0]}}
    assert _fails(_room(BENCH, a, b), library) == "position.overlap"
    b["position"]["offset"] = [0.2, 0.0]
    _solve(_room(BENCH, a, b), library)


def test_the_air_under_the_lamp_is_free_and_its_base_is_not(library):
    lamp = {"id": "lupa", "procedural": "lupa-anel-luz", "position": {"on_surface": "bancada", "offset": [0.0, -0.1]}}

    def mat(x):
        return {"id": "manta", "procedural": "manta-trabalho", "position": {"on_surface": "bancada", "offset": [x, 0.1]}}
    _solve(_room(BENCH, mat(0.27), lamp), library)                      # under the head, clear of the base
    assert _fails(_room(BENCH, mat(0.0), lamp), library) == "position.overlap"


def test_the_room_and_the_person_are_checked_too(library):
    assert _fails(_room({**BENCH, "position": {"against_wall": "back", "along": 1.2}}), library) == "position.out_of_room"
    on_person = {**BENCH, "position": {"against_wall": "back", "along": -0.5}}
    assert _fails(_room(on_person, mark=(-0.5, 0.0, -2.6)), library) == "position.on_mark"


def test_the_order_of_the_file_is_the_order_of_the_rules(library):
    child = {**CASE, "position": {"on_surface": "bancada"}}
    assert _fails(_room(child, BENCH), library) == "position.ref_unknown"
    assert positions.resolve(_room(BENCH, child), library) == positions.resolve(_room(BENCH, child), library)


def test_an_unknown_top_needs_its_height(library):
    shelf = {"id": "estante", "asset": "steel_frame_shelves_01", "at": [1.0, 0.0, -3.1]}
    crate = {"id": "engradado", "asset": "plastic_crate_02", "position": {"on_surface": "estante"}}
    assert _fails(_room(shelf, crate), library) == "position.top_unknown"
    crate["position"]["height"] = 0.62
    assert _solve(_room(shelf, crate), library)[1]["props"][1]["at"] == [0.0, 0.62, 0.0]


def _within(seconds: float, work):
    """What `work` returns, or a failure when it never does. A thread: a daemon does not hold the run back."""
    out = []
    t = threading.Thread(target=lambda: out.append(work()), daemon=True)
    t.start()
    t.join(seconds)
    assert out, f"não terminou em {seconds} s"
    return out[0]


LOOSE = {"id": "a", "procedural": "caixa", "at": [1.0, 0.0, -1.0]}


@pytest.mark.parametrize("props, want", [
    ([LOOSE, {"id": "b", "procedural": "caixa", "parent": "a"}, {"id": "a", "procedural": "caixa", "parent": "b"}],
     [("id.duplicate", "/props/3/id", "objeto repetido 'a' na sala; dê um id a cada cópia")]),
    ([LOOSE, {"id": "a", "procedural": "caixa", "parent": "a"}],
     [("id.duplicate", "/props/2/id", "objeto repetido 'a' na sala; dê um id a cada cópia")]),
    ([{"procedural": "caixa", "at": [1.0, 0.0, -1.0]}, {"procedural": "caixa", "position": {"on_surface": "caixa"}}],
     [("id.duplicate", "/props/2/procedural", "objeto repetido 'caixa' na sala; dê um id a cada cópia")]),
    # different names: the support that comes later, or not at all, is the unknown one of the document
    ([{"id": "a", "procedural": "caixa", "parent": "b"}, {"id": "b", "procedural": "caixa", "parent": "a"}], "/props/1/parent"),
    ([{"id": "a", "procedural": "caixa", "parent": "a"}], "/props/1/parent"),
    ([{"id": "a", "procedural": "caixa", "parent": "mesa"}], "/props/1/parent"),
], ids=["círculo com nome repetido", "apoiado no xará", "sem id", "um no outro", "em si mesmo", "apoio que não existe"])
def test_a_prop_is_never_its_own_support(library, props, want):
    data = {**rooms.load("bancada-tecnica").data, **_room(BENCH, *props), "variants": {}, "places": {}}
    issues = _within(5, lambda: rooms.validate(data, library))
    if isinstance(want, str):
        assert ("ref.parent_unknown", want) in [(i.code, i.path) for i in issues]
    else:
        assert [(i.code, i.path, i.message) for i in issues] == want


def test_a_place_with_the_name_of_a_prop_is_refused_once(library):
    data = {**rooms.load("bancada-tecnica").data, **_room(BENCH), "variants": {},
            "places": {"bancada": {"position": {"on_surface": "bancada"}}}}
    issues = _within(5, lambda: rooms.validate(data, library))
    assert [(i.code, i.path) for i in issues if i.severity == "error"] == [("id.duplicate", "/places/bancada")]

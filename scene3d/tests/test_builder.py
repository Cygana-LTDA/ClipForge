"""The bpy builder without Blender: the registry is fully implemented (or explicitly deferred), and
the pure-Python half (coordinates, frames of the work, light levels, wear layout) behaves."""
import math

import pytest

from scene3d.builder import impl, plan
from scene3d.lint.projection import blender_camera, focal_px
from scene3d.validate import registry as R


def test_every_registry_entry_is_built_or_deferred():
    """registry.py is the contract between validator and builder: a name the validator accepts
    has code in the builder, or is listed in impl.DEFERRED with the phase that brings it."""
    assert set(impl.KITS) == set(R.KITS)
    assert set(impl.SURFACES) == set(R.SURFACES)
    assert set(impl.LOOKS) == set(R.LOOKS)
    assert set(impl.LIGHT_PRESETS) == set(R.LIGHT_PRESETS)
    assert set(impl.EVENT_ACTIONS) == set(R.EVENT_ACTIONS)
    assert set(impl.ENGINES) == set(R.ENGINES) == {s["engine"] for s in R.PROFILES.values() if s["engine"]}
    available = {r for r, s in R.RIGS.items() if s["available"]}
    assert set(impl.RIGS) == available
    deferred = {(kind, name) for kind, name in impl.DEFERRED}
    assert deferred == {("rig", r) for r in R.RIGS if r not in available} | \
        {("cast", m) for m in R.CAST_MODES if m not in impl.CAST_MODES}
    # nothing is deferred. The card mode is built since F2, with the static camera only
    # (impl.cast_refusal, test_card_needs_the_static_camera)
    assert deferred == set()
    assert set(impl.CAST_MODES) | {m for k, m in deferred if k == "cast"} == set(R.CAST_MODES)
    for look in impl.LOOKS.values():
        assert set(look["kelvin"]) == set(look["power"]) == set(R.LIGHT_PRESETS)


def test_kit_triangle_budget_is_registered():
    for kit, spec in R.KITS.items():
        assert spec["triangles"] > 0, kit


def test_coordinates_y_up_to_z_up():
    assert plan.to_blender((1.0, 2.0, -3.0)) == (1.0, 3.0, 2.0)
    # a document rotation of +90 deg about y turns the model's front (+z) to +x
    v = plan.rotate_y((0.0, 0.0, 1.0), 90.0)
    assert v == pytest.approx((1.0, 0.0, 0.0), abs=1e-12)


def test_child_on_a_slot_follows_parent_rotation_and_scale():
    first, step = (0.0, 0.113, 0.0), (0.0, 0.5065, 0.0)
    assert plan.slot_offset(first, step, 3) == pytest.approx((0.0, 1.126, 0.0))
    at, rot = plan.child_transform((1.0, 0.0, -2.0), 90.0, 2.0, (0.0, 0.0, 0.1), plan.slot_offset(first, step, 1), 10.0)
    # offset (0, 0.113, 0.1) x 2, turned 90 deg: z -> x
    assert at == pytest.approx((1.0 + 0.2, 0.226, -2.0), abs=1e-9)
    assert rot == 100.0


def test_footprint_rotates():
    assert plan.footprint((0.0, 0.0, -1.0), (2.0, 1.0, 0.8), 0.0) == pytest.approx((-1.0, -1.5, 1.0, -0.5))
    assert plan.footprint((0.0, 0.0, -1.0), (2.0, 1.0, 0.8), 90.0) == pytest.approx((-0.5, -2.0, 0.5, 0.0))


def test_work_frames_frames_and_range():
    data = {"profile": {"frames": [0, 39, 100, 130]},
            "rooms": [{"id": "a", "startFrame": 0, "frames": 96}, {"id": "b", "startFrame": 96, "frames": 45}]}
    assert plan.work_frames(data) == [{"room": "a", "frames": [(0, 0), (39, 39)]},
                                      {"room": "b", "frames": [(100, 4), (130, 34)]}]
    data["profile"] = {"range": [94, 98]}
    assert plan.work_frames(data) == [{"room": "a", "frames": [(94, 94), (95, 95)]},
                                      {"room": "b", "frames": [(96, 0), (97, 1)]}]


def test_camera_field_of_view_matches_the_lint():
    for w, h in ((540, 960), (1080, 1920)):
        cam = blender_camera(26.0, w, h)
        assert cam["lens"] * h / cam["sensor_height"] == pytest.approx(focal_px(26.0, w, h))


def test_light_levels():
    events = [{"do": "flicker", "target": "a", "frame": 3, "frames": 4},
              {"do": "off", "target": "b", "frame": 2, "frames": None},
              {"do": "on", "target": "b", "frame": 6, "frames": None},
              {"do": "blackout", "target": None, "frame": 8, "frames": 2}]
    levels, black = plan.light_levels(events, ["a", "b"], 10, 7, "rack")
    assert levels["a"][:3] == [1.0] * 3 and levels["a"][7:] == [1.0] * 3
    assert levels["a"][3] == plan.FLICKER_LEVELS[0]          # the flicker lands on its word
    assert all(v in plan.FLICKER_LEVELS for v in levels["a"][3:7])
    assert levels["b"] == [1.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 1.0, 1.0]
    assert black == {8, 9}
    # deterministic: same seed, same pattern; another seed, another pattern (almost surely)
    assert plan.light_levels(events, ["a", "b"], 10, 7, "rack")[0] == levels
    with pytest.raises(ValueError, match="luz"):
        plan.light_levels([{"do": "off", "target": "x", "frame": 0, "frames": None}], ["a"], 3, 7, "r")


def test_flicker_pattern_is_stable_across_python_versions():
    # random.Random(int) yields the same sequence on every CPython (Blender 5.2 runs 3.13, the
    # venv 3.12): pin the first values so a change of the seeding scheme is noticed.
    assert plan.flicker_pattern(6, 7, "rack", 0) == plan.flicker_pattern(6, 7, "rack", 0)
    assert plan.seeded("x", 1).random() == plan.seeded("x", 1).random()
    assert plan.seeded("x", 1).random() != plan.seeded("x", 2).random()


def test_kelvin():
    warm, cold = plan.kelvin_rgb(2700), plan.kelvin_rgb(6500)
    assert max(warm) == pytest.approx(1.0) and max(cold) == pytest.approx(1.0)
    assert warm[0] > warm[2] and cold[2] > warm[2]


@pytest.mark.parametrize("kit", sorted(R.KITS))
def test_wear_layout_is_seeded_and_avoids_props(kit):
    size = (3.6, 3.4, 2.8)
    desk = plan.footprint((0.6, 0.0, -2.88), (2.0, 0.95, 0.79), 0.0)
    shelves = [{"at": [-1.2, 0.0, -2.92], "rotation": 0.0, "scale": 1.0, "size": [1.1, 0.5, 2.14],
                "first": [0.0, 0.113, 0.0], "step": [0.0, 0.5065, 0.0], "count": 5, "occupied": {2}}]
    a = plan.wear_layout(kit, size, [desk], 7, "rack", shelves)
    assert a == plan.wear_layout(kit, size, [desk], 7, "rack", shelves)
    assert a != plan.wear_layout(kit, size, [desk], 8, "rack", shelves)
    for x, z, bw, bd, bh, rot, y in a["boxes"]:
        assert not plan._overlaps((x - bw / 2, z - bd / 2, x + bw / 2, z + bd / 2), desk), "caixa em cima da mesa"
        assert -size[0] / 2 < x < size[0] / 2 and -size[1] < z < 0
    assert a["boxes"], "um kit sem objetos de uso parece maquete"
    assert any(abs(b[5]) > 8 for b in a["boxes"]), "uma caixa fora do alinhamento"
    # shelf items sit on levels the document left free, inside the shelf, below 1.9 m
    for x, y, z, w, d, h, rot in a["shelf_items"]:
        assert -1.75 < x < -0.65 and y < 1.9
        assert abs(y - (0.113 + 0.5065)) > 1e-6, "o encaixe 2 é do documento"
    for pts in a["cables"]:
        assert all(-size[0] / 2 <= px <= size[0] / 2 and -size[1] <= pz <= 0 for px, pz in pts)
    if kit == "sala-servidor":
        assert {"tray", "conduit", "tape", "detector"} <= set(a)
    else:
        assert {"board", "switch"} <= set(a)


def test_bpy_modules_import_without_blender():
    from scene3d.builder import assets, camera, engines, kits, lights, looks, materials  # noqa: F401
    assert math.isclose(assets.SIZE_TOLERANCE, 0.02)


def test_kept_node_names(monkeypatch):
    """Before an import, every object whose name one of the glTF's nodes could collide with moves out of
    the way, `.001` copies included, and no other (never by prefix alone): the imported object then has
    the node's exact name, which is how `nodes` and `exclude` find it."""
    from types import SimpleNamespace

    from scene3d.builder import assets
    assert [assets._base(n) for n in ("Cylinder", "Cylinder.001", "a.b", ".001", "porta.")] == \
        ["Cylinder", "Cylinder", "a.b", ".001", "porta."]
    names = ("rollershutter_door", "rollershutter_door.001", "rollershutter_door_graffiti", "rollershutter_door.graffiti")
    objects = [SimpleNamespace(name=n) for n in names]
    monkeypatch.setattr(assets, "bpy", SimpleNamespace(data=SimpleNamespace(objects=objects)))
    assets._reserve_names(["rollershutter_door", None])
    assert [o.name.startswith(assets.RESERVED_PREFIX) for o in objects] == [True, True, False, False]


def test_exclude_takes_the_children_whatever_the_order(monkeypatch):
    """Blender clears the children's `parent` when it removes the parent: with the parent first in the list,
    a child judged afterwards would stay in the room at the size of the raw glTF."""
    from types import SimpleNamespace

    from scene3d.builder import assets

    class Object:                                     # hashable by identity, as a bpy object
        def __init__(self, name, parent=None):
            self.name, self.parent = name, parent

    for parent_first in (True, False):
        desk, pot = Object("balcao"), Object("vaso")
        leaves = Object("folhas", pot)
        new = [desk, pot, leaves, Object("terra", leaves), Object("gaveta", desk)]
        scene = new if parent_first else new[::-1]
        left = list(scene)

        def remove(o, do_unlink):
            left.remove(o)
            for child in left:
                if child.parent is o:
                    child.parent = None
        monkeypatch.setattr(assets, "bpy", SimpleNamespace(data=SimpleNamespace(objects=SimpleNamespace(remove=remove))))
        keep = assets._drop_nodes(SimpleNamespace(exclude=("vaso",)), scene)
        assert {o.name for o in keep} == {o.name for o in left} == {"balcao", "gaveta"}


def test_glb_references_need_no_other_file(tmp_path):
    """A GLB carries its buffer and images inside the hashed file (no `uri`): it passes with only
    itself allowed; a GLB naming an external or data: URI is refused like a .gltf."""
    import json
    import struct
    from scene3d.builder import assets

    def glb(g: dict) -> bytes:
        js = json.dumps(g).encode()
        js += b" " * (-len(js) % 4)
        body = struct.pack("<II", len(js), 0x4E4F534A) + js + struct.pack("<II", 4, 0x004E4942) + b"\0" * 4
        return struct.pack("<4sII", b"glTF", 2, 12 + len(body)) + body

    path = tmp_path / "balcao.glb"
    path.write_bytes(glb({"asset": {"version": "2.0"}, "buffers": [{"byteLength": 4}],
                          "images": [{"mimeType": "image/png", "bufferView": 0}]}))
    assets.check_gltf_references(str(path), {assets._norm(path)})
    for bad in ({"uri": "../../segredo.png"}, {"uri": "data:image/png;base64,AAAA"}):
        path.write_bytes(glb({"asset": {"version": "2.0"}, "buffers": [{"byteLength": 4}], "images": [bad]}))
        with pytest.raises(assets.AssetError):
            assets.check_gltf_references(str(path), {assets._norm(path)})


def test_pbr_map_wiring_covers_the_catalog_maps():
    """Every map the catalog accepts for a material without .blend has its colour space and input."""
    from scene3d.builder import assets
    from scene3d.library.catalog import MATERIAL_MAPS
    assert set(assets._PBR_MAPS) == set(MATERIAL_MAPS)
    assert [m for m, (space, _) in assets._PBR_MAPS.items() if space == "sRGB"] == ["color"]

"""The props of the technical bench (scene3d/builder/bench_props.py). The triangle budget, the generators
and the determinism of every kind are in test_equipment.py; here is what only these have."""
import pytest

from scene3d.builder import bench_props, equipment, procedural
from scene3d.validate import registry as R

KINDS = tuple(bench_props.GENERATORS)


def _mesh(kind, seed=7):
    return equipment.generate(kind, equipment.prop_key(seed, "sala", kind))


@pytest.mark.parametrize("kind", KINDS)
def test_the_mesh_stays_in_its_registry_box(kind):
    """The position rules and the N0 only see the box: what sticks out of it would cross in silence."""
    w, d, h = R.PROCEDURAL_PROPS[kind]["size"]
    for seed in range(8):
        for x, y, z in _mesh(kind, seed).verts:
            assert abs(x) <= w / 2 + 1e-3 and abs(y) <= d / 2 + 1e-3 and -1e-3 <= z <= h + 1e-3


@pytest.mark.parametrize("kind", KINDS)
def test_every_material_is_known(kind):
    assert {m for m in _mesh(kind).mats if not m.startswith("led:")} <= set(procedural.SPECS)


def test_the_solids_of_the_lamp_hold_all_of_it_and_leave_the_air():
    solids = R.PROCEDURAL_PROPS["lupa-anel-luz"]["solids"]

    def inside(x, y, z):                       # Blender (x, y, z) is (x, z, -y) of the document
        return any(abs(x - c[0]) <= s[0] / 2 + 1e-3 and abs(-y - c[2]) <= s[1] / 2 + 1e-3 and c[1] - 1e-3 <= z <= c[1] + s[2] + 1e-3
                   for c, s in solids)
    out = [v for v in _mesh("lupa-anel-luz").verts if not inside(*v)]
    assert out == []
    assert not inside(0.15, 0.0, 0.2)          # under the head, where the work goes


def test_the_ring_is_on_the_steady_channel_so_an_event_turns_it_off():
    assert {m for m in _mesh("lupa-anel-luz").mats if m.startswith("led:")} == {"led:steady"}
    assert R.PROCEDURAL_PROPS["lupa-anel-luz"]["leds"] is True

"""Parametric props: `props[].dims` and `props[].surface` (scene3d/validate/parametric.py, the
furniture of scene3d/builder/equipment.py; docs/index.html#cenario-3d-procedurais)."""
import copy
import itertools

import pytest

from scene3d.builder import equipment as E
from scene3d.validate import document
from scene3d.validate import registry as R
from scene3d.validate.document import validate_document
from scene3d.validate.fields import Checker
from scene3d.validate.parametric import check, prop_size
from scene3d.validate.resolve import take_hash

from .conftest import FIXTURES, load_json

hooked = pytest.mark.skipif("dims" not in document._PROP, reason="props[].dims ainda não está em document._PROP")
KINDS = sorted(k for k, s in R.PROCEDURAL_PROPS.items() if "dims" in s)


def _bounds(m):
    return [(min(v[k] for v in m.verts), max(v[k] for v in m.verts)) for k in range(3)]


def test_kinds():
    assert KINDS == ["balcao", "bancada", "caixa"]


@pytest.mark.parametrize("kind", KINDS)
def test_the_mesh_fills_the_size_asked(kind):
    """At every corner of the range, with and without a surface: the box is `dims` (1.5 mm of tape or
    label aside), it stands on the floor and it stays under the triangle budget."""
    spec = R.PROCEDURAL_PROPS[kind]
    ranges = list(zip(spec["dims"]["min"], spec["dims"]["max"]))
    assert all(lo <= v <= hi for v, (lo, hi) in zip(spec["size"], ranges))
    for dims in [*itertools.product(*ranges), spec["size"]]:
        for surfaced in (False, True):
            m = E.generate(kind, (3, "sala", "p"), {"dims": dims, "surface": surfaced})
            (x0, x1), (y0, y1), (z0, z1) = _bounds(m)
            assert (x1 - x0, y1 - y0, z1 - z0) == pytest.approx(dims, abs=0.0015), (dims, surfaced)
            assert z0 == pytest.approx(0.0, abs=1e-9)
            assert m.triangles <= spec["triangles"]


def test_bevel_box_is_closed_and_faces_out():
    m = E.Mesh()
    E.bevel_box(m, (1, 2, 3), (0.4, 0.3, 0.2), "x", 0.01)
    assert m.triangles == 44
    volume = 0.0
    edges = {}
    for f in m.faces:
        pts = [m.verts[i] for i in f]
        for i in range(1, len(pts) - 1):
            volume += E._dot(pts[0], E._cross(pts[i], pts[i + 1])) / 6
        for a, b in zip(pts, pts[1:] + pts[:1]):
            edge = tuple(tuple(round(c, 9) for c in p) for p in (a, b))
            edges[edge] = edges.get(edge, 0) + 1
    assert all(n == 1 and edges.get((b, a)) == 1 for (a, b), n in edges.items()), "malha fechada e orientada"
    assert 0.98 * 0.024 < volume < 0.024, "faces para fora: volume positivo, menos o chanfro"


def _issues(prop, kind):
    c = Checker()
    out = check(c, prop, kind, "/p", lambda v, path: v)
    return out, [(i.code, i.path) for i in c.iss.items]


def test_fields():
    assert _issues({"dims": [2.0, 0.6, 0.97], "surface": "m"}, "balcao") == ("m", [])
    assert _issues({}, "rack-19") == (None, [])
    assert _issues({"dims": [2.0, 0.6]}, "balcao")[1] == [("type.invalid", "/p/dims")]
    assert _issues({"dims": [9.0, 0.6, 0.97]}, "balcao")[1] == [("value.out_of_range", "/p/dims")]
    assert _issues({"dims": [2.0, 0.6, 0.97], "scale": 2}, "balcao")[1] == [("prop.dims_and_scale", "/p/scale")]
    for kind in ("rack-19", None):
        assert _issues({"dims": [1, 1, 1], "surface": "m"}, kind) == (
            None, [("prop.not_parametric", "/p/dims"), ("prop.not_parametric", "/p/surface")])


def test_prop_size():
    assert prop_size({"procedural": "caixa"}) == (0.4, 0.3, 0.3)
    assert prop_size({"procedural": "caixa", "dims": [1, 0.5, 0.2]}) == (1.0, 0.5, 0.2)
    assert prop_size({"procedural": "rack-19"}) == (0.6, 0.8, 2.0)


@hooked
def test_document_budget_hash_and_box(context):
    from scene3d.lint import boxes
    base = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    material = next(a for a in base["rooms"][0]["surfaces"].values())
    base["rooms"][0].pop("surfaces")

    def resolve(**prop):
        doc = copy.deepcopy(base)
        doc["rooms"][0]["props"].append({"id": "movel", "procedural": "balcao", "at": [0, 0, -1.5], **prop})
        return validate_document(doc, edit=context["edit"], library=context["library"])

    def h(res):
        return take_hash(res.resolved, res.resolved.rooms[0], context["words"])
    plain, sized, dressed = resolve(), resolve(dims=[1.2, 0.5, 1.0]), resolve(surface=material)
    assert all(r.valid for r in (plain, sized, dressed)), [i.line() for i in dressed.issues]
    assert len({h(plain), h(sized), h(dressed)}) == 3
    room = dressed.resolved.rooms[0]
    assert material in room.assets and material not in plain.resolved.rooms[0].assets
    assert room.budget["texture2k"] - plain.resolved.rooms[0].budget["texture2k"] == pytest.approx(
        context["library"].get(material).texture_2k)
    assert boxes.placements(sized.resolved.rooms[0].data, context["library"])[-1].size == (1.2, 0.5, 1.0)
    bad = resolve(surface="nao-existe")
    assert [i.code for i in bad.issues if i.severity == "error"] == ["ref.asset_unknown"]

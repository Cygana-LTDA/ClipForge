"""Visible text of catalog models (scene3d.lint.text): a third-party brand legible near the camera
is an error of the validator, other text a warning of the N0 lint (docs/index.html#cenario-3d-catalogo)."""
import json

from scene3d.lint import text
from scene3d.lint.geometry import lint_scene
from scene3d.lint.projection import focal_px
from scene3d.validate import registry as R
from scene3d.validate.document import validate_document

from .conftest import FIXTURES, load_json

BASE = FIXTURES / "documents" / "invalid" / "prop-brand-legible.json"


def _validate(context, mutate=None):
    doc = load_json(BASE)
    if mutate:
        mutate(doc)
    return validate_document(json.dumps(doc), doc_path=BASE, edit=context["edit"], library=context["library"])


def _props(doc):
    return doc["rooms"][0]["props"]


def test_brand_near_the_camera_is_refused(context):
    res = _validate(context)
    errors = [i for i in res.issues if i.severity == "error"]
    assert [(i.code, i.path) for i in errors] == [("prop.brand_legible", "/rooms/0/props/2")]
    assert "px" in errors[0].message and res.resolved is None


def test_brand_far_enough_passes(context):
    # at the back wall the nearest corner is 4.75 m from the lens: a 2 cm glyph is ~5.6 px
    res = _validate(context, lambda d: _props(d)[2].update(at=[0.6, 0.0, -2.5]))
    assert res.valid, [i.line() for i in res.issues]
    want = focal_px(26, 1080, 1920) * 0.02 / (2.4 + 2.35)
    assert want < R.TEXT_MAX_GLYPH_PX
    assert text.text_runs(res.resolved) == []


def test_brand_outside_the_frame_passes(context):
    # 1.25-1.75 m to the right at 2.6 m from the lens, where the frame ends at ~1.06 m: never in frame
    res = _validate(context, lambda d: _props(d)[2].update(at=[1.5, 0.0, -0.2]))
    runs = text.text_runs(res.resolved) if res.resolved else None
    assert res.valid, [i.line() for i in res.issues]
    assert runs == []


def test_other_text_is_a_lint_warning(context):
    def mutate(d):
        _props(d)[2] = {"id": "caixa", "asset": "test_text_box", "at": [0.4, 0.0, -0.3]}
    res = _validate(context, mutate)
    assert res.valid, [i.line() for i in res.issues]
    rep = lint_scene(res.resolved, context["words"])
    found = [f for f in rep.findings if f.code == "prop.text_legible"]
    assert len(found) == 1 and found[0].slot == "caixa" and found[0].room == "rack"
    assert found[0].first == 0 and found[0].last == res.resolved.rooms[0].frames - 1
    assert any(name.startswith("texto impresso") and status == "aviso" for name, status, _ in rep.checks)


def test_placements_follow_the_builder(context):
    """A child on a catalog slot sits where plan.child_transform puts it (the builder's rule)."""
    from scene3d.builder import plan
    lib = context["library"]
    rack = lib.get("test_rack")
    room = {"props": [{"id": "rack", "asset": "test_rack", "at": [0.9, 0.0, -1.1], "rotation": 90},
                      {"id": "placa", "asset": "test_brand_sign", "parent": "rack", "slot": 3}]}
    pls = text.placements(room, lib)
    slot = plan.slot_offset(rack.slot_first, rack.slot_step, 3)
    at, rot = plan.child_transform((0.9, 0.0, -1.1), 90.0, 1.0, (0.0, 0.0, 0.0), slot, 0.0)
    assert [p.id for p in pls] == ["rack", "placa"]
    assert pls[1].at == at and pls[1].rotation == rot
    assert pls[1].asset.has_text and pls[1].asset.text_brand is True

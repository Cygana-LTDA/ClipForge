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


# ---------------------------------------------------------------- text.facing

def _faced(lib, facing, asset="test_brand_sign"):
    """The fixture library with `text.facing` on one asset (without it the rotation is ignored)."""
    import dataclasses
    from scene3d.library.catalog import Library
    changed = dataclasses.replace(lib.get(asset), text_facing=facing)
    return Library(assets={**lib.assets, asset: changed}, path=lib.path)


def _faced_px(context, facing, rotation):
    doc = load_json(BASE)
    _props(doc)[2]["rotation"] = rotation
    lib = _faced(context["library"], facing) if facing else context["library"]
    return validate_document(json.dumps(doc), doc_path=BASE, edit=context["edit"], library=lib)


def test_a_brand_turned_away_passes_only_when_the_catalog_says_where_it_is(context):
    front = (("+z", 0.02),)
    assert [i.code for i in _faced_px(context, front, 0).issues if i.severity == "error"] == ["prop.brand_legible"]
    for away in (160, 180, 90, -90):                     # from behind and edge-on: no text
        assert _faced_px(context, front, away).valid, away
    # the same sign without `facing`: turning it changes nothing, and the message says why
    (error,) = [i for i in _faced_px(context, None, 180).issues if i.severity == "error"]
    assert error.code == "prop.brand_legible" and "text.facing" in error.message
    assert "text.facing" not in next(i.message for i in _faced_px(context, front, 0).issues if i.severity == "error")


def test_the_side_that_looks_at_the_camera_counts(context):
    both = (("+z", 0.02), ("-z", 0.004))
    assert not _faced_px(context, both, 0).valid
    assert _faced_px(context, both, 180).valid           # only the 4 mm print is seen then


def test_side_px_shrinks_with_the_cosine(context):
    import math

    import pytest
    from scene3d.lint.projection import Camera
    cam = Camera((0.0, 0.5, 3.0), 0.0, 26.0)
    lib = _faced(context["library"], (("+z", 0.02),))

    def px(rotation):
        (pl,) = text.placements({"props": [{"id": "p", "asset": "test_brand_sign", "at": [0.0, 0.0, 0.0],
                                            "rotation": rotation}]}, lib)
        return text.side_px(cam, pl, "+z", 0.02, 1080, 1920)
    assert px(0) > px(30) > px(60) > 0 and px(180) is None
    # an upper bound: never under the glyph at the side's centre times the cosine of the turn
    for deg in (0, 30, 60):
        assert px(deg) >= focal_px(26, 1080, 1920) * 0.02 / 3.0 * math.cos(math.radians(deg)) * 0.99
    assert px(0) == pytest.approx(focal_px(26, 1080, 1920) * 0.02 / (3.0 - 0.15), rel=0.01)


def test_side_corners_lie_on_the_side(context):
    (pl,) = text.placements({"props": [{"id": "p", "asset": "test_brand_sign", "at": [1.0, 0.5, -2.0]}]},
                            context["library"])
    w, d, h = pl.size
    for axis, i, value in (("+x", 0, 1.0 + w / 2), ("-x", 0, 1.0 - w / 2), ("+z", 2, -2.0 + d / 2),
                           ("-z", 2, -2.0 - d / 2), ("+y", 1, 0.5 + h), ("-y", 1, 0.5)):
        pts = text.side_corners(pl, axis)
        assert len(set(pts)) == 4 and all(abs(p[i] - value) < 1e-9 for p in pts), axis

"""Take hash and frame cache key (docs/index.html#cenario-3d-render-input)."""
import copy

import pytest

from scene3d.library.catalog import parse_library
from scene3d.validate import registry as R
from scene3d.validate.document import validate_document
from scene3d.validate.resolve import frame_cache_key, take_hash, take_hash_material

from .conftest import FIXTURES, load_json

THREE = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
PROFILE = {"id": "N3", **{k: R.PROFILES["N3"][k] for k in ("engine", "samples", "threads", "width", "height")}}


def _hashes(context, doc=THREE, library=None, words=None):
    res = validate_document(doc, edit=context["edit"], library=library or context["library"])
    assert res.valid, [i.line() for i in res.issues]
    w = context["words"] if words is None else words
    return {r.id: take_hash(res.resolved, r, w) for r in res.resolved.rooms}


def _changed(doc, fn):
    d = copy.deepcopy(doc)
    fn(d)
    return d


def test_deterministic(context):
    a, b = _hashes(context), _hashes(context)
    assert a == b and all(len(h) == 64 for h in a.values())
    assert len(set(a.values())) == 3


def test_room_change_touches_only_that_room(context):
    base = _hashes(context)
    got = _hashes(context, _changed(THREE, lambda d: d["rooms"][0]["props"][2].update(rotation=45)))
    assert got["rack"] != base["rack"]
    assert got["corredor"] == base["corredor"] and got["escritorio"] == base["escritorio"]


def test_earlier_room_length_does_not_move_a_static_take(context):
    """With the static camera a room is framed on its own: the corridor lasting one more frame
    (tolerance) does not re-render the office."""
    base = _hashes(context)
    got = _hashes(context, _changed(THREE, lambda d: d["rooms"][1].update(duration=1.52)))
    assert got["corredor"] != base["corredor"]
    assert got["escritorio"] == base["escritorio"] and got["rack"] == base["rack"]


def test_layer_person_footage_does_not_rerender(context):
    """Layer mode: the person is composed by the ad; renaming the slot changes nothing, moving the
    mark does (it places the shadow proxy)."""
    base = _hashes(context)
    assert _hashes(context, _changed(THREE, lambda d: d["rooms"][0]["cast"][0].update(slot="kalleo")))["rack"] == base["rack"]
    assert _hashes(context, _changed(THREE, lambda d: d["rooms"][0]["cast"][0].update(mark=[0.2, 0.0, -0.6])))["rack"] != base["rack"]


def test_card_person_is_part_of_the_render(context):
    base = _hashes(context)
    got = _hashes(context, _changed(THREE, lambda d: d["rooms"][2]["cast"][0].update(slot="joao")))
    assert got["escritorio"] != base["escritorio"]


def test_word_anchor_follows_the_words(context):
    base = _hashes(context)
    words = copy.deepcopy(context["words"])
    words["R2"][6] += 0.5
    assert _hashes(context, words=words)["escritorio"] != base["escritorio"]


def test_global_fields_and_asset_hashes(context):
    base = _hashes(context)
    assert set(_hashes(context, _changed(THREE, lambda d: d["look"].update(seed=8))).values()).isdisjoint(base.values())
    lib_raw = load_json(context["library_path"])
    for a in lib_raw["assets"]:
        if a["id"] == "test_desk":
            a["files"][0]["sha256"] = "0" * 64
    got = _hashes(context, library=parse_library(lib_raw))
    assert got["rack"] != base["rack"] and got["escritorio"] != base["escritorio"]
    assert got["corredor"] == base["corredor"]        # the corridor has no desk


def test_material_excludes_ids_and_take_binding(context):
    res = validate_document(THREE, edit=context["edit"], library=context["library"])
    m = take_hash_material(res.resolved, res.resolved.rooms[0], context["words"])
    assert "id" not in m["room"] and "take" not in m["room"] and "events" not in m["room"]
    assert m["layoutOffset"] == 0.0 and m["frames"] == 96
    assert m["room"]["cast"] == [{"mode": "layer", "mark": [0.0, 0.0, -0.6]}]


def test_frame_key():
    th = "a" * 64
    k = frame_cache_key(th, PROFILE, 10)
    assert k == frame_cache_key(th, PROFILE, 10)
    assert k != frame_cache_key(th, PROFILE, 11)
    assert k != frame_cache_key("b" * 64, PROFILE, 10)
    assert k != frame_cache_key(th, {**PROFILE, "threads": 12}, 10)        # threads change the bytes
    assert k != frame_cache_key(th, {**PROFILE, "samples": 32}, 10)
    assert k != frame_cache_key(th, PROFILE, 10, blender_version="5.2.7")
    assert k != frame_cache_key(th, PROFILE, 10, builder_version="9.9.9")
    # the frame selection is not part of the key: N3 frames [0, 10] and [10] share frame 10
    assert k == frame_cache_key(th, {**PROFILE, "frames": [0, 10]}, 10)
    with pytest.raises(ValueError):
        frame_cache_key(th, PROFILE, -1)


def test_catalog_scale_and_tile_enter_the_hash(context):
    """A corrected scale (or size, tile, text) of an asset re-renders the rooms that show it, and only
    them: until builder 0.4.0 it left the old frames in the cache."""
    base = _hashes(context)
    for change in ({"scale": 2.0}, {"size": [1.0, 1.0, 1.0]}):
        lib_raw = load_json(context["library_path"])
        next(a for a in lib_raw["assets"] if a["id"] == "test_desk").update(change)
        got = _hashes(context, library=parse_library(lib_raw))
        assert got["rack"] != base["rack"] and got["corredor"] == base["corredor"], change

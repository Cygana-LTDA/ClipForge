"""clipforge.scene3d-render-input v1: fixtures, the builder of the input and its refusals."""
import hashlib
import json
from pathlib import Path

import pytest

from scene3d.validate import registry as R
from scene3d.validate.build_input import build_render_input
from scene3d.validate.issues import ValidationFailed
from scene3d.validate.render_input import validate_render_input

from .conftest import FIXTURES, load_json

VALID = sorted((FIXTURES / "render-input" / "valid").glob("*.json"))
INVALID = sorted((FIXTURES / "render-input" / "invalid").glob("*.expected.json"))
PILOT = FIXTURES / "documents" / "valid" / "pilot-layer.json"
THREE = FIXTURES / "documents" / "valid" / "three-rooms.json"


@pytest.mark.parametrize("path", VALID, ids=lambda p: p.stem)
def test_valid_inputs(path):
    assert validate_render_input(load_json(path)) == []


@pytest.mark.parametrize("exp_path", INVALID, ids=lambda p: p.name.replace(".expected.json", ""))
def test_invalid_inputs(exp_path):
    exp = load_json(exp_path)
    issues = validate_render_input(load_json(exp_path.parent / exp["input"]))
    assert {i.trio() for i in issues} == {tuple(x) for x in exp["issues"]}, [i.line() for i in issues]


def _build(context, doc=PILOT, profile="N3", **kw):
    kw.setdefault("frames", [0, 39] if R.PROFILES[R.canonical_profile(profile)]["select"] == "frames" else None)
    return build_render_input(doc, profile, output_dir=Path("out"), words_path=context["words_path"],
                              assets_root=Path("C:/assets"), library=context["library"], check_files=False, **kw)


def test_profile_fields_come_from_the_registry(context):
    d = _build(context)
    assert d["profile"] == {"id": "N3", "engine": "eevee", "samples": 64, "threads": 6, "width": 540,
                            "height": 960, "frames": [0, 39]}
    assert d["blender"] == {"version": "5.2.6"} and d["builder"] == {"version": R.BUILDER_VERSION}
    assert d["takes"] == [{"id": "R1", "startFrame": 0, "frames": 96}]
    assert d["rooms"][0]["events"] == [{"do": "flicker", "target": "teto-fluorescente", "frame": 39, "frames": 18}]
    assert "engine" not in load_json(PILOT) and "engine" not in json.dumps(load_json(PILOT)["look"])


def test_aliases_are_canonical(context):
    draft = _build(context, profile="draft")
    n6 = _build(context, profile="N6")
    assert draft["profile"] == n6["profile"] == {**{k: R.PROFILES["N6"][k] for k in
                                                   ("engine", "samples", "threads", "width", "height")},
                                                 "id": "N6", "range": [0, 96]}


def test_n0_never_reaches_blender(context):
    with pytest.raises(ValueError, match="sem Blender"):
        _build(context, profile="N0", frames=None)


def test_frames_vs_range(context):
    with pytest.raises(ValueError, match="intervalo"):
        _build(context, profile="N7", frames=[0])
    with pytest.raises(ValueError, match="quadros escolhidos"):
        _build(context, profile="N4", frames=None)


def test_segment_limit(context):
    with pytest.raises(ValidationFailed):
        _build(context, profile="N5", range_=[0, 61])
    assert _build(context, profile="N5", range_=[30, 90])["profile"]["range"] == [30, 90]


def test_word_events_need_words(context):
    with pytest.raises(ValueError, match="words.json"):
        build_render_input(PILOT, "N3", output_dir=Path("out"), frames=[0], library=context["library"],
                           assets_root=Path("C:/assets"), check_files=False)


def test_invalid_document_refused(tmp_path, context):
    doc = load_json(PILOT)
    doc["rooms"][0]["kit"] = "nave"
    p = tmp_path / "scene.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(ValidationFailed, match="ref.kit_unknown"):
        build_render_input(p, "N3", output_dir=tmp_path, frames=[0], library=context["library"])


def test_missing_assets_stop_the_build(context, tmp_path):
    """Never a download during the build: a missing asset is an error with the fetch command."""
    with pytest.raises(ValidationFailed, match="scene3d.library fetch --download"):
        build_render_input(PILOT, "N3", output_dir=tmp_path, frames=[0], words_path=context["words_path"],
                           assets_root=tmp_path, library=context["library"], check_files=True)


def test_check_files_rehashes(tmp_path, context):
    """With real files on disk the input validates, and a changed file invalidates it."""
    lib_raw = load_json(context["library_path"])
    root = tmp_path / "assets"
    for a in lib_raw["assets"]:
        for f in a["files"]:
            data = f"bytes de {f['path']}".encode()
            p = root / f["path"]
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
            f["sha256"] = hashlib.sha256(data).hexdigest()
            f["bytes"] = len(data)
    from scene3d.library.catalog import load_library
    lib_path = tmp_path / "library.json"
    lib_path.write_text(json.dumps(lib_raw), encoding="utf-8")
    lib = load_library(lib_path)
    d = build_render_input(PILOT, "N4", output_dir=tmp_path / "out", frames=[0, 48], words_path=context["words_path"],
                           assets_root=root, library=lib, check_files=True)
    assert validate_render_input(d, check_files=True) == []
    changed = Path(d["assets"][0]["files"][0]["path"])
    changed.write_bytes(b"outro")
    trios = {i.trio() for i in validate_render_input(d, check_files=True)}
    assert ("error", "file.hash_mismatch", "/assets/0/files/0/sha256") in trios


def test_one_run_names_every_problem_in_the_order_of_the_input():
    """The pinned versions, the takes and rooms, the profile, the files and the recorded pictures, each with
    its own problems; `masks` asks for a Workbench session and `probes` for a room without people."""
    data = load_json(FIXTURES / "render-input" / "valid" / "proof-N4.json")
    data.update(extra=1, fps=25, blender=5, seed=-1)
    data["document"]["sha256"] = "A"
    data["builder"]["version"] = "0.0.1"
    data["output"]["dir"] = "out"
    data["takes"][1]["startFrame"] = 95
    rack, corridor, office = data["rooms"]
    rack.update(takeHash="x", frames=90)
    rack["events"][0].update(frame=80, frames=20)
    corridor["events"] = None
    office["take"] = "B9"
    data["profile"].update(samples=1, frames=[0, 1, 2, 3])
    data["assets"][1]["files"][0].update(role="nada", bytes=0)
    data.update(masks=["rack"], probes=["rack", "nada"])
    data["people"] = [{"room": "rack", "slot": "leon", "mode": "voz", "material": {"slot": "leon"}, "sequence": {}}]
    data["screens"] = [{"room": "nada", "prop": "tela", "material": {}, "sequence": {}},
                       {"room": "corredor", "prop": "tela", "sequence": None, "material": {
                           "prop": "outra", "video": "x", "start": None, "end": None, "frames": 9, "size": [0, 1]}}]
    issues = [(i.code, i.path) for i in validate_render_input(data)]
    # the missing fields of the empty pictures are the shape check's (test_fields.py)
    assert [i for i in issues if i[0] != "field.required"] == [
        ("field.unknown", "/extra"),
        ("value.invalid", "/document/sha256"),
        ("type.invalid", "/blender"),
        ("builder.version_mismatch", "/builder/version"),
        ("value.invalid", "/fps"),
        ("value.invalid", "/seed"),
        ("value.invalid", "/output/dir"),
        ("timing.not_contiguous", "/takes/1/startFrame"),
        ("value.invalid", "/rooms/0/takeHash"),
        ("event.out_of_room", "/rooms/0/events/0/frames"),
        ("timing.not_contiguous", "/rooms/1/startFrame"),
        ("type.invalid", "/rooms/1/events"),
        ("ref.take_unknown", "/rooms/2/take"),
        ("timing.not_contiguous", "/rooms/2/startFrame"),
        ("timing.total_mismatch", "/totalFrames"),
        ("profile.mismatch", "/profile/samples"),
        ("value.out_of_range", "/profile/frames"),
        ("value.invalid", "/masks"),
        ("ref.room_unknown", "/probes/1"),
        ("value.invalid", "/probes"),
        ("value.invalid", "/assets/1/files/0/role"),
        ("value.invalid", "/assets/1/files/0/bytes"),
        ("value.invalid", "/people/0/mode"),
        ("value.invalid", "/people/0/material"),
        ("value.invalid", "/people/0/material/fgr"),
        ("value.invalid", "/people/0/material/pha"),
        ("type.invalid", "/people/0/material/plane"),
        ("value.invalid", "/people/0/material/frames"),
        ("value.invalid", "/people/0/sequence/path"),
        ("value.invalid", "/people/0/sequence/sha256"),
        ("ref.room_unknown", "/screens/0/room"),
        ("value.invalid", "/screens/1/material/prop"),
        ("value.invalid", "/screens/1/material/video"),
        ("value.invalid", "/screens/1/material/frames"),
        ("value.invalid", "/screens/1/material/start"),
        ("type.invalid", "/screens/1/material/size"),
        ("type.invalid", "/screens/1/sequence")]


def test_the_takes_may_miss_the_scene_by_one_frame():
    for extra, want in ((1, []), (2, [("timing.total_mismatch", "/takes")])):
        data = load_json(FIXTURES / "render-input" / "valid" / "proof-N4.json")
        data["takes"][-1]["frames"] += extra
        assert [(i.code, i.path) for i in validate_render_input(data)] == want


def test_an_event_starts_inside_its_room():
    data = load_json(FIXTURES / "render-input" / "valid" / "proof-N4.json")
    room = data["rooms"][0]
    room["events"][0].update(frame=room["frames"], frames=None)
    assert [(i.code, i.path) for i in validate_render_input(data)] == [("value.invalid", "/rooms/0/events/0/frame")]


def test_a_screen_comes_once_per_room():
    data = load_json(FIXTURES / "render-input" / "valid" / "proof-N4.json")
    data["screens"] = [{"room": "rack", "prop": "tela", "material": {}, "sequence": {}}] * 2
    issues = [(i.code, i.path) for i in validate_render_input(data) if i.path.startswith("/screens/1")]
    assert issues == [("id.duplicate", "/screens/1/prop")]


def test_the_range_ends_with_the_scene():
    for past, want in ((0, []), (1, [("value.out_of_range", "/profile/range")])):
        data = load_json(FIXTURES / "render-input" / "valid" / "delivery-N7.json")
        data["profile"]["range"] = [data["totalFrames"] - 10, data["totalFrames"] + past]
        assert [(i.code, i.path) for i in validate_render_input(data)] == want


def test_only_a_person_in_a_layer_follows_the_soles():
    data = load_json(FIXTURES / "render-input" / "valid" / "proof-N4.json")
    room = data["rooms"][0]
    follow = {"eye": [0, 1.4, 1], "rows": [[0, 1], [1, 1]], "scale": [1] * room["frames"]}
    for mode, want in (("layer", []), ("card", ["só no modo layer"])):
        data["people"] = [{"room": room["id"], "slot": "leon", "mode": mode, "sequence": {},
                           "material": {"slot": "leon", "mode": mode, "frames": room["frames"], "follow": follow}}]
        said = [i.message for i in validate_render_input(data) if i.path == "/people/0/material/follow"]
        assert said == want

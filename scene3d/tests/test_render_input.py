"""clipforge.scene3d-render-input v1: fixtures, the builder of the input and its refusals."""
import hashlib
import json
from pathlib import Path

import pytest

from scene3d.validate import registry as R
from scene3d.validate.issues import ValidationFailed
from scene3d.validate.render_input import build_render_input, validate_render_input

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

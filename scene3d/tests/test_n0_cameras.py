"""N0 on the moving rigs without a pillar and on the live screens (scene3d/lint): the checks read the
camera Blender will use, and the warnings of docs/index.html#cenario-3d-movimentos and #cenario-3d-tela."""
import copy
import shutil
import subprocess

import pytest

from scene3d.author import __main__ as author_cli
from scene3d.lint.geometry import LintReport, lint_scene
from scene3d.lint.projection import camera_at
from scene3d.lint.screens import CODE, lint_screens
from scene3d.validate import moves
from scene3d.validate import registry as R
from scene3d.validate.document import validate_document, validate_file

from .conftest import FIXTURES, load_json

PUSH = {"rig": "push-in", "height": 1.35, "focal": 26, "distance": 1.1, "travel": 0.35}
ORBIT = {"rig": "orbit", "height": 1.35, "focal": 26, "distance": 1.1, "pivot": -1.6, "angle": 14}


@pytest.fixture
def lint(context):
    def run(camera):
        doc = {**copy.deepcopy(load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")), "camera": camera}
        res = validate_document(doc, edit=context["edit"], library=context["library"])
        return res, lint_scene(res.resolved, context["words"]) if res.valid else None
    return run


@pytest.mark.parametrize("camera", [PUSH, ORBIT])
def test_the_n0_projects_the_camera_of_the_move(camera):
    for k in (0, 17, 59):
        assert camera_at(camera, k, 60) == moves.camera_of(camera, k, 60)
    assert camera_at(camera, 0, 60) != camera_at(camera, 59, 60)


@pytest.mark.parametrize("camera, warned", [(PUSH, False), (ORBIT, True)])
def test_a_layer_person_is_a_warning_only_where_she_does_not_go_with_the_room(lint, camera, warned):
    res, report = lint(camera)
    assert res.valid, [i.line() for i in res.issues]
    layers = {r.id for r in res.resolved.rooms for p in r.data.get("cast", []) if p["mode"] == "layer"}
    assert layers and {f.room for f in report.findings if f.code == "cast.layer_on_move"} == (layers if warned else set())
    grows = [c for c in report.checks if "pessoa na aproximação" in c[0]]
    assert len(grows) == (0 if warned else len(layers)) and all(c[1] == "ok" for c in grows)
    assert not any(f.code in ("cast.layer_on_dolly", "cast.feet_slide") for f in report.findings)


def test_the_floor_running_under_the_feet_is_a_warning(lint):
    def slides(**change):
        return [f for f in lint({**ORBIT, **change})[1].findings if f.code == "cast.feet_slide"]
    res, _ = lint(ORBIT)
    marks = [p["mark"] for r in res.resolved.rooms for p in r.data.get("cast", []) if p["mode"] == "layer"]
    x, _, z = marks[0]
    far = {"distance": 3.0, "x": x, "angle": 12}
    assert moves.feet_seen({**ORBIT, **far, "pivot": z}, marks[0], 60)
    assert not slides(**far, pivot=z)
    assert slides(**far, pivot=z - 1.0)
    # close to the lens the feet are below the picture: nothing to see
    assert not moves.feet_seen({**ORBIT, "pivot": z - 1.0, "focal": 50}, marks[0], 60)
    assert not slides(pivot=z - 1.0, focal=50)


def test_a_fast_move_is_a_warning_and_a_slow_one_is_not(lint):
    def fast(camera):
        return [f for f in lint(camera)[1].findings if f.code == "camera.speed_high"]
    assert not fast({**ORBIT, "angle": 2})
    limit, R.DOLLY_SPEED_WARN_PX = R.DOLLY_SPEED_WARN_PX, 0.5
    try:
        assert fast(ORBIT)
    finally:
        R.DOLLY_SPEED_WARN_PX = limit


def test_a_move_out_of_the_room_is_refused(lint):
    res, _ = lint({**PUSH, "distance": -1.0, "travel": 1.5, "x": 1.9})
    assert {i.code for i in res.issues if i.severity == "error"} == {"camera.path_invalid"}


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="FFmpeg no PATH")
def test_a_screen_that_flashes_is_a_warning_and_a_missing_video_is_said(tmp_path, context):
    doc = load_json(FIXTURES / "documents" / "valid" / "three-rooms.json")
    shutil.copyfile(FIXTURES / "edit" / "edit.json", tmp_path / "edit.json")
    doc["timing"]["edit"] = "edit.json"
    doc["rooms"][0]["props"].append({"id": "monitor", "procedural": "carrinho-monitor", "at": [0, 0, 0], "scale": 2.5,
                                     "screen": {"video": "a.mp4"}})
    path = tmp_path / "scene.json"
    author_cli.write_revision(path, doc)
    scene = validate_file(path, library=context["library"]).resolved

    def run():
        report = LintReport(scene.fps, scene.total_frames, scene.scene_start_frame)
        lint_screens(scene, report, path)
        return report
    missing = run()
    assert missing.findings == [] and "não medido" in missing.checks[0][2]
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=white:size=320x180:rate=30:duration=4,"
                    "geq=lum='if(lt(mod(N,6),3),235,16)':cb=128:cr=128", str(tmp_path / "a.mp4")], check=True)
    [finding] = run().findings
    assert (finding.code, finding.slot, finding.room) == (CODE, "monitor", doc["rooms"][0]["id"])


def test_a_piece_of_furniture_with_its_size_by_command(tmp_path):
    shutil.copyfile(FIXTURES / "edit" / "edit.json", tmp_path / "edit.json")
    doc = str(tmp_path / "scene.json")
    assert author_cli.main(["new", "--edit", str(tmp_path / "edit.json"), "--out", doc, "--brand", "shiva-labs",
                            "--look", "escritorio-dia", "--room", "sala:escritorio-pequeno:R1"]) == 0
    add = ["prop", "add", "--document", doc, "--room", "sala", "--procedural", "bancada", "--surface", "laminate_floor_02"]
    assert author_cli.main([*add, "--id", "bancada", "--at", "[-0.9, 0, -1.2]", "--dims", "[1.2, 0.6, 0.9]"]) == 0
    assert load_json(tmp_path / "scene.json")["rooms"][0]["props"][-1] == {
        "id": "bancada", "procedural": "bancada", "at": [-0.9, 0, -1.2], "surface": "laminate_floor_02",
        "dims": [1.2, 0.6, 0.9]}
    assert author_cli.main([*add, "--id", "outra", "--at", "[0, 0, -1.2]", "--dims", "[9, 0.6, 0.9]"]) == 2

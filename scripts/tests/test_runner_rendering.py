"""testrunner/rendering.py: which requests draw for real, and which take the whole machine."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import common, rendering, reserves  # noqa: E402
import suite_map  # noqa: E402


def test_a_focused_run_that_renders_for_real_queues_as_long(tmp_path, monkeypatch):
    for name in list(os.environ):
        if rendering.E2E_SWITCH.fullmatch(name):
            monkeypatch.delenv(name)
    tests = tmp_path / "scene3d" / "tests"
    tests.mkdir(parents=True)
    (tests / "test_e2e_room.py").write_text("def test_x(): pass\n", encoding="utf-8")
    (tests / "test_plate.py").write_text("@pytest.mark.render\ndef test_x(): pass\n", encoding="utf-8")
    (tests / "test_plan.py").write_text("def test_x(): pass\n", encoding="utf-8")
    (tests / "test_module.py").write_text("pytestmark = [pytest.mark.render]\ndef test_x(): pass\n", encoding="utf-8")
    (tests / "test_text.py").write_text("CODE = '''\n@pytest.mark.render\n'''\ndef test_x(): pass\n", encoding="utf-8")
    long_run = lambda suite, *args: rendering.renders_for_real({suite: list(args)}, tmp_path)
    assert not long_run("scene3d", "test_plan.py", "-k", "x")
    assert long_run("scene3d", "test_plan.py", "scene3d/tests/test_e2e_room.py::test_x")
    assert long_run("scene3d", "tests/test_plate.py") and long_run("scene3d", "test_module.py")
    assert not long_run("scene3d", "test_text.py")              # the mark inside a string is not a mark
    assert long_run("api", "--filter", "FullyQualifiedName~AnimationLintEndToEnd")
    assert not long_run("api", "--filter", "Category!=Render&FullyQualifiedName~Scheduler")
    monkeypatch.setenv("CLIPFORGE_SCENE3D_E2E", "1")
    assert long_run("scene3d", "test_plan.py")


def test_only_an_end_to_end_run_takes_the_whole_machine_and_the_wider_ceiling(monkeypatch):
    for switch in [k for k in os.environ if rendering.E2E_SWITCH.fullmatch(k)]:
        monkeypatch.delenv(switch)
    monkeypatch.delenv(common.RAM_ENV, raising=False)
    assert not rendering.end_to_end({"vertical-ad": ["test_scene_mask.py"]})       # render tests, on the CPU
    assert rendering.renders_for_real({"vertical-ad": ["test_scene_mask.py"]})
    assert rendering.end_to_end({"api": ["--filter", "FullyQualifiedName~EndToEnd"]})
    assert common.ram_ceiling(None) < common.ram_ceiling(None, True) == common.E2E_RAM_MIB
    assert reserves.machine_need({"core": []}, True)["need"].whole
    monkeypatch.setenv("CLIPFORGE_SCENE3D_E2E", "1")
    assert rendering.end_to_end({"scripts": []})


def test_a_render_suite_takes_the_whole_machine(monkeypatch):
    for switch in [k for k in os.environ if rendering.E2E_SWITCH.fullmatch(k)]:
        monkeypatch.delenv(switch)
    assert all(rendering.end_to_end({suite: []}) and rendering.takes_heavy_lock({suite: []}) for suite in suite_map.GPU_SUITES)
    # drawn by software: one CPU slot and no lock, but never in the quick lane
    assert not rendering.end_to_end({"animation-golden": []}) and not rendering.takes_heavy_lock({"animation-golden": []})
    assert rendering.renders_for_real({"animation-golden": []})
    assert not rendering.takes_heavy_lock({"api": []})
    monkeypatch.setenv("CLIPFORGE_ANIMATION_E2E", "1")       # the lint end to end inside `api` takes the lock too
    assert rendering.takes_heavy_lock({"api": []})

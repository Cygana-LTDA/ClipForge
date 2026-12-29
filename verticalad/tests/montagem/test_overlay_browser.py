"""overlay.browser of edit.json: how the browser paints the interface frames. The cases are shared with the Core
(backend/tests/ClipForge.Core.Tests/VerticalAdEditOverlayBrowserTests.cs). An approved video never changes mode by
itself: without the field, the command and the receipt are the ones of before it."""
import json
import subprocess
from pathlib import Path

import pytest

import adlib
import module_home
import overlay_folder
import preview
import range_preview
import ui_frames
from test_caption_fit import group, overlay_workspace, real_page

CASES = json.loads((Path(__file__).parents[1] / "fixtures" / "overlay" / "browser.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_the_mode_is_gpu_software_or_absent(case):
    doc = {"overlay": {"timeline": "t.js", **({"browser": case["value"]} if "value" in case else {})}}
    if case["valid"]:
        adlib.validate_optional_fields(doc)
    else:
        with pytest.raises(ValueError, match="overlay.browser must be one of gpu, software"):
            adlib.validate_optional_fields(doc)


def test_only_software_changes_the_command_and_the_receipt(tmp_path, monkeypatch):
    ed, work = overlay_workspace(tmp_path, [group(["Oi"])])
    overlay_folder.stage_overlay(ed, work)
    keys, commands = {}, {}

    def run(cmd, **kw):
        commands[mode] = cmd
        raise RuntimeError("stop before the browser")
    monkeypatch.setattr(module_home, "renderer_ready", lambda *a: True)
    monkeypatch.setattr(subprocess, "run", run)
    for mode in ("absent", "gpu", "software"):
        ed.data["overlay"] = {"timeline": "timeline.js", **({} if mode == "absent" else {"browser": mode})}
        keys[mode] = ui_frames.frames_receipt(ed, work).key
        for go in (lambda: ui_frames.stage_frames(ed, work, 1), lambda: range_preview.range_ui_frames(ed, work, 1, 0, 2, tmp_path / "r"),
                   lambda: preview.render_ui(work / "overlay" / "overlay.html", tmp_path / "p", 30, [1], None, adlib.browser_args(ed))):
            with pytest.raises(RuntimeError, match="stop"):
                go()
            assert ("--browser" in commands[mode]) == (mode == "software")
        assert commands[mode][-2:] == ["--browser", "software"] if mode == "software" else True
    assert keys["absent"] == keys["gpu"] != keys["software"]


def test_only_the_browser_that_opens_is_in_the_receipt(tmp_path, monkeypatch):
    """CHROME_PATH in quotes, or of a file that is gone, opens the next of the list: the frames are the same, and so is the key."""
    ed, work = overlay_workspace(tmp_path, [group(["Oi"])])
    overlay_folder.stage_overlay(ed, work)
    other = tmp_path / "chrome.exe"
    other.write_bytes(b"x")

    def key(chosen):
        monkeypatch.setenv("CHROME_PATH", chosen)
        return ui_frames.frames_receipt(ed, work).key
    assert key("") == key(str(tmp_path / "sumiu.exe")) == key(f'"{other}"') != key(str(other))


@real_page
def test_a_frame_of_the_other_mode_is_never_copied(tmp_path):
    ed, work = overlay_workspace(tmp_path, [group(["Uma", "legenda"], t0=0.0)])
    overlay_folder.stage_overlay(ed, work)

    def frames(out, mode, *extra):
        sigs = tmp_path / f"{out}.json"
        r = subprocess.run(["node", str(module_home.MODULE_DIR / "renderer" / "frames.js"), str(work / "overlay" / "overlay.html"),
                            str(tmp_path / out), "--list", "20", "--sigs", str(sigs), *mode, *extra], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return json.loads(r.stdout.strip().splitlines()[-1])["reused"], json.loads(sigs.read_text())["browser"]
    software = ["--browser", "software"]
    reuse = ["--reuse-from", str(tmp_path / "a"), "--reuse-sigs", str(tmp_path / "a.json")]
    _, gpu = frames("a", [])
    assert frames("b", ["--browser", "gpu"], *reuse) == (1, gpu)
    assert frames("c", software, *reuse) == (0, gpu + " software")
    assert frames("d", software) and (tmp_path / "d" / "o_0020.png").read_bytes() == (tmp_path / "c" / "o_0020.png").read_bytes()


def test_frames_js_refuses_an_unknown_mode(tmp_path):
    r = subprocess.run(["node", str(module_home.MODULE_DIR / "renderer" / "frames.js"), "x.html", str(tmp_path), "--list", "1", "--browser", "cpu"],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "gpu or software" in r.stderr

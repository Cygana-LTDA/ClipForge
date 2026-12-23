"""renderer/probe.js through frames.js: element boxes and roles (--rects, --probe-only), frame
signatures (--sigs) and frame reuse between two overlay folders (--reuse-from), as hook versions
use it. Skips without Node, Chrome/Edge or the renderer's node_modules."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

MODULE = Path(__file__).resolve().parents[2]
FRAMES_JS = MODULE / "renderer" / "frames.js"


def _browser():
    c = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
         "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
         "/usr/bin/google-chrome", "/usr/bin/chromium"]
    return next((x for x in c if x and Path(x).exists()), None)


pytestmark = [
    pytest.mark.render,
    pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH"),
    pytest.mark.skipif(not (MODULE / "renderer" / "node_modules" / "puppeteer-core").exists(), reason="renderer node_modules missing"),
    pytest.mark.skipif(_browser() is None, reason="Chrome/Edge not found"),
    pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH"),
]

PAGE = """<!doctype html><html><head><meta charset="utf-8"><style>
*{margin:0;padding:0;box-sizing:border-box} html,body{width:1080px;height:1920px;background:transparent;font-family:sans-serif}
#stage{position:absolute;inset:0} .abs{position:absolute} .full{position:absolute;inset:0}
#hook{left:100px;top:230px;width:880px;height:120px;font-size:60px;color:#fff;text-align:center}
#card{left:44px;top:500px;width:400px;height:200px;background:#222;border-radius:20px}
#cap{left:0;right:0;top:1180px;height:0;display:flex;justify-content:center}
#capLine{position:absolute;transform:translateY(-50%);font-size:64px;color:#fff;white-space:nowrap}
#glow{background:radial-gradient(circle,rgba(255,0,0,.5),transparent)}
</style></head><body><div id="stage">
<div id="bg" class="full" style="background:#101010"></div>
<div id="glow" class="full"></div>
<div id="hook" class="abs"></div>
<div id="card" class="abs"><span>Fila</span></div>
<div id="layer" class="full"><div id="chip" class="abs" style="left:700px;top:1300px;padding:10px;background:#f0f;color:#000">chip</div></div>
<svg id="cursor" class="abs" data-safe="ignore" width="50" height="50" style="left:1000px;top:1800px"><rect width="50" height="50" fill="#fff"/></svg>
<div id="phone" class="abs" data-safe="decor" style="left:0;top:1400px;width:300px;height:500px;background:#050505"></div>
<div id="cap" class="abs"><div id="capLine"></div></div>
</div>
<script src="hook.js"></script>
<script>
document.getElementById('hook').textContent = window.HOOK.title;
window.render = t => {
  const f = Math.round(t * 30);
  document.getElementById('hook').style.opacity = f < 2 ? 1 : 0;
  document.getElementById('card').style.transform = `translate(${f * 10}px,0)`;
  document.getElementById('capLine').innerHTML = '<span>palavra</span> <span>' + f + '</span>';
};
</script></body></html>"""


def _folder(tmp_path, name, title):
    d = tmp_path / name
    d.mkdir()
    (d / "overlay.html").write_text(PAGE, encoding="utf-8")
    (d / "hook.js").write_text(f"window.HOOK = {json.dumps({'title': title})};\n", encoding="utf-8")
    return d


def _rgba(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgba", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(1920, 1080, 4).astype(int)


def _run(*args):
    r = subprocess.run(["node", str(FRAMES_JS), *map(str, args)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1]) if r.stdout.strip().startswith("{") or "{" in r.stdout else None


def test_probe_only_reports_ink_boxes_roles_and_skips_ignored(tmp_path):
    d = _folder(tmp_path, "a", "Quem responde")
    rects = tmp_path / "rects.json"
    summary = _run(d / "overlay.html", tmp_path / "out", "--fps", "30", "--frames", "3", "--probe-only", "--rects", rects)
    assert summary["mode"] == "probe" and not list((tmp_path / "out").glob("*.png"))
    doc = json.loads(rects.read_text(encoding="utf-8"))
    assert doc["schema"] == "clipforge.vertical-ad-rects" and doc["frames"] == 3
    units = {u[0]: u for u in doc["rects"]["0"]}
    assert set(units) == {"bg", "hook", "card", "chip", "phone", "cap"}      # glow (gradient only) and cursor are not ink
    assert units["bg"][1] == "backdrop" and units["phone"][1] == "decor" and units["cap"][1] == "caption"
    assert units["chip"][1] == "ui"                                         # opened from the transparent full layer
    hook = units["hook"]
    assert hook[2] > 100 and hook[4] < 980 and hook[6] == "Quem responde"     # the text run, not the 880 px box
    assert units["card"][2:6] == [44, 500, 444, 700] and units["cap"][6] == "palavra 0"
    assert "hook" not in {u[0] for u in doc["rects"]["2"]}                    # opacity 0
    assert {u[0]: u for u in doc["rects"]["2"]}["card"][2] == 64


def test_reuse_copies_identical_frames_and_renders_the_rest(tmp_path):
    a, b = _folder(tmp_path, "a", "Gancho A"), _folder(tmp_path, "b", "Gancho B")
    _run(a / "overlay.html", tmp_path / "ova", "--fps", "30", "--list", "0,1,2,3", "--sigs", tmp_path / "sigs-a.json")
    s = _run(b / "overlay.html", tmp_path / "ovb", "--fps", "30", "--list", "0,1,2,3",
             "--reuse-from", tmp_path / "ova", "--reuse-sigs", tmp_path / "sigs-a.json")
    assert s["reused"] == 2                                                   # frames 2-3: the hook title is hidden
    _run(b / "overlay.html", tmp_path / "ovb-full", "--fps", "30", "--list", "0,1,2,3")
    for f in (2, 3):                                                          # reused = copied from the main render
        name = f"o_{f:04d}.png"
        assert (tmp_path / "ovb" / name).read_bytes() == (tmp_path / "ova" / name).read_bytes(), name
    for f in range(4):
        # every frame matches a full render of version B; Chrome's raster can differ by 1-2 levels on
        # a few anti-aliased pixels between two sessions (seen once in ~10 runs), never more
        name = f"o_{f:04d}.png"
        diff = np.abs(_rgba(tmp_path / "ovb" / name) - _rgba(tmp_path / "ovb-full" / name))
        assert diff.max() <= 2 and (diff.max(-1) > 0).mean() < 0.001, (name, int(diff.max()))
    assert np.abs(_rgba(tmp_path / "ovb" / "o_0000.png") - _rgba(tmp_path / "ova" / "o_0000.png")).max() > 50   # titles differ


def test_reuse_is_refused_when_assets_differ(tmp_path):
    a, b = _folder(tmp_path, "a", "X"), _folder(tmp_path, "b", "X")
    (b / "brand.css").write_text("body{}", encoding="utf-8")                  # a non-script asset changed
    _run(a / "overlay.html", tmp_path / "ova", "--fps", "30", "--list", "0,1", "--sigs", tmp_path / "sigs.json")
    s = _run(b / "overlay.html", tmp_path / "ovb", "--fps", "30", "--list", "0,1",
             "--reuse-from", tmp_path / "ova", "--reuse-sigs", tmp_path / "sigs.json")
    assert s["reused"] == 0


def test_rerender_of_the_same_version_reuses_its_frames_unless_the_page_code_changed(tmp_path):
    # build.py --blocks: the main version re-renders after a caption fix and copies its own frames
    # whose signature did not change. The signature does not see stylesheets inside overlay.html,
    # so a change there (a Skill update between two renders) must disable the reuse.
    a = _folder(tmp_path, "a", "X")
    _run(a / "overlay.html", tmp_path / "ov1", "--fps", "30", "--list", "0,1,2", "--sigs", tmp_path / "sigs.json")
    doc = json.loads((tmp_path / "sigs.json").read_text(encoding="utf-8"))
    assert doc["code"] and doc["browser"]
    (a / "hook.js").write_text("window.HOOK = {\"title\": \"Y\"};\n", encoding="utf-8")   # data file: only frames 0-1 change
    s = _run(a / "overlay.html", tmp_path / "ov2", "--fps", "30", "--list", "0,1,2",
             "--reuse-from", tmp_path / "ov1", "--reuse-sigs", tmp_path / "sigs.json")
    assert s["reused"] == 1
    (a / "overlay.html").write_text(PAGE.replace("background:#222", "background:#2a2"), encoding="utf-8")
    s = _run(a / "overlay.html", tmp_path / "ov3", "--fps", "30", "--list", "0,1,2",
             "--reuse-from", tmp_path / "ov1", "--reuse-sigs", tmp_path / "sigs.json")
    assert s["reused"] == 0
    old = {k: v for k, v in doc.items() if k not in ("code", "browser")}     # signatures from before the guard
    (tmp_path / "old.json").write_text(json.dumps(old), encoding="utf-8")
    (a / "overlay.html").write_text(PAGE, encoding="utf-8")
    s = _run(a / "overlay.html", tmp_path / "ov4", "--fps", "30", "--list", "0,1,2",
             "--reuse-from", tmp_path / "ov1", "--reuse-sigs", tmp_path / "old.json")
    assert s["reused"] == 0

"""Rhythm that sees changes inside a card (IRISAC 09/12, item 10): the Scenes write data-beat (the
inner marks already reached: messages and their typing dots, checks, rows, steps) and
renderer/probe.js adds it to the unit's text hash, so qc.unit_events counts a message entering or the
typing dots appearing as a visual event. Before, "4.5 s sem evento visual" stayed with the dots on
screen, because only the entry of the card was seen."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import qc

MODULE = Path(__file__).resolve().parents[2]
TEMPLATE = MODULE / "template"
SCENES_DIR = TEMPLATE / "scenes"
FRAMES_JS = MODULE / "renderer" / "frames.js"


def _browser():
    import os
    c = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
         "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"]
    return next((p for p in c if p and Path(p).exists()), None)


needs_renderer = pytest.mark.skipif(
    not shutil.which("node") or not (MODULE / "renderer" / "node_modules" / "puppeteer-core").exists() or _browser() is None,
    reason="node, the renderer node_modules or Chrome/Edge missing")


def _page(tmp: Path, body_js: str) -> Path:
    shutil.copy2(TEMPLATE / "engine.js", tmp / "engine.js")
    shutil.copytree(SCENES_DIR, tmp / "scenes")
    names = ["core.js"] + sorted(p.name for p in SCENES_DIR.glob("*.js") if p.name != "core.js")
    scripts = "".join(f'<script src="scenes/{n}"></script>' for n in names)
    html = f"""<!doctype html><html><head><meta charset="utf-8">
<style>:root{{--accent:#3D7BFF;--accentRgb:61,123,255;--problem:#F2A93B;--problemRgb:242,169,59}}</style>
<link rel="stylesheet" href="scenes/scenes.css">
<style>*{{box-sizing:border-box;margin:0;padding:0}}html,body{{width:1080px;height:1920px;background:transparent;overflow:hidden;font-family:sans-serif;color:#fff}}</style>
</head><body><div id="stage" style="position:absolute;inset:0;overflow:hidden"></div>
<script src="engine.js"></script>{scripts}
<script>{body_js}</script></body></html>"""
    page = tmp / "scene.html"
    page.write_text(html, encoding="utf-8")
    return page


def _probe(tmp: Path, page: Path, frames: int) -> dict:
    rects = tmp / "rects.json"
    r = subprocess.run(["node", str(FRAMES_JS), str(page), str(tmp / "png"), "--fps", "30", "--frames", str(frames),
                        "--probe-only", "--rects", str(rects), "--workers", "1"], capture_output=True, text=True, timeout=240)
    assert r.returncode == 0, r.stdout + r.stderr
    return json.loads(rects.read_text(encoding="utf-8"))


# ------------------------------------------------------------------ static

def test_scenes_with_inner_marks_write_beats():
    core = (SCENES_DIR / "core.js").read_text(encoding="utf-8")
    assert "NS.beat = function" in core
    for name, mark in (("chat.js", "beats"), ("checklist.js", "ck"), ("pending.js", "ti"), ("service.js", "st")):
        src = (SCENES_DIR / name).read_text(encoding="utf-8")
        assert re.search(r"NS\.beat\(el, t, " + mark, src), name


def test_probe_hash_only_changes_for_units_with_beats():
    src = (MODULE / "renderer" / "probe.js").read_text(encoding="utf-8")
    assert "fnv(beats ? full + '\\u0001' + beats : full)" in src


def test_hash_change_without_text_counts_as_a_change_event():
    # a card that stays still, then its hash changes with the same text (typing dots: beat 0 -> 1)
    def units(f):
        return [["chat", "ui", 100, 300, 600, 700, "Suporte", "h0" if f < 60 else "h1"]]
    doc = {"fps": 30, "frames": 90, "rects": {str(f): units(f) for f in range(90)}}
    ev = qc.unit_events(doc)
    assert [(e["kind"], e["t"]) for e in ev] == [("entry", 0.0), ("change", 2.0)]


# ------------------------------------------------------------------ rendered

@needs_renderer
def test_chat_typing_dots_and_messages_are_rhythm_events(tmp_path):
    # chat enters at 0.3 s; message 2 at 2.0 s with 0.4 s of typing dots; message 3 ("out", no dots)
    # at 3.5 s. Frames 0..149 (5 s).
    js = """
const sc = Scenes.chat(null, {title: 'Suporte', sub: 'online', avatar: {initials: 'SP'},
  messages: [{from: 'in', text: 'Oi?'}, {from: 'in', text: 'Tem horário?'}, {from: 'out', text: 'Tem sim'}]}, {});
window.render = t => sc.render(t, {in: .3, msgs: [null, 2.0, 3.5]});
window.render(0);"""
    doc = _probe(tmp_path, _page(tmp_path, js), 150)
    ev = [e for e in qc.unit_events(doc) if e["unit"].startswith("scn")]
    times = [(e["kind"], round(e["t"], 2)) for e in ev]
    assert times[0][0] == "entry" and abs(times[0][1] - 0.3) < 0.15, times
    changes = [t for k, t in times if k == "change"]
    # typing dots at 1.6 s, the message at 2.0 s, the "out" message at 3.5 s
    assert any(abs(t - 1.6) < 0.07 for t in changes), times
    assert any(abs(t - 2.0) < 0.07 for t in changes), times
    assert any(abs(t - 3.5) < 0.07 for t in changes), times
    # the rhythm sees no 4 s gap any more between the entry and the end
    rep = qc.rhythm({"endCard": 5.0, "total": 5.0, "takes": [{"id": "R1", "out": 0.0, "end": 5.0}]}, ev)
    assert rep["longGaps"] == []


@needs_renderer
def test_service_steps_without_new_text_are_events(tmp_path):
    js = """
const sc = Scenes.service(null, {title: 'Serviço', steps: ['Planejar', 'Executar']}, {});
window.render = t => sc.render(t, {in: .3, steps: [1.5, 3.0]});
window.render(0);"""
    doc = _probe(tmp_path, _page(tmp_path, js), 120)
    changes = [round(e["t"], 2) for e in qc.unit_events(doc) if e["kind"] == "change" and e["unit"].startswith("scn")]
    assert any(abs(t - 1.5) < 0.1 for t in changes) and any(abs(t - 3.0) < 0.1 for t in changes), changes


@needs_renderer
def test_units_without_beats_keep_their_hash(tmp_path):
    # a hand-written card (no Scenes): the hash is the FNV of its text, as before
    js = """
const d = document.createElement('div'); d.id = 'card';
d.style.cssText = 'position:absolute;left:100px;top:300px;width:400px;height:200px;background:#222';
d.textContent = 'Olá'; document.getElementById('stage').appendChild(d);
window.render = t => {};"""
    doc = _probe(tmp_path, _page(tmp_path, js), 2)
    unit = doc["rects"]["0"][0]
    h = 0x811c9dc5
    for ch in "Olá":
        h ^= ord(ch); h = (h * 0x01000193) & 0xFFFFFFFF
    assert unit[0] == "card" and unit[7] == f"{h:08x}"

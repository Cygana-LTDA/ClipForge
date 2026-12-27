"""Seals that keep off the site's text (2026-12-10, Cygana react: frente A item 3, frente B item 6).

Scenes.avoid(el, take, opts) (template/scenes/page.js) hides or moves an overlay element while a
line of the site scrolls under it, reading the page's scroll.json (overlay.data); review.py warns
about overlay over the site's text through pagetext.check. The first tests run page.js in Node; the
last renders a real overlay folder with frames.js --probe-only and reviews it."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import ad_timing
import adlib
import module_home
import overlay_folder
import pagetext

MODULE = module_home.MODULE_DIR
TEMPLATE = MODULE / "template"
FPS = 30
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH")


def _browser():
    c = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
         "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
         "/usr/bin/google-chrome", "/usr/bin/chromium"]
    return next((p for p in c if p and Path(p).exists()), None)


def _doc(scroll):
    return {"schema": "clipforge.site-scroll", "version": 1, "fps": FPS, "frames": len(scroll),
            "viewport": {"name": "mobile", "width": 360, "height": 640, "scale": 3}, "scroll": scroll,
            "header": {"height": 0, "bottom": 0}, "targets": {},
            "text": [[17, 118, 251, 33], [37, 778, 123, 33]], "textFixed": []}


def _edit(tmp_path, doc, header=0):
    doc = dict(doc, header={"height": header, "bottom": 0})
    (tmp_path / "p1.scroll.json").write_text(json.dumps(doc), encoding="utf-8")
    d = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "cygana", "fps": FPS,
         "intro": {"seconds": 0.5, "videoLead": 0.0}, "variant": "organic", "endCard": {"seconds": 1.5},
         "sources": {"C": {"file": "c.mov"}, "P1": {"file": "p1.mov", "tonemap": "off"}},
         "frame": {"scale": 1.0, "cropX": 0, "cropY": 0},
         "takes": [{"id": "S0", "source": "C", "start": 0.0, "end": 2.0, "text": "olha", "picture": {"source": "P1", "start": 0.0}},
                   {"id": "S1", "source": "C", "start": 2.0, "end": 2.5, "text": "fim"}],
         "overlay": {"timeline": "timeline.js", "data": {"P1": "p1.scroll.json"}},
         "cover": {"at": 0.0, "output": "out/capa.png"}, "output": "out/001 - T.mp4"}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return adlib.load_edit(p)


def _timing(ed):
    t = {"fps": ed.fps, "frames": ed.total_frames, "intro": ed.intro,
         "takes": [{"id": k.id, "out": round(k.out, 4), "end": round(k.out_end, 4), "src": [k.start, round(k.end, 4)],
                    "zoom": k.zoom} for k in ed.takes]}
    return ad_timing.add_picture_timing(ed, t)


# The line at page y 778-811 scrolls up through the seal at output y 380-440 (page y ~127-147 + scrollY)
SCROLL = [600 + 2 * i for i in range(60)]          # S0 shows page frames 0..59

NODE_SCRIPT = r"""
const fs = require('fs'), vm = require('vm');
const [engine, page, inFile] = process.argv.slice(2);
const inp = JSON.parse(fs.readFileSync(inFile, 'utf8'));
const ctx = { console, TIMING: inp.timing, DATA: inp.data, DATA_TAKES: inp.takes };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(engine, 'utf8') + '\n' + fs.readFileSync(page, 'utf8') + `
;globalThis.__out = inp_cases.map(c => Array.from({length: TIMING.frames}, (_, f) => Scenes.avoid(null, 'S0', Object.assign({t: f / TIMING.fps}, c))));`,
  Object.assign(ctx, { inp_cases: inp.cases }));
process.stdout.write(JSON.stringify(ctx.__out));
"""


def _avoid(tmp_path, ed, doc, cases):
    takes = pagetext.page_takes(ed, {"P1": doc})
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps({"timing": _timing(ed), "data": {"P1": doc}, "takes": takes, "cases": cases}), encoding="utf-8")
    script = tmp_path / "avoid.js"
    script.write_text(NODE_SCRIPT, encoding="utf-8")
    r = subprocess.run(["node", str(script), str(TEMPLATE / "engine.js"), str(TEMPLATE / "scenes" / "page.js"), str(inp)],
                       capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def _blocked_frames(ed, doc, box, margin=8, header=0):
    """Frames of S0 where the box (+ margin) crosses a text box, from pagetext (the review's side)."""
    k, info = ed.take("S0"), pagetext.page_takes(ed, {"P1": doc})["S0"]
    r = (box[0] - margin, box[1] - margin, box[0] + box[2] + margin, box[1] + box[3] + margin)
    out = set()
    for f in range(int(round(k.out * FPS)), int(round(k.out_end * FPS))):
        boxes = pagetext.text_boxes(doc, info, pagetext.source_frame(doc, pagetext.source_time(ed, k, f)))
        if any(r[0] < b[2] and r[2] > b[0] and r[1] < b[3] and r[3] > b[1] for b in boxes) or (header and r[1] < header):
            out.add(f)
    return out


@needs_node
def test_avoid_hides_the_seal_while_a_line_passes_and_fades_around_it(tmp_path):
    doc = _doc(SCROLL)
    ed = _edit(tmp_path, doc)
    box = [100, 380, 300, 60]
    hide, free = _avoid(tmp_path, ed, doc, [{"box": box}, {"box": [600, 1500, 300, 60]}])
    blocked = _blocked_frames(ed, doc, box)
    f0, f1 = int(round(ed.take("S0").out * FPS)), int(round(ed.take("S0").out_end * FPS))
    assert 10 <= len(blocked) < f1 - f0, "the fixture must pass a line under the seal for a while"
    for f, a in enumerate(hide):
        if f < f0 or f >= f1:
            assert a == {"o": 1, "dx": 0, "dy": 0, "hit": False}, f          # outside the take: untouched
        elif f in blocked:
            assert a["o"] == 0 and a["hit"] is True, f
        else:
            near = min(abs(f - b) for b in blocked)
            assert (a["o"] == 1) == (near >= 5), (f, a)                       # 0.15 s fade at 30 fps
            assert 0 < a["o"] <= 1
    assert all(a["o"] == 1 for a in free)


@needs_node
def test_avoid_min_on_and_moves(tmp_path):
    doc = _doc(SCROLL)
    ed = _edit(tmp_path, doc)
    box = [100, 380, 300, 60]
    f0 = int(round(ed.take("S0").out * FPS))
    blocked = _blocked_frames(ed, doc, box)
    first = min(blocked) - f0                       # free stretch before the line: shorter than 5 s
    long_min, moved = _avoid(tmp_path, ed, doc, [{"box": box, "minOn": 5}, {"box": box, "moves": [[0, 0], [0, 30], [0, 900], [0, 960]]}])
    assert all(a["o"] == 0 for a in long_min[f0:f0 + 60]), first
    # the move with the most free frames over the whole take, the same on every frame
    assert {(a["dx"], a["dy"]) for a in moved[f0:f0 + 60]} == {(0, 900)}
    assert all(a["o"] == 1 for a in moved[f0:f0 + 60])


@needs_node
def test_avoid_keeps_below_the_fixed_header(tmp_path):
    doc = _doc([0] * 60)
    ed = _edit(tmp_path, doc, header=80)
    f0 = int(round(ed.take("S0").out * FPS))
    under, below, off = _avoid(tmp_path, ed, dict(doc, header={"height": 80, "bottom": 0}),
                               [{"box": [700, 200, 300, 60]}, {"box": [700, 260, 300, 60]}, {"box": [700, 200, 300, 60], "header": False}])
    assert under[f0]["o"] == 0          # 80 px CSS = 240 px of output
    assert below[f0]["o"] == 1 and off[f0]["o"] == 1


# ------------------------------------------------------------------ real overlay page + review

TIMELINE = r"""
const CONTENT = { hook: [] };
function box(id, x, y) {
  const el = document.createElement('div');
  el.id = id;
  el.style.cssText = `position:absolute;left:${x}px;top:${y}px;width:300px;height:60px;background:#c00;opacity:0;visibility:hidden`;
  document.getElementById('stage').appendChild(el);
  return el;
}
const sealA = box('sealAvoid', 100, 380), sealB = box('sealRaw', 100, 380), dot = box('ctaDot', 0, 0);
dot.dataset.safe = 'decor';          // drawn on the text on purpose (an outline): out of the review
const MINE = ['sealAvoid', 'sealRaw', 'ctaDot'];
function scene(t) {
  for (const e of document.getElementById('stage').children) if (!MINE.includes(e.id)) S(e, 0);   // template UI off
  const k = TIMING.takes.find(x => x.id === 'S0'), on = t >= k.out && t < k.end;
  const a = Scenes.avoid(sealA, 'S0', { box: [100, 380, 300, 60] });
  S(sealA, on ? a.o : 0, a.dx, a.dy);
  S(sealB, on ? 1 : 0);
  const p = pageAt('S0', 37, 778);
  S(dot, on ? 1 : 0, p.x, p.y);
}
setup(CONTENT, scene);
"""


@needs_node
@pytest.mark.skipif(not (MODULE / "renderer" / "node_modules" / "puppeteer-core").exists(), reason="renderer node_modules missing")
@pytest.mark.skipif(_browser() is None, reason="Chrome/Edge not found")
def test_rendered_page_follows_the_scroll_and_review_flags_only_the_raw_seal(tmp_path):
    doc = _doc(SCROLL)
    ed = _edit(tmp_path, doc)
    ov = tmp_path / "overlay"
    shutil.copytree(TEMPLATE, ov)
    (ov / "brand.css").write_text(":root{--font:'Segoe UI';--accentRgb:61,123,255;--problemRgb:242,169,59;--bgRgb:10,10,10}", encoding="utf-8")
    module_home.write_js(ov / "timing.js", "TIMING", _timing(ed))
    module_home.write_js(ov / "captions.js", "CAPS", [])
    module_home.write_js(ov / "hook.js", "HOOK", {"id": None, "title": None})
    (ov / "timeline.js").write_text(TIMELINE, encoding="utf-8")
    overlay_folder.stage_overlay_data(ed, ov)
    rects = tmp_path / "rects.json"
    r = subprocess.run(["node", str(MODULE / "renderer" / "frames.js"), str(ov / "overlay.html"), str(tmp_path / "probe"),
                        "--fps", "30", "--frames", str(ed.total_frames), "--probe-only", "--rects", str(rects)],
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    doc_rects = json.loads(rects.read_text(encoding="utf-8"))
    k = ed.take("S0")
    f0 = int(round(k.out * FPS))
    # the dot sits on the page point (37, 778) as the page scrolls: (778 - scrollY) * 3
    for f in (f0, f0 + 30, f0 + 59):
        dot = next(u for u in doc_rects["rects"][str(f)] if u[0] == "ctaDot")
        assert dot[2] == pytest.approx(37 * 3, abs=1) and dot[3] == pytest.approx((778 - SCROLL[f - f0]) * 3, abs=1)
    review = pagetext.check(ed, doc_rects)
    assert [h["unit"] for h in review["hits"]] == ["sealRaw"]

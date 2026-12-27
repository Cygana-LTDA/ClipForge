"""Overlay pinned to a scrolling site (2026-12-10, Cygana react frentes A and B, item «rolagem como
fonte de verdade única»).

renderer/site.cjs writes <id>.scroll.json next to each scroll video; edit.json overlay.data hands
it to the page under the id of the source that shows the site; overlay_folder.stage_overlay_data writes
overlay/data.js (window.DATA, window.DATA_TAKES) and template/scenes/page.js maps page px to output
px frame by frame (Scenes.page, pageAt). These tests pin the validation, the overlay stage, the JS
mapping against its Python mirror (scripts/pagetext.py, used by review.py) and the review warning
for overlay over the site's text."""
import json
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


def _page_doc(frames=120):
    return {"schema": "clipforge.site-scroll", "version": 1, "fps": FPS, "frames": frames,
            "viewport": {"name": "mobile", "width": 360, "height": 640, "scale": 3},
            "scroll": [min(1500, i * 10) for i in range(frames)], "bottom": 1540, "height": 2180,
            "header": {"height": 80, "bottom": 0}, "fixed": [], "heads": [],
            "targets": {"cta": {"box": [40, 1400, 280, 48], "pinned": False}, "menu": {"box": [300, 20, 40, 40], "pinned": True}},
            "text": [[17, 118, 251, 33], [37, 778, 123, 33], [40, 1400, 280, 48], [17, 1918, 196, 23]],
            "textFixed": [[17, 28, 116, 23], [288, 568, 56, 56]]}


TAKES = [
    # the site as a cutaway over the voice, real speed, plain frame
    {"id": "S0", "source": "C", "start": 0.0, "end": 1.0, "text": "olha", "picture": {"source": "P1", "start": 0.5},
     "frame": {"scale": 1.0, "cropX": 0, "cropY": 0}},
    # the site plate itself, reframed and zoomed
    {"id": "S1", "source": "P1", "start": 1.0, "end": 2.0, "text": "esse", "zoom": 1.1,
     "frame": {"scale": 1.2, "cropX": 108, "cropY": 192, "face": [540, 900]}},
    {"id": "S2", "source": "C", "start": 2.0, "end": 2.5, "text": "aqui"},
    # the site at a constant 2x
    {"id": "S3", "source": "C", "start": 2.5, "end": 3.0, "audio": "mute",
     "picture": {"source": "P1", "start": 2.0, "end": 3.0, "speed": 2}, "frame": {"scale": 1.0, "cropX": 0, "cropY": 0}},
]


def _edit(tmp_path, data=None, takes=None, **extra):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "cygana", "fps": FPS,
         "intro": {"seconds": 0.5, "videoLead": 0.2}, "variant": "organic", "endCard": {"seconds": 1.5},
         "sources": {"C": {"file": "c.mov"}, "P1": {"file": "p1.mov", "tonemap": "off"}}, "takes": takes or TAKES,
         "overlay": {"timeline": "timeline.js"}, "cover": {"at": 0.0, "output": "out/capa.png"}, "output": "out/001 - T.mp4"}
    if data is not None:
        d["overlay"]["data"] = data
    d.update(extra)
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return adlib.load_edit(p)


def _write_page(tmp_path, name="p1.scroll.json", doc=None):
    p = tmp_path / name
    p.write_text(json.dumps(doc or _page_doc()), encoding="utf-8")
    return p


# ------------------------------------------------------------------ validation

@pytest.mark.parametrize("value, msg", [
    ([], "must be an object"),
    ({}, "at least one entry"),
    ({"bad name": "a.json"}, "invalid name"),
    ({"P1": "a.txt"}, ".json"),
    ({"P1": None}, ".json"),
    ({"P1": ""}, ".json"),
    ({f"p{i}": "a.json" for i in range(65)}, "at most 64"),
])
def test_overlay_data_errors(tmp_path, value, msg):
    with pytest.raises(ValueError, match=msg):
        _edit(tmp_path, data=value)


def test_overlay_data_is_optional_and_accepted(tmp_path):
    assert "data" not in _edit(tmp_path).data["overlay"]
    ed = _edit(tmp_path, data={"P1": "p1.scroll.json", "extra": "x.json"})
    assert ed.data["overlay"]["data"]["P1"] == "p1.scroll.json"


# ------------------------------------------------------------------ overlay stage

def _ov(tmp_path) -> Path:
    ov = tmp_path / "overlay"
    ov.mkdir()
    shutil.copy2(TEMPLATE / "overlay.html", ov / "overlay.html")
    return ov


def test_overlay_stage_writes_data_js_and_loads_it_before_engine(tmp_path):
    _write_page(tmp_path)
    (tmp_path / "x.json").write_text('{"a": 1}', encoding="utf-8")
    ed = _edit(tmp_path, data={"P1": "p1.scroll.json", "extra": "x.json"})
    ov = _ov(tmp_path)
    overlay_folder.stage_overlay_data(ed, ov)
    js = (ov / "data.js").read_text(encoding="utf-8")
    data = json.loads(js.split("window.DATA = ", 1)[1].split(";\n", 1)[0])
    takes = json.loads(js.split("window.DATA_TAKES = ", 1)[1].rstrip().rstrip(";"))
    assert data["extra"] == {"a": 1} and data["P1"]["scroll"][3] == 30
    # every take whose IMAGE comes from P1 (its own source or takes[].picture), with its frame and zoom
    assert sorted(takes) == ["S0", "S1", "S3"]
    assert takes["S1"] == {"page": "P1", "scale": 1.2, "cropX": 108, "cropY": 192, "face": [540.0, 900.0], "zoom": 1.1}
    html = (ov / "overlay.html").read_text(encoding="utf-8")
    assert html.index('<script src="data.js"></script>') < html.index('<script src="engine.js"></script>')
    overlay_folder.stage_overlay_data(ed, ov)            # idempotent: the tag is added once
    assert (ov / "overlay.html").read_text(encoding="utf-8").count("data.js") == 1


def test_overlay_stage_without_data_changes_nothing(tmp_path):
    ed = _edit(tmp_path)
    ov = _ov(tmp_path)
    before = (ov / "overlay.html").read_bytes()
    overlay_folder.stage_overlay_data(ed, ov)
    assert not (ov / "data.js").exists()
    assert (ov / "overlay.html").read_bytes() == before


def test_overlay_stage_names_a_missing_or_broken_file(tmp_path):
    ed = _edit(tmp_path, data={"P1": "nada.json"})
    with pytest.raises(FileNotFoundError, match="overlay.data.P1"):
        overlay_folder.stage_overlay_data(ed, _ov(tmp_path))
    (tmp_path / "nada.json").write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="overlay.data.P1: .* not valid JSON"):
        overlay_folder.stage_overlay_data(_edit(tmp_path, data={"P1": "nada.json"}), tmp_path / "overlay")


def test_template_loads_the_page_module():
    html = (TEMPLATE / "overlay.html").read_text(encoding="utf-8")
    assert html.index('<script src="scenes/core.js">') < html.index('<script src="scenes/page.js">') < html.index('<script src="timeline.js">')


# ------------------------------------------------------------------ page.js == pagetext.py

NODE_SCRIPT = r"""
const fs = require('fs'), vm = require('vm');
const [engine, page, inFile] = process.argv.slice(2);
const inp = JSON.parse(fs.readFileSync(inFile, 'utf8'));
const ctx = { console, TIMING: inp.timing, DATA: inp.data, DATA_TAKES: inp.takes };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(engine, 'utf8') + '\n' + fs.readFileSync(page, 'utf8') + `
;globalThis.__out = {};
for (const id of Object.keys(DATA_TAKES)) {
  const k = TIMING.takes.find(x => x.id === id), rows = [];
  for (let f = Math.round(k.out * TIMING.fps); f < Math.round(k.end * TIMING.fps); f++) {
    const t = f / TIMING.fps;
    window.cfTime = t;                               // the default t, as render(t) sets it
    rows.push({ f, at: pageAt(id, 100, 500), fixed: Scenes.page.at(id, 300, 20, t, {pinned: true}),
                text: Scenes.page.text(id), cta: Scenes.page.box(id, 'cta', t), sy: Scenes.page.scrollY(id, t) });
  }
  __out[id] = { rows, header: Scenes.page.header(id) };
}`, ctx);
process.stdout.write(JSON.stringify(ctx.__out));
"""


def _timing(ed):
    t = {"fps": ed.fps, "frames": ed.total_frames, "intro": ed.intro,
         "takes": [{"id": k.id, "out": round(k.out, 4), "end": round(k.out_end, 4), "src": [k.start, round(k.end, 4)],
                    "zoom": k.zoom} for k in ed.takes]}
    return ad_timing.add_picture_timing(ed, t)


@needs_node
def test_page_js_maps_like_pagetext_frame_by_frame(tmp_path):
    doc = _page_doc()
    _write_page(tmp_path, doc=doc)
    ed = _edit(tmp_path, data={"P1": "p1.scroll.json"})
    takes = pagetext.page_takes(ed, {"P1": doc})
    inp = tmp_path / "in.json"
    inp.write_text(json.dumps({"timing": _timing(ed), "data": {"P1": doc}, "takes": takes}), encoding="utf-8")
    script = tmp_path / "page_test.js"
    script.write_text(NODE_SCRIPT, encoding="utf-8")
    r = subprocess.run(["node", str(script), str(TEMPLATE / "engine.js"), str(TEMPLATE / "scenes" / "page.js"), str(inp)],
                       capture_output=True, text=True, check=True)
    got = json.loads(r.stdout)
    assert sorted(got) == ["S0", "S1", "S3"]
    checked = 0
    for tid, res in got.items():
        k, info = ed.take(tid), takes[tid]
        m = pagetext.Mapper(doc, info)
        assert res["header"] == pytest.approx(m.y(80))
        for row in res["rows"]:
            frame = pagetext.source_frame(doc, pagetext.source_time(ed, k, row["f"]))
            sy = doc["scroll"][frame]
            assert row["sy"] == sy, (tid, row["f"])
            assert row["at"]["on"] is True
            assert (row["at"]["x"], row["at"]["y"]) == (pytest.approx(m.x(100)), pytest.approx(m.y(500 - sy)))
            assert (row["fixed"]["x"], row["fixed"]["y"]) == (pytest.approx(m.x(300)), pytest.approx(m.y(20)))
            assert row["cta"]["y"] == pytest.approx(m.y(1400 - sy)) and row["cta"]["h"] == pytest.approx(m.y(48) - m.y(0))
            want = pagetext.text_boxes(doc, info, frame)
            assert len(row["text"]) == len(want)
            for a, b in zip(row["text"], want):
                assert a == pytest.approx(list(b))
            checked += 1
    assert checked == ed.take("S0").frames + ed.take("S1").frames + ed.take("S3").frames
    # the cutaway S0 starts at picture.start 0.5 s of the page video: frame 15, scrollY 150
    assert got["S0"]["rows"][0]["sy"] == 150
    # the 2x take S3 walks the page video two frames per output frame
    s3 = [r["sy"] for r in got["S3"]["rows"]]
    assert s3[1] - s3[0] == 20


def test_mapper_follows_frame_and_zoom():
    doc = _page_doc()
    plain = pagetext.Mapper(doc, {"scale": 1.0, "cropX": 0, "cropY": 0, "face": [648, 690], "zoom": 1.0})
    assert (plain.x(100), plain.y(200)) == (300, 600)
    z = pagetext.Mapper(doc, {"scale": 1.2, "cropX": 108, "cropY": 192, "face": [540.0, 900.0], "zoom": 1.1})
    # plate 3x, frame scale 1.2 minus the crop, then the punch-in: 1188/1080 wide, crop int(540*1.1-540)=54
    assert z.x(100) == pytest.approx((100 * 3 * 1.2 - 108) * 1188 / 1080 - 54)
    assert z.y(200) == pytest.approx((200 * 3 * 1.2 - 192) * 2112 / 1920 - 90)


# ------------------------------------------------------------------ review: overlay over the site's text

def _rects(units_by_frame: dict) -> dict:
    return {"schema": "clipforge.vertical-ad-rects", "version": 1, "fps": FPS, "rects": {str(f): u for f, u in units_by_frame.items()}}


def test_review_warns_about_a_seal_over_the_site_text(tmp_path):
    doc = _page_doc()
    doc["scroll"] = [0] * doc["frames"]              # page still at the top: h1 line at y 118-151 (out 354-453)
    _write_page(tmp_path, doc=doc)
    ed = _edit(tmp_path, data={"P1": "p1.scroll.json"})
    s0 = ed.take("S0")
    f0 = int(round(s0.out * FPS))
    seal = ["sealX", "ui", 100, 380, 400, 440, "SITE FICTÍCIO"]
    ring = ["ring", "decor", 40, 340, 820, 470, ""]
    cap = ["cap", "caption", 100, 380, 900, 460, "olha"]
    free = ["chip", "ui", 600, 1000, 900, 1080, "ok"]
    frames = {f: [seal, ring, cap, free] for f in range(f0, f0 + 12)}          # 0.4 s over the text
    frames.update({f: [seal] for f in range(f0 + 20, f0 + 23)})               # 0.1 s: entry motion, ignored
    r = pagetext.check(ed, _rects(frames))
    assert r["checked"] and r["takes"] == ["S0", "S1", "S3"]
    assert r["hits"] == [{"unit": "sealX", "take": "S0", "start": round(f0 / FPS, 2), "end": round((f0 + 12) / FPS, 2), "frames": 12}]
    assert "overlay sobre texto do site: sealX" in r["lines"][0] and "Scenes.avoid" in r["lines"][0]
    # the same seal over a take that shows no page is not a finding
    s2 = int(round(ed.take("S2").out * FPS))
    assert pagetext.check(ed, _rects({f: [seal] for f in range(s2, s2 + 12)}))["hits"] == []


def test_review_page_text_is_silent_without_pages(tmp_path):
    assert pagetext.check(_edit(tmp_path), _rects({})) is None
    _write_page(tmp_path)
    r = pagetext.check(_edit(tmp_path, data={"P1": "p1.scroll.json"}), None)
    assert r["checked"] is False and r["reason"] == "sem rects.json"

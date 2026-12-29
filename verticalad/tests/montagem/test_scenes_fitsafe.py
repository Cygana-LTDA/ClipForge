"""scenes.fitSafe (2026-12-10; IRISAC «O desconto das duas», 09/12: three preview rounds to fit the
panel card). Opt-in: the overlay stage loads renderer/fitsafe.js, which moves (and shrinks when it
must) the Scenes cards into the largest free box of their height, the zones.free_box rule. Without
the field the overlay folder is the template's, byte for byte (test_build_compose)."""
import json
import shutil
import subprocess

import pytest

import adlib
import module_home
import overlay_folder
from formats import zones

MODULE = module_home.MODULE_DIR
FITSAFE = MODULE / "renderer" / "fitsafe.js"


@pytest.mark.parametrize("value", [{"fitSafe": True}, {"fitSafe": False}, {}])
def test_scenes_field_accepts_an_object_with_a_boolean(value):
    adlib.validate_optional_fields({"scenes": value})


@pytest.mark.parametrize("value", [None, True, [], {"fitSafe": "yes"}, {"fitSafe": None}, {"fitSafe": True, "margin": 20}])
def test_scenes_field_rejects_anything_else(value):
    with pytest.raises(ValueError):
        adlib.validate_optional_fields({"scenes": value})


SHARED = json.loads((MODULE / "tests" / "fixtures" / "overlay" / "scenes.json").read_text(encoding="utf-8"))["cases"]


@pytest.mark.parametrize("case", SHARED, ids=lambda c: c["name"])
def test_the_two_readers_take_the_same_scenes(case):
    if case["valid"]:
        adlib.validate_optional_fields({"scenes": case["value"]})
    else:
        with pytest.raises(ValueError, match="scenes"):
            adlib.validate_optional_fields({"scenes": case["value"]})


def _edit(tmp_path, **extra):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 1, "fps": 30, "intro": {"seconds": 1}, "brand": "irisac",
         "takes": [{"id": "R1", "start": 0, "end": 1}], "endCard": {"seconds": 1},
         "overlay": {"timeline": "timeline.js"}, **extra}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def _stage(tmp_path, **extra):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    for f in ("timing.js", "captions.js"):
        (work / f).write_text("window.X = {};\n", encoding="utf-8")
    (tmp_path / "timeline.js").write_text("// timeline\n", encoding="utf-8")
    overlay_folder.stage_overlay(adlib.load_edit(_edit(tmp_path, **extra)), work)
    return work / "overlay"


def test_stage_overlay_loads_fitsafe_only_when_asked(tmp_path):
    ov = _stage(tmp_path, scenes={"fitSafe": True}, destinations=["reels", "tiktok"])
    page = (ov / "overlay.html").read_text(encoding="utf-8")
    assert page.index("scenes/pending.js") < page.index('<script src="safe.js">') < page.index('<script src="fitsafe.js">') \
        < page.index('<script src="timeline.js">')
    safe = json.loads((ov / "safe.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))
    assert safe["zones"] == [list(r) for _, _, r in zones.unsafe_rects(("reels", "tiktok"))]
    assert (ov / "fitsafe.js").read_bytes() == FITSAFE.read_bytes()
    # turned off again: the folder is the template's (the frames receipt hashes the whole folder)
    ov = _stage(tmp_path, scenes={"fitSafe": False})
    assert not (ov / "safe.js").exists() and not (ov / "fitsafe.js").exists()
    assert (ov / "overlay.html").read_bytes() == (MODULE / "template" / "overlay.html").read_bytes()


def test_the_shape_goes_to_the_page_only_when_asked(tmp_path, capsys):
    plain = (_stage(tmp_path) / "brand.css").read_text(encoding="utf-8")
    assert "scn" not in plain
    css = (_stage(tmp_path, scenes={"shape": {"corners": 0, "text": 1.5}}) / "brand.css").read_text(encoding="utf-8")
    assert css == plain + ":root{--scnText:1.5;--scnCorner:0}\n" and "scenes.shape.text 1.5" in "".join(capsys.readouterr())


def test_fitsafe_is_not_part_of_the_template():
    assert not list((MODULE / "template").rglob("fitsafe.js"))
    src = FITSAFE.read_text(encoding="utf-8")
    code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("//")).strip()
    assert code.startswith("(function () {") and code.endswith("})();") and "'use strict'" in code


# ------------------------------------------------------------------ in the page

def _browser():
    import os
    from pathlib import Path
    c = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
         "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"]
    return next((p for p in c if p and Path(p).exists()), None)


needs_renderer = pytest.mark.skipif(
    not shutil.which("node") or not (MODULE / "renderer" / "node_modules" / "puppeteer-core").exists() or _browser() is None,
    reason="node, the renderer's node_modules or Chrome/Edge missing")

BRAND = (":root{--font:'Segoe UI';--accent:#3D7BFF;--accentRgb:61,123,255;--accentDeep:#2A5CD0;--accentDeepRgb:42,92,208;"
         "--accentHi:#8FB3FF;--accentHiRgb:143,179,255;--accentLight:#B9CEFF;--accentLightRgb:185,206,255;"
         "--problem:#F2A93B;--problemRgb:242,169,59;--bg:#0A0A0A;--bgRgb:10,10,10}")
CHAT = {"title": "Suporte", "sub": "online", "avatar": {"initials": "SP"}, "footnote": "Simulação",
        "messages": [{"from": "in", "text": "Oi?"}, {"from": "out", "text": "Olá!"}]}


def _render(tmp_path, cards, dests=zones.DEFAULT_DESTINATIONS, fit=True):
    """cards: [(name, opts)] chat cards entering at 0.3 s; returns {name: box} of frame 60 (rects.json)."""
    shutil.copy2(MODULE / "template" / "engine.js", tmp_path / "engine.js")
    shutil.copytree(MODULE / "template" / "scenes", tmp_path / "scenes")
    shutil.copy2(FITSAFE, tmp_path / "fitsafe.js")
    module_home.write_js(tmp_path / "safe.js", "SAFE", {"w": 1080, "h": 1920, "zones": [list(r) for _, _, r in zones.unsafe_rects(dests)]})
    scripts = "".join(f'<script src="scenes/{n}"></script>' for n in ["core.js", "chat.js"])
    extra = '<script src="safe.js"></script><script src="fitsafe.js"></script>' if fit else ""
    make = "\n".join(f"const c{i} = Scenes.chat(null, {json.dumps(CHAT)}, {json.dumps(o)}); c{i}.el.id = '{name}';"
                     for i, (name, o) in enumerate(cards))
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{BRAND}</style>
<link rel="stylesheet" href="scenes/scenes.css">
<style>*{{box-sizing:border-box;margin:0;padding:0}}html,body{{width:1080px;height:1920px;background:transparent;overflow:hidden;font-family:'Segoe UI',sans-serif;color:#fff}}</style>
</head><body><div id="stage" style="position:absolute;inset:0;overflow:hidden"></div>
<script src="engine.js"></script>{scripts}{extra}
<script>
{make}
window.render = t => {{ {" ".join(f"c{i}.render(t, {{in: .3}});" for i in range(len(cards)))} }};
window.render(0);
</script></body></html>"""
    page = tmp_path / "page.html"
    page.write_text(html, encoding="utf-8")
    out, rects = tmp_path / "png", tmp_path / "rects.json"
    r = subprocess.run(["node", str(MODULE / "renderer" / "frames.js"), str(page), str(out), "--fps", "30", "--list", "60",
                        "--rects", str(rects)], capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr
    units = json.loads(rects.read_text(encoding="utf-8"))["rects"]["60"]
    return {u[0]: u[2:6] for u in units}


@needs_renderer
def test_cards_move_into_the_free_box_of_their_height(tmp_path):
    cards = [("wide", {"x": 44, "y": 860, "width": 960}),          # into TikTok's left margin and action column
             ("high", {"x": 300, "y": 120, "width": 470}),         # under the top band
             ("kept", {"x": 44, "y": 1300, "width": 470, "fitSafe": False})]
    boxes = _render(tmp_path, cards)
    wide, high, kept = boxes["wide"], boxes["high"], boxes["kept"]
    assert 120 <= wide[0] and wide[2] <= 780 + 1                                       # shrunk to the 660 px free
    assert 288 <= wide[1] and wide[3] <= 1248 + 1                                      # lifted above the bottom band
    assert high[1] >= 288 - 1 and 300 - 1 <= high[0]                                   # pushed below Shorts' top band
    assert kept[0] == pytest.approx(44 + 0, abs=24)                                   # opted out: where it was asked
    doc = {"rects": {"60": [[n, "ui", *b] for n, b in boxes.items() if n != "kept"]}}
    assert zones.frame_violations(doc["rects"]["60"], zones.DEFAULT_DESTINATIONS) == []


@needs_renderer
def test_without_the_opt_in_the_cards_stay_where_the_timeline_put_them(tmp_path):
    boxes = _render(tmp_path, [("wide", {"x": 44, "y": 860, "width": 960})], fit=False)
    assert boxes["wide"][0] < 120 and boxes["wide"][2] > 780

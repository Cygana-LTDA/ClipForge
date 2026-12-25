"""Tests for the scene library (template/scenes/, item 3; catalogue in references/scenes.md).

Static checks always run: overlay.html wiring (SCENE marker, scene scripts/styles, auto-width end
button) and the isolation rules that keep the approved videos rendering identically (one global,
`.scn`-prefixed CSS). The render checks build a minimal page per scene and run renderer/frames.js;
they skip when Node, Chrome/Edge or the renderer's node_modules are missing.
"""
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import adlib

MODULE = Path(__file__).resolve().parents[2]
TEMPLATE = MODULE / "template"
SCENES_DIR = TEMPLATE / "scenes"
FRAMES_JS = MODULE / "renderer" / "frames.js"
OVERLAY = (TEMPLATE / "overlay.html").read_text(encoding="utf-8")
SCENE_SCRIPTS = sorted(p.name for p in SCENES_DIR.glob("*.js"))


# ------------------------------------------------------------------ static wiring

def test_overlay_has_exactly_one_scene_marker_inside_stage_before_cta():
    # build.py replaces every occurrence, so the marker must appear once (never inside a comment)
    assert OVERLAY.count("<!--SCENE-->") == 1
    i = OVERLAY.index("<!--SCENE-->")
    assert OVERLAY.index('<div id="stage">') < i < OVERLAY.index('<div id="cta"')


def test_overlay_loads_every_scene_script_after_engine_and_before_timeline():
    assert SCENE_SCRIPTS, "template/scenes has no scripts"
    pos = {name: OVERLAY.find(f'<script src="scenes/{name}"></script>') for name in SCENE_SCRIPTS}
    missing = [n for n, p in pos.items() if p < 0]
    assert not missing, f"overlay.html does not load {missing}"
    engine, timeline = OVERLAY.index('<script src="engine.js">'), OVERLAY.index('<script src="timeline.js">')
    assert all(engine < p < timeline for p in pos.values())
    assert pos["core.js"] == min(pos.values()), "core.js must load before the scenes that use it"


def test_overlay_links_scene_styles_after_brand_css_in_head():
    head = OVERLAY[:OVERLAY.index("</head>")]
    assert head.index('href="brand.css"') < head.index('href="scenes/scenes.css"')


def test_end_button_has_auto_width_and_never_wraps():
    tag = re.search(r'<div id="eBtn"[^>]*>', OVERLAY).group(0)
    assert "min-width:500px" in tag and "white-space:nowrap" in tag
    assert not re.search(r"[^-]width:\d", tag), "a fixed width would wrap long labels again"
    engine = (TEMPLATE / "engine.js").read_text(encoding="utf-8")
    assert "centerEndButton()" in engine


def test_scene_scripts_only_export_the_scenes_global():
    # Hand-written timelines (lote 30/11) declare top-level consts such as CSS, HTML or laneChip; a
    # top-level declaration here would collide with them, so every file is a single IIFE.
    for name in SCENE_SCRIPTS:
        src = (SCENES_DIR / name).read_text(encoding="utf-8")
        code = "\n".join(l for l in src.splitlines() if not l.lstrip().startswith("//")).strip()
        assert code.startswith("(function () {") and code.endswith("})();"), name
        assert "'use strict'" in code, name


def test_scene_css_only_styles_scn_classes():
    css = re.sub(r"/\*.*?\*/", "", (SCENES_DIR / "scenes.css").read_text(encoding="utf-8"), flags=re.S)
    selectors = [s.strip() for block in re.findall(r"([^{}]+)\{", css) for s in block.split(",")]
    assert selectors
    bad = [s for s in selectors if not s.startswith(".scn")]
    assert not bad, f"selectors outside the .scn namespace: {bad}"
    assert "transition" not in css and "animation" not in css and "@keyframes" not in css


def test_scene_files_hold_no_client_text():
    # texts come from data/CONTENT; the library must not carry a client's copy or palette
    # (comments may cite the video a scene was extracted from; code and styles may not)
    for name in SCENE_SCRIPTS + ["scenes.css"]:
        src = re.sub(r"/\*.*?\*/", "", (SCENES_DIR / name).read_text(encoding="utf-8"), flags=re.S)
        code = "\n".join(l.split("//")[0] if not l.lstrip().startswith("//") else "" for l in src.splitlines()).lower()
        for word in ("cygana", "atomx", "shiva", "irisac", "lotus", "renata", "boa safra", "#be1622", "#f2a93b"):
            assert word not in code, (name, word)


# ------------------------------------------------------------------ render checks

def _browser():
    c = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
         "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
         "/usr/bin/google-chrome", "/usr/bin/chromium"]
    return next((p for p in c if p and Path(p).exists()), None)


needs_renderer = [
    pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH"),
    pytest.mark.skipif(not (MODULE / "renderer" / "node_modules" / "puppeteer-core").exists(), reason="renderer node_modules missing (npm install)"),
    pytest.mark.skipif(_browser() is None, reason="Chrome/Edge not found"),
]

BRAND = (":root{--font:'Segoe UI';--accent:#3D7BFF;--accentRgb:61,123,255;--accentDeep:#2A5CD0;--accentDeepRgb:42,92,208;"
         "--accentHi:#8FB3FF;--accentHiRgb:143,179,255;--accentLight:#B9CEFF;--accentLightRgb:185,206,255;"
         "--problem:#F2A93B;--problemRgb:242,169,59;--bg:#0A0A0A;--bgRgb:10,10,10}")

# (factory, data, opts, marks): neutral fictitious data; every scene enters at t=0.3 so frame 0 must
# be fully transparent (nothing shown before `in`) and frame 60 (t=2.0) must show the scene.
CASES = {
    "floorplan": ("floorplan", {"title": "Planta", "note": {"before": "Antes", "after": "Depois"}, "rack": {"x": 30, "y": 470, "label": "Rack"},
                   "desks": [{"at": [40, 250], "to": [250, 300], "lost": True}, {"at": [130, 250], "to": [340, 300]}],
                   "room": {"x": 270, "y": 30, "w": 170, "h": 170}, "equipment": [{"at": [60, 150], "icon": "printer", "label": "Impressora"}],
                   "footnote": "Simulação"}, {}, {"in": .3, "move": .5, "lost": .8, "clear": 1.2, "desks": 1.3, "room": 1.4, "equipment": 1.5, "cables": 1.6}),
    "lane": ("lane", {"title": "Fila", "startLabel": "novo", "endLabel": "Feito", "count": 3,
                      "items": [{"label": "#1", "sub": "ok"}, {"label": "#2", "sub": "fora", "exception": True}], "footnote": "Simulação"},
             {"intro": {"x": 92, "y": 560, "scale": 1.4}}, {"in": .3, "dock": 1.0, "pass": [[0, .3, 1.2]], "stuck": [[1, .5, 1.0]]}),
    "flowchart": ("flowchart", {"title": "Aprovação", "start": "Novo", "question": "Regra?", "yes": "Sim", "no": "Não", "target": "Feito",
                                "targetDone": "✓", "approver": {"initials": "AB", "name": "Ana B.", "role": "aprova"}, "approve": "Aprovar",
                                "reject": "Recusar", "approved": "✓ Aprovado", "tags": ["A", "B"], "badge": "1º",
                                "tokens": {"pass": "#1", "exception": "#2", "approved": "#2 ✓"}}, {},
                  {"in": .3, "pass": {"at": .4, "down": .5, "right": .7}, "no": .8, "exception": {"at": .9, "down": 1.0, "no": 1.1},
                   "approver": 1.2, "approve": 1.5, "decision": 1.6, "tags": [1.7, 1.8], "badge": 1.9}),
    "thermometer": ("thermometer", {"title": "QUENTE?", "from": 60, "to": 90, "sub": "na mesa", "noiseLabel": "Ruído", "footnote": "Simulação"},
                    {}, {"in": .3, "rise": [.5, 1.5], "noise": 1.0}),
    "airflow": ("airflow", {"title": "Entrada de ar", "device": "laptop", "blocked": "left", "inLabel": "entra", "outLabel": "sai",
                            "note": {"free": "livre", "blocked": "tampada"}, "footnote": "Simulação"},
                {}, {"in": .3, "flow": .4, "block": .8, "clear": 3.0}),
    "explorer": ("explorer", {"title": "Arquivos", "toast": "Arquivo não encontrado", "footnote": "Simulação",
                              "files": [{"name": "a.xlsx", "meta": "ontem", "type": "xls"}, {"name": "b.docx", "meta": "hoje", "type": "doc", "lost": True}]},
                 {}, {"in": .3, "lost": 1.0, "toast": 1.3}),
    "chat": ("chat", {"title": "Suporte", "sub": "online", "avatar": {"initials": "SP"}, "footnote": "Simulação",
                      "messages": [{"from": "day", "text": "hoje"}, {"from": "in", "text": "Oi?", "time": "10:00"}, {"from": "out", "text": "Olá!", "label": "EQUIPE"}]},
             {}, {"in": .3, "msgs": [None, .8, 1.5]}),
    "checklist": ("checklist", {"title": "Confira", "items": ["Um", "Dois"], "badge": "Pronto", "footnote": "Simulação"}, {}, {"in": .3, "checks": [.6, .9], "badge": 1.2}),
    "service": ("service", {"title": "Serviço", "sub": "como fazemos", "steps": ["Planejar", "Executar"], "button": "Agendar"}, {}, {"in": .3, "steps": [.6, 1.0], "button": 1.4}),
    "pending": ("pending", {"title": "Pendentes", "label": "há {n} h", "items": [{"title": "#1", "sub": "x", "hours": 5}]}, {}, {"in": .3, "items": [.5], "lock": 1.2}),
    "chip": ("chip", {"text": "Chip", "icon": "check", "tone": "light"}, {"x": 44, "y": 600}, {"in": .3, "out": 5}),
}


def _page(tmp: Path, factory: str, data, opts, marks) -> Path:
    shutil.copy2(TEMPLATE / "engine.js", tmp / "engine.js")
    shutil.copytree(SCENES_DIR, tmp / "scenes")
    (tmp / "logo-symbol.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="5" fill="#fff"/></svg>', encoding="utf-8")
    scripts = "".join(f'<script src="scenes/{n}"></script>' for n in ["core.js"] + [n for n in SCENE_SCRIPTS if n != "core.js"])
    html = f"""<!doctype html><html><head><meta charset="utf-8"><style>{BRAND}</style>
<link rel="stylesheet" href="scenes/scenes.css">
<style>*{{box-sizing:border-box;margin:0;padding:0}}html,body{{width:1080px;height:1920px;background:transparent;overflow:hidden;font-family:'Segoe UI',sans-serif;color:#fff}}</style>
</head><body><div id="stage" style="position:absolute;inset:0;overflow:hidden"></div>
<script src="engine.js"></script>{scripts}
<script>
if (document.querySelector('.scn, .scn-layer')) throw new Error('scene DOM exists before any factory call');
const sc = Scenes.{factory}(null, {json.dumps(data, ensure_ascii=False)}, {json.dumps(opts)});
const marks = {json.dumps(marks)};
window.render = t => sc.render(t, marks);
window.render(0);
</script></body></html>"""
    page = tmp / "scene.html"
    page.write_text(html, encoding="utf-8")
    return page


def _alpha_max(png: Path) -> int:
    av = pytest.importorskip("av")
    with av.open(str(png)) as c:
        return int(next(c.decode(video=0)).to_ndarray(format="rgba")[..., 3].max())


@pytest.mark.render
@pytest.mark.parametrize("name", sorted(CASES))
@needs_renderer[0]
@needs_renderer[1]
@needs_renderer[2]
def test_scene_renders_without_page_errors(name, tmp_path):
    factory, data, opts, marks = CASES[name]
    page = _page(tmp_path, factory, data, opts, marks)
    out = tmp_path / "png"
    r = subprocess.run(["node", str(FRAMES_JS), str(page), str(out), "--fps", "30", "--list", "0,60"],
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stdout + r.stderr          # frames.js exits 2 on any page error
    assert (out / "o_0000.png").exists() and (out / "o_0060.png").exists()
    assert _alpha_max(out / "o_0000.png") == 0, "scene visible before its `in` mark"
    assert _alpha_max(out / "o_0060.png") > 0, "scene not visible after its `in` mark"


# ------------------------------------------------------------------ marks, without a browser

# core.js and thermometer.js over a DOM stub: S() records what each scene wrote for a frame.
NODE_HARNESS = r"""
const fs = require('fs'), vm = require('vm'), path = require('path');
const [tpl, spec] = [process.argv[2], JSON.parse(fs.readFileSync(0, 'utf8'))];
const element = () => { const e = { style: {}, dataset: {}, className: '', innerHTML: '', offsetWidth: 460, classList: { add() {} },
  appendChild() {}, insertBefore() {}, querySelectorAll: () => [], closest: () => null };
  const parts = {}; e.querySelector = s => /noise/.test(s) ? null : (parts[s] = parts[s] || element()); return e; };
const document = { getElementById: () => null, createElement: element, body: element(), querySelectorAll: () => [] };
const ctx = vm.createContext({ document, TIMING: { takes: [], words: {} }, console });
ctx.window = ctx;
for (const f of ['engine.js', 'scenes/core.js', 'scenes/thermometer.js'])
  vm.runInContext(fs.readFileSync(path.join(tpl, f), 'utf8'), ctx);
let out;
try {
  const scenes = spec.scenes.map(s => ctx.Scenes[s.factory](null, s.data || {}, s.opts));
  out = spec.times.map(t => scenes.map((s, i) => { s.render(t, spec.scenes[i].marks || {});
    const v = s.el.querySelector('.scn-th-val');
    return { opacity: +s.el.style.opacity, transform: s.el.style.transform, value: v.innerHTML, color: v.style.color,
             bar: s.el.querySelector('.scn-th-bar').style.height }; }));
} catch (e) { out = { error: e.message }; }
console.log(JSON.stringify(out));
"""
needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH")


def _frames(scenes: list[dict], times: list[float]):
    r = subprocess.run(["node", "-e", NODE_HARNESS, "x", str(TEMPLATE)], input=json.dumps({"scenes": scenes, "times": times}),
                       capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def _card(slot=None, **marks):
    return {"factory": "thermometer", "opts": {"x": 40, "y": 280, "marks": marks, **({"slot": slot} if slot else {})}}


FPS_TIMES = [f / 30 for f in range(150)]


@needs_node
def test_without_slot_the_exit_still_overlaps_the_next_scene():
    both = [f for f in _frames([_card(**{"in": 0, "out": 2}), _card(**{"in": 2.1})], FPS_TIMES) if all(s["opacity"] > .001 for s in f)]
    assert both, "the historical overlap is what the approved videos show"


@needs_node
@pytest.mark.parametrize("first", [{"in": 0, "out": 2}, {"in": 0, "out": 1.75}, {"in": 0, "out": 2.4}, {"in": 0}, {"out": 2}])
def test_slot_ends_the_exit_when_the_next_scene_enters(first):
    frames = _frames([_card("col", **first), _card("col", **{"in": 2.1})], FPS_TIMES)
    assert not [t for t, f in zip(FPS_TIMES, frames) if all(s["opacity"] > .001 for s in f)]
    assert frames[45][0]["opacity"] == 1                                  # on screen before its exit (t = 1.5)
    assert any(0 < f[0]["opacity"] < 1 for f in frames[50:63]), "the exit became a hard cut"
    # pure function of t: any order gives the same frames (a hidden scene skips its inner elements)
    shown = lambda fs: [[s if s["opacity"] else None for s in f] for f in fs]
    assert shown(_frames([_card("col", **first), _card("col", **{"in": 2.1})], FPS_TIMES[::-1])[::-1]) == shown(frames)


@needs_node
def test_slot_changes_nothing_without_a_collision():
    marks = [{"in": 0, "out": 1}, {"in": 2, "out": 4}]
    assert _frames([_card("col", **m) for m in marks], FPS_TIMES) == _frames([_card(**m) for m in marks], FPS_TIMES)
    overlap = [{"in": 0, "out": 2}, {"in": 2.1}]
    assert _frames([_card(f"s{i}", **m) for i, m in enumerate(overlap)], FPS_TIMES) == _frames([_card(**m) for m in overlap], FPS_TIMES)


@needs_node
def test_slot_refuses_marks_it_cannot_know_before_the_first_frame():
    assert "opts.marks" in _frames([{"factory": "thermometer", "opts": {"slot": "col"}, "marks": {"in": 1}}], [0])["error"]
    late = {**_card("col", **{"in": 0, "out": 2}), "marks": {"out": 3}}
    assert "opts.marks" in _frames([late], [0])["error"]
    assert "same time" in _frames([_card("col", **{"in": 1}), _card("col", **{"in": 1})], [0])["error"]


@needs_node
def test_slot_also_holds_chips():
    chips = [{"factory": "chip", "data": {"text": x}, "opts": {"slot": "chip", "marks": m}} for x, m in (("a", {"in": 0, "out": 2}), ("b", {"in": 2.1}))]
    assert not [f for f in _frames(chips, FPS_TIMES) if all(s["opacity"] > .001 for s in f)]


def _thermo(marks, times, **data):
    scene = {"factory": "thermometer", "data": {"from": 60, "to": 90, "hot": .8, **data}, "opts": {}, "marks": marks}
    return [f[0] for f in _frames([scene], times)]


@needs_node
def test_thermometer_track_goes_up_and_down_with_the_colour():
    f = _thermo({"track": [[1, 60], [2, 90], [3, 90], [4, 70]]}, [0, 1.5, 2.5, 3.5, 5])
    assert [x["value"] for x in f] == ["60 °C", "75 °C", "90 °C", "80 °C", "70 °C"]
    assert [x["color"] == "var(--problem)" for x in f] == [False, False, True, False, False]
    assert f[0]["bar"] == "40px" and f[2]["bar"] == "168px"


@needs_node
def test_thermometer_rise_keeps_its_curve():
    f = _thermo({"rise": [.5, 1.5]}, [.5, 1, 1.8])
    h = 1 - (1 - .5 / 1.3) ** 3
    assert [x["value"] for x in f] == ["60 °C", f"{round(60 + 30 * h)} °C", "90 °C"]


@needs_node
@pytest.mark.parametrize("track", [[], [[1, 60], [1, 70]], [[2, 60], [1, 70]], [[1, "60"]]])
def test_thermometer_refuses_a_bad_track(track):
    scene = {"factory": "thermometer", "opts": {}, "marks": {"track": track}}
    assert "increasing times" in _frames([scene], [0])["error"]


COLORS_HARNESS = r"""
const fs = require('fs'), vm = require('vm'), path = require('path');
const [tpl, spec] = [process.argv[2], JSON.parse(fs.readFileSync(0, 'utf8'))];
const element = () => { const e = { vars: {}, dataset: {}, appendChild() {}, insertBefore() {} };
  e.style = { setProperty(k, v) { e.vars[k] = v; } }; return e; };
const made = [], create = () => (made.push(element()), made[made.length - 1]);
const document = { getElementById: () => null, createElement: create, body: element(), documentElement: element(), querySelectorAll: () => [] };
const ctx = vm.createContext({ document }); ctx.window = ctx;
for (const f of ['engine.js', 'scenes/core.js']) vm.runInContext(fs.readFileSync(path.join(tpl, f), 'utf8'), ctx);
let out;
try {
  if (spec.page) ctx.Scenes.colors(spec.page);
  if (spec.shape) ctx.Scenes.shape(spec.shape);
  const el = ctx.Scenes.mount(document.body, 'x', '', { colors: spec.scene, shape: spec.sceneShape });
  if ('logo' in spec) out = { html: ctx.Scenes.logo(spec.logo === null ? undefined : spec.logo, 40) };
  else out = { page: document.documentElement.vars, scene: el.vars };
} catch (e) { out = { error: e.message }; }
console.log(JSON.stringify(out));
"""


def _colors(**spec):
    r = subprocess.run(["node", "-e", COLORS_HARNESS, "x", str(TEMPLATE)], input=json.dumps(spec), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


@needs_node
def test_colours_are_only_written_when_the_video_picks_them():
    assert _colors() == {"page": {}, "scene": {}}
    got = _colors(page={"ink": "#102030"}, scene={"accent": "#0A0B0C", "problemInk": "#FFFFFF"})
    assert got["page"] == {"--scnInk": "#102030", "--scnInkRgb": "16,32,48"}
    assert got["scene"] == {"--accent": "#0A0B0C", "--accentRgb": "10,11,12", "--problemInk": "#FFFFFF", "--problemInkRgb": "255,255,255",
                            "--scnProblemInk": "#FFFFFF", "--scnProblemInkRgb": "255,255,255"}
    assert "tinta" in _colors(scene={"tinta": "#102030"})["error"] and "#RRGGBB" in _colors(page={"ink": "red"})["error"]


@needs_node
def test_the_shape_of_one_scene_is_the_one_edit_json_writes_for_the_video():
    pick = {"text": 1.2, "corners": 0, "lines": 2, "shadow": 0.5, "discs": "square"}
    page = dict(re.findall(r"(--\w+):(.*?)(?=;--|})", adlib.scene_shape_css({"shape": pick})))
    assert len(page) == 5 and _colors(shape=pick)["page"] == _colors(sceneShape=pick)["scene"] == page
    for bad, why in (({"radius": 1}, "unknown field"), ({"text": 0}, "from 0.1"), ({"corners": "4px"}, "from 0 to 10"), ({"discs": "star"}, "square")):
        assert why in _colors(sceneShape=bad)["error"]


@needs_node
def test_the_logo_of_a_card_is_the_symbol_until_the_video_picks_another():
    symbol = {"html": '<img src="logo-symbol.svg" style="width:40px">'}
    assert _colors(logo=None) == _colors(logo=True) == symbol and _colors(logo=False) == {"html": ""}
    assert '<img src="logos/symbolDark.svg" style="width:40px" onerror=' in _colors(logo="symbolDark")["html"]
    assert "kit" in _colors(logo="../x")["error"] and "kit" in _colors(logo="onDark")["error"]


def test_every_scene_colour_has_a_place_and_a_fallback():
    # a name with no place would be a silent no-op; a --scn* without fallback would change the videos that pick nothing
    core = (SCENES_DIR / "core.js").read_text(encoding="utf-8")
    names = re.findall(r"'(\w+)'", re.search(r"SCENE_COLORS = \[(.*?)\]", core).group(1))
    code = "".join(p.read_text(encoding="utf-8") for p in [TEMPLATE / "engine.js", *SCENES_DIR.glob("*.*")])
    used = re.findall(r"var\(--scn(\w+?)(?:Rgb)?([,)])", code)
    shapes = {"scnDisc": "discs", **{var: name for name, (var, _) in adlib.SCENE_SHAPE.items()}}
    assert re.search(r"SHAPE_VAR = \{(.*?)\}", core).group(1).strip() == ", ".join(
        f"{name}: '{var}'" for var, name in [*list(shapes.items())[1:], ("scnDisc", "discs")])       # the page and adlib agree
    assert {u[0].lower() + u[1:] for u, _ in used} == set(names) | {v[3:].lower() for v in shapes} and all(end == "," for _, end in used)


def test_every_letter_corner_line_and_shadow_of_the_scenes_takes_the_shape():
    # a size written without its multiplier would ignore the video's choice in one scene and follow it in the others
    code = "\n".join(p.read_text(encoding="utf-8") for p in SCENES_DIR.glob("*.*"))
    values = re.findall(r"(?:font-size|radius|border(?:-top|-bottom)?|box-shadow) *[:=] *([^;\"'}]*)", code)
    assert len(values) > 90
    assert not [v for v in values if re.search(r"[1-9]\d*px(?!\*var\(--scn(?:Text|Corner|Line|Shadow),1\))|50%", v.replace("var(--scnDisc,50%)", ""))]


def test_every_factory_has_a_render_case():
    factories = set()
    for name in SCENE_SCRIPTS:
        factories |= set(re.findall(r"NS\.(\w+) = function \(root, data, opts\)", (SCENES_DIR / name).read_text(encoding="utf-8")))
    assert factories == {c[0] for c in CASES.values()}

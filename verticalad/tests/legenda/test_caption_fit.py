"""Caption safe area (2026-12-07, Pixel «O chamado que todo T.I. recebe»): the key-frame preview
reported one caption overflow of +9 px in TikTok's button column and the review of the render five,
up to +86 px, because the preview only probed ~12 key frames. safearea.py gives both the same rects
and rule, measures caption groups in the overlay page (renderer/capfit.js) and, with the opt-in
captions.fitSafe, splits the groups that do not fit at word boundaries."""
import json
import os
import shutil
from pathlib import Path

import pytest

import adlib
import module_home
import overlay_folder
import safearea
import words_stage
from formats import zones

CENTRE, Y0, Y1 = 540, 1140, 1222


def word_w(text):
    return 34 * len(text) + 18           # a toy font: 34 px per character + the 9 px margins


def stub_measure(calls=None):
    """Boxes of a centred caption line whose width is the sum of its words (like #capLine)."""
    def measure(items):
        if calls is not None:
            calls.append(len(items))
        out = []
        for g in items:
            w = sum(word_w(x[0]) for x in g["w"])
            out.append([CENTRE - w / 2, Y0, CENTRE + w / 2, Y1])
        return out
    return measure


def group(words, t0=1.0, step=0.3, k=(), c="p", end=None):
    w = [[x, round(t0 + i * step, 3)] for i, x in enumerate(words)]
    return {"w": w, "k": list(k), "c": c, "end": end if end is not None else round(t0 + len(words) * step + 0.4, 3)}


def test_overflow_measures_side_zones_and_flags_full_width_bands():
    assert safearea.overflow([300, Y0, 800, Y1], ["tiktok"]) == (20, False)        # TikTok buttons start at x 780
    assert safearea.overflow([300, Y0, 781, Y1], ["tiktok"]) == (0, False)         # 1 px: inside the tolerance
    assert safearea.overflow([300, Y0, 800, Y1], ["reels", "meta-ads"]) == (0, False)
    assert safearea.overflow([300, 1240, 700, 1300], ["meta-ads"])[1] is True       # bottom band: breaking cannot fix it
    assert safearea.overflow(None, ["tiktok"]) == (0, False)


def test_a_wide_group_is_split_at_the_best_word_boundary():
    # "Tá, mas o que que" (the Pixel R4 group before the manual break): 532 px > TikTok's 480 px
    caps = [group(["Oi,"]), group(["Tá,", "mas", "o", "que", "que"], t0=3.0, k=[3]), group(["aparece"], t0=5.0)]
    calls = []
    plans = safearea.plan_caption_fit(caps, stub_measure(calls), ["tiktok"])
    assert [p["group"] for p in plans] == [1] and plans[0]["fixed"]
    # «Tá, mas|o que que»: as balanced as «Tá, mas o|que que» and earlier; «Tá,|mas o que que» is lopsided
    assert plans[0]["parts"] == [(0, 1), (2, 4)] and plans[0]["px"] == 26
    assert calls == [3, 14]                                 # all groups once, then the sub-ranges of the bad one
    fitted = safearea.apply_caption_fit(caps, plans)
    assert [safearea.caption_text(g) for g in fitted] == ["Oi,", "Tá, mas", "o que que", "aparece"]
    a, b = fitted[1], fitted[2]
    assert a["end"] == b["w"][0][1] and b["end"] == caps[1]["end"]     # no gap, no overlap
    assert a["k"] == [] and b["k"] == [1]                   # the keyword keeps its word
    assert a["c"] == b["c"] == "p"
    assert all(not safearea.overflow(box, ["tiktok"])[0] for box in stub_measure()(fitted))
    timing = {"takes": [{"id": "R4", "out": 2.5, "end": 4.9}]}
    assert safearea.describe(caps, plans, timing) == ["R4: «Tá, mas o que que» (+26 px) -> «Tá, mas|o que que»"]


def test_split_recurses_and_never_merges_groups():
    caps = [group(["computador", "não", "funcionando", "agora"])]
    plans = safearea.plan_caption_fit(caps, stub_measure(), ["tiktok"])
    fitted = safearea.apply_caption_fit(caps, plans)
    assert all(len(g["w"]) <= len(caps[0]["w"]) for g in fitted)
    assert " ".join(safearea.caption_text(g) for g in fitted) == safearea.caption_text(caps[0])
    assert all(not safearea.overflow(box, ["tiktok"])[0] for box in stub_measure()(fitted))
    assert len(fitted) > 1


def test_a_single_word_that_does_not_fit_is_reported_not_fixed():
    caps = [group(["inconstitucionalmente"])]            # 732 px
    plans = safearea.plan_caption_fit(caps, stub_measure(), ["tiktok"])
    assert plans[0]["parts"] == [(0, 0)] and not plans[0]["fixed"]
    assert safearea.apply_caption_fit(caps, plans) == caps
    assert "+82 px" in safearea.describe(caps, plans)[0]          # zones.penetration: the smaller side of the overlap


def test_groups_that_fit_are_untouched_and_need_no_second_measure():
    caps = [group(["Oi,", "tudo", "bem?"])]
    calls = []
    assert safearea.plan_caption_fit(caps, stub_measure(calls), zones.DEFAULT_DESTINATIONS) == []
    assert calls == [1]


def test_advice_runs_only_for_caption_overflows(tmp_path):
    ed = type("E", (), {"data": {}})()
    ui = [{"role": "ui", "unit": "card", "dest": "tiktok", "zone": "left"}]
    assert safearea.caption_advice(ed, tmp_path, ["tiktok"], ui) == []


def test_fitsafe_is_a_boolean_opt_in(tmp_path):
    doc = json.loads((module_home.MODULE_DIR.parent / "skills" / "clipforge-vertical-ad" / "examples" / "irisac-003" / "edit.json").read_text(encoding="utf-8"))
    for value, ok in ((True, True), (False, True), ("yes", False), (None, False), (1, False)):
        doc["captions"] = {**doc.get("captions", {}), "fitSafe": value}
        p = tmp_path / "edit.json"
        p.write_text(json.dumps(doc), encoding="utf-8")
        if ok:
            assert adlib.load_edit(p).data["captions"]["fitSafe"] is value
        else:
            with pytest.raises(ValueError, match="fitSafe"):
                adlib.load_edit(p)


# ---------------------------------------------------------------- capfit.js in the real page

def _browser():
    c = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
         "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"]
    return next((x for x in c if x and Path(x).exists()), None)


real_page = pytest.mark.skipif(
    not shutil.which("node") or _browser() is None
    or not (module_home.MODULE_DIR / "renderer" / "node_modules" / "puppeteer-core").exists(),
    reason="needs node, Chrome/Edge and the renderer's node_modules")


def overlay_workspace(tmp_path, caps, fit=False):
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "pixel",
           "sources": {"A": {"file": "raw.mp4"}}, "fps": 30, "intro": {"seconds": 0.0},
           "variant": "organic", "endCard": "none", "destinations": ["tiktok"],
           "takes": [{"id": "R1", "source": "A", "start": 0.0, "end": 6.0, "text": "x"}],
           "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4"}
    if fit:
        doc["captions"] = {"fitSafe": True}
    (tmp_path / "edit.json").write_text(json.dumps(doc), encoding="utf-8")
    (tmp_path / "timeline.js").write_text("const CONTENT = {hook: [['Teste']]};\nsetup(CONTENT, t => {});\n", encoding="utf-8")
    work = tmp_path / "work"
    work.mkdir()
    module_home.write_js(work / "timing.js", "TIMING", {"fps": 30, "frames": 180, "takes": [{"id": "R1", "out": 0.0, "end": 6.0}],
                                                   "words": {"R1": []}, "glitch": []})
    module_home.write_js(work / "captions.js", "CAPS", caps)
    ed = adlib.load_edit(tmp_path / "edit.json")
    return ed, work


@real_page
def test_capfit_measures_the_real_caption_line(tmp_path):
    caps = [group(["Oi"], t0=0.5), group(["Tá,", "mas", "o", "que", "que", "aparece", "agora"], t0=2.0, k=[5])]
    ed, work = overlay_workspace(tmp_path, caps)
    overlay_folder.stage_overlay(ed, work)
    boxes = safearea.capfit_measure(work / "overlay" / "overlay.html", tmp_path / "scratch")(caps)
    small, wide = boxes
    # centred on x 540 around y 1180 (template #cap), the long group much wider than the short one
    assert abs((small[0] + small[2]) / 2 - 540) < 3 and small[1] < 1180 < small[3]
    assert wide[2] - wide[0] > 3 * (small[2] - small[0])
    assert safearea.overflow(wide, ["tiktok"])[0] > 0 and safearea.overflow(small, ["tiktok"]) == (0, False)
    assert not list((tmp_path / "scratch").iterdir())        # temporary files removed


def words_workspace(tmp_path, caps, **captions):
    ed, work = overlay_workspace(tmp_path, caps)
    ed.data["captions"] = captions
    return ed, work


WIDE = ["Na", "Pixel,", "a", "rede", "fica", "organizada,", "etiquetada", "e", "monitorada"]


@pytest.mark.render
@real_page
@pytest.mark.parametrize("timeline", ["ok", "missing", "broken"])
def test_the_words_stage_warns_about_a_caption_that_leaves_the_frame(tmp_path, timeline):
    ed, work = words_workspace(tmp_path, [group(["Oi"], t0=0.5), group(WIDE, t0=2.0, k=[1])])
    if timeline == "missing":
        (tmp_path / "timeline.js").unlink()
    elif timeline == "broken":
        (tmp_path / "timeline.js").write_text("throw new Error('sem a palavra');", encoding="utf-8")
    lines = words_stage.cut_caption_lines(ed, work)
    assert len(lines) == 2 and lines[0].startswith("! legenda sai da tela: R1, 2.00 a ")
    assert int(lines[0].split("» tem ")[1].split(" px")[0]) > 1500          # the whole line, words outside included
    broken = lines[0].split(" -> «")[1].rstrip("»")
    assert "|" in broken and broken.replace("|", " ") == " ".join(WIDE)
    assert not (work / "overlay").exists() and not list((work / ".build-cache").iterdir())


def test_the_width_check_opens_no_browser_for_short_or_fitted_captions(tmp_path, monkeypatch):
    monkeypatch.setattr(safearea, "capfit_measure", lambda *a, **k: pytest.fail("browser"))
    ed, work = words_workspace(tmp_path, [group(["Uma", "legenda", "curta"], t0=1.0)])
    assert words_stage.cut_caption_lines(ed, work) == []
    module_home.write_js(work / "captions.js", "CAPS", [group(WIDE, t0=2.0)])
    ed.data["captions"] = {"fitSafe": True}
    assert words_stage.cut_caption_lines(ed, work) == []


def test_the_words_stage_never_fails_because_of_the_width(tmp_path, monkeypatch):
    def no_browser(*a, **k):
        raise RuntimeError("sem navegador")
    monkeypatch.setattr(safearea, "capfit_measure", no_browser)
    ed, work = words_workspace(tmp_path, [group(WIDE, t0=2.0)])
    assert words_stage.cut_caption_lines(ed, work) == ["! largura da legenda não medida: sem navegador"]


@real_page
def test_fitsafe_rewrites_only_the_overlay_captions(tmp_path):
    caps = [group(["Tá,", "mas", "o", "que", "que", "aparece", "agora"], t0=2.0, k=[5])]
    ed, work = overlay_workspace(tmp_path, caps, fit=True)
    grouped = (work / "captions.js").read_bytes()
    overlay_folder.stage_overlay(ed, work)
    fitted = safearea.read_caps(work / "overlay" / "captions.js")
    assert len(fitted) > 1 and " ".join(map(safearea.caption_text, fitted)) == safearea.caption_text(caps[0])
    assert (work / "captions.js").read_bytes() == grouped               # the words stage's groups stay
    boxes = safearea.capfit_measure(work / "overlay" / "overlay.html", tmp_path / "scratch")(fitted)
    assert all(safearea.overflow(b, ["tiktok"])[0] == 0 for b in boxes)
    # without the opt-in the overlay keeps the words stage's captions byte for byte
    off = tmp_path / "off"
    off.mkdir()
    ed2, work2 = overlay_workspace(off, caps)
    overlay_folder.stage_overlay(ed2, work2)
    assert (work2 / "overlay" / "captions.js").read_bytes() == (work2 / "captions.js").read_bytes()

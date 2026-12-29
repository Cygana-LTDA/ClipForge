"""Caption placement and style per take (captions.style / takes[].caption, capstyle.py) and the
caption-over-face/neck check of the preview (capface.py).

Cygana «site feito por IA» v002 (08/12/2026): the caption had one position for the whole video,
moving it per take was a hack in timeline.js, and three review rounds went to captions over the
head and the neck."""
import json

import numpy as np
import pytest

import adlib
import capface
import capstyle
import module_home
import overlay_folder
import safearea
from test_caption_fit import group, overlay_workspace, real_page
from media import face

DESTS = ["reels", "meta-ads", "tiktok", "shorts"]


def irisac_doc():
    return json.loads((module_home.MODULE_DIR.parent / "skills" / "clipforge-vertical-ad" / "examples" / "irisac-003" / "edit.json").read_text(encoding="utf-8"))


def load(tmp_path, doc):
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(doc), encoding="utf-8")
    return adlib.load_edit(p)


# ---------------------------------------------------------------- contract

def test_caption_style_is_accepted_in_v1_and_resolved_per_take(tmp_path):
    doc = irisac_doc()
    assert doc["version"] == 1
    doc["captions"] = {**doc.get("captions", {}), "style": {"y": 900, "size": 46, "outline": {"width": 1.5}, "shadow": "strong"}}
    first = doc["takes"][0]["id"]
    doc["takes"][0]["caption"] = {"y": 1205, "outline": "none", "shadow": {"y": 2, "blur": 8}}
    ed = load(tmp_path, doc)
    styles = capstyle.take_styles(ed)
    assert styles[first] == {"y": 1205, "size": 46, "outline": "0px transparent", "shadow": "0px 2px 8px #000000BF"}
    other = ed.takes[1].id
    assert styles[other] == {"y": 900, "size": 46, "outline": "1.5px #000000D9", "shadow": capstyle.SHADOW_PRESETS["strong"]}
    assert capstyle.effective_y(ed, first) == 1205 and capstyle.effective_y(ed, other) == 900


@pytest.mark.parametrize("style, match", [
    ({"y": 59}, r"\.y must"),
    ({"y": 1861}, r"\.y must"),
    ({"y": True}, r"\.y must"),
    ({"size": 1921}, r"\.size must"),
    ({"Y": 900}, "unknown field"),
    ({"outline": {"width": 0}}, r"outline\.width"),
    ({"outline": {"color": "#000000"}}, r"\.outline must"),
    ({"outline": {"width": 2, "color": "black"}}, r"outline\.color"),
    ({"shadow": "heavy"}, r"\.shadow must"),
    ({"shadow": {"blur": 1081}}, r"shadow\.blur"),
    ({"shadow": {"x": 1, "spread": 2}}, "unknown field"),
    (None, "must be an object"),
])
def test_invalid_caption_styles_are_rejected(tmp_path, style, match):
    doc = irisac_doc()
    doc["takes"][0]["caption"] = style
    with pytest.raises(ValueError, match=match):
        load(tmp_path, doc)
    doc = irisac_doc()
    doc["captions"] = {**doc.get("captions", {}), "style": style}
    with pytest.raises(ValueError, match=match):
        load(tmp_path, doc)


def test_caption_on_a_take_without_speech_is_rejected(tmp_path):
    doc = irisac_doc()
    t = doc["takes"][0]
    t["audio"] = "ambient"
    t.pop("text", None)
    t.pop("keywords", None)
    t["caption"] = {"y": 900}
    with pytest.raises(ValueError, match="no `caption`"):
        load(tmp_path, doc)


def test_edit_without_the_fields_has_no_styles(tmp_path):
    ed = load(tmp_path, irisac_doc())
    assert not capstyle.has_styles(ed) and capstyle.take_styles(ed) == {}
    caps = [group(["Oi"], t0=ed.takes[0].out + 0.1)]
    assert capstyle.apply_to_caps(ed, caps) == caps


def test_fitsafe_split_keeps_the_style():
    g = {**group(["um", "dois", "tres"], k=[1]), "s": {"y": 700}}
    assert safearea.subgroup(g, 1, 2)["s"] == {"y": 700}
    assert "s" not in safearea.subgroup(group(["um", "dois"]), 0, 0)


# ---------------------------------------------------------------- the real overlay page

def styled_workspace(tmp_path, caps, caption=None, css=None):
    ed, work = overlay_workspace(tmp_path, caps)
    doc = json.loads((tmp_path / "edit.json").read_text(encoding="utf-8"))
    if caption is not None:
        doc["takes"][0]["caption"] = caption
    if css is not None:
        (tmp_path / "scene.css").write_text(css, encoding="utf-8")
        doc["overlay"]["css"] = "scene.css"
    return load(tmp_path, doc), work


def measured(tmp_path, work):
    caps = safearea.read_caps(work / "overlay" / "captions.js")
    return caps, safearea.capfit_measure(work / "overlay" / "overlay.html", tmp_path / "scratch")(caps)


def centre(box):
    return (box[1] + box[3]) / 2


@real_page
def test_without_the_fields_the_overlay_is_unchanged(tmp_path):
    caps = [group(["Sem", "estilo"], t0=1.0, k=[1])]
    ed, work = styled_workspace(tmp_path, caps)
    overlay_folder.stage_overlay(ed, work)
    for name in ("captions.js", "timing.js"):
        assert (work / "overlay" / name).read_bytes() == (work / name).read_bytes()
    caps2, (box,) = measured(tmp_path, work)
    assert "s" not in caps2[0]
    assert abs(centre(box) - 1180) <= 2                      # template #cap


@real_page
def test_per_take_y_and_size_move_the_probed_caption(tmp_path):
    caps = [group(["Com", "estilo"], t0=1.0, k=[1])]
    ed, work = styled_workspace(tmp_path, caps, caption={"y": 700, "size": 96})
    overlay_folder.stage_overlay(ed, work)
    assert (work / "captions.js").read_bytes() != (work / "overlay" / "captions.js").read_bytes()
    caps2, (box,) = measured(tmp_path, work)
    assert caps2[0]["s"] == {"y": 700, "size": 96}
    assert abs(centre(box) - 700) <= 2
    plain = tmp_path / "plain"
    plain.mkdir()
    ed0, work0 = styled_workspace(plain, caps)
    overlay_folder.stage_overlay(ed0, work0)
    _, (box0,) = measured(plain, work0)
    assert (box[3] - box[1]) > 1.3 * (box0[3] - box0[1])     # 96 px font against the template's 64


@real_page
def test_take_style_beats_an_important_rule_of_scene_css(tmp_path):
    css = "#cap{top:900px !important}\n#capLine{font-size:40px !important}\n"
    caps = [group(["Cena", "importante"], t0=1.0, k=[1])]
    plain = tmp_path / "plain"
    plain.mkdir()
    ed0, work0 = styled_workspace(plain, caps, css=css)
    overlay_folder.stage_overlay(ed0, work0)
    _, (box0,) = measured(plain, work0)
    assert abs(centre(box0) - 900) <= 4                      # the scene's rule applies without the field
    ed, work = styled_workspace(tmp_path, caps, caption={"y": 1300}, css=css)
    overlay_folder.stage_overlay(ed, work)
    _, (box,) = measured(tmp_path, work)
    assert abs(centre(box) - 1300) <= 4


# ---------------------------------------------------------------- capface: face and neck

def skin_frame(face_c=(540, 800), face_wh=(270, 340), neck_w=110, neck_to=1150):
    """A synthetic 360x640 analysis frame (STEP 3): dark wall, dark hair cap, a skin face and neck
    and a cream blouse from the neck down (the blouse passes the Skill's loose skin box, Cr ~135,
    like the Cygana blouse)."""
    s = capface.STEP
    img = np.zeros((capface.H // s, capface.W // s, 3), np.uint8)
    img[:] = (40, 50, 70)
    yy, xx = np.mgrid[0:img.shape[0], 0:img.shape[1]]
    cx, cy, rx, ry = face_c[0] / s, face_c[1] / s, face_wh[0] / 2 / s, face_wh[1] / 2 / s
    hair = ((xx - cx) / (rx * 1.15)) ** 2 + ((yy - (cy - 0.25 * ry)) / (ry * 1.05)) ** 2 <= 1
    img[hair] = (30, 22, 20)
    face = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    img[face] = (220, 170, 140)
    neck = (np.abs(xx - cx) <= neck_w / 2 / s) & (yy >= cy + 0.8 * ry) & (yy < neck_to / s)
    img[neck] = (220, 170, 140)
    img[yy >= neck_to / s] = (235, 225, 200)
    return img


def test_person_boxes_find_face_and_neck_and_ignore_the_blouse():
    p = capface.person_boxes(skin_frame(), seed=(540, 800))
    assert p and p["method"] == "edit"
    x0, y0, x1, y1 = p["face"]
    assert abs((x0 + x1) / 2 - 540) < 25 and 600 < y0 < 660 and 900 < y1 < 1000
    n = p["neck"]
    assert n and 440 < n[0] and n[2] < 640 and 1100 < n[3] <= 1160        # stops where the blouse starts
    # without a seed the most face-like blob is used
    auto = capface.person_boxes(skin_frame())
    assert auto and auto["method"] == "auto" and capface.gap(auto["face"], p["face"]) < 0
    # a seed on the wall (a screen take's global frame.face): no skin near it, auto mode
    assert capface.person_boxes(skin_frame(), seed=(100, 300))["method"] == "auto"


def test_label_and_free_centres():
    m = np.zeros((6, 8), bool)
    m[1:3, 1:3] = True
    m[4:6, 5:8] = True
    lab, n = face.label(m)
    assert n == 2 and len({lab[1, 1], lab[5, 7]}) == 2
    assert capface.safe_band(DESTS) == (288, 1248)
    free = capface.free_centres(300, 60, 540, [[300, 600, 780, 1000], [460, 1000, 620, 1100]], DESTS)
    assert free == [[316, 558], [1142, 1220]]
    assert capface.free_centres(300, 60, 540, [[0, 100, 100, 1900]], DESTS) == [[316, 1220]]   # beside the caption


def fake_edit(tmp_path, face=(540, 800)):
    doc = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "cygana",
           "sources": {"A": {"file": "raw.mp4"}}, "fps": 30, "intro": {"seconds": 0.0},
           "variant": "organic", "endCard": "none",
           "frame": {"scale": 1.0, "cropX": 0, "cropY": 0, "face": list(face)},
           "takes": [{"id": "caveira", "source": "A", "start": 0.0, "end": 2.0, "text": "x", "caption": {"y": 1110}}],
           "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4"}
    return load(tmp_path, doc)


def caption_boxes(y, h=60, w=300, n=60):
    return {f: [540 - w // 2, y - h // 2, 540 + w // 2, y + h // 2] for f in range(n)}


def test_caption_over_the_neck_is_reported_with_a_free_position(tmp_path):
    ed = fake_edit(tmp_path)
    k = ed.takes[0]
    img = skin_frame()
    people = {f: capface.person_boxes(img, capface.explicit_face(ed, k)) for f in (5, 30, 55)}
    e = capface.take_entry(ed, k, caption_boxes(1110), people, DESTS, None)
    assert [c["part"] for c in e["collisions"]] == ["pescoço"] and e["side"] == "below"
    assert not e["infeasible"] and e["suggestY"] is not None
    lines = capface.describe(ed, e, DESTS)
    assert len(lines) == 1 and "sobre o pescoço" in lines[0] and '"caption": {"y": ' in lines[0]
    # at the suggested centre the caption clears the person: no line
    ok = capface.take_entry(ed, k, caption_boxes(e["suggestY"]), people, DESTS, None)
    assert not ok["collisions"] and capface.describe(ed, ok, DESTS) == []


def test_infeasible_position_suggests_a_reframe(tmp_path):
    """Cygana 001 caveira: asked below the neck, but at frame.scale 1.0 the neck runs past the
    bottom of the safe band; above the head still fits, and a reframe makes room below."""
    ed = fake_edit(tmp_path, face=(540, 1000))
    k = ed.takes[0]
    people = {f: {"face": [420, 900, 660, 1180], "head": [350, 760, 730, 1190], "neck": [470, 1180, 610, 1300],
                  "method": "edit"} for f in (5, 30, 55)}
    caps = caption_boxes(1205)
    e = capface.take_entry(ed, k, caps, people, DESTS, (1080, 1920))
    assert e["infeasible"] and e["side"] == "below"
    assert e["suggestY"] is not None and e["suggestY"] < 760                  # above the head is the fallback
    below = [o for o in e["reframe"] if o["side"] == "below"]
    assert below and e["reframe"][0]["side"] == "below"                       # the requested side first
    o = below[0]
    assert o["frame"]["scale"] > 1.0 and o["captionY"] <= 1248 - 30 + 2
    lines = capface.describe(ed, e, DESTS)
    assert "inviável" in lines[0] and any("reenquadre com takes[].frame" in ln for ln in lines)
    # without the plate size (source not found) the report still says it is infeasible
    e2 = capface.take_entry(ed, k, caps, people, DESTS, None)
    assert e2["infeasible"] and e2["reframe"] == []
    assert "nenhum reenquadramento" in capface.describe(ed, e2, DESTS)[-1]


def test_check_without_inputs_does_not_raise(tmp_path):
    ed = fake_edit(tmp_path)
    r = capface.check(ed, tmp_path, None, DESTS)
    assert r["checked"] is False and r["lines"] == []
    r = capface.check(ed, tmp_path, {"rects": {}}, DESTS)
    assert r["checked"] is False and "base.mp4" in r["reason"]


def test_preview_draws_the_measured_band_and_the_person_per_frame():
    import preview
    from test_preview import MASK, TIMING
    entries = [{"frame": 78, "t": 2.6, "reason": "a"}, {"frame": 604, "t": 20.133, "reason": "b"}]
    seg = preview.segment_of(TIMING, 78)
    people = {78: {"head": [300, 500, 780, 1000], "neck": [460, 1000, 620, 1100]}}
    marks = preview.frame_marks(entries, TIMING, {seg: (700, 60)}, people)
    assert [k for k, _ in marks[0]] == ["caption", "head", "neck"]
    f = preview.build_filter(entries, 30, TIMING, True, font=None, mask=MASK, marks=marks)
    assert "drawbox=x=0:y=660:w=1080:h=80:color=cyan@0.9:t=5:enable='eq(n,0)'" in f
    assert "color=magenta@0.9:t=5:enable='eq(n,0)'" in f and "color=orange@0.9:t=5:enable='eq(n,0)'" in f
    assert "y=1120" not in f                                    # no fixed band at y 1180
    assert "magenta = cabeca" in f


@pytest.mark.skipif(not __import__("shutil").which("ffmpeg"), reason="ffmpeg not on PATH")
def test_check_reads_base_mp4_and_reports_the_neck(tmp_path):
    import subprocess
    ed = fake_edit(tmp_path)
    big = np.repeat(np.repeat(skin_frame(), capface.STEP, axis=0), capface.STEP, axis=1)
    work = tmp_path / "work"
    work.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920", "-r", "30",
                    "-i", "-", "-vf", "loop=59:1:0", "-frames:v", "60", "-c:v", "libx264", "-qp", "0", "-pix_fmt", "yuv444p",
                    str(work / "base.mp4")], input=big.tobytes(), check=True)
    rects = {"rects": {str(f): [["cap", "caption", *b, "texto", "h"]] for f, b in caption_boxes(1110).items()}}
    r = capface.check(ed, work, rects, DESTS)
    assert r["checked"] and len(r["takes"]) == 1
    e = r["takes"][0]
    assert e["method"] == "edit" and [c["part"] for c in e["collisions"]] == ["pescoço"]
    assert r["lines"] and r["lines"][0].startswith("legenda × rosto: caveira (legenda em y 1110): sobre o pescoço")
    assert capface.caption_bands(ed, rects) == {"caveira": (1110, 60)}


def test_a_word_rounded_before_the_cut_keeps_its_own_take():
    # Real Pixel, 09/12: R8 had caption.y 980 and R9 none; R9 starts at frame 523 (17.4333 s) and
    # its first word reads 17.43 in captions.js, so the group of R9 got R8's style.
    from types import SimpleNamespace as NS
    r8 = NS(id="R8", out=445 / 30, out_end=523 / 30, caption={"y": 980})
    r9 = NS(id="R9", out=523 / 30, out_end=571 / 30, caption=None)
    ed = NS(fps=30, takes=[r8, r9], data={"captions": {}})
    assert capstyle.take_at(ed, 17.43).id == "R9"
    assert capstyle.take_at(ed, 17.40).id == "R8"            # a frame before the cut is still R8
    caps = [{"w": [["Chamado", 15.75]], "end": 16.37}, {"w": [["A", 17.43]], "end": 19.03}]
    assert [g.get("s") for g in capstyle.apply_to_caps(ed, caps)] == [{"y": 980}, None]


@real_page
def test_frames_after_a_styled_take_sign_like_an_unstyled_render(tmp_path):
    # Real Pixel, 09/12: after R8's styled caption, removeProperty left style="" on #cap and every
    # later frame got a new signature, so a caption fix re-rendered 210 frames instead of R8's 78.
    import subprocess
    sigs = {}
    for name, s in (("styled", {"y": 700}), ("plain", None)):
        caps = [group(["Um", "dois"], t0=0.5), group(["Três"], t0=2.0)]
        root = tmp_path / name
        root.mkdir()
        ed, work = overlay_workspace(root, caps)
        overlay_folder.stage_overlay(ed, work)
        if s:
            caps[0]["s"] = s
        module_home.write_js(work / "overlay" / "captions.js", "CAPS", caps)
        out = root / "sigs.json"
        subprocess.run(["node", str(module_home.MODULE_DIR / "renderer" / "frames.js"), str(work / "overlay" / "overlay.html"),
                        str(root / "ov"), "--fps", "30", "--frames", "90", "--probe-only", "--sigs", str(out)],
                       check=True, capture_output=True)
        sigs[name] = json.loads(out.read_text(encoding="utf-8"))["sigs"]
    assert sigs["styled"]["20"] != sigs["plain"]["20"]                       # the styled group itself
    after = [f for f in range(50, 90) if sigs["styled"][str(f)] != sigs["plain"][str(f)]]
    assert after == []

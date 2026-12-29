"""Contract fields of 2026-12-02: variant (ad | organic) and endCard "none", destinations, grade
as an object, hooks[] (alternative openings), and how build.py uses them. Media tests use a
small synthetic source and skip without FFmpeg."""
import json
import shutil
import subprocess

import numpy as np
import pytest

import ad_grade
import ad_sound
import ad_timing
import adlib
import base_stage
import build
import module_home
import overlay_folder
import plate_filters
import speech
import take_speech
from media import media_cache

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg not on PATH")


def _doc(**over):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "t", "brand": "irisac", "source": "raw.mp4",
         "fps": 30, "intro": {"seconds": 0.5}, "endCard": {"seconds": 1.0},
         "takes": [{"id": "R1", "start": 0.2, "end": 1.0, "text": "Quem responde"},
                   {"id": "R2", "start": 1.0, "end": 1.8, "text": "no sábado"}],
         "overlay": {"timeline": "timeline.js"}, "cover": {"at": 0.2, "output": "out/capa.png"}, "output": "out/003 - T.mp4"}
    d.update(over)
    return d


def _load(tmp_path, doc, hook=None):
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    return adlib.load_edit(p, hook=hook)


# ------------------------------------------------------------------ variant / end card

def test_ad_is_the_default_and_keeps_its_end_card(tmp_path):
    ed = _load(tmp_path, _doc())
    assert (ed.variant, ed.end_card_mode, ed.end_frames) == ("ad", "card", 30)
    assert ed.destinations == ("reels", "meta-ads", "tiktok", "shorts")


def test_organic_defaults_to_two_seconds_and_none_ends_on_the_last_take(tmp_path):
    d = _doc(variant="organic")
    del d["endCard"]
    assert _load(tmp_path, d).end_frames == 60
    for variant in ("organic", "ad"):                  # an ad without the card says so
        ed = _load(tmp_path, _doc(variant=variant, endCard="none"))
        assert (ed.variant, ed.end_card_mode, ed.end_frames) == (variant, "none", 0)
        assert ed.end_card == ed.total == ed.takes[-1].out_end
        assert adlib.resolve(ed, "end") == ed.total


@pytest.mark.parametrize("over,msg", [
    ({"variant": "organic", "endCard": {"seconds": 0}}, "more than 0 and up to 60"),
    ({"variant": "organic", "endCard": {"seconds": 61}}, "more than 0 and up to 60"),
    ({"endCard": "off"}, "endCard must be"),
    ({"variant": "reel"}, "variant must be"),
    ({"endCard": {"secs": 3}}, "endCard must be"),
    ({"destinations": ["reels", "kwai"]}, "unknown destination"),
    ({"destinations": []}, "non-empty list"),
    ({"destinations": ["reels", "reels"]}, "repeated"),
])
def test_invalid_variant_end_card_and_destinations(tmp_path, over, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, _doc(**over))


@pytest.mark.parametrize("seconds", [0.8, 2.0, 5.0])
def test_an_organic_end_card_has_the_length_the_style_asks(tmp_path, seconds):
    assert _load(tmp_path, _doc(variant="organic", endCard={"seconds": seconds})).end_frames == round(seconds * 30)


def test_ads_still_require_the_end_card(tmp_path):
    d = _doc()
    del d["endCard"]
    with pytest.raises(ValueError, match="needs endCard"):
        _load(tmp_path, d)


# ------------------------------------------------------------------ grade

def test_grade_preset_strings_render_the_historical_filters():
    assert ad_grade.grade_filter("lotus-dark") == ad_grade.GRADES["lotus-dark"]
    assert ad_grade.grade_filter(None) == ad_grade.GRADES["lotus-dark"]
    assert ad_grade.grade_filter({"preset": "neutral"}) == ad_grade.GRADES["neutral"]
    assert ad_grade.grade_filter({"preset": "lotus-dark", "contrast": 1.0, "exposure": 0}) == ad_grade.GRADES["lotus-dark"]


def test_grade_object_adds_filters_after_the_preset_in_order():
    f = ad_grade.grade_filter({"preset": "neutral", "vignette": 0.75, "saturation": 0.9, "contrast": 1.1,
                               "tint": 20, "temperature": 50, "exposure": 0.5})
    assert f == (ad_grade.GRADES["neutral"] + ",exposure=exposure=0.5,colortemperature=temperature=5000,"
                 "colorchannelmixer=gg=0.9800,eq=contrast=1.1:saturation=0.9,vignette=angle=0.7854")


@pytest.mark.parametrize("g,msg", [
    ("teal", "grade must be one of"), ({"preset": "teal"}, "grade.preset"), ({"exposure": 3}, r"grade.exposure"),
    ({"lut": "x.cube"}, "unknown field"), ({"saturation": True}, "grade.saturation"), (5, "preset name or an object"),
])
def test_invalid_grades_are_rejected(tmp_path, g, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, _doc(grade=g))


def test_take_filter_uses_the_grade_object(tmp_path):
    ed = _load(tmp_path, _doc(grade={"preset": "lotus-dark", "exposure": -0.3}))
    vf = plate_filters.take_video_filter(ed, ed.takes[0], tonemap=False)
    assert ad_grade.GRADES["lotus-dark"] + ",exposure=exposure=-0.3,unsharp" in vf


def _mean_rgb(vf: str) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=0x8a7a6a:s=64x64:r=1", "-frames:v", "1",
                        "-vf", f"format=yuv420p,{vf},format=rgb24", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(64, 64, 3).astype(float).mean(axis=(0, 1))


@needs_ffmpeg
@pytest.mark.parametrize("key,value,check", [
    ("exposure", 0.7, lambda a, b: b.mean() > a.mean() + 10),
    ("exposure", -0.7, lambda a, b: b.mean() < a.mean() - 10),
    ("temperature", 60, lambda a, b: (b[0] - b[2]) > (a[0] - a[2]) + 5),     # warmer: more red than blue
    ("temperature", -60, lambda a, b: (b[0] - b[2]) < (a[0] - a[2]) - 5),
    ("tint", 60, lambda a, b: b[1] < a[1] - 2),                              # magenta: less green
    ("saturation", 0.0, lambda a, b: np.ptp(b) < 6),
])
def test_grade_adjustments_move_the_picture_the_documented_way(key, value, check):
    base = _mean_rgb(ad_grade.grade_filter({"preset": "neutral"}))
    moved = _mean_rgb(ad_grade.grade_filter({"preset": "neutral", key: value}))
    assert check(base, moved), (base, moved)


# ------------------------------------------------------------------ hooks

HOOK = {"id": "resultado", "title": [["Zero", "*recados"], ["perdidos"]],
        "takes": [{"id": "R1", "start": 2.0, "end": 3.2, "text": "Outro gancho"}]}


def test_hook_version_replaces_the_opening_and_suffixes_outputs(tmp_path):
    main = _load(tmp_path, _doc(hooks=[HOOK, {"id": "B", "title": [["Só", "*título"]]}]))
    assert main.hook is None and main.hook_ids == ("resultado", "B")
    assert main.data["output"] == "out/003 - T.mp4"
    h = _load(tmp_path, _doc(hooks=[HOOK]), hook="resultado")
    assert h.hook == {"id": "resultado", "title": HOOK["title"]}
    assert [k.id for k in h.takes] == ["R1", "R2"] and h.takes[0].start == 2.0 and h.takes[0].text == "Outro gancho"
    assert h.takes[1].start == main.takes[1].start                    # the body is the main one
    assert h.data["output"] == "out/003 - T - resultado.mp4" and h.data["cover"]["output"] == "out/capa - resultado.png"
    assert "hooks" not in h.data
    assert _load(tmp_path, _doc(hooks=[HOOK]), hook="main").hook is None


def test_hook_intro_cover_and_output_overrides(tmp_path):
    hook = {"id": "C", "intro": {"seconds": 1.5}, "cover": {"at": 0.4, "output": "x/c.png"}, "output": "x/v.mp4"}
    h = _load(tmp_path, _doc(hooks=[hook]), hook="C")
    assert h.intro == 1.5 and h.takes[0].out == 1.5
    assert h.data["cover"] == {"at": 0.4, "output": "x/c.png"} and h.data["output"] == "x/v.mp4"


@pytest.mark.parametrize("hooks,msg", [
    ([{"id": "main", "title": [["a"]]}], "not be main"),
    ([{"id": "B"}], "changes nothing"),
    ([{"id": "B", "title": [["a"]]}, {"id": "B", "title": [["b"]]}], "repeated"),
    ([{"id": "B", "music": {}}], "unknown field"),
    ([{"id": "B", "title": ["a"]}], "list of lines"),
    ([{"id": "B", "takes": [{"id": "R2", "start": 1, "end": 2}]}], "opening takes in order"),
    ([{"id": "B", "takes": [{"id": "R1", "start": 1, "end": 2}, {"id": "R2", "start": 2, "end": 3}]}], "at least one body take"),
    ([{"id": "B", "takes": [{"id": "R1", "start": 3, "end": 2}]}], "hook B: take R1: end must be after start"),
    ([{"id": "B", "title": [["a"]], "output": "x.mov"}], "output must be a .mp4"),
    ([], "1 to 10"),
])
def test_invalid_hooks_fail_on_every_load(tmp_path, hooks, msg):
    with pytest.raises(ValueError, match=msg):
        _load(tmp_path, _doc(hooks=hooks))


def test_unknown_hook_is_an_error(tmp_path):
    with pytest.raises(KeyError):
        _load(tmp_path, _doc(hooks=[HOOK]), hook="nope")


def test_suffixed_keeps_the_folder_text():
    assert adlib.suffixed("Clips/X/003 - T.mp4", "B") == "Clips/X/003 - T - B.mp4"
    assert adlib.suffixed("C:\\Clips\\003.mp4", "B") == "C:\\Clips\\003 - B.mp4"


def test_select_versions(tmp_path):
    ed = _load(tmp_path, _doc(hooks=[HOOK, {"id": "B", "title": [["x"]]}]))
    assert build.select_versions(ed, None) == ["main", "resultado", "B"]
    assert build.select_versions(ed, "B,main") == ["main", "B"]
    with pytest.raises(SystemExit):
        build.select_versions(ed, "C")


def _overlay(tmp_path, ed):
    work = tmp_path / "work"
    work.mkdir(exist_ok=True)
    for f in ("timing.js", "captions.js"):
        (work / f).write_text("window.X = {};\n", encoding="utf-8")
    (tmp_path / "timeline.js").write_text("// timeline\n", encoding="utf-8")
    overlay_folder.stage_overlay(ed, work)
    return (work / "overlay" / "hook.js").read_text(encoding="utf-8")


def test_stage_overlay_writes_hook_js(tmp_path):
    js = _overlay(tmp_path, _load(tmp_path, _doc(hooks=[HOOK]), hook="resultado"))
    assert json.loads(js.split("=", 1)[1].rstrip().rstrip(";")) == {"id": "resultado", "title": HOOK["title"]}
    js = _overlay(tmp_path, _load(tmp_path, _doc()))
    assert json.loads(js.split("=", 1)[1].rstrip().rstrip(";")) == {"id": None, "title": None}


def test_whisper_words_are_cached_per_take(tmp_path, monkeypatch):
    src = tmp_path / "raw.mp4"
    src.write_bytes(b"x")
    ed = _load(tmp_path, _doc())
    calls = []
    monkeypatch.setattr(speech, "transcribe", lambda a, hot, lang: calls.append(1) or [{"text": "Quem", "start": 0.0, "end": 0.2, "p": 1.0}])
    k = ed.takes[0]
    w1 = take_speech.cached_transcription(k, None, "", "pt", tmp_path / "cache")
    w2 = take_speech.cached_transcription(k, None, "", "pt", tmp_path / "cache")
    assert w1 == w2 and len(calls) == 1
    take_speech.cached_transcription(k, None, "IRISAC", "pt", tmp_path / "cache")     # other hotwords: new entry
    assert len(calls) == 2
    src.write_bytes(b"changed raw")                                            # a changed raw file invalidates
    take_speech.cached_transcription(k, None, "", "pt", tmp_path / "cache")
    assert len(calls) == 3


# ------------------------------------------------------------------ end card "none" with real FFmpeg

@needs_ffmpeg
def test_base_and_audio_without_end_card(tmp_path):
    src = tmp_path / "raw.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=2.5",
                    "-f", "lavfi", "-i", "sine=f=330:r=48000:d=2.5", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "35",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(src)], check=True)
    ed = _load(tmp_path, _doc(variant="organic", endCard="none", frame={"scale": 1.0, "cropX": 0, "cropY": 0, "face": [540, 960]},
                              intro={"seconds": 0.5, "videoLead": 0.1}))
    work = tmp_path / "work"
    work.mkdir()
    cache = tmp_path / "cache"
    base_stage.stage_base(ed, work, cache)                       # raises unless base.mp4 has total_frames
    # plates go to the shared cache (media_cache.root()); the per-folder cache is only read
    assert len(list((media_cache.root() / "plates").rglob("*.mp4"))) == 2 and not list(cache.glob("plate-*.mp4"))
    first = (work / "v_R1.mp4").stat().st_size
    base_stage.stage_base(ed, work, cache)                       # second run: plates come from the cache
    assert (work / "v_R1.mp4").stat().st_size == first
    for k in ed.takes:
        k.words = [{"text": "x", "start": k.out, "end": k.out + 0.1}]
    (work / "timing.js").write_text("window.TIMING = " + json.dumps({"words": {k.id: [["x", k.out, k.out + 0.1]] for k in ed.takes}}) + ";",
                                    encoding="utf-8")
    ad_sound.stage_audio(ed, work)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(work / "mix.wav")],
                               capture_output=True, text=True, check=True).stdout)
    assert abs(dur - ed.total) < 0.03


def test_build_main_runs_each_version_in_its_own_folder(tmp_path, monkeypatch):
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(_doc(hooks=[HOOK, {"id": "B", "title": [["x"]]}]), ensure_ascii=False), encoding="utf-8")
    (tmp_path / "timeline.js").write_text("// timeline\n", encoding="utf-8")
    work = tmp_path / "work"
    for d in (work, work / "hooks" / "B"):
        d.mkdir(parents=True, exist_ok=True)
        for f in ("timing.js", "captions.js"):
            (d / f).write_text("window.X = {};\n", encoding="utf-8")
    monkeypatch.setattr("sys.argv", ["build.py", str(p), "--work", str(work), "--stages", "overlay", "--hook", "main,B"])
    build.main()
    assert '"id": null' in (work / "overlay" / "hook.js").read_text(encoding="utf-8")
    assert '"id": "B"' in (work / "hooks" / "B" / "overlay" / "hook.js").read_text(encoding="utf-8")
    assert not (work / "hooks" / "resultado").exists()
    monkeypatch.setattr("sys.argv", ["build.py", str(p), "--work", str(work), "--stages", "compose", "--output", "x.mp4"])
    with pytest.raises(SystemExit, match="single version"):
        build.main()


# ------------------------------------------------------------------ safe layout (template)

def test_safe_layout_only_when_the_edit_declares_covering_destinations(tmp_path):
    # approved edits have no `destinations`: historical layout (timing.js unchanged)
    assert ad_timing.layout_keys(_load(tmp_path, _doc())) == {}
    assert ad_timing.layout_keys(_load(tmp_path, _doc(destinations=["reels"]))) == {}
    for dest in (["meta-ads"], ["tiktok"], ["reels", "shorts"], ["reels", "meta-ads", "tiktok", "shorts"]):
        assert ad_timing.layout_keys(_load(tmp_path, _doc(destinations=dest))) == {"safeLayout": True}
    # hook versions keep the edit's destinations
    doc = _doc(destinations=["tiktok"], hooks=[{"id": "B", "title": [["Outro"]]}])
    assert ad_timing.layout_keys(_load(tmp_path, doc, hook="B")) == {"safeLayout": True}


def test_template_safe_layout_rules_stay_inside_the_common_area():
    tpl = module_home.MODULE_DIR / "template"
    html = (tpl / "overlay.html").read_text(encoding="utf-8")
    eng = (tpl / "engine.js").read_text(encoding="utf-8")
    assert "body.safe-layout #hook{top:305px !important}" in html            # >= 288 (Shorts top)
    assert "body.safe-layout #logoFlash{left:130px !important}" in html      # >= 120 (TikTok side)
    assert "left:300px !important;right:300px !important" in html            # end sub-line x 300-780
    assert "TIMING.safeLayout" in eng and "END_BTN_Y = SAFE_LAYOUT ? 978 : 1112" in eng

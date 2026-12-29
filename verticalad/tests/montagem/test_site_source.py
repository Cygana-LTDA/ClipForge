"""sources.<id>.kind "site" (2026-12-10, Cygana react batch, item 7 of the site theme): a page the
build records scrolling with renderer/site.cjs, cached by spec in the media cache, handed to the
overlay as its page (Scenes.page, pageAt) and kept out of the colour comparison like a screen.

Validation runs everywhere; the recording uses the local fixture (file://, no network) and skips
without Node, ffmpeg, Chrome/Edge or the renderer's node_modules."""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import adlib
import layer_plan
import module_home
import overlay_folder
import pagetext
import review
import site_source
from media import media_cache, media_tools

MODULE = module_home.MODULE_DIR
FIXTURE = MODULE / "tests" / "fixtures" / "site" / "index.html"


def _browser():
    c = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
         "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
         "/usr/bin/google-chrome", "/usr/bin/chromium"]
    return next((p for p in c if p and Path(p).exists()), None)


needs_browser = [
    pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH"),
    pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not on PATH"),
    pytest.mark.skipif(not (MODULE / "renderer" / "node_modules" / "puppeteer-core").exists(), reason="renderer node_modules missing"),
    pytest.mark.skipif(_browser() is None, reason="Chrome/Edge not found"),
]


@pytest.fixture(autouse=True)
def cache_root(tmp_path):
    media_cache.set_root(tmp_path / "cache")
    yield tmp_path / "cache"
    media_cache.set_root(None)


SITE = {"kind": "site", "url": "mock/index.html", "scroll": [{"t": 0, "y": 0}, {"t": 1.5, "y": "#sobre"}],
        "targets": [{"name": "cta", "selector": ".cta"}]}


def _edit(tmp_path, site=None, takes=None, **top):
    mock = tmp_path / "mock"
    mock.mkdir(exist_ok=True)
    shutil.copy2(FIXTURE, mock / "index.html")
    d = {"schema": "clipforge.vertical-ad-edit", "version": 2, "title": "t", "brand": "cygana", "overlay": {"timeline": "t.js"}, "fps": 30,
         "intro": {"seconds": 0.5}, "variant": "organic", "endCard": {"seconds": 1.5},
         "sources": {"C": {"file": "c.mov"}, "W": site if site is not None else dict(SITE)},
         "takes": takes or [{"id": "S0", "source": "C", "start": 0.0, "end": 1.0, "text": "olha esse site", "picture": {"source": "W", "start": 0.2}},
                            {"id": "S1", "source": "C", "start": 1.0, "end": 1.5, "text": "viu"}],
         "cover": {"at": 0.0, "output": "out/capa.png"}, "output": "out/001 - T.mp4", **top}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


def test_site_source_is_read_with_its_spec_and_a_cached_video(tmp_path, cache_root):
    ed = adlib.load_edit(_edit(tmp_path))
    w = ed.sources["W"]
    assert w.kind == "site" and w.tonemap == "off"
    assert w.file == w.site["url"] == (tmp_path / "mock" / "index.html").resolve().as_uri()
    assert w.site == {"url": w.file, "viewport": "mobile", "scroll": SITE["scroll"], "targets": SITE["targets"]}
    assert w.path.parent == cache_root / "site" and w.path.suffix == ".mp4"
    assert ed.take("S0").video_path == w.path and ed.take("S0").video_tonemap == "off"
    assert (ed.sources["C"].kind, ed.sources["C"].site) == ("camera", None)     # raw files unchanged
    assert w.kind_declared and ed.is_screen(ed.take("S0")) and not ed.is_screen(ed.take("S1"))
    # the cache name follows what decides the pixels: same spec, same file; another key, another file
    assert adlib.load_edit(_edit(tmp_path)).sources["W"].path == w.path
    other = dict(SITE, scroll=[{"t": 0, "y": 0}, {"t": 2, "y": "bottom"}])
    assert adlib.load_edit(_edit(tmp_path, site=other)).sources["W"].path != w.path
    web = dict(SITE, url="https://example.com/", still=True)
    assert adlib.load_edit(_edit(tmp_path, site=web)).sources["W"].site["still"] is True


@pytest.mark.parametrize("site,msg", [
    ({**SITE, "kind": "panel"}, "kind must be one of camera, screen, site"),
    ({**SITE, "kind": None}, "kind must be one of camera, screen, site"),
    ({**SITE, "kind": "camera"}, "unknown field(s) scroll, targets, url"),
    ({**SITE, "file": "x.mp4"}, "unknown field(s) file"),
    ({**SITE, "tonemap": "off"}, "unknown field(s) tonemap"),
    ({k: v for k, v in SITE.items() if k != "url"}, ".url must be"),
    ({**SITE, "url": "ftp://x"}, "http(s):// or file://"),
    ({**SITE, "url": "mock/index.php"}, ".html file"),
    ({**SITE, "viewport": "desktop"}, "viewport must be one of mobile"),
    ({**SITE, "scroll": []}, "scroll must be a list"),
    ({**SITE, "scroll": [{"t": 0}]}, "exactly one of y"),
    ({**SITE, "scroll": [{"t": 0, "y": 0, "text": "a"}]}, "exactly one of y"),
    ({**SITE, "scroll": [{"t": 1, "y": 0}, {"t": 1, "y": 9}]}, "after the previous key"),
    ({**SITE, "scroll": [{"t": -1, "y": 0}]}, ".t must be seconds"),
    ({**SITE, "scroll": [{"t": 0, "y": ""}]}, ".y must be px"),
    ({**SITE, "scroll": [{"t": 0, "y": None}]}, ".y must be px"),
    ({**SITE, "scroll": [{"t": 0, "y": 0, "ease": 1}]}, "unknown field(s) ease"),
    ({**SITE, "targets": [{"name": "a", "selector": ".a"}, {"name": "a", "text": "b"}]}, "is repeated"),
    ({**SITE, "targets": [{"name": "a"}]}, "exactly one non-empty selector or text"),
    ({**SITE, "targets": [{"name": "a b", "selector": ".a"}]}, ".name must match"),
    ({**SITE, "still": "yes"}, "still must be true or false"),
])
def test_invalid_site_sources_are_rejected(tmp_path, site, msg):
    with pytest.raises(ValueError) as e:
        adlib.load_edit(_edit(tmp_path, site=site))
    assert msg in str(e.value), str(e.value)


def test_a_take_cannot_cut_its_sound_from_a_site(tmp_path):
    takes = [{"id": "S0", "source": "W", "start": 0.0, "end": 1.0, "audio": "mute"}]
    with pytest.raises(ValueError, match="is a site"):
        adlib.load_edit(_edit(tmp_path, takes=takes))


def test_recording_covers_the_takes_and_the_last_key(tmp_path):
    ed = adlib.load_edit(_edit(tmp_path))
    spec = site_source.site_spec(ed, "W")
    assert spec["duration"] == 3.0 and spec["fps"] == 30 and spec["overwrite"] is True      # last key 1.5 + 1 s
    assert spec["out"] == ed.sources["W"].path.name and spec["targets"] == SITE["targets"]
    long = [{"id": "S0", "source": "C", "start": 0.0, "end": 1.0, "picture": {"source": "W", "start": 4.2}, "audio": "mute"}]
    assert site_source.site_spec(adlib.load_edit(_edit(tmp_path, takes=long)), "W")["duration"] == 6.0     # 5.2 + 0.5 s
    ramp = [{"id": "S0", "source": "C", "start": 0.0, "end": 1.0, "audio": "mute",
             "picture": {"source": "W", "start": 0.0, "end": 7.0, "speed": 7}}]
    assert site_source.site_spec(adlib.load_edit(_edit(tmp_path, takes=ramp)), "W")["duration"] == 8.0


LAYERED = [{"id": "S0", "source": "C", "start": 0.0, "end": 1.0, "text": "olha esse site",
            "layers": [{"source": "W", "start": 4.0, "scale": 0.5, "x": 40, "y": 900}]}]


def test_site_as_a_layer_is_recorded_for_the_layer_span(tmp_path):
    ed = adlib.load_edit(_edit(tmp_path, takes=LAYERED))
    assert site_source.site_uses(ed, "W") and not ed.is_screen(ed.take("S0"))      # the take still shows the camera
    assert site_source.site_needed_seconds(ed, "W") == pytest.approx(5.0)
    assert site_source.site_spec(ed, "W")["duration"] == 6.0                        # 4.0 + 1 s of take + 0.5 s, ceil
    plain = [{"id": "S0", "source": "C", "start": 0.0, "end": 1.0, "text": "a"}]
    assert not site_source.site_uses(adlib.load_edit(_edit(tmp_path, takes=plain)), "W")


def test_plan_says_a_site_is_still_to_record(tmp_path):
    ed = adlib.load_edit(_edit(tmp_path))
    assert site_source.site_status(ed) == [{"source": "W", "status": "record", "file": str(ed.sources["W"].path),
                                            "why": "rolagem ainda não gravada"}]
    plain = [{"id": "S0", "source": "C", "start": 0.0, "end": 1.0, "text": "a"}]
    assert site_source.site_status(adlib.load_edit(_edit(tmp_path, takes=plain))) == []


def test_colour_review_treats_site_takes_as_screens(tmp_path, monkeypatch):
    ed = adlib.load_edit(_edit(tmp_path))
    seen = {}

    def fake(src, takes, fps, source, kinds=None):
        seen["ids"], seen["kinds"] = [t["id"] for t in takes], kinds
        return {"source": source, "takes": [], "median": None, "white": None, "cast": None, "screenTakes": ["S0"]}

    monkeypatch.setattr(review.qc, "color_report", fake)
    timing = {"takes": [{"id": "S0", "out": 0.5, "end": 1.5}, {"id": "S1", "out": 1.5, "end": 2.0}]}
    report = {"warnings": []}
    review.check_color(ed, tmp_path, tmp_path / "v.mp4", timing, report)
    # a site is a screen (adlib.SCREEN_KINDS): the same path as "kind": "screen", out of medians and flags
    assert seen["ids"] == ["S0", "S1"] and seen["kinds"] == {"S0": "screen"}


def test_edits_without_site_sources_keep_their_colour_report(tmp_path, monkeypatch):
    takes = [{"id": "S0", "source": "C", "start": 0.0, "end": 1.0, "text": "a"}]
    ed = adlib.load_edit(_edit(tmp_path, takes=takes))
    out = {"source": "x", "takes": [], "median": None, "white": None, "cast": None}
    monkeypatch.setattr(review.qc, "color_report", lambda *a: dict(out))
    report = {"warnings": []}
    review.check_color(ed, tmp_path, tmp_path / "v.mp4", {"takes": [{"id": "S0", "out": 0.5, "end": 1.5}]}, report)
    assert report["color"] == out


def test_a_site_asks_for_the_renderer_modules_before_recording(tmp_path, monkeypatch):
    """Worktrees have no node_modules: renderer_ready points `node site.cjs` at the main checkout's."""
    ed = adlib.load_edit(_edit(tmp_path))
    asked = []
    monkeypatch.setattr(module_home, "renderer_ready", lambda r: asked.append(r.name) or False)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("node ran without its modules"))
    with pytest.raises(RuntimeError, match="sources.W: faltam os módulos .* npm install"):
        site_source.ensure_sites(ed)
    assert asked == ["renderer"]


def test_the_review_reads_a_page_recorded_in_the_old_cache_folder(tmp_path, monkeypatch):
    media_cache.set_root(None)
    monkeypatch.delenv(media_cache.ENV, raising=False)
    monkeypatch.setattr(media_cache, "DEFAULT_DIR", tmp_path / "home")
    monkeypatch.setattr(media_cache, "legacy_checkouts", lambda: [tmp_path / "principal"])
    monkeypatch.setattr(media_cache, "_legacy", None)
    ed = adlib.load_edit(_edit(tmp_path))
    old = tmp_path / "principal" / media_cache.LEGACY_SUBDIR / "site"
    old.mkdir(parents=True)
    (old / (ed.sources["W"].path.stem + ".scroll.json")).write_text('{"schema": "clipforge.site-scroll"}', encoding="utf-8")
    monkeypatch.setattr(media_cache, "_legacy", None)
    assert pagetext.load_pages(ed)["W"] == {"schema": "clipforge.site-scroll"}
    assert not (tmp_path / "home" / "site").exists()                     # only read


@pytest.mark.render
@needs_browser[0]
@needs_browser[1]
@needs_browser[2]
@needs_browser[3]
def test_build_records_the_site_once_and_hands_its_page_to_the_overlay(tmp_path, cache_root):
    fps = 10                                      # the recording costs per frame; nothing here depends on the rate
    ed = adlib.load_edit(_edit(tmp_path, fps=fps))
    w = ed.sources["W"]
    with pytest.raises(FileNotFoundError, match="run the build"):
        pagetext.load_pages(ed)
    site_source.ensure_sites(ed)
    sj = w.path.with_name(w.path.stem + ".scroll.json")
    doc = json.loads(sj.read_text(encoding="utf-8"))
    assert doc["frames"] == 3 * fps and doc["url"] == w.file and "cta" in doc["targets"]
    assert not list(w.path.parent.glob("*.part"))
    probe = media_tools.probe_source(str(w.path))
    assert (probe["width"], probe["height"]) == (1080, 1920)
    stamp = (w.path.stat().st_mtime_ns, sj.stat().st_mtime_ns)
    site_source.ensure_sites(adlib.load_edit(_edit(tmp_path, fps=fps)))                 # unchanged: not recorded again
    assert (w.path.stat().st_mtime_ns, sj.stat().st_mtime_ns) == stamp
    assert [x["status"] for x in site_source.site_status(ed)] == ["reuse"]      # build.py --plan agrees
    longer = [{**t, "end": 4.0} if t["id"] == "S0" else {**t, "start": 4.0, "end": 4.5}
              for t in json.loads((tmp_path / "edit.json").read_text(encoding="utf-8"))["takes"]]
    assert site_source.site_status(adlib.load_edit(_edit(tmp_path, fps=fps, takes=longer)))[0]["why"] == "spec ou duração mudou"
    (tmp_path / "mock" / "index.html").write_text(FIXTURE.read_text(encoding="utf-8") + "<!-- x -->", encoding="utf-8")
    assert site_source.site_status(ed)[0]["why"] == "arquivo local da página mudou"
    shutil.copy2(FIXTURE, tmp_path / "mock" / "index.html")
    # the page reaches the overlay under the source id, with no overlay.data entry
    ov = tmp_path / "ov"
    shutil.copytree(MODULE / "template", ov)
    overlay_folder.stage_overlay_data(ed, ov)
    text = (ov / "data.js").read_text(encoding="utf-8")
    data = json.loads(text.split("window.DATA = ", 1)[1].split(";\nwindow.DATA_TAKES", 1)[0])
    assert list(data) == ["W"] and data["W"]["specHash"] == doc["specHash"]
    assert '"S0"' in text and '"S1"' not in text.split("window.DATA_TAKES", 1)[1]
    # the same recording works as a takes[].layers source: the plate composes the cached video
    led = adlib.load_edit(_edit(tmp_path, fps=fps, takes=[{**LAYERED[0], "layers": [{"source": "W", "start": 0.5, "scale": 0.5, "x": 40, "y": 900}]}]))
    k = led.take("S0")
    plan = layer_plan.LayerPlan(led, k, 0, k.layers[0], k.frames, 0, 1)
    assert plan.size == (1080, 1920) and plan.shown == (540, 960)
    assert plan.resolve() == {"<layer0.source>": str(led.sources["W"].path)}

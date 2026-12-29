"""Site tools of the Skill (renderer/site.cjs, scripts/plate.py), brought in from the Cygana react
batch of 07/12/2026 (frente B items 2, 3, 5 and 9; general note item 4).

The page is a local fixture (tests/fixtures/site/index.html, file://, no network) with what made
those sites hard to measure: a sticky 80 px header, a block revealed on scroll from translateY(28px)
that hides again off screen, an element with an infinite animation, a lazy image and a fixed button.
The browser tests skip when Node, Chrome/Edge or the renderer's node_modules are missing."""
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

import plate
from media import media_tools

MODULE = Path(__file__).resolve().parents[2]
SITE_JS = MODULE / "renderer" / "site.cjs"
FIXTURE = MODULE / "tests" / "fixtures" / "site" / "index.html"


def _browser():
    c = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
         "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
         "/usr/bin/google-chrome", "/usr/bin/chromium"]
    return next((p for p in c if p and Path(p).exists()), None)


needs_node = pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH")
needs_ffmpeg = pytest.mark.skipif(not (shutil.which("ffmpeg") and shutil.which("ffprobe")), reason="ffmpeg not on PATH")
needs_browser = [
    needs_node, needs_ffmpeg,
    pytest.mark.skipif(not (MODULE / "renderer" / "node_modules" / "puppeteer-core").exists(), reason="renderer node_modules missing"),
    pytest.mark.skipif(_browser() is None, reason="Chrome/Edge not found"),
]


def _skip_without_browser():
    for m in needs_browser:
        if m.args[0]:
            pytest.skip(m.kwargs["reason"])


def _site(*args, check=True, timeout=180):
    r = subprocess.run(["node", str(SITE_JS), *map(str, args)], capture_output=True, text=True, encoding="utf-8", timeout=timeout)
    if check and r.returncode != 0:
        raise AssertionError(f"site.cjs {args[0]} exited {r.returncode}\n{r.stdout}\n{r.stderr}")
    return r


def _page_copy(tmp_path) -> Path:
    d = tmp_path / "mock"
    d.mkdir(exist_ok=True)
    p = d / "index.html"
    shutil.copy2(FIXTURE, p)
    return p


def _spec(tmp_path, page: Path, name="a", **extra) -> Path:
    spec = {"url": page.as_uri(), "out": f"{name}.mp4", "duration": 1.0, "fps": 10,
            "scroll": [{"t": 0, "y": 0}, {"t": 0.5, "y": "#contato"}, {"t": 0.9, "text": "Simulação"}],
            "targets": [{"name": "cta", "selector": ".cta"}, {"name": "sobre", "text": "Sobre nós"}]}
    spec.update(extra)
    f = tmp_path / f"{name}.json"
    f.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return f


def _frames(mp4: Path) -> int:
    r = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries",
                        "stream=nb_read_frames", "-of", "csv=p=0", str(mp4)], capture_output=True, text=True, check=True)
    return media_tools.probe_count(r.stdout)


def test_probe_count_reads_the_trailing_comma_of_ffprobe_9():
    assert media_tools.probe_count("96\n") == media_tools.probe_count("96,\n") == 96
    with pytest.raises(ValueError):
        media_tools.probe_count("N/A\n")


# ------------------------------------------------------------------ map: the page measured still

def test_map_measures_the_still_page_with_header_and_targets(tmp_path, common_chrome):
    _skip_without_browser()
    out = tmp_path / "map.json"
    r = _site("map", FIXTURE.as_uri(), "--text-rects", "--select", ".cta", "--find", "Sobre nós", "--out", out)
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["still"] is True
    assert doc["height"] == 2180 and doc["max"] == 1540
    # the sticky header is reported (the overlay must keep below it), the fixed button too
    assert doc["header"]["height"] == 80
    assert any(f["el"] == "div.whats" and f["position"] == "fixed" for f in doc["fixed"])
    assert "cabeçalho fixo: 80 px" in r.stderr
    # the revealed block is measured where it shows (780), not 28 px down where it waits off screen
    heads = {h["text"]: h["y"] for h in doc["heads"]}
    assert heads["Sobre nós"] == 780 and heads["Contato"] == 1320
    assert doc["targets"][".cta"]["box"] == [40, 1400, 280, 48]
    assert doc["targets"]["Sobre nós"]["box"][1] == 780
    # text lines in page px (padding 3), pinned ones (header, fixed button) in screen px
    assert any(abs(y - 777) <= 3 and x == 37 for x, y, w, h in doc["text"]), doc["text"]
    assert not any(abs(y - 805) <= 3 and x == 37 for x, y, w, h in doc["text"])
    assert any(y < 80 for x, y, w, h in doc["textFixed"])
    assert any(x > 280 and y > 560 for x, y, w, h in doc["textFixed"])
    assert not any(y < 80 for x, y, w, h in doc["text"]), "the sticky header must not count as page text"


# ------------------------------------------------------------------ scroll: video + scroll.json

@pytest.mark.render
def test_scroll_writes_the_video_and_the_scroll_json(tmp_path):
    _skip_without_browser()
    page = _page_copy(tmp_path)
    spec = _spec(tmp_path, page)
    r = _site("scroll", spec)
    mp4, sj = tmp_path / "a.mp4", tmp_path / "a.scroll.json"
    assert mp4.is_file() and sj.is_file() and not (tmp_path / "a.mp4.part").exists()
    assert _frames(mp4) == 10
    doc = json.loads(sj.read_text(encoding="utf-8"))
    assert doc["schema"] == "clipforge.site-scroll" and doc["version"] == 1
    assert doc["fps"] == 10 and doc["frames"] == 10 and len(doc["scroll"]) == 10
    assert doc["viewport"] == {"name": "mobile", "width": 360, "height": 640, "scale": 3}
    # selector and text keys resolved to px: #contato (1280) 70 px below the top, the footer text past the end
    assert doc["keys"] == [{"t": 0, "y": 0}, {"t": 0.5, "y": 1210}, {"t": 0.9, "y": 1540}]
    assert doc["scroll"][0] == 0 and doc["scroll"][5] == 1210 and doc["scroll"][-1] == 1540
    assert all(a <= b for a, b in zip(doc["scroll"], doc["scroll"][1:]))
    assert doc["header"]["height"] == 80 and doc["bottom"] == 1540
    assert doc["targets"]["cta"]["box"] == [40, 1400, 280, 48]
    assert doc["targets"]["sobre"]["box"][1] == 780
    assert doc["text"] and doc["textFixed"]
    assert str(page) in doc["files"]
    assert doc["video"]["bytes"] == mp4.stat().st_size
    assert "rolagens: 1 gravada(s), 0 inalterada(s)" in r.stdout


@pytest.mark.render
def test_scroll_redoes_only_what_changed(tmp_path):
    _skip_without_browser()
    page = _page_copy(tmp_path)
    a = _spec(tmp_path, page, "a", overwrite=True, fps=2)
    b = _spec(tmp_path, page, "b", overwrite=True, fps=2, scroll=[{"t": 0, "y": 300}])
    _site("scroll", a, b)
    stamp = {n: (tmp_path / f"{n}.mp4").stat().st_mtime_ns for n in "ab"}
    # nothing changed: both kept
    r = _site("scroll", a, b)
    assert "rolagens: 0 gravada(s), 2 inalterada(s)" in r.stdout
    assert all((tmp_path / f"{n}.mp4").stat().st_mtime_ns == stamp[n] for n in "ab")
    # one spec changed: only that one is recorded again
    b.write_text(b.read_text(encoding="utf-8").replace('"y": 300', '"y": 320'), encoding="utf-8")
    r = _site("scroll", a, b)
    assert "rolagens: 1 gravada(s), 1 inalterada(s)" in r.stdout
    assert (tmp_path / "a.mp4").stat().st_mtime_ns == stamp["a"]
    assert json.loads((tmp_path / "b.scroll.json").read_text(encoding="utf-8"))["scroll"][0] == 320
    # the local page changed: every spec of that page is recorded again
    page.write_text(page.read_text(encoding="utf-8").replace("Pão quente", "Pão fresco"), encoding="utf-8")
    r = _site("scroll", a, b)
    assert "rolagens: 2 gravada(s), 0 inalterada(s)" in r.stdout


@pytest.mark.render
def test_scroll_refuses_to_replace_a_changed_video_without_overwrite(tmp_path, common_chrome):
    _skip_without_browser()
    page = _page_copy(tmp_path)
    a = _spec(tmp_path, page, fps=2)
    _site("scroll", a)
    a.write_text(a.read_text(encoding="utf-8").replace('"duration": 1.0', '"duration": 0.8'), encoding="utf-8")
    r = _site("scroll", a, check=False)
    assert r.returncode == 2 and "já existe" in r.stderr


@needs_node
def test_scroll_waits_for_a_part_in_progress(tmp_path):
    out = tmp_path / "a.mp4"
    out.write_bytes(b"old")
    (tmp_path / "a.mp4.part").write_bytes(b"")
    t0 = time.monotonic()
    r = _site("wait", out, "--timeout", "1", check=False)
    assert r.returncode == 3 and "timeout" in r.stderr
    assert time.monotonic() - t0 < 30
    (tmp_path / "a.mp4.part").unlink()
    assert _site("wait", out, "--timeout", "1").returncode == 0
    # a spec whose output is being written by another process is refused, never written twice
    page = _page_copy(tmp_path)
    (tmp_path / "a.mp4.part").write_bytes(b"")
    r = _site("scroll", _spec(tmp_path, page, overwrite=True), check=False)
    assert r.returncode == 2 and "being written" in r.stderr


@needs_node
@pytest.mark.parametrize("bad, msg", [
    ({"zoom": 2}, "unknown field"),
    ({"scroll": [{"t": 0, "y": 0, "text": "x"}]}, "exactly one of y or text"),
    ({"scroll": [{"t": 0, "y": 0}], "keys": [{"t": 0, "y": 0}]}, "scroll or keys"),
    ({"out": "a.mov"}, ".mp4"),
    ({"duration": 0}, "duration"),
    ({"viewport": "desktop"}, "viewport"),
    ({"targets": [{"name": "a", "selector": ".x", "text": "y"}]}, "exactly one of selector or text"),
])
def test_scroll_spec_errors(tmp_path, bad, msg):
    spec = {"url": "file:///x.html", "out": "a.mp4", "duration": 1, "scroll": [{"t": 0, "y": 0}]}
    spec.update(bad)
    f = tmp_path / "s.json"
    f.write_text(json.dumps(spec), encoding="utf-8")
    r = _site("hash", f, check=False)
    assert r.returncode == 1 and msg in r.stderr


@needs_node
def test_spec_hash_ignores_out_and_overwrite_and_reads_old_keys(tmp_path):
    base = {"url": "file:///x.html", "out": "a.mp4", "duration": 1, "keys": [{"t": 0, "y": 0}]}
    hashes = []
    for extra in ({}, {"out": "b.mp4", "overwrite": True}, {"settle": 900}):
        f = tmp_path / "s.json"
        f.write_text(json.dumps({**base, **extra}), encoding="utf-8")
        hashes.append(_site("hash", f).stdout.strip())
    assert hashes[0] == hashes[1] != hashes[2]


# ------------------------------------------------------------------ plate.py

def _lavfi(out: Path, src: str, frames: int, extra: list[str] | None = None) -> Path:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", src, *(extra or []), "-frames:v", str(frames),
                    "-pix_fmt", "yuv420p", str(out)], check=True)
    return out


def _matte(tmp_path, frames=12) -> Path:
    m = tmp_path / "matte"
    m.mkdir()
    _lavfi(m / "fgr.mp4", "testsrc2=s=1080x1920:r=30", frames)
    _lavfi(m / "pha.mp4", "color=c=white:s=1080x1920:r=30", frames)
    raw = tmp_path / "raw.mov"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x240:r=30", "-f", "lavfi", "-i",
                    "sine=f=440:sample_rate=48000", "-t", "2", "-c:a", "pcm_s16le", str(raw)], check=True)
    (m / "matte.json").write_text(json.dumps({"source": str(raw), "start": 0.5, "end": 0.5 + frames / 30, "frames": frames}),
                                  encoding="utf-8")
    return m


@needs_ffmpeg
def test_plate_writes_atomically_and_records_the_scroll(tmp_path):
    m = _matte(tmp_path)
    site = _lavfi(tmp_path / "s.mp4", "color=c=navy:s=1080x1920:r=30", 12)
    (tmp_path / "s.scroll.json").write_text("{}", encoding="utf-8")
    out = tmp_path / "plates" / "p.mov"
    assert plate.main(["--matte", str(m), "--site", str(site), "--out", str(out)]) == 0
    assert out.is_file() and not plate.part_of(out).exists()
    assert _frames(out) == 12
    info = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert info["frames"] == 12 and info["siteScroll"] == str((tmp_path / "s.scroll.json").resolve())
    # never overwritten without --overwrite
    assert plate.main(["--matte", str(m), "--site", str(site), "--out", str(out)]) == 2
    assert plate.main(["--matte", str(m), "--site", str(site), "--out", str(tmp_path / "p.mp4")]) == 2


@needs_ffmpeg
def test_plate_waits_for_inputs_being_written(tmp_path):
    m = _matte(tmp_path)
    site = _lavfi(tmp_path / "s.mp4", "color=c=navy:s=1080x1920:r=30", 12)
    plate.part_of(site).write_bytes(b"")
    out = tmp_path / "p.mov"
    # still being written: refused right away, or after --wait runs out
    assert plate.main(["--matte", str(m), "--site", str(site), "--out", str(out)]) == 1
    assert plate.main(["--matte", str(m), "--site", str(site), "--out", str(out), "--wait", "1"]) == 3
    assert not out.exists() and not plate.part_of(out).exists()


def test_wait_ready_returns_when_the_part_goes_away(tmp_path):
    f = tmp_path / "x.mp4"
    f.write_bytes(b"x")
    plate.part_of(f).write_bytes(b"")
    polls = []

    def fake_sleep(_):
        polls.append(1)
        plate.part_of(f).unlink()

    orig = plate.time.sleep
    plate.time.sleep = fake_sleep
    try:
        plate.wait_ready([f], timeout=60, log=lambda *_: None)
    finally:
        plate.time.sleep = orig
    assert polls == [1]
    with pytest.raises(TimeoutError, match="não ficou pronto"):
        plate.wait_ready([tmp_path / "nada.mp4"], timeout=0, log=lambda *_: None)

"""Cover with a cut-out person over a background, photos from the iPhone and a low face (2026-12-10).

Cygana react «site feito por IA» (07/12): the cover of Parte 1 needed the HEIC photo decoded by hand, a
one-off matte_still.py and an FFmpeg composition over the bakery site (4 rounds to keep the logo off the
site's text); the cover of Parte 2 had the face low in the frame and took 3 tries of `offset` and
`textTop` to keep it off the title (frente A item 8, frente B item 8)."""
import json
import os
import re
import shutil
import subprocess
import sys

import numpy as np
import pytest

import cover_frames
import module_home
from media import matte
from media import media_tools

COVER = module_home.MODULE_DIR / "covers" / "cover.js"
PUPPETEER = module_home.MODULE_DIR / "renderer" / "node_modules" / "puppeteer-core"
BROWSERS = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
            "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
            "/usr/bin/google-chrome", "/usr/bin/chromium"]
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")
needs_browser = pytest.mark.skipif(shutil.which("node") is None or not PUPPETEER.exists()
                                   or not any(b and os.path.exists(b) for b in BROWSERS),
                                   reason="needs node, renderer/node_modules and Chrome or Edge")


def _image(path, color="red", size="1080x1920", extra=()):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={color}:s={size}", "-frames:v", "1",
                    *extra, str(path)], check=True)
    return path


def _cover(tmp_path, entry, guias=False):
    capa = tmp_path / "capa.json"
    capa.write_text(json.dumps({"brand": "cygana", **entry}, ensure_ascii=False), encoding="utf-8")
    env = {**os.environ, "CLIPFORGE_PYTHON": sys.executable}
    r = subprocess.run(["node", str(COVER), str(capa), *(["--guias"] if guias else [])], capture_output=True,
                       text=True, encoding="utf-8", env=env, timeout=180)
    assert r.returncode == 0, r.stderr
    return r


def _jpeg(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(1920, 1080, 3).astype(float)


BASE = {"id": "capa", "logo": "logo-vertical.svg", "lines": ["Site feito", "por *IA*?"], "out": "capa.jpg"}


def test_cover_reads_the_same_brands_folder_as_the_scripts():
    """The folder of the brand kits is written once per language; whoever moves it changes the two together."""
    line = re.search(r"^const BRANDS = path\.join\(ROOT, ([^)]+)\);", COVER.read_text(encoding="utf-8"), re.M)
    assert line, "covers/cover.js: const BRANDS changed its form"
    parts = re.findall(r"'([^']+)'", line.group(1))
    assert module_home.MODULE_DIR.parent.joinpath(*parts) == module_home.BRANDS_DIR


# ------------------------------------------------------------------ cover_frames.py with photos

@needs_ffmpeg
@pytest.mark.parametrize("ext,extra", [(".png", ()), (".avif", ("-c:v", "libaom-av1", "-still-picture", "1"))])
def test_cover_frames_decodes_a_photo_at_full_size(tmp_path, ext, extra):
    # an iPhone HEIC is a HEIF tile grid; the same no-filter decode (matte.still_png) reads AVIF and PNG.
    # The real IMG_0244 (2268x4032, 512 px tiles) was checked by hand with FFmpeg 9.1: a -vf on it fails.
    photo = _image(tmp_path / f"IMG_0244{ext}", "blue", "300x400", extra)
    out = tmp_path / "work"
    assert cover_frames.main([str(photo), "--out", str(out)]) == 0
    png = out / "IMG_0244.png"
    p = media_tools.probe_source(str(png))
    assert (p["width"], p["height"]) == (300, 400)
    assert cover_frames.main([str(photo), "--out", str(out), "--pick", "1.0"]) == 2       # never overwrites
    assert matte.is_still("x.HEIC") and matte.is_still("x.heif") and not matte.is_still("x.MOV")


# ------------------------------------------------------------------ cover.js

@pytest.mark.render
@needs_ffmpeg
@needs_browser
def test_background_shows_where_a_free_face_target_uncovers_the_canvas(tmp_path):
    _image(tmp_path / "foto.tif", "red")                  # a format Chrome cannot draw: decoded to PNG first
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x00FF00:s=1080x1920:d=1",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(tmp_path / "site.mp4")], check=True)
    entry = {**BASE, "image": "foto.tif", "face": [540, 1500], "zoom": 1.0, "faceFree": True,
             "background": "site.mp4", "bgAt": 0.5, "bgOffset": [0, 100]}
    r = _cover(tmp_path, entry)
    img = _jpeg(tmp_path / "capa.jpg")
    # the face goes to y 760: the photo (1920 tall) ends at 1180 and fades over its last 200 px
    top = img[500:560, 200:880].reshape(-1, 3).mean(0)
    low = img[1240:1280, 200:880].reshape(-1, 3).mean(0)
    assert top[0] > 120 and top[1] < 60                     # the red photo
    assert low[1] - low[0] > 8                              # the green site under it (darkened by the shade)
    html = (tmp_path / "work" / "capa.html").read_text(encoding="utf-8")
    assert ".bg { position: absolute; left: 0px; top: 100px;" in html and "mask-image" in html
    assert "rosto cai sob o título" not in r.stderr
    # without faceFree the photo is still clamped to cover the canvas, as before
    plain = {**BASE, "image": "foto.tif", "face": [540, 1500], "zoom": 1.0, "out": "plain.jpg"}
    _cover(tmp_path, plain)
    low = _jpeg(tmp_path / "plain.jpg")[1240:1280, 200:880].reshape(-1, 3).mean(0)
    assert low[0] > low[1] and "mask-image" not in (tmp_path / "work" / "capa.html").read_text(encoding="utf-8")


@pytest.mark.render
@needs_ffmpeg
@needs_browser
def test_text_top_auto_moves_the_title_off_a_low_face(tmp_path):
    _image(tmp_path / "foto.png", "gray")
    low_face = {**BASE, "image": "foto.png", "face": [540, 1250], "zoom": 1.0}
    r = _cover(tmp_path, {**low_face, "out": "fixo.jpg"})
    assert "rosto cai sob o título" in r.stderr and "texto y 1110" in r.stdout      # reported, not moved
    r = _cover(tmp_path, {**low_face, "textTop": "auto", "out": "auto.jpg"})
    assert "texto subiu" in r.stdout and "rosto cai sob o título" not in r.stderr
    y0, y1 = (int(v) for v in r.stdout.split("texto y ")[1].split(" ")[0].split("–"))
    face_top = 1250 - 0.16 * 1080
    assert y1 <= face_top - 40 + 1 and y0 >= 262 + 74 + 30 - 1
    # a face that is not under the title keeps the default position
    r = _cover(tmp_path, {**BASE, "image": "foto.png", "face": [540, 760], "zoom": 1.0, "textTop": "auto", "out": "alto.jpg"})
    assert "texto y 1110" in r.stdout and "subiu" not in r.stdout


def _real_model():
    try:
        return matte.find_model()
    except matte.ModelMissing:
        return None


@pytest.mark.render
@needs_ffmpeg
@needs_browser
@pytest.mark.skipif(_real_model() is None, reason="modelo RVM ausente (CLIPFORGE_RVM_MODEL ou ~/.cache/clipforge/rvm)")
def test_cutout_runs_matte_still_and_draws_over_the_background(tmp_path):
    photo = tmp_path / "foto.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x305070:s=540x960", "-vf",
                    "drawbox=x=170:y=200:w=200:h=760:color=0xE0C0A0:t=fill", "-frames:v", "1", str(photo)], check=True)
    _image(tmp_path / "fundo.png", "0x00FF00")
    _cover(tmp_path, {**BASE, "image": "foto.png", "face": [270, 300], "zoom": 1.0, "cutout": {"levels": [120, 235]},
                      "background": "fundo.png"})
    cut = tmp_path / "work" / "capa-recorte.png"
    p = media_tools.probe_source(str(cut))
    assert p["width"] == 1080 and (tmp_path / "capa.jpg").is_file()


# ------------------------------------------------------------------ the look capa.json may choose (covers/look.js)

LOOK = r"""
const { look } = require(process.argv[1]);
const [c, cfg] = JSON.parse(process.argv[2]);
const pick = f => { try { return f(); } catch (e) { return { error: e.message }; } };
console.log(JSON.stringify([pick(() => look({})), pick(() => look(c, cfg)),
  ...[{ title: { colour: '#FFFFFF' } }, { pillInk: 'white' }, { shade: { top: 2 } }, { textArea: { left: 600, right: 500 } }, { title: null }]
    .map(bad => pick(() => look(bad)).error || null)]));
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_a_cover_keeps_the_approved_look_until_capa_json_chooses():
    chosen = {"title": {"color": "#1C1B2E", "size": 60, "case": "lower", "shadow": "none"}, "backgroundColor": "#F6F1E7",
              "shade": {"bottom": 0.5, "top": 0}, "edge": "none", "textArea": {"left": 70, "align": "left"}}
    r = subprocess.run(["node", "-e", LOOK, str(COVER.with_name("look.js")), json.dumps([chosen, {"pillInk": "#101010", "edge": "#FF0000"}])],
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    assert r.returncode == 0, r.stderr
    plain, own, *errors = json.loads(r.stdout)
    # the page of the covers approved until 24/12/2026, as it was written
    assert plain["title"] == "color: #fff; font-weight: 800; font-size: 124px; line-height: 1.12; letter-spacing: -1px;"
    assert (plain["left"], plain["right"], plain["width"], plain["size"], plain["minSize"], plain["align"]) == (140, 140, 800, 124, 80, "center")
    assert (plain["paper"], plain["pillInk"], plain["titleShadow"]) == ("#0A0A0A", "#fff", "0 6px 28px rgba(0,0,0,.65)")
    assert "to top, #0A0A0A 0, rgba(10,10,10,.97) 420px, rgba(10,10,10,.80) 700px" in plain["shade"]
    assert (own["paper"], own["pillInk"], own["edge"], own["width"], own["minSize"]) == ("#F6F1E7", "#101010", "none", 870, 60)
    assert "text-transform: lowercase" in own["title"] and "rgba(246,241,231,0) 0" in own["shade"] and "rgba(246,241,231,0.5) 0" in own["shade"]
    assert len(errors) == 5 and all(errors)

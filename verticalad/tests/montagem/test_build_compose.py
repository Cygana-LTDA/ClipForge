"""build.py: compose (overlay pixel-format normalization, stems, output overrides), per-video
colours and per-video scene injection. Media tests need ffmpeg/ffprobe on PATH; everything is
written under pytest's tmp_path."""
import json
import shutil
import struct
import subprocess
import zlib
from pathlib import Path

import numpy as np
import pytest

import ad_files
import ad_sound
import adlib
import build

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                reason="ffmpeg/ffprobe not on PATH")

W = H = 96
FPS = 30
INTRO_F, TAKE_F, END_F = 6, 12, 6            # 0.2 s + 0.4 s + 0.2 s = 24 frames
TOTAL_F = INTRO_F + TAKE_F + END_F
BASE_LEVEL = 128
MARK = 32                                    # marker square size (top-left corner)


def png_bytes(pixels: np.ndarray) -> bytes:
    """Minimal PNG encoder: (H, W, 3) uint8 -> colour type 2 (rgb24), (H, W, 4) -> type 6 (rgba),
    the two formats Chrome's screenshots produce."""
    h, w, c = pixels.shape
    ctype = {3: 2, 4: 6}[c]
    rows = np.zeros((h, w * c + 1), np.uint8)          # the 0 in front of each row: no filter
    rows[:, 1:] = pixels.reshape(h, -1)

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    return (build.PNG_SIGNATURE + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, ctype, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(rows.tobytes(), 1)) + chunk(b"IEND", b""))


def write_png(path: Path, pixels: np.ndarray) -> None:
    path.write_bytes(png_bytes(pixels))


def level(i: int) -> int:
    return 48 + 8 * i                        # distinct marker level per frame: a 1-frame shift is visible


def opaque(i: int) -> bool:
    # intro and end card fully opaque (Chrome -> rgb24), takes partly transparent (-> rgba)
    return i < INTRO_F or i >= INTRO_F + TAKE_F


def make_overlay(ov: Path) -> None:
    ov.mkdir(parents=True)
    for i in range(TOTAL_F):
        if opaque(i):
            px = np.full((H, W, 3), level(i), np.uint8)
        else:
            px = np.zeros((H, W, 4), np.uint8)
            px[:MARK, :MARK] = (level(i), level(i), level(i), 255)
        write_png(ov / f"o_{i:04d}.png", px)


def make_workspace(tmp: Path) -> tuple[adlib.Edit, Path]:
    work = tmp / "work"
    work.mkdir()
    edit = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "t", "brand": "irisac",
            "source": "none.mov", "fps": FPS, "frame": {}, "intro": {"seconds": INTRO_F / FPS},
            "takes": [{"id": "R1", "start": 1.0, "end": 1.0 + TAKE_F / FPS, "text": "a b"}],
            "endCard": {"seconds": END_F / FPS}, "overlay": {"timeline": "timeline.js"},
            "cover": {"at": 0.4, "output": "never/used.png"}, "output": "never/used.mp4"}
    (tmp / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    ed = adlib.load_edit(tmp / "edit.json")
    assert ed.total_frames == TOTAL_F
    adlib.write_js(work / "timing.js", "TIMING", {"words": {"R1": [["a", 0.25, 0.4], ["b", 0.4, 0.6]]}, "glitch": []})
    # like the real plate: black under the intro and the end card, picture (flat grey) under the take,
    # so an overlay frame lost at a format switch shows up as a black frame
    g = f"0x{BASE_LEVEL:02x}{BASE_LEVEL:02x}{BASE_LEVEL:02x}"
    seg = lambda c, n: f"color=c={c}:s={W}x{H}:r={FPS},trim=end_frame={n}"
    adlib.run(["ffmpeg", "-v", "error", "-y", "-filter_complex",
               f"{seg('black', INTRO_F)}[a];{seg(g, TAKE_F)}[b];{seg('black', END_F)}[c];[a][b][c]concat=n=3:v=1:a=0,format=yuv420p[v]",
               "-map", "[v]", "-c:v", "libx264", "-crf", "12", str(work / "base.mp4")])
    assert ad_files.count_frames(work / "base.mp4") == TOTAL_F
    adlib.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:r=48000",
               "-t", f"{ed.total:.4f}", "-ac", "2", "-c:a", "pcm_s16le", str(work / "mix.wav")])
    make_overlay(work / "ov")
    return ed, work


def decode_rgb(path: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, H, W, 3).astype(float)


def probe(path: Path) -> dict:
    return adlib.ffprobe_json(str(path))


def test_png_format_reads_ihdr(tmp_path):
    write_png(tmp_path / "a.png", np.zeros((4, 4, 3), np.uint8))
    write_png(tmp_path / "b.png", np.zeros((4, 4, 4), np.uint8))
    assert build.png_format(tmp_path / "a.png") == (8, 2)
    assert build.png_format(tmp_path / "b.png") == (8, 6)
    (tmp_path / "c.png").write_bytes(b"not a png at all, just bytes")
    with pytest.raises(ValueError):
        build.png_format(tmp_path / "c.png")


def test_normalize_keeps_uniform_rgba_sequence(tmp_path):
    ov = tmp_path / "ov"; ov.mkdir()
    for i in range(3):
        write_png(ov / f"o_{i:04d}.png", np.zeros((8, 8, 4), np.uint8))
    assert build.normalize_overlay_frames(ov, tmp_path / "ov_rgba") == ov
    assert not (tmp_path / "ov_rgba").exists()


def test_compose_mixed_rgb24_rgba_sequence_has_no_black_frame_and_no_delay(tmp_path):
    ed, work = make_workspace(tmp_path)
    before = {f.name: f.read_bytes() for f in (work / "ov").iterdir()}
    out, cover = tmp_path / "deliv" / "out.mp4", tmp_path / "deliv" / "capa.png"
    build.stage_compose(ed, work, False, output=str(out), cover_output=str(cover))

    frames = decode_rgb(out)
    assert len(frames) == TOTAL_F
    for i, fr in enumerate(frames):
        assert fr.mean() > 30, f"frame {i} is black"
        mark = fr[8:MARK - 8, 8:MARK - 8].mean()
        assert abs(mark - level(i)) < 3.5, f"frame {i}: overlay level {mark:.1f}, expected {level(i)} (overlay shifted?)"
        if not opaque(i):
            assert abs(fr[W // 2 + 16:, H // 2 + 16:].mean() - BASE_LEVEL) < 3.5, f"frame {i}: base not visible"

    # the renderer's folder is untouched; the normalized copy is all rgba
    assert {f.name: f.read_bytes() for f in (work / "ov").iterdir()} == before
    assert {build.png_format(f) for f in (work / "ov_rgba").iterdir()} == {(8, 6)}


def test_compose_writes_stems_and_remuxes_delivery(tmp_path):
    ed, work = make_workspace(tmp_path)
    out, cover = tmp_path / "deliv" / "out.mp4", tmp_path / "deliv" / "capa.png"
    build.stage_compose(ed, work, False, output=str(out), cover_output=str(cover))

    video = work / "stems" / "video.mp4"
    vs = probe(video)["streams"]
    assert [s["codec_type"] for s in vs] == ["video"]
    assert vs[0]["color_primaries"] == "bt709" and vs[0]["color_transfer"] == "bt709"
    assert ad_files.count_frames(video) == TOTAL_F

    os_ = probe(out)["streams"]
    v = next(s for s in os_ if s["codec_type"] == "video")
    a = next(s for s in os_ if s["codec_type"] == "audio")
    assert a["codec_name"] == "aac" and a["sample_rate"] == "48000"
    assert v["color_primaries"] == "bt709"
    assert ad_files.count_frames(out) == TOTAL_F
    # the delivered picture is the stems bitstream copied, not re-encoded
    pk = lambda p: subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "packet=size",
                                   "-of", "csv=p=0", str(p)], capture_output=True, text=True, check=True).stdout
    assert pk(out) == pk(video)

    st = json.loads((work / "stems" / "stems.json").read_text(encoding="utf-8"))
    assert st["schema"] == "clipforge.vertical-ad-stems" and st["version"] == 1
    assert (st["video"], st["voice"], st["sfx"]) == ("stems/video.mp4", "voice.wav", "sfx.wav")
    assert (st["fps"], st["frames"], st["total"]) == (FPS, TOTAL_F, round(ed.total, 4))
    assert st["mix"] == ad_sound.MIX_DEFAULTS
    assert Path(st["output"]) == out.resolve()
    assert st["createdAt"].endswith("Z")
    assert cover.is_file()

    # the overrides are protected like edit.json outputs
    with pytest.raises(FileExistsError):
        build.stage_compose(ed, work, False, output=str(out), cover_output=str(cover))
    build.stage_compose(ed, work, True, output=str(out), cover_output=str(cover))


def _seed_previous_render(work: Path, out: Path | None = None) -> dict:
    """Stand-ins for a previous good render: stems/video.mp4, stems.json and, optionally, the delivery."""
    (work / "stems").mkdir(exist_ok=True)
    files = {work / "stems" / "video.mp4": b"previous stems video", work / "stems" / "stems.json": b'{"previous": true}'}
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        files[out] = b"previous delivery"
    for f, b in files.items():
        f.write_bytes(b)
    return files


def _assert_untouched(files: dict, work: Path, out: Path) -> None:
    for f, b in files.items():
        assert f.read_bytes() == b, f"{f.name} was replaced by a failed compose"
    if out not in files:
        assert not out.exists(), "a failed compose left a delivery behind"
    assert sorted(p.name for p in (work / "stems").iterdir()) == ["stems.json", "video.mp4"], "temp files left in stems/"
    assert sorted(p.name for p in out.parent.iterdir()) == sorted(f.name for f in files if f.parent == out.parent)


def _count_frames_off_by_one(match):
    real = ad_files.count_frames

    def fake(path):
        n = real(path)
        return n - 1 if match(Path(path)) else n
    return fake


@pytest.mark.parametrize("overwrite", [False, True])
def test_compose_delivery_frame_mismatch_is_an_error_and_keeps_previous_render(tmp_path, monkeypatch, overwrite):
    ed, work = make_workspace(tmp_path)
    out = tmp_path / "deliv" / "out.mp4"
    files = _seed_previous_render(work, out if overwrite else None)
    if not overwrite:
        out.parent.mkdir(parents=True)
    # the muxed delivery (wherever it is written) loses a frame; the stems video is fine
    monkeypatch.setattr(ad_files, "count_frames", _count_frames_off_by_one(lambda p: p.parent == out.parent))
    with pytest.raises(RuntimeError, match="after muxing"):
        build.stage_compose(ed, work, overwrite, output=str(out), cover_output=str(tmp_path / "deliv" / "capa.png"))
    _assert_untouched(files, work, out)


def test_compose_stems_frame_mismatch_keeps_previous_stems(tmp_path, monkeypatch):
    ed, work = make_workspace(tmp_path)
    out = tmp_path / "deliv" / "out.mp4"
    out.parent.mkdir(parents=True)
    files = _seed_previous_render(work)
    monkeypatch.setattr(ad_files, "count_frames", _count_frames_off_by_one(lambda p: p.parent == work / "stems"))
    with pytest.raises(RuntimeError, match="frames, expected"):
        build.stage_compose(ed, work, False, output=str(out), cover_output=str(tmp_path / "deliv" / "capa.png"))
    _assert_untouched(files, work, out)


def test_compose_mux_failure_keeps_previous_stems(tmp_path, monkeypatch):
    ed, work = make_workspace(tmp_path)
    out = tmp_path / "deliv" / "out.mp4"
    files = _seed_previous_render(work, out)

    def broken_mux(video, mix, dest):
        Path(dest).write_bytes(b"half a file")
        raise RuntimeError("ffmpeg died while muxing")
    monkeypatch.setattr(build, "mux_delivery", broken_mux)
    with pytest.raises(RuntimeError, match="ffmpeg died"):
        build.stage_compose(ed, work, True, output=str(out), cover_output=str(tmp_path / "deliv" / "capa.png"))
    _assert_untouched(files, work, out)


def test_compose_success_leaves_no_temp_files(tmp_path):
    ed, work = make_workspace(tmp_path)
    out, cover = tmp_path / "deliv" / "out.mp4", tmp_path / "deliv" / "capa.png"
    _seed_previous_render(work, out)
    build.stage_compose(ed, work, True, output=str(out), cover_output=str(cover))
    assert sorted(p.name for p in (work / "stems").iterdir()) == ["stems.json", "video.mp4"]
    assert sorted(p.name for p in out.parent.iterdir()) == ["capa.png", "out.mp4"]
    assert ad_files.count_frames(work / "stems" / "video.mp4") == TOTAL_F == ad_files.count_frames(out)
    assert json.loads((work / "stems" / "stems.json").read_text(encoding="utf-8"))["schema"] == build.STEMS_SCHEMA


def test_output_paths_overrides(tmp_path):
    ed, _ = make_workspace(tmp_path)
    out, cover = build.output_paths(ed)
    folder = ed.path.parent.resolve()
    assert out == folder / "never/used.mp4" and cover == folder / "never/used.png"
    out, cover = build.output_paths(ed, str(tmp_path / "o.mp4"), str(tmp_path / "c.png"))
    assert (out, cover) == (tmp_path / "o.mp4", tmp_path / "c.png")
    del ed.data["cover"]
    assert build.output_paths(ed, str(tmp_path / "o.mp4"))[1] is None
    with pytest.raises(ValueError):
        build.output_paths(ed, None, str(tmp_path / "c.png"))


def test_a_file_at_the_old_place_is_named_and_left_alone(tmp_path, monkeypatch):
    """Until 2026-12-24 a relative output started at the repository root."""
    ed, _ = make_workspace(tmp_path)
    monkeypatch.setattr(ad_files, "REPO", tmp_path / "repo")
    old = tmp_path / "repo" / "never" / "used.mp4"
    new = build.output_paths(ed)[0]
    assert build.old_delivery_warnings(ed) == [] and build.delivered_path(ed).resolve() == new
    old.parent.mkdir(parents=True)
    old.write_bytes(b"entregue")
    [warning] = build.old_delivery_warnings(ed)
    assert str(old.resolve()) in warning and str(new) in warning
    assert build.delivered_path(ed) == old                       # review.py and music.py still find it
    assert build.old_delivery_warnings(ed, output="x.mp4") == []
    new.parent.mkdir(parents=True)
    new.write_bytes(b"novo")
    assert build.delivered_path(ed).resolve() == new and old.read_bytes() == b"entregue"
    ed.data["output"] = str(old)                                 # an absolute path is the same file as before
    assert build.old_delivery_warnings(ed) == [] and build.output_paths(ed)[0] == old.resolve()


# ------------------------------------------------------------------ colours (item 8)

KIT = {"accent": "#E4007C", "problem": "#25D366", "bg": "#0A0A0A"}


def test_color_overrides_replace_kit_values_and_rgb_variables():
    c = build.apply_color_overrides(KIT, {"problem": "#F2A93B"})
    assert c == {**KIT, "problem": "#F2A93B"} and KIT["problem"] == "#25D366"
    css = build.brand_css(c, "Font.ttf")
    assert "--problem:#F2A93B;--problemRgb:242,169,59;" in css
    assert "--accent:#E4007C;--accentRgb:228,0,124;" in css
    assert build.brand_css(build.apply_color_overrides(KIT, None), "Font.ttf") == build.brand_css(KIT, "Font.ttf")


def test_a_colour_the_kit_lacks_is_accepted_and_named(monkeypatch):
    said = []
    monkeypatch.setattr(adlib, "log", said.append)
    assert build.apply_color_overrides(KIT, {"mint": "#9FE8C7"}) == {**KIT, "mint": "#9FE8C7"}
    assert len(said) == 1 and "mint" in said[0]
    build.apply_color_overrides(KIT, {"problem": "#F2A93B"})
    assert len(said) == 1
    for key in ("font", "accentRgb", "a b", "1a", ""):
        with pytest.raises(ValueError, match="cannot name a colour"):
            adlib.validate_optional_fields({"colors": {key: "#F2A93B"}})


def _edit(tmp_path, **extra):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 1, "fps": 30, "intro": {"seconds": 1},
         "takes": [{"id": "R1", "start": 0, "end": 1}], "endCard": {"seconds": 1},
         "overlay": {"timeline": "timeline.js"}, **extra}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d), encoding="utf-8")
    return p


@pytest.mark.parametrize("extra", [
    {"colors": ["#FFFFFF"]},
    {"colors": {"problem": "F2A93B"}},
    {"colors": {"problem": "#F2A93"}},
    {"colors": {"problem": 123}},
    {"overlay": {"timeline": "timeline.js", "html": ""}},
    {"overlay": {"timeline": "timeline.js", "css": 5}},
    {"overlay": "timeline.js"},
])
def test_load_edit_rejects_invalid_optional_fields(tmp_path, extra):
    with pytest.raises(ValueError):
        adlib.load_edit(_edit(tmp_path, **extra))


def test_load_edit_accepts_optional_fields_and_plain_v1(tmp_path):
    ed = adlib.load_edit(_edit(tmp_path, colors={"problem": "#f2a93b"},
                               overlay={"timeline": "timeline.js", "html": "scene.html", "css": "scene.css"}))
    assert ed.data["colors"] == {"problem": "#f2a93b"}
    example = adlib.MODULE_DIR.parent / "skills" / "clipforge-vertical-ad" / "examples" / "irisac-003" / "edit.json"
    if example.is_file():
        assert adlib.load_edit(example).total_frames > 0


# ------------------------------------------------------------------ template / scene (item 3)

def test_inject_scene():
    page = ("<html><head><!-- build.py replaces the <!--SCENE--> marker -->\n"
            "<link rel=\"stylesheet\" href=\"brand.css\"></head><body>\n  <!--SCENE-->\n</body></html>")
    out = build.inject_scene(page, "<div id=x></div>", True)
    assert "<body>\n<div id=x></div>\n</body>" in out
    assert "replaces the <!--SCENE--> marker -->" in out          # the doc comment is not touched
    assert out.count("<div id=x>") == 1
    assert out.index("brand.css") < out.index('href="scene.css"') < out.index("</head>")
    assert build.inject_scene(page, None, False) == page
    assert build.inject_scene("<head></head>no marker", "<p>", False) == "<head></head>no marker"
    with pytest.raises(ValueError):
        build.inject_scene("<body></body>", None, True)


def _overlay_workspace(tmp_path, overlay):
    work = tmp_path / "work"; work.mkdir()
    for f in ("timing.js", "captions.js"):
        (work / f).write_text("window.X = {};\n", encoding="utf-8")
    (tmp_path / "timeline.js").write_text("// timeline\n", encoding="utf-8")
    ed = adlib.load_edit(_edit(tmp_path, brand="irisac", overlay=overlay, colors={"problem": "#F2A93B"}))
    build.stage_overlay(ed, work)
    return work / "overlay"


def test_stage_overlay_copies_whole_template_and_scene(tmp_path):
    (tmp_path / "scene.html").write_text("<div id=sceneRoot></div>", encoding="utf-8")
    (tmp_path / "scene.css").write_text("#sceneRoot{color:red}", encoding="utf-8")
    ov = _overlay_workspace(tmp_path, {"timeline": "timeline.js", "html": "scene.html", "css": "scene.css"})
    tpl = adlib.MODULE_DIR / "template"
    for f in tpl.rglob("*"):
        if f.is_file() and "__pycache__" not in f.parts:
            assert (ov / f.relative_to(tpl)).is_file(), f"template file {f.relative_to(tpl)} not copied"
    assert (ov / "scene.html").read_text(encoding="utf-8") == "<div id=sceneRoot></div>"
    assert (ov / "scene.css").is_file()
    page = (ov / "overlay.html").read_text(encoding="utf-8")
    assert '<link rel="stylesheet" href="scene.css">' in page
    if build.SCENE_MARKER_LINE.search((tpl / "overlay.html").read_text(encoding="utf-8")):
        assert page.count("<div id=sceneRoot></div>") == 1 and not build.SCENE_MARKER_LINE.search(page)
    assert "--problem:#F2A93B;--problemRgb:242,169,59;" in (ov / "brand.css").read_text(encoding="utf-8")


def test_stage_overlay_without_scene_keeps_template_page(tmp_path):
    ov = _overlay_workspace(tmp_path, {"timeline": "timeline.js"})
    assert (ov / "overlay.html").read_bytes() == (adlib.MODULE_DIR / "template" / "overlay.html").read_bytes()
    assert not (ov / "scene.html").exists()


def test_stage_overlay_missing_scene_file_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        _overlay_workspace(tmp_path, {"timeline": "timeline.js", "html": "missing.html"})


# ------------------------------------------------------------------ problem colour (2026-12-02)

def _kit(name):
    return json.loads((adlib.BRANDS_DIR / name / "brand.json").read_text(encoding="utf-8"))


def _rgb_lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def _contrast(a, b):
    la, lb = sorted((_rgb_lum(a), _rgb_lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


@pytest.mark.parametrize("name", ["shiva-labs", "atomx", "pixel", "cygana"])
def test_problem_colour_is_the_manual_pink_with_readable_ink(name):
    # the user rejected the orange problem colour (an orange pill with dark text recalls another brand)
    c = _kit(name)["colors"]
    assert c["problem"].upper() == "#EB7B88" == c["accentHi"].upper()            # Rosa Destaque (manual)
    r, g, b = (int(c["problem"][i:i + 2], 16) for i in (1, 3, 5))
    assert not (r > 200 and 100 <= g <= 190 and b < 80)                         # not orange/amber
    assert _contrast(c["problem"], c["problemInk"]) >= 4.5 > _contrast(c["problem"], "#FFFFFF")
    css = build.brand_css(c, "Exo 2")
    assert "--problemInk:#0A0A0A;" in css


def test_problem_ink_is_optional_and_the_template_falls_back_to_white():
    tpl = adlib.MODULE_DIR / "template"
    assert ".pill.g{background:var(--problem);color:var(--problemInk,#fff)}" in (tpl / "overlay.html").read_text(encoding="utf-8")
    assert "var(--problemInk,#fff)" in (tpl / "scenes" / "checklist.js").read_text(encoding="utf-8")
    css = build.brand_css({k: v for k, v in _kit("atomx")["colors"].items() if k != "problemInk"}, "Exo 2")
    assert "--problemInk" not in css                                            # a kit without ink keeps white text


def test_kits_use_only_manual_swatches():
    # 2026-12-21: every kit colour comes from the brand manuals 2027 (no derived reds or pinks, no blue or green)
    eco = {"#BE1622", "#AC151F", "#EB7B88", "#0A0A0A"}
    for name in ("atomx", "cygana", "pixel", "shiva-labs"):
        c = _kit(name)["colors"]
        assert {v.upper() for v in c.values()} <= eco and c["accentDeep"].upper() == "#AC151F"
    c = _kit("irisac")["colors"]
    assert {v.upper() for v in c.values()} <= {"#DA4A61", "#C63651", "#F07A8D", "#FF8FA3", "#0A0A0A"}
    assert c["problem"].upper() == "#F07A8D" and _contrast(c["problem"], c["problemInk"]) >= 4.5

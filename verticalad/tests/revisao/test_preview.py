"""Tests for scripts/preview.py (key-frame preview sheet) and renderer/frames.js --list.

Pure selection/filter helpers run without a browser; the FFmpeg and frames.js integration tests
skip when FFmpeg, Node, Chrome/Edge or the renderer's node_modules are missing.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

import preview

MODULE = Path(__file__).resolve().parents[2]
FRAMES_JS = MODULE / "renderer" / "frames.js"

TIMING = {
    "fps": 30, "frames": 820, "intro": 2.6, "endCard": 24.1333, "total": 27.3333,
    "takes": [
        {"id": "R1", "out": 2.6, "end": 5.8},
        {"id": "R2", "out": 5.8, "end": 10.2},
        {"id": "R3", "out": 10.2, "end": 17.6333},
        {"id": "R4", "out": 17.6333, "end": 24.1333},
    ],
    "words": {
        "R1": [["Se", 2.89, 3.08], ["arquivo", 3.24, 3.6], ["sumir,", 3.6, 4.38], ["arquivo", 4.4, 4.6]],
        "R2": [["Antes", 6.11, 6.32], ["abre", 7.84, 7.89]],
        "R3": [["acesso", 11.32, 11.58]],
        "R4": [["Pixel", 20.093, 20.273], ["EntÃ£o", 22.373, 22.553]],
    },
    "glitch": [[20.003, 20.283], [23.933, 24.253]],
}
MASK = "drawbox=x=0:y=0:w=1080:h=220:color=red@0.28:t=fill"


# ------------------------------------------------------------------ pure helpers

def test_parse_frame_list_sorts_dedupes_and_accepts_mixed_separators():
    assert preview.parse_frame_list("40, 12\n95 12") == [12, 40, 95]


@pytest.mark.parametrize("text", ["", "12,x", "-3", "1.5"])
def test_parse_frame_list_rejects_invalid_entries(text):
    with pytest.raises(ValueError):
        preview.parse_frame_list(text)


def test_anchors_from_timeline_reads_word_calls_with_quotes_and_nth():
    js = """const A = word('R1', 'sumir'); const B = word("R4","Pixel") - 0.07;
            const C = word('R1', 'arquivo', 2); const D = word('R1', 'sumir'); wordAt('R2', 0);"""
    assert preview.anchors_from_timeline(js) == [("R1", "sumir", 1), ("R4", "Pixel", 1), ("R1", "arquivo", 2)]


def test_resolve_anchor_matches_engine_normalisation():
    assert preview.resolve_anchor(TIMING, "R1", "sumir") == 3.6          # punctuation ignored
    assert preview.resolve_anchor(TIMING, "R4", "entÃ£o") == 22.373       # case ignored, accents kept
    assert preview.resolve_anchor(TIMING, "R1", "arquivo", 2) == 4.4
    assert preview.resolve_anchor(TIMING, "R1", "arquivo", 3) is None
    assert preview.resolve_anchor(TIMING, "R9", "x") is None


def test_segment_of_compares_in_frames_not_rounded_seconds():
    # R4 starts at 17.6333 s = frame 529; 529/30 = 17.6333.. must already be R4
    assert preview.segment_of(TIMING, 529) == "R4"
    assert preview.segment_of(TIMING, 528) == "R3"
    assert preview.segment_of(TIMING, 0) == "intro"
    assert preview.segment_of(TIMING, 724) == "final"


def test_select_frames_default_contains_every_key_moment():
    anchors = [("R1", "sumir", 1), ("R2", "abre", 1), ("R3", "acesso", 1), ("R4", "entÃ£o", 1)]
    sel = preview.select_frames(TIMING, 12, cover_t=1.6, anchors=anchors)
    frames = [e["frame"] for e in sel]
    reasons = {e["reason"]: e["frame"] for e in sel}
    assert frames == sorted(set(frames)) and len(frames) <= 12
    assert reasons["capa"] == 48
    assert reasons["tela final"] == 724 + preview.END_CARD_OFFSET
    assert reasons["ultimo quadro"] == 819
    for k in TIMING["takes"]:
        assert reasons[f"inicio {k['id']}"] == round(k["out"] * 30)
    assert [e["frame"] for e in sel if e["reason"] == "glitch"] == [604, 723]   # middle of each window
    assert "R2 abre" in reasons and reasons["R2 abre"] == round((7.84 + preview.ANCHOR_OFFSET) * 30)
    assert all(b - a >= preview.MIN_GAP for a, b in zip(frames, frames[1:]))
    assert all(0 <= f < 820 for f in frames)


def test_select_frames_small_budget_keeps_priority_order():
    sel = preview.select_frames(TIMING, 2, cover_t=1.6)
    assert [e["reason"] for e in sel] == ["capa", "inicio R1"]
    # cover, take starts, end card, scene ends, last frame, glitches: cut at any point of that order
    ends = [(300, "scn-lane"), (500, "panel")]
    order = [why for _, why in preview.key_moments(TIMING, 1.6, ends)]
    assert order == ["capa", "inicio R1", "inicio R2", "inicio R3", "inicio R4", "tela final",
                     "fim scn-lane", "fim panel", "ultimo quadro", "glitch", "glitch"]
    for n in range(1, len(order) + 1):
        assert {e["reason"] for e in preview.select_frames(TIMING, n, 1.6, [("R1", "sumir", 1)], ends)} == set(order[:n])


def test_left_out_line_names_the_frames_and_the_smallest_sample():
    moments = preview.key_moments(TIMING, 1.6, [(300, "scn-lane")])
    assert preview.left_out_line(moments, len(moments)) is None
    line = preview.left_out_line(moments, 7)
    assert line.startswith(f"3 de {len(moments)} quadros") and "ultimo quadro (#819)" in line and f"--sample {len(moments)} " in line
    assert "fim scn-lane" not in line


def _rects(**units):
    """rects.json frames 0..299 from {name: [(first, last), ...]} (role `ui`, or name__role)."""
    out = {}
    for f in range(300):
        out[str(f)] = [[name.split("__")[0], (name.split("__") + ["ui"])[1], 0, 0, 10, 10, "", "0"]
                       for name, runs in units.items() if any(a <= f <= b for a, b in runs)]
    return out


def test_scene_ends_steps_back_before_the_exit():
    rects = _rects(panel=[(30, 120)], phone__decor=[(0, 90)], cap__caption=[(0, 299)], cta__cta=[(200, 299)], s1bg__backdrop=[(0, 200)])
    assert preview.scene_ends(rects, 30) == [(80, "phone"), (110, "panel")]


def test_scene_ends_skips_chips_and_flashes_and_joins_a_dimmed_card():
    rects = _rects(**{"scn-chip": [(0, 90)], "chipBrand": [(0, 90)], "logoFlash": [(100, 124)], "scn-service": [(120, 150), (170, 200)]})
    assert preview.scene_ends(rects, 30) == [(190, "scn-service")]
    # the same card twice, far apart: two scenes
    assert preview.scene_ends(_rects(panel=[(0, 60), (150, 250)]), 30) == [(50, "panel"), (240, "panel")]
    assert preview.scene_ends(None, 30) == []


def test_select_frames_drops_near_duplicates():
    # the cover at frame 79 collides with the R1 start (78): the higher-priority cover is kept
    sel = preview.select_frames(TIMING, 20, cover_t=79 / 30)
    frames = [e["frame"] for e in sel]
    assert 79 in frames and 78 not in frames


def test_label_text_strips_drawtext_syntax():
    s = preview.label_text({"frame": 7, "t": 0.233, "reason": "R1:it's 50%"}, "R1")
    assert s.startswith("#0007  0.23s  R1")
    for ch in ":%'\\,;[]\"":
        assert ch not in s


def test_ff_font_escapes_drive_colon():
    assert preview.ff_font("C:/Windows/Fonts/arial.ttf") == "fontfile='C\\:/Windows/Fonts/arial.ttf':"
    assert preview.ff_font(None) == ""


def test_build_filter_with_base_selects_frames_and_applies_compose_glitch():
    entries = [{"frame": 78, "t": 2.6, "reason": "a"}, {"frame": 604, "t": 20.133, "reason": "glitch"}]
    f = preview.build_filter(entries, 30, TIMING, True, font=None, mask=MASK)
    assert "select='eq(n\\,78)+eq(n\\,604)'" in f
    assert "rgbashift=rh=-14:bh=14:rv=4:enable='between(t,20.003,20.283)+between(t,23.933,24.253)'" in f
    assert "[1]format=rgba[u0];[2]format=rgba[u1];[u0][u1]concat=n=2" in f
    assert MASK in f and "tile=2x1" in f
    assert "color=yellow" in f and "y=1120" in f                         # action columns + caption band (centred on y 1180)
    assert "enable='eq(n,0)'" in f and "enable='eq(n,1)'" in f              # one label per thumbnail
    assert "shortest" not in f and "endall" not in f


def test_build_filter_without_base_uses_grey_plate_and_warns_in_legend():
    entries = [{"frame": 5, "t": 0.167, "reason": ""}]
    f = preview.build_filter(entries, 30, TIMING, False, font=None, mask=MASK)
    assert f.startswith("[0]trim=end_frame=1") and "rgbashift" not in f
    assert "SEM base.mp4" in f


def test_build_filter_rejects_unsorted_entries():
    with pytest.raises(ValueError):
        preview.build_filter([{"frame": 9, "t": 0.3}, {"frame": 3, "t": 0.1}], 30, TIMING, True, mask=MASK)


def test_review_mask_is_read_from_review_py():
    m = preview.review_mask()
    assert m.startswith("drawbox=") and "x=940:y=1000" in m


def test_grid():
    assert preview.grid(12) == (6, 2)
    assert preview.grid(13) == (6, 3)
    assert preview.grid(1) == (1, 1)


# ------------------------------------------------------------------ FFmpeg integration (no browser)

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg not on PATH")


def _pixel(png: Path, x: int, y: int) -> tuple[int, int, int]:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-vf", f"crop=1:1:{x}:{y}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True, check=True).stdout
    return raw[0], raw[1], raw[2]


@needs_ffmpeg
def test_sheet_keeps_alpha_when_first_ui_frame_is_opaque_rgb24(tmp_path):
    # regression: frames.js writes opaque frames as rgb24; concat negotiated rgb24 for all frames
    # and the base video disappeared behind every UI layer
    base = tmp_path / "base.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x3060c0:s=1080x1920:r=30:d=0.4",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(base)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x00ff00:s=1080x1920", "-frames:v", "1",
                    "-pix_fmt", "rgb24", str(tmp_path / "o_0002.png")], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x00000000:s=1080x1920,format=rgba", "-frames:v", "1",
                    "-pix_fmt", "rgba", str(tmp_path / "o_0008.png")], check=True)
    entries = [{"frame": 2, "t": 0.067, "reason": ""}, {"frame": 8, "t": 0.267, "reason": ""}]
    timing = {**TIMING, "glitch": []}
    out = tmp_path / "sheet.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(base), "-i", str(tmp_path / "o_0002.png"), "-i", str(tmp_path / "o_0008.png"),
                    "-filter_complex", preview.build_filter(entries, 30, timing, True, preview.find_font(), mask=MASK),
                    "-map", "[v]", "-frames:v", "1", "-update", "1", str(out)], check=True)
    w, h = map(int, subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(out)],
                                   capture_output=True, text=True, check=True).stdout.strip().split(","))
    legend_h = 14 + 26 * 3
    assert (w, h) == (2 * 8 + 2 * preview.THUMB_W + 8, legend_h + 2 * 8 + 640)
    cy = legend_h + 8 + 320                                             # y=960 in the frame: no mask/outline there
    g = _pixel(out, 8 + 180, cy)
    b = _pixel(out, 8 + preview.THUMB_W + 8 + 180, cy)
    assert g[1] > 200 and g[0] < 60 and g[2] < 60                       # opaque UI frame wins
    assert abs(b[0] - 0x30) < 30 and abs(b[1] - 0x60) < 30 and abs(b[2] - 0xc0) < 30   # base shows through


# ------------------------------------------------------------------ frames.js --list (browser)

def _browser():
    c = [os.environ.get("CHROME_PATH"), "C:/Program Files/Google/Chrome/Application/chrome.exe",
         "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", "C:/Program Files/Microsoft/Edge/Application/msedge.exe"]
    return next((p for p in c if p and Path(p).exists()), None)


# The page picks a random colour once per load and paints it in the top-left corner on every
# render(t): every PNG carrying the same colour proves the frames came from one browser session.
SESSION_HTML = """<!doctype html><html><head><style>html,body{margin:0;background:transparent}
#s{position:absolute;left:0;top:0;width:8px;height:8px}#b{position:absolute;left:0;top:20px;height:8px;background:#fff}</style></head>
<body><div id="s"></div><div id="b"></div><script>
const c = [1, 2, 3].map(() => 40 + Math.floor(Math.random() * 200));
document.getElementById('s').style.background = `rgb(${c.join(',')})`;
window.render = t => { document.getElementById('b').style.width = Math.round(t * 30) + 'px'; };
</script></body></html>"""


@needs_ffmpeg
@pytest.mark.skipif(not shutil.which("node"), reason="node not on PATH")
@pytest.mark.skipif(not (MODULE / "renderer" / "node_modules" / "puppeteer-core").exists(), reason="renderer node_modules missing (npm install)")
@pytest.mark.skipif(_browser() is None, reason="Chrome/Edge not found")
def test_frames_js_list_renders_only_listed_frames_in_one_session(tmp_path):
    html = tmp_path / "overlay.html"
    html.write_text(SESSION_HTML, encoding="utf-8")
    out = tmp_path / "ov"
    r = subprocess.run(["node", str(FRAMES_JS), str(html), str(out), "--fps", "30", "--list", "40,3,12,12"],
                       capture_output=True, text=True, timeout=180)
    assert r.returncode == 0, r.stderr
    summary = json.loads(r.stdout.strip().splitlines()[-1])
    assert summary["mode"] == "list" and summary["frames"] == 3 and summary["sessions"] == 1
    names = sorted(p.name for p in out.iterdir())
    assert names == ["o_0003.png", "o_0012.png", "o_0040.png"]
    colours = {_pixel(out / n, 2, 2) for n in names}
    assert len(colours) == 1                                            # one page load for all frames
    # render(t) still received f / fps: the bar is f px wide
    assert _pixel(out / "o_0012.png", 11, 22) == (255, 255, 255)

    lf = tmp_path / "frames.txt"
    lf.write_text("5\n7\n", encoding="utf-8")
    r2 = subprocess.run(["node", str(FRAMES_JS), str(html), str(tmp_path / "ov2"), "--fps", "30", "--list-file", str(lf)],
                        capture_output=True, text=True, timeout=180)
    assert r2.returncode == 0, r2.stderr
    assert sorted(p.name for p in (tmp_path / "ov2").iterdir()) == ["o_0005.png", "o_0007.png"]

    bad = subprocess.run(["node", str(FRAMES_JS), str(html), str(tmp_path / "ov3"), "--list", "4,x"],
                         capture_output=True, text=True, timeout=60)
    assert bad.returncode != 0 and "invalid frame number" in bad.stderr

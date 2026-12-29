"""build.py --range (2026-12-07, Pixel «O chamado que todo T.I. recebe»): preview only an interval of
the output timeline with the real plates, the UI layer and the mixed audio, in
<work>/preview/range-<a>-<b>.mp4. On the Pixel every opening test (slow motion, freeze, ramp) cost a
full 5-6 min render; the quick tests were hand-made FFmpeg cuts without UI or captions."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import ad_files
import adlib
import audio
import build
import cached_blocks
import module_home
import range_preview
import speech
from media import media_tools
from test_build_compose import write_png

FFMPEG = shutil.which("ffmpeg") and shutil.which("ffprobe")


def write_edit(root: Path) -> Path:
    # two takes from a moving test pattern; R2 is a frozen cutaway, R1 carries the intro lead
    doc = {
        "schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Range", "brand": "pixel",
        "sources": {"A": {"file": "raw.mp4", "tonemap": "off"}}, "fps": 30,
        "frame": {"scale": 1, "cropX": 0, "cropY": 0}, "grade": "neutral",
        "intro": {"seconds": 0.2, "videoLead": 0.1}, "endCard": {"seconds": 0.2},
        "takes": [{"id": "R1", "source": "A", "start": 0.1, "end": 0.6, "text": "Oi tudo"},
                  {"id": "R2", "source": "A", "start": 0.6, "end": 1.0, "text": "Bem",
                   "picture": {"source": "A", "start": 1.2, "freeze": True}}],
        "glitch": [{"at": "R2", "before": 0.05, "after": 0.1}],
        "overlay": {"timeline": "timeline.js"}, "output": "entrega.mp4",
    }
    path = root / "edit.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    (root / "timeline.js").write_text("// range", encoding="utf-8")
    return path


def fake_words(sound, *a):
    # one call per take; the first take has two words, the second one
    return [{"text": "Oi", "start": 0.02, "end": 0.2}, {"text": "tudo", "start": 0.22, "end": 0.45}] \
        if len(sound) > 0.45 * audio.SR_FALA else [{"text": "Bem", "start": 0.02, "end": 0.3}]


def load(tmp_path, words=True):
    ed = adlib.load_edit(write_edit(tmp_path))
    if words:
        ed.take("R1").words = [{"text": "Oi", "start": 0.25, "end": 0.4}, {"text": "tudo", "start": 0.45, "end": 0.6}]
        ed.take("R2").words = [{"text": "Bem", "start": 0.72, "end": 0.9}]
    return ed


def test_range_accepts_seconds_and_anchors(tmp_path):
    ed = load(tmp_path)
    assert range_preview.parse_range(ed, "0:0.5") == (0.0, 0.5)
    assert range_preview.parse_range(ed, "R1:R2+0.1") == pytest.approx((0.2, 0.8))
    assert range_preview.parse_range(ed, "R1:tudo:end") == pytest.approx((0.45, 1.1))     # 'R1:tudo' is one anchor
    assert range_preview.parse_range(ed, "R1:tudo..total") == pytest.approx((0.45, 1.3))
    assert range_preview.parse_range(ed, "0.1..R2") == pytest.approx((0.1, 0.7))


@pytest.mark.parametrize("spec,msg", [
    ("0.5", "write A:B"),
    ("R9:1", "no reading"),
    ("R1:tuda:1", "did you mean|no reading"),
    ("0.5:0.2", "must be after"),
    ("x:1", "no reading"),
])
def test_invalid_ranges_are_errors(tmp_path, spec, msg):
    with pytest.raises(ValueError, match=msg):
        range_preview.parse_range(load(tmp_path), spec)


def test_range_frames_round_and_clip(tmp_path):
    ed = load(tmp_path)                      # 39 frames: intro 6, R1 15, R2 12, end 6
    assert ed.total_frames == 39
    assert range_preview.range_frames(ed, 0.0, 0.5) == (0, 15)
    assert range_preview.range_frames(ed, 0.51, 9.0) == (15, 39)
    with pytest.raises(ValueError, match="after the end"):
        range_preview.range_frames(ed, 2.0, 3.0)
    with pytest.raises(ValueError, match="shorter than one frame"):
        range_preview.range_frames(ed, 0.5, 0.51)


def test_base_segments_follow_stage_base(tmp_path):
    ed = load(tmp_path)
    # the 0.1 s lead (3 frames) moves from the intro black to the first plate
    assert cached_blocks.base_segments(ed) == [("intro", 0, 3), (0, 3, 18), (1, 21, 12), ("end", 33, 6)]


def decode(path: Path, w=54, h=96) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vf", f"scale={w}:{h}", "-f", "rawvideo",
                       "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, h, w, 3).astype(float)


def pcm(path: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "s16le", "-ac", "1", "-ar", "48000", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.int16).astype(float)


@pytest.mark.skipif(not FFMPEG, reason="needs FFmpeg")
def test_range_preview_matches_the_full_render(tmp_path, monkeypatch, capsys):
    edit = write_edit(tmp_path)
    work = tmp_path / "build"
    media_tools.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=2",
                     "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000:duration=2",
                     "-c:v", "libx264", "-threads:v", "2", "-pix_fmt", "yuv420p", "-c:a", "aac",
                     "-shortest", str(tmp_path / "raw.mp4")])
    monkeypatch.setattr(speech, "transcribe", fake_words)
    skill = tmp_path / "skill"
    shutil.copytree(module_home.MODULE_DIR / "template", skill / "template")
    shutil.copytree(module_home.BRANDS_DIR / "pixel", skill / "brands" / "pixel")
    renderer = skill / "renderer"
    (renderer / "node_modules" / "puppeteer-core").mkdir(parents=True)
    for name in ("frames.js", "probe.js", "package-lock.json"):
        shutil.copyfile(module_home.MODULE_DIR / "renderer" / name, renderer / name)
    monkeypatch.setattr(module_home, "MODULE_DIR", skill)
    monkeypatch.setattr(module_home, "BRANDS_DIR", skill / "brands")
    real_run = subprocess.run
    node_calls = []

    def ui_frame(i: int) -> np.ndarray:
        # a UI box whose position depends on the frame number: a one-frame shift is visible
        px = np.zeros((1920, 1080, 4), np.uint8)
        x = 40 * (i % 20)
        px[1500:1700, x:x + 200] = (250, 30, 30, 255)
        return px

    def run(args, **kwargs):
        if args[0] != "node":
            return real_run(args, **kwargs)
        out = Path(args[3])
        out.mkdir(exist_ok=True)
        if "--frames" in args:              # full render
            frames = range(int(args[args.index("--frames") + 1]))
            for flag, data in (("--rects", {}), ("--sigs", {}), ("--cache-dependencies", {"allAssetsTracked": True})):
                Path(args[args.index(flag) + 1]).write_text(json.dumps(data), encoding="utf-8")
        else:                               # range render: absolute frame numbers
            frames = range(int(args[args.index("--from") + 1]), int(args[args.index("--to") + 1]) + 1)
        node_calls.append(("full" if "--frames" in args else "range", len(frames)))
        for i in frames:
            write_png(out / f"o_{i:04d}.png", ui_frame(i))
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", run)

    def cli(*extra):
        monkeypatch.setattr("audio.compor.efeitos_simples._rng", np.random.default_rng(7))
        monkeypatch.setattr("sys.argv", ["build.py", str(edit), "--work", str(work), *extra])
        build.main()
        return capsys.readouterr().out

    full = tmp_path / "full.mp4"
    cli("--output", str(full))
    base_before = (work / "base.mp4").read_bytes()
    # reuse.json is the reuse report, not a receipt: the range's words stage may update it
    receipts = {p.name: p.read_bytes() for p in (work / ".build-cache").glob("*.json") if p.name != "reuse.json"}

    # 1) the range crosses the R1/R2 cut, the frozen cutaway and the glitch; UI from the full render
    log = cli("--range", "R1+0.2:R2+0.2")
    preview = work / "preview" / "range-0.40-0.90.mp4"
    assert preview.is_file() and "reaproveitados do render completo" in log
    assert ad_files.count_frames(preview) == 15
    got, ref = decode(preview), decode(full)[12:27]
    assert np.abs(got - ref).mean() < 3.0
    # shifted by one frame the difference is clearly larger: the range is frame-exact
    assert np.abs(got[1:] - decode(full)[12:26]).mean() > np.abs(got - ref).mean() + 2
    a, b = pcm(preview), pcm(full)[int(0.4 * 48000):int(0.9 * 48000)]
    n = min(len(a), len(b))
    assert abs(len(a) - len(b)) < 2048 and np.abs(a[:n] - b[:n]).mean() < 0.02 * np.abs(b[:n]).mean() + 50

    # nothing of the full build moved: no delivery, same base and receipts, no leftovers
    assert not (tmp_path / "entrega.mp4").exists()
    assert (work / "base.mp4").read_bytes() == base_before
    assert {p.name: p.read_bytes() for p in (work / ".build-cache").glob("*.json") if p.name != "reuse.json"} == receipts
    assert sorted(p.name for p in (work / "preview").iterdir()) == ["range-0.40-0.90.mp4"]

    # 2) after a timeline change only the range frames are rendered (and the overlay is rebuilt)
    (tmp_path / "timeline.js").write_text("// range v2", encoding="utf-8")
    log = cli("--range", "0:0.3", "--stages", "overlay,base,audio,frames,compose")
    assert node_calls[-1] == ("range", 9) and "renderizando 9 quadros" in log
    assert ad_files.count_frames(work / "preview" / "range-0.00-0.30.mp4") == 9
    assert not (tmp_path / "entrega.mp4").exists()


def test_range_refuses_output_flags_and_several_versions(tmp_path, monkeypatch):
    edit = write_edit(tmp_path)
    monkeypatch.setattr("sys.argv", ["build.py", str(edit), "--work", str(tmp_path / "w"), "--range", "0:1",
                                     "--output", str(tmp_path / "x.mp4")])
    with pytest.raises(SystemExit, match="no --output"):
        build.main()

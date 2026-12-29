"""build.py --blocks (brief §2, acceptance «corrigir a legenda de uma única tomada»): base and final
composition by cached blocks. A caption fix in one take re-encodes only that take's blocks; every
other frame of the export is copied bit for bit, frame count, timestamps and A/V sync are kept, a
failure mid-encode leaves the previous outputs alone, and a changed plate re-encodes only its base
block. Chromium is replaced by a fake frames.js; FFmpeg runs for real on a small synthetic edit."""
import contextlib
import functools
import io
import json
import os
import shutil
import subprocess
import zlib
from pathlib import Path

import numpy as np
import pytest

import ad_files
import adlib
import build
import cached_blocks
import final_video
import module_home
import speech
from build_molds import Molds, fingerprint
from media import media_cache, media_tools
from media.keys import file_stamp
from test_build_compose import png_bytes, write_png

pytestmark = [pytest.mark.render,
              pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs FFmpeg")]

FPS = 30
# intro 6 frames (3 black + the 3-frame lead of R1), R1 30, R2 21, R3 48, end card 6 = 111 frames;
# with BLOCK_SECONDS = 1 the blocks are: abertura, R1.1 (30), R1.2 (3), R2 (21), R3.1 (30), R3.2 (18), tela final
TOTAL = 111


def write_edit(root: Path, **changes) -> Path:
    doc = {
        "schema": "clipforge.vertical-ad-edit", "version": 2, "title": "Blocos", "brand": "pixel",
        "sources": {"A": {"file": "raw.mp4", "tonemap": "off"}}, "fps": FPS,
        "frame": {"scale": 1, "cropX": 0, "cropY": 0}, "grade": "neutral",
        "intro": {"seconds": 0.2, "videoLead": 0.1}, "endCard": {"seconds": 0.2},
        "takes": [{"id": "R1", "source": "A", "start": 0.1, "end": 1.1, "text": "Oi"},
                  {"id": "R2", "source": "A", "start": 1.1, "end": 1.8, "text": "Oi"},
                  {"id": "R3", "source": "A", "start": 1.8, "end": 3.4, "text": "Oi"}],
        "glitch": [{"at": "R2", "before": 0.05, "after": 0.1}],
        "overlay": {"timeline": "timeline.js"}, "output": "unused.mp4",
    }
    for take_id, fields in changes.items():
        next(t for t in doc["takes"] if t["id"] == take_id).update(fields)
    path = root / "edit.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    if not (root / "timeline.js").exists():
        (root / "timeline.js").write_text("// anchored", encoding="utf-8")
    return path


def read_js(path: Path):
    return json.loads(path.read_text(encoding="utf-8").split("=", 1)[1].rstrip().rstrip(";"))


def ui_look(i: int, timing: dict, caps: list, absolute: bool) -> tuple:
    """A fake UI frame. Intro and end card are opaque (rgb24, like Chrome); a take frame shows a box
    that moves with the frame number INSIDE the take and whose colour comes from the caption text of
    the take, so a caption change touches only that take. `absolute`: an extra marker driven by the
    absolute frame number (an animation not anchored to the take)."""
    t = i / FPS
    take = next((k for k in timing["takes"] if k["out"] - 1e-6 <= t < k["end"] - 1e-6), None)
    if take is None:
        return (200 if t >= timing["endCard"] - 1e-6 else 30,)
    text = " ".join(w[0] for c in caps if take["out"] - 1e-6 <= c["w"][0][1] < take["end"] for w in c["w"])
    shade = 60 + zlib.crc32(text.encode("utf-8")) % 180
    local = i - round(take["out"] * FPS)
    return shade, local % 40, i % 60 if absolute else None


@functools.lru_cache(maxsize=None)
def ui_png(look: tuple) -> bytes:
    """The file of that look. Every build draws the same hundred pictures again, so each one is compressed once."""
    if len(look) == 1:
        px = np.full((1920, 1080, 3), look[0], np.uint8)
    else:
        shade, step, marker = look
        px = np.zeros((1920, 1080, 4), np.uint8)
        px[1400:1600, 20 * step:20 * step + 200] = (shade, 255 - shade, 90, 255)
        if marker is not None:
            px[300:400, 100:300] = (4 * marker, 50, 200, 255)
    return png_bytes(px)


def copy_skill(skill: Path) -> None:
    shutil.copytree(module_home.MODULE_DIR / "template", skill / "template")
    shutil.copytree(module_home.BRANDS_DIR / "pixel", skill / "brands" / "pixel")
    renderer = skill / "renderer"
    (renderer / "node_modules" / "puppeteer-core").mkdir(parents=True)
    for name in ("frames.js", "probe.js", "package-lock.json"):
        shutil.copyfile(module_home.MODULE_DIR / "renderer" / name, renderer / name)


def fake_renderer(monkeypatch, skill: Path, calls: list):
    """The Skill copy at `skill` (copy_skill) and a frames.js that writes ui_look."""
    monkeypatch.setattr(module_home, "MODULE_DIR", skill)
    monkeypatch.setattr(module_home, "BRANDS_DIR", skill / "brands")
    real_run = subprocess.run

    def run(args, **kwargs):
        if args[0] != "node":
            return real_run(args, **kwargs)
        overlay = Path(args[2]).parent
        timing, caps = read_js(overlay / "timing.js"), read_js(overlay / "captions.js")
        absolute = "absolute" in (overlay / "timeline.js").read_text(encoding="utf-8")
        out = Path(args[3])
        out.mkdir()
        count = int(args[args.index("--frames") + 1])
        calls.append(count)
        for i in range(count):
            (out / f"o_{i:04d}.png").write_bytes(ui_png(ui_look(i, timing, caps, absolute)))
        for flag, data in (("--rects", {}), ("--sigs", {}), ("--cache-dependencies", {"allAssetsTracked": True})):
            Path(args[args.index(flag) + 1]).write_text(json.dumps(data), encoding="utf-8")
        return subprocess.CompletedProcess(args, 0)

    monkeypatch.setattr(subprocess, "run", run)


def fake_words(audio, *a):
    return [{"text": "Oi", "start": 0.05, "end": 0.3}]


def prepare(monkeypatch, tmp: Path, calls: list) -> None:
    """What a build of the work folder `tmp` needs around it, in a test and while a mold is made."""
    monkeypatch.setenv("CLIPFORGE_RENDER_LOCK_DIR", str(tmp / "render-lock"))
    monkeypatch.setenv("CLIPFORGE_WHISPER_LOCK_DIR", str(tmp / "whisper-lock"))
    monkeypatch.setenv(media_cache.ENV, str(tmp / "va-cache"))      # copied with the folder that links to it
    monkeypatch.setattr(media_cache, "_ids", {})
    monkeypatch.delenv(cached_blocks.BLOCKS_ENV, raising=False)
    monkeypatch.setattr(cached_blocks, "BLOCK_SECONDS", 1)
    monkeypatch.setattr(speech, "transcribe", fake_words)
    fake_renderer(monkeypatch, tmp / "skill", calls)


def make_source(tmp: Path) -> None:
    tmp.mkdir()
    media_tools.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc2=s=1080x1920:r=30:d=3.6",
                     "-f", "lavfi", "-i", "sine=frequency=330:sample_rate=48000:duration=3.6",
                     "-c:v", "libx264", "-threads:v", "2", "-pix_fmt", "yuv420p", "-c:a", "aac",
                     "-shortest", str(tmp / "raw.mp4")])
    copy_skill(tmp / "skill")


def first_build(molds: Molds, monkeypatch, name: str, *extra) -> tuple[Path, list, str]:
    """(work folder with the edit already built once into 001.mp4, the calls of frames.js so far, the log of that
    build). The build is the real one, made once per session."""
    def make(site: Path):
        molds.workspace("source", make_source)
        calls: list = []
        with pytest.MonkeyPatch.context() as m, contextlib.redirect_stdout(io.StringIO()) as log:
            prepare(m, site, calls)
            run_build(m, write_edit(site), site / "build", site / "001.mp4", *extra)
        return tuple(calls), log.getvalue()

    tmp, (made, log) = molds.workspace(name, make)
    calls = list(made)
    prepare(monkeypatch, tmp, calls)
    return tmp, calls, log


@pytest.fixture
def setup(molds, monkeypatch):
    tmp, _ = molds.workspace("source", make_source)
    calls = []
    prepare(monkeypatch, tmp, calls)
    return tmp, calls


@pytest.fixture
def built(molds, monkeypatch):
    """The edit after `build.py --blocks`."""
    return first_build(molds, monkeypatch, "blocks", "--blocks")


@pytest.fixture
def built_base(molds, monkeypatch):
    """The edit after `build.py --blocks --stages words,overlay,base`."""
    return first_build(molds, monkeypatch, "blocks-base", "--blocks", "--stages", "words,overlay,base")


def run_build(monkeypatch, edit: Path, work: Path, out: Path, *extra) -> None:
    monkeypatch.setattr("audio.compor.efeitos_simples._rng", np.random.default_rng(7))     # one CLI invocation each
    monkeypatch.setattr("sys.argv", ["build.py", str(edit), "--work", str(work), "--output", str(out), *extra])
    build.main()


def cli(monkeypatch, capsys, edit: Path, work: Path, out: Path, *extra) -> str:
    run_build(monkeypatch, edit, work, out, *extra)
    return capsys.readouterr().out


def decode(path: Path) -> np.ndarray:
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "yuv420p", "-"],
                       capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.uint8).reshape(-1, 1080 * 1920 * 3 // 2)


def stream(path: Path, kind: str) -> dict:
    return next(s for s in media_tools.ffprobe_json(str(path))["streams"] if s["codec_type"] == kind)


def audio_packets(path: Path) -> str:
    return subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "packet=pts,size",
                           "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True).stdout


def psnr(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    # frame by frame: the two whole clips as float64 committed some 8 GB, near the runner's ceiling
    mse = np.array([((x.astype(np.float64) - y) ** 2).mean() for x, y in zip(a, b)])
    return 10 * np.log10(255 ** 2 / np.maximum(mse, 1e-10))


def frames_of(ed: adlib.Edit, take_id: str) -> range:
    k = ed.take(take_id)
    lead = int(round(ed.lead * ed.fps)) if k is ed.takes[0] else 0
    first = int(round(k.out * ed.fps)) - lead
    return range(first, int(round(k.out_end * ed.fps)))


def test_caption_fix_reencodes_only_that_take(built, monkeypatch, capsys):
    tmp, calls, first = built
    edit, work = tmp / "edit.json", tmp / "build"
    assert "base: 5 blocos; reaproveitados: nenhum" in first
    assert "compose: 7 blocos; reaproveitados 0" in first
    assert ad_files.count_frames(tmp / "001.mp4") == TOTAL

    # the single pass of the same edit, in its own work folder, for quality and sync
    single = cli(monkeypatch, capsys, edit, tmp / "single", tmp / "single.mp4")
    assert "compose: codificando imagem final" in single and "blocos" not in single

    write_edit(tmp, R2={"text": "Ei"})                       # the caption of R2 only
    second = cli(monkeypatch, capsys, edit, work, tmp / "002.mp4", "--blocks")
    assert "base: montagem de imagem reaproveitada" in second
    assert "audio: voz, trilha, efeitos e mix reaproveitados" in second
    assert "compose: 7 blocos; reaproveitados 6: abertura, R1.1, R1.2, R3.1, R3.2, tela final; recodificados 1: R2 " in second
    assert len(calls) == 3

    ed = adlib.load_edit(edit)
    a, b, s = decode(tmp / "001.mp4"), decode(tmp / "002.mp4"), decode(tmp / "single.mp4")
    assert len(a) == len(b) == len(s) == TOTAL
    changed = set(frames_of(ed, "R2"))
    for i in range(TOTAL):
        if i in changed:
            assert not np.array_equal(a[i], b[i]), f"frame {i} of R2 did not change"
        else:
            assert np.array_equal(a[i], b[i]), f"frame {i} outside R2 is not the reused block"

    # visually equivalent to the single pass, including the frames right at the block joints
    # (glitch frames excluded: their temporal noise restarts with each encode)
    glitched = final_video.glitch_frames(read_js(work / "timing.js")["glitch"], FPS, TOTAL)
    keep = [i for i in range(TOTAL) if i not in glitched]
    q = psnr(a[keep], s[keep])
    assert q.min() > 40, f"PSNR block vs single pass: min {q.min():.1f} dB"

    # same frame count, duration, timestamps and audio: the A/V sync of the delivery is kept
    for p in (tmp / "001.mp4", tmp / "002.mp4", work / "stems" / "video.mp4"):
        cached_blocks.check_timeline(p, TOTAL)
    for p in (tmp / "001.mp4", tmp / "002.mp4"):
        v, au = stream(p, "video"), stream(p, "audio")
        sv, sa = stream(tmp / "single.mp4", "video"), stream(tmp / "single.mp4", "audio")
        assert (v["start_time"], v["duration"], v["color_primaries"]) == (sv["start_time"], sv["duration"], "bt709")
        assert (au["start_time"], au["duration"]) == (sa["start_time"], sa["duration"])
        assert audio_packets(p) == audio_packets(tmp / "single.mp4")

    # same edit again: nothing re-encoded, only the remux
    again = cli(monkeypatch, capsys, edit, work, tmp / "003.mp4", "--blocks", "--stages", "compose")
    assert "compose: imagem final reaproveitada, apenas remux" in again


def test_cut_that_shifts_later_frames(built, monkeypatch, capsys):
    tmp, _, _ = built
    edit, work = tmp / "edit.json", tmp / "build"

    # R1 ends 0.2 s earlier: every later frame moves. The UI is anchored to the takes, so R2 and R3
    # keep their plates, their UI frames and their glitch: those blocks are reused where they land.
    write_edit(tmp, R1={"end": 0.9})
    log = cli(monkeypatch, capsys, edit, work, tmp / "002.mp4", "--blocks")
    assert "recodificados: R1 " in log                       # base: only the shortened plate
    assert "reaproveitados 5: abertura, R2, R3.1, R3.2, tela final; recodificados 1: R1 " in log
    assert ad_files.count_frames(tmp / "002.mp4") == TOTAL - 6
    cached_blocks.check_timeline(tmp / "002.mp4", TOTAL - 6)
    a, b = decode(tmp / "001.mp4"), decode(tmp / "002.mp4")
    assert np.array_equal(a[36:], b[30:])                    # R2 onwards, shifted by 6 frames

    # an animation timed on the absolute frame changes every frame: every block is re-encoded
    (tmp / "timeline.js").write_text("// absolute", encoding="utf-8")
    log = cli(monkeypatch, capsys, edit, work, tmp / "003.mp4", "--blocks")
    assert "reaproveitados 2: abertura, tela final; recodificados 4:" in log      # opaque frames carry no marker


def test_failure_mid_encode_keeps_previous_outputs(built, monkeypatch, capsys):
    tmp, _, _ = built
    edit, work, out = tmp / "edit.json", tmp / "build", tmp / "001.mp4"
    before = {p: p.read_bytes() for p in (out, work / "stems" / "video.mp4", work / "stems" / "stems.json", work / "base.mp4")}
    receipt = (work / ".build-cache" / "compose.json").read_bytes()

    write_edit(tmp, R1={"text": "Ei"}, R3={"text": "Ei"})    # two takes, four blocks
    real = media_tools.run
    encodes = []

    def flaky(cmd, *a, **k):
        if any("rgbashift" in str(x) for x in cmd):
            encodes.append(1)
            if len(encodes) == 2:
                Path(cmd[-1]).write_bytes(b"half a block")
                raise RuntimeError("ffmpeg killed mid-encode")
        return real(cmd, *a, **k)

    monkeypatch.setattr(media_tools, "run", flaky)
    with pytest.raises(RuntimeError, match="killed"):
        cli(monkeypatch, capsys, edit, work, out, "--blocks", "--overwrite")
    for p, data in before.items():
        assert p.read_bytes() == data, f"{p.name} changed after a failed compose"
    assert (work / ".build-cache" / "compose.json").read_bytes() == receipt
    assert sorted(p.name for p in (work / "stems").iterdir()) == ["stems.json", "video.mp4"]
    leftovers = [p.name for p in (work / "cache" / "blocks").iterdir() if p.name.startswith(".")]
    assert leftovers == [], leftovers

    monkeypatch.setattr(media_tools, "run", real)
    log = cli(monkeypatch, capsys, edit, work, out, "--blocks", "--overwrite")
    # the block finished before the failure was published and is reused now
    assert "reaproveitados 4:" in log and "recodificados 3:" in log
    assert ad_files.count_frames(out) == TOTAL


def test_base_rebuild_touches_only_the_changed_plate(built_base, monkeypatch, capsys):
    tmp, _, _ = built_base
    edit, work = tmp / "edit.json", tmp / "build"
    base_a = decode(work / "base.mp4")
    manifest_a = json.loads((work / "base-blocks.json").read_text(encoding="utf-8"))
    # the single pass base of the same edit: same pixels up to encoding noise (same colour handling)
    cli(monkeypatch, capsys, edit, tmp / "single", tmp / "s.mp4", "--stages", "words,overlay,base")
    q = psnr(base_a, decode(tmp / "single" / "base.mp4"))
    assert q.min() > 45, f"block base vs single-pass base: min {q.min():.1f} dB"
    # the matrix tag decides how compose converts the UI to YUV: it must stay unspecified, as in the single pass
    matrix = lambda p: stream(p, "video").get("color_space", "unknown")
    assert matrix(work / "base.mp4") == matrix(tmp / "single" / "base.mp4") == "unknown"

    write_edit(tmp, R3={"frame": {"cropX": 0, "cropY": 0, "scale": 1.1}})
    log = cli(monkeypatch, capsys, edit, work, tmp / "001.mp4", "--blocks", "--stages", "base")
    assert "base: 5 blocos; reaproveitados: abertura, R1, R2, tela final; recodificados: R3 " in log
    base_b = decode(work / "base.mp4")
    ed = adlib.load_edit(edit)
    r3 = set(frames_of(ed, "R3"))
    for i in range(TOTAL):
        assert np.array_equal(base_a[i], base_b[i]) != (i in r3), f"base frame {i}"
    manifest_b = json.loads((work / "base-blocks.json").read_text(encoding="utf-8"))
    assert [s["key"] for s in manifest_a["segments"]][:3] == [s["key"] for s in manifest_b["segments"]][:3]


def test_compose_without_block_base_falls_back_to_single_pass(setup, monkeypatch, capsys):
    tmp, _ = setup
    edit, work = write_edit(tmp), tmp / "build"
    cli(monkeypatch, capsys, edit, work, tmp / "001.mp4")                    # single pass
    log = cli(monkeypatch, capsys, edit, work, tmp / "002.mp4", "--blocks", "--stages", "compose")
    assert "não foi montada por blocos" in log and "compose: imagem final reaproveitada" in log
    monkeypatch.setenv(cached_blocks.BLOCKS_ENV, "1")                                # machine default
    log = cli(monkeypatch, capsys, edit, work, tmp / "003.mp4", "--stages", "base,compose")
    assert "base: reconstruindo montagem de imagem por blocos" in log and "compose: 7 blocos" in log
    log = cli(monkeypatch, capsys, edit, work, tmp / "004.mp4", "--no-blocks", "--stages", "base,compose")
    assert "base: reconstruindo montagem de imagem\n" in log and "compose: codificando imagem final" in log


def test_frames_failure_keeps_the_previous_render(setup, monkeypatch, capsys):
    tmp, calls = setup
    edit, work = write_edit(tmp), tmp / "build"
    cli(monkeypatch, capsys, edit, work, tmp / "001.mp4", "--stages", "words,overlay,frames")
    before = {p.name: p.read_bytes() for p in (work / "ov").iterdir()}
    rects = (work / "rects.json").read_bytes()

    real_run = subprocess.run

    def dying(args, **kwargs):
        if args[0] == "node":
            out = Path(args[3])
            out.mkdir()
            write_png(out / "o_0000.png", np.zeros((1920, 1080, 4), np.uint8))   # killed after one frame
            raise subprocess.CalledProcessError(1, args)
        return real_run(args, **kwargs)

    monkeypatch.setattr(subprocess, "run", dying)
    (tmp / "timeline.js").write_text("// absolute", encoding="utf-8")
    with pytest.raises(subprocess.CalledProcessError):
        cli(monkeypatch, capsys, edit, work, tmp / "001.mp4", "--stages", "overlay,frames")
    assert {p.name: p.read_bytes() for p in (work / "ov").iterdir()} == before
    assert (work / "rects.json").read_bytes() == rects
    assert not list(work.glob(".ov-*")) and not list(work.glob(".rects-*"))


def test_short_plate_never_reaches_the_base(built_base, monkeypatch, capsys):
    tmp, _, _ = built_base
    edit, work = tmp / "edit.json", tmp / "build"
    before = (work / "base.mp4").read_bytes()
    write_edit(tmp, R3={"end": 3.9})                         # the raw file has only 3.6 s
    with pytest.raises(RuntimeError, match="frames, expected"):
        cli(monkeypatch, capsys, edit, work, tmp / "001.mp4", "--blocks", "--stages", "words,base")
    assert (work / "base.mp4").read_bytes() == before
    assert not (work / "base-blocks.json").exists()          # the receipt was invalidated with it
    assert not [p.name for p in (work / "cache" / "blocks").iterdir() if p.name.startswith(".")]


def test_check_timeline_rejects_a_gap(setup):
    tmp, _ = setup
    a = tmp / "a.mp4"
    media_tools.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:s=64x64:r=30:d=0.5",
                     "-vf", "select='not(eq(n\\,7))'", "-fps_mode", "passthrough", "-c:v", "libx264", str(a)])
    with pytest.raises(RuntimeError, match="not continuous|expected"):
        cached_blocks.check_timeline(a, 14)


def test_join_ignores_a_short_last_frame_in_a_block(setup):
    # Real Pixel copy, 09/12: the ramp plate R1 and R11 gave base blocks whose last frame was a few
    # ticks short (97 frames, 3.233008 s at 1/15360), and the concat demuxer started the next block
    # that early: «timestamps not continuous at the block joints (steps [507, 512])».
    tmp, _ = setup
    files, metas = [], []
    for i, (n, color) in enumerate([(10, "gray"), (7, "white"), (5, "black")]):
        p = tmp / f"blk{i}.mp4"
        last = "if(eq(N\\,%d)\\,DURATION-5\\,DURATION)" % (n - 1)
        enc = tmp / f"enc{i}.mp4"
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={color}:s=64x64:r=30:d=1",
                         "-frames:v", str(n), "-c:v", "libx264", "-g", "1", "-video_track_timescale", "15360", str(enc)])
        # stream copy: packet durations are in 1/15360 here, so the last frame loses 5 ticks
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-i", str(enc), "-c", "copy", "-bsf:v", f"setts=duration='{last}'", str(p)])
        files.append(p)
        metas.append({"frames": n, "extradata": "same"})
    durations = [float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                       str(p)], capture_output=True, text=True).stdout) for p in files]
    assert durations[0] < 10 / 30 - 1e-4                      # the defect is really in the block
    out = tmp / "joined.mp4"
    cached_blocks.join_blocks(files, metas, 22, out, [], 30)          # check_timeline inside: one step, from 0


def test_every_test_gets_the_first_build_untouched_and_a_changed_mold_stops_the_suite(tmp_path):
    molds = Molds(tmp_path / "molds")
    made = []

    def make(site: Path):
        made.append(1)
        (site / "cache").mkdir(parents=True)
        (site / "empty").mkdir()
        (site / "cache" / "plate").write_bytes(b"1")
        (site / "v_R1").hardlink_to(site / "cache" / "plate")
        (site / "gone").write_bytes(b"3")
        (site / "path.txt").write_text(str(site), encoding="utf-8")
        return "log"

    def state(folder: Path) -> list:
        return [file_stamp(p) for p in sorted(folder.rglob("*")) if p.is_file()]        # what the receipts compare

    site, log = molds.workspace("m", make)
    before, stamps = fingerprint(site), state(site)
    assert log == "log" and (site / "v_R1").samefile(site / "cache" / "plate")          # linked as the build left it
    assert not any(p.samefile(molds.folder("m") / p.relative_to(site)) for p in site.rglob("*") if p.is_file())
    (site / "v_R1").write_bytes(b"in place")                                            # through the link, into the cache
    (site / "gone").unlink()
    (site / "new").write_bytes(b"x")
    os.utime(site / "path.txt", ns=(1, 1))
    again, _ = molds.workspace("m", make)
    assert made == [1] and again == site and fingerprint(site) == before and state(site) == stamps
    (molds.folder("m") / "path.txt").write_text("x", encoding="utf-8")
    with pytest.raises(AssertionError, match="alterado"):
        molds.workspace("m", make)

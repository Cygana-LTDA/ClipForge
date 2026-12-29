"""media/matte.py and the command of the ad, scripts/recorte/matte.py (2026-12-10, Cygana react «site feito por IA», nota geral item 2 e frente A item 4).

The Skill had no cutout: the person over the site was matted by a lot script (tools/matte.py) with RVM
in ONNX, and the cover photo by another (matte_still.py). These tests run the pipeline with a fake
network that writes its own recurrent history into the alpha, so the warm-up, the pause cuts and the
cache are checked without the model; the real model only runs when it is on the machine (it never
goes to Git: GPL-3.0)."""
import json
import shutil
import subprocess
import sys

import numpy as np
import pytest

import matte as command
import module_home
from media import matte

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")


class FakeRvm:
    """Stand-in for the ONNX session: r1o = r1i + 1, so the state counts the passes since the last
    reset; pha = 10 x that count (/255) and fgr = the input."""

    def __init__(self):
        self.calls = 0

    def run(self, _outputs, feeds):
        self.calls += 1
        hist = float(feeds["r1i"].reshape(-1)[0]) + 1.0
        src = feeds["src"]
        pha = np.full((1, 1, src.shape[2], src.shape[3]), min(hist, 25) * 10 / 255.0, np.float32)
        r = np.full((1, 1, 1, 1), hist, np.float32)
        return [src, pha, r, r, r, r]


@pytest.fixture
def fake_model(tmp_path, monkeypatch):
    model = tmp_path / "rvm.onnx"
    model.write_bytes(b"not a real model")
    monkeypatch.setenv(matte.MODEL_ENV, str(model))
    sessions = []
    monkeypatch.setattr(matte, "_session", lambda m: sessions.append(FakeRvm()) or sessions[-1])
    return sessions


def _cut_video(path, seconds_a=1.0, seconds_b=1.0):
    """Two visibly different scenes joined at `seconds_a`, like the pieces of a paused iPhone recording.
    Both move: a frozen picture would reuse the previous output (repeated frames)."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=180x320:r=30:d={seconds_a}",
                    "-f", "lavfi", "-i", f"smptebars=s=180x320:r=30:d={seconds_b},scroll=h=0.02", "-filter_complex",
                    "[0][1]concat=n=2:v=1:a=0,format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10",
                    str(path)], check=True)
    return path


def _gray_frames(path):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 320, 180).astype(float)


# ------------------------------------------------------------------ model lookup and licence

def test_missing_model_says_where_and_how(tmp_path, monkeypatch):
    monkeypatch.setenv(matte.MODEL_ENV, str(tmp_path / "nada.onnx"))
    with pytest.raises(matte.ModelMissing, match="--download") as e:
        matte.find_model()
    assert "GPL-3.0" in str(e.value) and matte.MODEL_ENV in str(e.value)
    explicit = tmp_path / "m.onnx"
    explicit.write_bytes(b"x")
    assert matte.find_model(explicit) == explicit          # --model wins over the environment


def test_model_is_never_versioned():
    # the release file is GPL-3.0: *.onnx and artifacts/ stay out of Git
    ignore = (module_home.MODULE_DIR.parent / ".gitignore").read_text(encoding="utf-8").split()
    assert "*.onnx" in ignore and "/artifacts/" in ignore
    assert matte.MODEL_URL.startswith("https://github.com/PeterL1n/RobustVideoMatting/releases/download/")
    assert len(matte.MODEL_SHA256) == 64


def test_default_model_comes_from_the_machine_folder_then_the_old_one(tmp_path, monkeypatch):
    monkeypatch.delenv(matte.MODEL_ENV, raising=False)
    monkeypatch.setattr(matte, "MODEL_DIR", tmp_path / "home")
    monkeypatch.setattr(matte.media_cache, "legacy_checkouts", lambda: [tmp_path / "worktree", tmp_path / "principal"])
    with pytest.raises(matte.ModelMissing, match="home"):
        matte.find_model()
    old = tmp_path / "principal" / matte.LEGACY_MODEL_SUBDIR
    old.mkdir(parents=True)
    (old / matte.MODEL_NAME).write_bytes(b"x")
    assert matte.find_model() == old / matte.MODEL_NAME
    (tmp_path / "home").mkdir()
    for name, _ in matte.MODELS.values():
        (tmp_path / "home" / name).write_bytes(b"x")
    assert matte.find_model() == tmp_path / "home" / matte.MODEL_NAME
    assert matte.find_model("resnet50") == tmp_path / "home" / "rvm_resnet50_fp32.onnx"


def test_a_model_outside_the_table_is_refused_unless_asked(tmp_path, monkeypatch):
    model = tmp_path / "m.onnx"
    model.write_bytes(b"corrompido")
    src = tmp_path / "bruto.mp4"
    src.write_bytes(b"x")
    monkeypatch.delenv(matte.UNKNOWN_ENV)
    with pytest.raises(matte.ModelUnknown, match="allow-unknown-model"):
        matte.matte_key(src, 0.0, 3, model=model)
    with pytest.raises(matte.ModelUnknown):
        matte.matte_still(src, model=model)
    monkeypatch.setenv(matte.UNKNOWN_ENV, "1")
    assert matte.matte_key(src, 0.0, 3, model=model)[2] == model
    monkeypatch.delenv(matte.UNKNOWN_ENV)
    digest = matte.media_cache.source_id(model).split(":")[1]
    monkeypatch.setitem(matte.MODELS, "teste", (model.name, digest))
    assert matte.matte_key(src, 0.0, 3, model=model)[2] == model


# ------------------------------------------------------------------ warm-up and cuts

@pytest.mark.parametrize("start,warmup,cuts,want", [
    (2.0, 1.0, [], 30),
    (0.4, 1.0, [], 12),                 # the file starts before the warm-up would
    (2.0, 1.0, [1.5], 15),              # never across a pause cut before the take
    (2.0, 1.0, [2.0], 0),               # a cut on the first frame: no warm-up at all
    (2.0, 1.0, [2.5, 0.5], 30),         # cuts after the start or before the warm-up do not matter
    (2.0, 0.0, [], 0),
])
def test_warm_up_respects_the_pause_cuts(start, warmup, cuts, want):
    assert matte.warm_frames(start, warmup, cuts) == want


@needs_ffmpeg
def test_scdet_finds_the_joint_of_a_paused_recording(tmp_path):
    src = _cut_video(tmp_path / "pausa.mp4")
    assert matte.detect_cuts(src, 0.3, 1.8) == [1.0]
    assert matte.detect_cuts(src, 0.0, 0.9) == []


@needs_ffmpeg
def test_warm_up_stops_at_the_cut_and_the_state_restarts_inside_the_take(tmp_path, fake_model):
    src = _cut_video(tmp_path / "pausa.mp4")
    # take 0.8-1.1 s with 0.2 s of warm-up: 6 warm frames, then the cut at 1.0 s (kept frame 6)
    r = matte.matte_frames(src, 0.8, 9, width=180, warmup=0.2)
    info = r["info"]
    assert not r["cached"] and info["frames"] == 9 and info["warmupFrames"] == 6
    assert info["cuts"] == [1.0] and info["innerCuts"] == [1.0]
    hist = np.round(_gray_frames(r["pha"]).mean(axis=(1, 2)) / 10)
    # 6 warm passes, then one pass per frame; at the cut the state is zeroed and the first frame of the
    # new piece settles with SETTLE_PASSES passes
    s = matte.SETTLE_PASSES
    assert hist.tolist() == [7, 8, 9, 10, 11, 12, s, s + 1, s + 2]
    # a take that starts right after the cut warms up only on its own piece
    r2 = matte.matte_frames(src, 1.1, 3, width=180, warmup=0.5)
    assert r2["info"]["warmupFrames"] == 3
    assert np.round(_gray_frames(r2["pha"]).mean(axis=(1, 2)) / 10).tolist() == [4, 5, 6]


@needs_ffmpeg
def test_explicit_cuts_replace_scdet_and_a_first_frame_without_history_settles(tmp_path, fake_model):
    src = _cut_video(tmp_path / "pausa.mp4")
    r = matte.matte_frames(src, 0.0, 3, width=180, warmup=1.0, cuts=[])
    assert r["info"]["warmupFrames"] == 0 and r["info"]["cuts"] == []
    s = matte.SETTLE_PASSES
    assert np.round(_gray_frames(r["pha"]).mean(axis=(1, 2)) / 10).tolist() == [s, s + 1, s + 2]


@needs_ffmpeg
def test_cache_by_content_and_request(tmp_path, fake_model):
    src = _cut_video(tmp_path / "a.mp4")
    first = matte.matte_frames(src, 0.2, 4, width=180, warmup=0.1)
    copy = tmp_path / "copia renomeada.mp4"
    shutil.copyfile(src, copy)
    again = matte.matte_frames(copy, 0.2, 4, width=180, warmup=0.1)     # same content, other path: hit
    assert again["cached"] and again["fgr"] == first["fgr"] and len(fake_model) == 1
    other = matte.matte_frames(src, 0.2, 4, width=180, warmup=0.2)      # another request: miss
    assert not other["cached"] and other["fgr"] != first["fgr"]
    fgr = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=pix_fmt,color_space,nb_frames",
                          "-of", "json", str(first["fgr"])], capture_output=True, text=True, check=True).stdout
    s = json.loads(fgr)["streams"][0]
    assert s["pix_fmt"] == "yuv444p" and s["color_space"] == "bt709"


def _video(path, fps, seconds=1.0):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=180x320:r={fps}:d={seconds}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10", "-pix_fmt", "yuv420p", str(path)], check=True)
    return path


@needs_ffmpeg
def test_a_repeated_frame_of_the_fps_conversion_reuses_the_previous_output(tmp_path, fake_model):
    src = _video(tmp_path / "24.mp4", 24)
    r = matte.matte_frames(src, 0.0, 30, width=180, cuts=[])
    info = r["info"]
    assert info["fpsConversion"] == {"sourceFps": 24.0, "fps": 30, "kind": "duplicate"}
    assert info["duplicatedFrames"] == 6 and info["networkFrames"] == 24 and info["matteVersion"] == "matte-v2"
    hist = np.round(_gray_frames(r["pha"]).mean(axis=(1, 2)) / 10)
    # the fake alpha counts the passes: it stays put on each copy and never skips a new frame
    steps = np.diff(hist[:20])                                  # the fake saturates at 25 passes
    assert set(steps.tolist()) == {0.0, 1.0}
    assert fake_model[0].calls == 24 - 1 + matte.SETTLE_PASSES   # the first frame settles
    same = matte.matte_frames(_video(tmp_path / "30.mp4", 30), 0.0, 30, width=180, cuts=[])["info"]
    assert same["duplicatedFrames"] == 0 and same["networkFrames"] == 30 and same["fpsConversion"]["kind"] == "none"


@needs_ffmpeg
def test_a_new_version_keeps_the_finished_matte_of_the_previous_one(tmp_path, fake_model, monkeypatch):
    # an approved piece with "matte": "auto" finds its matte by the key: a bump must not redo it in silence
    src = _cut_video(tmp_path / "a.mp4")
    ask = dict(width=180, warmup=0.1)
    with monkeypatch.context() as m:
        m.setattr(matte, "MATTE_VERSION", "matte-v1")
        m.setattr(matte, "PREVIOUS_VERSIONS", ())
        old = matte.matte_frames(src, 0.2, 4, **ask)
        old_key = matte.matte_key(src, 0.2, 4, **ask)[1]
    assert matte.matte_key(src, 0.2, 4, **ask)[1] == old_key
    kept = matte.matte_frames(src, 0.2, 4, **ask)
    assert kept["cached"] and kept["pha"] == old["pha"] and len(fake_model) == 1
    # another request is a matte of the current version
    assert matte.matte_frames(src, 0.2, 5, **ask)["info"]["matteVersion"] == matte.MATTE_VERSION
    # a renewal is asked for, and from then on it answers for the build too
    new = matte.matte_frames(src, 0.2, 4, renew=True, **ask)
    assert not new["cached"] and new["pha"] != old["pha"] and old["pha"].is_file()
    assert matte.matte_frames(src, 0.2, 4, **ask)["pha"] == new["pha"]


@needs_ffmpeg
def test_other_mattes_of_the_same_interval_are_named(tmp_path, fake_model, monkeypatch):
    src = _cut_video(tmp_path / "a.mp4")
    assert matte.other_mattes_hint(src, 0.2, 4) == ""
    matte.matte_frames(src, 0.1, 10, width=180, warmup=0.1)
    hint = matte.other_mattes_hint(src, 0.2, 4)
    assert "rvm.onnx" in hint and "0.10-0.43 s" in hint and matte.MODEL_ENV in hint
    assert matte.other_mattes_hint(src, 0.2, 30) == ""          # it does not cover the interval


@needs_ffmpeg
def test_cli_defaults_to_the_whole_file_and_previews(tmp_path, fake_model):
    src = _video(tmp_path / "a.mp4", 30, 0.5)
    out, other = tmp_path / "um", tmp_path / "outro"
    assert command.main([str(src), "--out", str(out), "--cuts", "none", "--preview"]) == 0
    assert matte.read_matte_folder(out)["info"]["frames"] == 15
    assert (out / "previa.mp4").is_file() and (out / "previa.png").is_file()
    assert command.main([str(src), "--start", "0.2", "--out", str(other), "--cuts", "none", "--warmup", "0.1"]) == 0
    assert matte.read_matte_folder(other)["info"]["frames"] == 9
    # a finished folder, against another one: the seconds they share
    assert command.main([str(out), "--preview", "--compare", str(other)]) == 2                    # never overwrites
    assert command.main([str(out), "--preview", "--compare", str(other), "--overwrite"]) == 0
    size = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-show_entries", "stream=width,nb_read_frames",
                           "-of", "csv=p=0", str(out / "previa.mp4")], capture_output=True, text=True, check=True).stdout
    assert size.strip() == f"{4 * command.PANEL_W},9"
    assert not list(out.glob(".previa*"))
    stranger = tmp_path / "estranho"
    assert command.main([str(_cut_video(tmp_path / "b.mp4")), "--end", "0.2", "--out", str(stranger), "--cuts", "none"]) == 0
    assert command.main([str(out), "--preview", "--compare", str(stranger), "--overwrite"]) == 2


@needs_ffmpeg
def test_cli_out_folder_is_what_layers_read(tmp_path, fake_model):
    src = _cut_video(tmp_path / "a.mp4")
    out = tmp_path / "matte" / "R1"
    assert command.main([str(src), "--start", "0.2", "--end", "0.4", "--out", str(out), "--warmup", "0.1",
                       "--cuts", "none"]) == 0
    m = matte.read_matte_folder(out)
    assert m["info"]["frames"] == 6 and m["info"]["start"] == 0.2 and m["fgr"].is_file()
    # never overwrites a folder that already holds a matte
    assert command.main([str(src), "--start", "0.2", "--end", "0.4", "--out", str(out), "--cuts", "none"]) == 2
    with pytest.raises(FileNotFoundError, match="matte.json"):
        matte.read_matte_folder(tmp_path)


@needs_ffmpeg
def test_still_is_an_rgba_png_with_alpha_levels(tmp_path, fake_model):
    photo = tmp_path / "foto.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=360x640", "-frames:v", "1",
                    str(photo)], check=True)
    out = tmp_path / "recorte.png"
    # fake alpha after 6 passes = 60/255; levels 0,100 stretch it to 153
    assert command.main(["--still", str(photo), "--out", str(out), "--levels", "0,100"]) == 0
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                         capture_output=True, check=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(1920, 1080, 4)
    assert abs(int(px[..., 3].mean()) - 153) <= 1
    assert command.main(["--still", str(photo), "--out", str(out)]) == 2          # never overwrites


# ------------------------------------------------------------------ the real model (only where it is installed)

def _real_model():
    try:
        return matte.find_model()
    except matte.ModelMissing:
        return None


@needs_ffmpeg
@pytest.mark.skipif(_real_model() is None, reason="modelo RVM ausente (CLIPFORGE_RVM_MODEL ou ~/.cache/clipforge/rvm)")
def test_real_rvm_on_a_few_small_frames(tmp_path):
    src = tmp_path / "pessoa.mp4"
    # a bright figure on a flat background; only shapes and ranges are checked, not the matting quality
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x305070:s=180x320:r=30:d=0.5",
                    "-vf", "drawbox=x=50:y=60:w=80:h=200:color=0xE0C0A0:t=fill,format=yuv420p",
                    "-c:v", "libx264", "-preset", "ultrafast", str(src)], check=True)
    r = matte.matte_frames(src, 0.1, 4, width=180, warmup=0.1, cuts=[])
    pha = _gray_frames(r["pha"])
    assert pha.shape == (4, 320, 180) and 0 <= pha.min() <= pha.max() <= 255
    still = matte.matte_still(src.with_suffix(".mp4"), width=180, passes=2)
    assert still["png"].is_file()


def test_the_model_asked_for_is_published_only_when_it_is_the_one(tmp_path):
    """Without the network: the «release» is a file of this machine."""
    import hashlib
    release = tmp_path / "rvm.onnx"
    release.write_bytes(b"pesos")
    right, dest = hashlib.sha256(b"pesos").hexdigest(), tmp_path / "modelos" / "rvm.onnx"
    dest.parent.mkdir()
    with pytest.raises(RuntimeError, match="diferente do esperado"):
        matte.download_model(dest, release.as_uri(), "0" * 64)
    assert list(dest.parent.iterdir()) == []
    assert matte.download_model(dest, release.as_uri(), right) == dest and dest.read_bytes() == b"pesos"


@needs_ffmpeg
def test_a_loose_matte_is_converted_by_the_grade_of_the_ad(tmp_path, fake_model, monkeypatch):
    import adcolor
    asked, seen, real = [], [], matte.matte_frames
    monkeypatch.setattr(adcolor, "raw", lambda *a: asked.append(a) or "negate")
    monkeypatch.setattr(matte, "matte_frames", lambda *a, **k: seen.append(k["convert"]) or real(*a, **k))
    src = _video(tmp_path / "a.mp4", 30, 0.2)
    assert command.main([str(src), "--edit", "edit.json", "--out", str(tmp_path / "R1"), "--cuts", "none", "--warmup", "0"]) == 0
    assert asked == [("edit.json", str(src), False, 30)] and seen == ["negate"]


def test_the_command_of_the_cut_out_opens_from_any_folder(tmp_path):
    done = subprocess.run([sys.executable, command.__file__, "--help"], cwd=tmp_path, capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert done.returncode == 0 and "--preview" in done.stdout, done.stderr

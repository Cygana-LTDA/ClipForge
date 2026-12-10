"""scripts/matte.py (2026-12-10, Cygana react «site feito por IA», nota geral item 2 e frente A item 4).

The Skill had no cutout: the person over the site was matted by a lot script (tools/matte.py) with RVM
in ONNX, and the cover photo by another (matte_still.py). These tests run the pipeline with a fake
network that writes its own recurrent history into the alpha, so the warm-up, the pause cuts and the
cache are checked without the model; the real model only runs when it is on the machine (it never
goes to Git: GPL-3.0)."""
import json
import shutil
import subprocess

import numpy as np
import pytest

import matte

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
    """Two visibly different scenes joined at `seconds_a`, like the pieces of a paused iPhone recording."""
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"testsrc2=s=180x320:r=30:d={seconds_a}",
                    "-f", "lavfi", "-i", f"smptebars=s=180x320:r=30:d={seconds_b}", "-filter_complex",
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
    ignore = (matte.REPO / ".gitignore").read_text(encoding="utf-8").split()
    assert "*.onnx" in ignore and "/artifacts/" in ignore
    assert matte.MODEL_URL.startswith("https://github.com/PeterL1n/RobustVideoMatting/releases/download/")
    assert len(matte.MODEL_SHA256) == 64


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


@needs_ffmpeg
def test_cli_out_folder_is_what_layers_read(tmp_path, fake_model):
    src = _cut_video(tmp_path / "a.mp4")
    out = tmp_path / "matte" / "R1"
    assert matte.main([str(src), "--start", "0.2", "--end", "0.4", "--out", str(out), "--warmup", "0.1",
                       "--cuts", "none"]) == 0
    m = matte.read_matte_folder(out)
    assert m["info"]["frames"] == 6 and m["info"]["start"] == 0.2 and m["fgr"].is_file()
    # never overwrites a folder that already holds a matte
    assert matte.main([str(src), "--start", "0.2", "--end", "0.4", "--out", str(out), "--cuts", "none"]) == 2
    with pytest.raises(FileNotFoundError, match="matte.json"):
        matte.read_matte_folder(tmp_path)


@needs_ffmpeg
def test_still_is_an_rgba_png_with_alpha_levels(tmp_path, fake_model):
    photo = tmp_path / "foto.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=360x640", "-frames:v", "1",
                    str(photo)], check=True)
    out = tmp_path / "recorte.png"
    # fake alpha after 6 passes = 60/255; levels 0,100 stretch it to 153
    assert matte.main(["--still", str(photo), "--out", str(out), "--levels", "0,100"]) == 0
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                         capture_output=True, check=True).stdout
    px = np.frombuffer(raw, np.uint8).reshape(1920, 1080, 4)
    assert abs(int(px[..., 3].mean()) - 153) <= 1
    assert matte.main(["--still", str(photo), "--out", str(out)]) == 2          # never overwrites


# ------------------------------------------------------------------ the real model (only where it is installed)

def _real_model():
    try:
        return matte.find_model()
    except matte.ModelMissing:
        return None


@needs_ffmpeg
@pytest.mark.skipif(_real_model() is None, reason="modelo RVM ausente (CLIPFORGE_RVM_MODEL ou artifacts/vertical-ad/_models/rvm)")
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

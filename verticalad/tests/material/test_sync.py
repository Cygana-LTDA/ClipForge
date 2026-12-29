"""sync.py: where each piece of each take falls in the reference, by the audio (2026-12-10).

Cygana react «site feito por IA» (07/12): the iPhone takes were placed on the OBS screen recording by a
one-off NCC script; the IMG_0252 was recorded with pauses (the iPhone joins the pieces in one file) and
the whole-file correlation of 0.22 looked like an out-of-sync narration. Here a synthetic reference of
noise bursts is cut into a take with a pause, at another gain and with its own noise."""
import json
import shutil
import subprocess
import wave

import numpy as np
import pytest

import sync

SR = 16000
needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs FFmpeg")


def _speechlike(seconds: float, seed: int = 7) -> np.ndarray:
    """Noise in bursts of 80-400 ms with random levels and gaps: an envelope with shape, like speech."""
    rng = np.random.default_rng(seed)
    out = np.zeros(int(seconds * SR), np.float32)
    t = 0
    while t < len(out):
        n = int(rng.uniform(0.08, 0.4) * SR)
        out[t:t + n] = rng.normal(0, 1, len(out[t:t + n])) * 10 ** (rng.uniform(-35, -8) / 20)
        t += n + int(rng.uniform(0.03, 0.25) * SR)
    return out


def _take(ref: np.ndarray, spans, gain=0.3, noise_db=-55, seed=3) -> np.ndarray:
    rng = np.random.default_rng(seed)
    a = np.concatenate([ref[int(s * SR):int(e * SR)] for s, e in spans]) * gain
    return (a + rng.normal(0, 10 ** (noise_db / 20), len(a))).astype(np.float32)


def _wav(path, a):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(a, -1, 1) * 32767).astype(np.int16).tobytes())
    return path


@needs_ffmpeg
def test_cli_uses_the_picture_cut_and_writes_the_tables(tmp_path):
    ref = _speechlike(40)
    take = _take(ref, [(5, 12), (13, 18)])                                # a 1 s pause: too short for the audio alone
    _wav(tmp_path / "ref.wav", ref)
    _wav(tmp_path / "take.wav", take)
    # the iPhone joint shows as a jump of the picture at 7 s
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=160x284:r=30:d=7",
                    "-f", "lavfi", "-i", "color=c=blue:s=160x284:r=30:d=5", "-i", str(tmp_path / "take.wav"),
                    "-filter_complex", "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-map", "2:a",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", str(tmp_path / "IMG_0252.mov")],
                   check=True)
    out, md = tmp_path / "sync.json", tmp_path / "sync.md"
    assert sync.main([str(tmp_path / "ref.wav"), str(tmp_path / "IMG_0252.mov"), "--out", str(out), "--md", str(md)]) == 0
    doc = json.loads(out.read_text(encoding="utf-8"))
    assert doc["schema"] == "clipforge.vertical-ad-sync" and doc["version"] == 1 and len(doc["refs"]) == 1
    t = doc["takes"][0]
    assert t["cuts"] and abs(t["cuts"][0] - 7.0) < 0.05
    # AAC priming shifts the take by a few ms; the offsets stay within 30 ms
    assert [p["split"] for p in t["pieces"]] == ["início", "imagem"]
    assert abs(t["pieces"][0]["offset"] - 5) < 0.03 and abs(t["pieces"][1]["offset"] - 6) < 0.03
    text = md.read_text(encoding="utf-8")
    assert "### IMG_0252.mov" in text and "+6,0" in text and "imagem" in text
    # never overwrites
    assert sync.main([str(tmp_path / "ref.wav"), str(tmp_path / "IMG_0252.mov"), "--out", str(out)]) == 2


def test_the_table_says_the_reference_of_each_piece_and_what_has_no_pair():
    piece = {"start": 0.0, "end": 8.0, "ref": 0, "offset": 10.0, "refStart": 10.0, "refEnd": 18.0, "corr": 0.95, "split": "início", "check": None}
    other = {**piece, "start": 8.0, "end": 17.0, "ref": 1, "offset": 22.0, "refStart": 30.0, "refEnd": 39.0, "split": "correlação"}
    md = sync.markdown({"refs": ["Tela 2.mp4", "Tela 3.mp4"], "takes": [{"file": "IMG_0252.MOV", "pieces": [piece, other]}]})
    assert "1 = `Tela 2.mp4`, 2 = `Tela 3.mp4`" in md and "| 2 |" in md and "+22,00" in md
    lost = {**other, "ref": None, "offset": None, "refStart": None, "refEnd": None, "corr": 0.31, "check": "sem par"}
    assert "não está na referência" in sync.markdown({"refs": ["r.mp4"], "takes": [{"file": "t.mov", "pieces": [piece, lost]}]})

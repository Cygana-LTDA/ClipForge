"""music.py apply updates stems/stems.json (2026-12-10): review.py reviews the manifest's `output`,
so after a remix it must review the remix, not the previous delivery (Shiva Switch parte 2 item 7,
known gap of 1.4.0). Synthetic workspace with stems (lavfi) and a hand-made catalog under tmp_path;
needs ffmpeg/ffprobe."""
import hashlib
import json
import shutil
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
import pytest

import music
import review

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "trilha" / "music.py"
FPS, TOTAL = 30, 8.0
CREATED = "2026-12-01T00:00:00Z"

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None,
                                reason="ffmpeg/ffprobe not on PATH")


def ff(*args):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def md5(p: Path) -> str:
    return hashlib.md5(p.read_bytes()).hexdigest()


def track(folder: Path, tid: str = "faixa") -> None:
    """20 s of kicks at 120 BPM, louder from 8 s; licence note and a catalog entry written by hand."""
    sr = 44100
    t = np.arange(20 * sr) / sr
    ph = np.mod(t, 0.5)
    x = np.sin(2 * np.pi * 60 * ph) * np.exp(-ph * 12) * np.where(t >= 8, 0.6, 0.15)
    with wave.open(str(folder / f"{tid}.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((x * 32767).astype(np.int16).tobytes())
    (folder / f"{tid} - licença.txt").write_text('Faixa: "Teste", de Teste\nLicença: licença de teste\n', encoding="utf-8")
    (folder / "catalogo.json").write_text(json.dumps({"schema": "clipforge.track-catalog", "version": 1, "tracks": [
        {"id": tid, "file": f"{tid}.wav", "licenseNote": f"{tid} - licença.txt", "bpm": 120.0, "dropAt": 8.0}]}),
        encoding="utf-8")


@pytest.fixture()
def ws(tmp_path):
    work = tmp_path / "work"; work.mkdir()
    ff("-f", "lavfi", "-i", f"sine=f=220:r=48000:d={TOTAL}", "-ac", "1", "-c:a", "pcm_s16le", work / "voice.wav")
    ff("-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={TOTAL}", "-c:a", "pcm_s16le", work / "sfx.wav")
    timing = {"fps": FPS, "frames": int(TOTAL * FPS), "total": TOTAL,
              "words": {"T1": [["ola", 1.2, 1.5]], "T2": [["compre", 4.2, 4.6]]}}
    (work / "timing.js").write_text(f"window.TIMING = {json.dumps(timing)};\n", encoding="utf-8")
    delivered = tmp_path / "001 - Teste.mp4"
    ff("-f", "lavfi", "-i", f"testsrc2=s=180x320:r={FPS}:d={TOTAL}", "-f", "lavfi", "-i", f"sine=f=440:d={TOTAL}",
       "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", delivered)
    edit = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "teste", "brand": "atomx",
            "source": "nao-usado.mov", "fps": FPS, "frame": {}, "intro": {"seconds": 1.0},
            "takes": [{"id": "T1", "start": 0, "end": 3, "text": "ola"}, {"id": "T2", "start": 3, "end": 6, "text": "compre"}],
            "endCard": {"seconds": 1.0},
            "mix": {"lufs": -14, "truePeak": -1.5, "musicDb": -5, "sfxDb": -3, "duckThreshold": 0.022, "duckRatio": 4.5},
            "overlay": {"timeline": "timeline.js"}, "output": str(delivered)}
    (tmp_path / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    tracks = tmp_path / "trilhas"; tracks.mkdir()
    track(tracks)
    return {"root": tmp_path, "work": work, "edit": tmp_path / "edit.json", "delivered": delivered, "tracks": tracks}


def with_stems(ws) -> dict:
    """What compose leaves behind: stems/video.mp4 and a manifest whose output is the delivery."""
    (ws["work"] / "stems").mkdir()
    ff("-i", ws["delivered"], "-map", "0:v", "-c", "copy", ws["work"] / "stems" / "video.mp4")
    doc = {"schema": "clipforge.vertical-ad-stems", "version": 1, "video": "stems/video.mp4", "voice": "voice.wav",
           "sfx": "sfx.wav", "fps": FPS, "frames": int(TOTAL * FPS), "total": TOTAL,
           "mix": {"lufs": -14, "truePeak": -1.5, "musicDb": -11, "sfxDb": -3, "duckThreshold": 0.022, "duckRatio": 4.5},
           "output": str(ws["delivered"].resolve()), "createdAt": CREATED}
    (ws["work"] / "stems" / "stems.json").write_text(json.dumps(doc, indent=1), encoding="utf-8")
    return doc


def apply(ws, out, *extra):
    return subprocess.run([sys.executable, str(SCRIPT), "apply", str(ws["edit"]), "--work", str(ws["work"]),
                           "--dir", str(ws["tracks"]), "--track", "faixa", "--output", str(out), *map(str, extra)],
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def test_apply_points_stems_at_the_remix_and_review_follows(ws):
    before = with_stems(ws)
    delivered_md5 = md5(ws["delivered"])
    out = ws["root"] / "002 - Teste (trilha).mp4"
    r = apply(ws, out, "--drop-on", "T2")
    assert r.returncode == 0, r.stderr
    st = json.loads((ws["work"] / "stems" / "stems.json").read_text(encoding="utf-8"))
    assert st["output"] == str(out.resolve())
    assert (st["music"], st["mixAudio"], st["apply"], st["trackId"]) == (
        "music/faixa/music.wav", "music/faixa/mix.wav", "music/faixa/apply.json", "faixa")
    for k in ("schema", "version", "video", "voice", "sfx", "fps", "frames", "total", "createdAt"):
        assert st[k] == before[k], k
    assert st["mix"]["musicDb"] == -5            # the settings of this mix (the edit's), not the old manifest's
    for k in ("music", "mixAudio", "apply"):
        assert (ws["work"] / st[k]).is_file(), k
    manifest = json.loads((ws["work"] / "music" / "faixa" / "apply.json").read_text(encoding="utf-8"))
    assert manifest["stemsUpdated"] is True and manifest["videoSource"] == "stems"
    # review.py now reviews the remix; the previous delivery is untouched
    ed = music.adlib.load_edit(str(ws["edit"]))
    assert review.delivered_video(ed, ws["work"]) == (out.resolve(), "stems/stems.json")
    assert md5(ws["delivered"]) == delivered_md5

    # a second remix moves the manifest again; the first remix stays as it was
    first_md5 = md5(out)
    out2 = ws["root"] / "003 - Teste (trilha 2).mp4"
    r = apply(ws, out2, "--drop-on", "T1")
    assert r.returncode == 0, r.stderr
    assert review.delivered_video(ed, ws["work"])[0] == out2.resolve()
    assert md5(out) == first_md5


def test_apply_without_stems_writes_no_manifest(ws):
    out = ws["root"] / "002 - sem stems.mp4"
    r = apply(ws, out, "--drop-on", "T2")
    assert r.returncode == 0, r.stderr
    assert not (ws["work"] / "stems").exists()
    manifest = json.loads((ws["work"] / "music" / "faixa" / "apply.json").read_text(encoding="utf-8"))
    assert manifest["stemsUpdated"] is False and manifest["videoSource"] == "delivered"


def test_failed_apply_leaves_the_manifest_alone(ws):
    with_stems(ws)
    sp = ws["work"] / "stems" / "stems.json"
    raw = sp.read_bytes()
    out = ws["root"] / "existe.mp4"
    out.write_bytes(b"nao mexa")
    assert apply(ws, out, "--drop-on", "T2").returncode == 2
    r = apply(ws, ws["root"] / "x.mp4", "--drop-on", "T9")                # unknown anchor
    assert r.returncode != 0
    assert sp.read_bytes() == raw and out.read_bytes() == b"nao mexa"


def test_update_stems_skips_a_manifest_rewritten_meanwhile(ws):
    """A build between the start of the apply and its end wins: the manifest is not touched."""
    before = with_stems(ws)
    sp = ws["work"] / "stems" / "stems.json"
    newer = {**before, "createdAt": "2026-12-02T00:00:00Z"}
    sp.write_text(json.dumps(newer), encoding="utf-8")
    raw = sp.read_bytes()
    mdir = ws["work"] / "music" / "faixa"
    assert music.update_stems(ws["work"], before, output=ws["root"] / "y.mp4", mdir=mdir, track_id="faixa",
                              mix={"musicDb": -5}) is False
    assert sp.read_bytes() == raw

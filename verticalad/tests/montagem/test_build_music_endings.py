"""ad_sound.stage_music endings (2026-12-02): music.file as a catalog id, generated tracks (musicgen)
that already fit the video keep their cadence (no fade-out), and `"ending": "outro"` places a
generated track's outro so its final hit lands on the last frame. Licensed tracks keep the exact
historical filter strings."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pytest

import ad_sound
import adlib
import speech
import track_catalog

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="ffmpeg not on PATH")

GEN_NOTE = """Faixa: "Tech 120 BPM (seed 1)", de ClipForge musicgen
Origem: gerada por código (musicgen.py)
BPM: 120
Virada: 1.000 s
Final: {outro:.3f} s (cadência)
Aprovação: pendente
"""


def _edit(tmp_path, music_block, total_takes=((0.0, 2.0),)):
    d = {"schema": "clipforge.vertical-ad-edit", "version": 1, "title": "t", "brand": "irisac", "source": "raw.mp4",
         "fps": 30, "intro": {"seconds": 1.0}, "endCard": {"seconds": 1.0},
         "takes": [{"id": f"R{i + 1}", "start": a, "end": b} for i, (a, b) in enumerate(total_takes)],
         "overlay": {"timeline": "timeline.js"}, "output": "x.mp4", "music": music_block}
    p = tmp_path / "edit.json"
    p.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
    return adlib.load_edit(p)


def _tone(path: Path, parts):
    """parts: [(freq, seconds)] concatenated into a stereo 48 kHz WAV."""
    ins, labels = [], []
    for i, (f, s) in enumerate(parts):
        ins += ["-f", "lavfi", "-i", f"sine=f={f}:r=48000:d={s}"]
        labels.append(f"[{i}]")
    subprocess.run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", "".join(labels) + f"concat=n={len(parts)}:v=0:a=1,pan=stereo|c0=c0|c1=c0",
                    "-c:a", "pcm_s16le", str(path)], check=True)


def _tr(**kw):
    return {"path": Path("t.wav"), "id": "t", "generated": False, "bpm": None, "dropAt": 2.0, "outroAt": None, "duration": 30.0, **kw}


# ------------------------------------------------------------------ filter strings

def test_licensed_tracks_keep_the_historical_filters(tmp_path):
    ending = {"start": 20.0, "at": "end-0.5", "gainDb": 6, "fadeOutAfter": 3.47, "fadeDur": 0.6}
    ed = _edit(tmp_path, {"file": "t.wav", "license": "x", "dropAt": 2.0, "dropOn": "R1", "bpm": 120, "ending": ending})
    m = ed.data["music"]
    fc, _ = ad_sound.music_filter(ed, m, _tr(bpm=120))
    start, xf = 2.0 - 1.0, ed.end_card - 0.5
    bar = 2.0; pos = start + xf; es = pos + round((20.0 - pos) / bar) * bar
    assert fc == (f"[0]atrim={start:.3f}:{start + ed.total + 1:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.06,afade=t=out:st={xf:.3f}:d=0.55[m1];"
                  f"[0]atrim={es:.3f}:{es + ed.total:.3f},asetpts=PTS-STARTPTS,volume=6dB,afade=t=in:d=0.4,afade=t=out:st=3.47:d=0.6,"
                  f"adelay={int(xf * 1000)}|{int(xf * 1000)}[m2];[m1][m2]amix=inputs=2:normalize=0,atrim=0:{ed.total:.4f},aresample=48000[m]")
    fc, _ = ad_sound.music_filter(ed, {**m, "ending": None}, _tr())
    assert fc == (f"[0]atrim={start:.3f}:{start + ed.total + 1:.3f},asetpts=PTS-STARTPTS,afade=t=in:d=0.06,"
                  f"afade=t=out:st={ed.total - 1.0:.3f}:d=1.0,atrim=0:{ed.total:.4f},aresample=48000[m]")


def test_generated_track_fitted_to_the_video_has_no_fade(tmp_path):
    ed = _edit(tmp_path, {"file": "t.wav", "license": "x", "dropAt": 1.0, "dropOn": "R1"})   # start = 0
    fc, msg = ad_sound.music_filter(ed, ed.data["music"], _tr(generated=True, dropAt=1.0, duration=ed.total + 0.02))
    assert "afade=t=out" not in fc and "cadence" in msg
    # a generated track of another length still fades; a licensed one always does
    assert "afade=t=out" in ad_sound.music_filter(ed, ed.data["music"], _tr(generated=True, dropAt=1.0, duration=ed.total + 3))[0]
    assert "afade=t=out" in ad_sound.music_filter(ed, ed.data["music"], _tr(dropAt=1.0, duration=ed.total))[0]


def test_outro_splice_places_the_final_hit_on_the_last_frame(tmp_path):
    ed = _edit(tmp_path, {"file": "t.wav", "license": "x", "dropAt": 1.0, "dropOn": "R1", "ending": "outro"})
    fc, _ = ad_sound.music_filter(ed, ed.data["music"], _tr(generated=True, dropAt=1.0, outroAt=10.0, duration=11.5))
    xf = ed.total - 1.5
    assert f"atrim=0:{xf:.4f},afade=t=out:st={xf - 0.02:.4f}:d=0.02[m1]" in fc
    assert f"[0]atrim=10.0000,asetpts=PTS-STARTPTS,afade=t=in:d=0.02,adelay={int(round(xf * 1000))}|" in fc
    assert "volume=" not in fc and "d=0.55" not in fc                       # no bar snapping, no long fade
    with pytest.raises(ValueError, match="needs outroAt"):
        ad_sound.music_filter(ed, ed.data["music"], _tr(generated=True, dropAt=1.0))
    with pytest.raises(ValueError, match="before the drop"):
        ad_sound.music_filter(ed, ed.data["music"], _tr(generated=True, dropAt=1.0, outroAt=2.0, duration=10.0))


@pytest.mark.parametrize("block,msg", [
    ({"file": "t.wav", "license": "x", "ending": "fade"}, "music.ending"),
    ({"file": "t.wav", "license": "x", "outroAt": -1}, "outroAt"),
])
def test_invalid_music_endings(tmp_path, block, msg):
    with pytest.raises(ValueError, match=msg):
        _edit(tmp_path, block)


# ------------------------------------------------------------------ track metadata

@needs_ffmpeg
def test_catalog_id_and_generated_note_fill_the_track_metadata(tmp_path, monkeypatch):
    lib = tmp_path / "trilhas"
    lib.mkdir()
    _tone(lib / "gen.wav", [(440, 2.0)])
    (lib / "gen - licença.txt").write_text(GEN_NOTE.format(outro=1.5), encoding="utf-8")
    (lib / track_catalog.CATALOG_NAME).write_text(json.dumps({"schema": track_catalog.CATALOG_SCHEMA, "version": 1, "tracks": [
        {"id": "gen", "file": "gen.wav", "licenseNote": "gen - licença.txt", "origin": "generated", "bpm": 120, "dropAt": 1.0, "outroAt": 1.5}]}),
        encoding="utf-8")
    monkeypatch.setattr(track_catalog, "DEFAULT_DIR", lib)
    ed = _edit(tmp_path, {"file": "gen", "license": "gerada", "dropOn": "R1"})
    tr = ad_sound.music_track(ed, ed.data["music"])
    assert tr["path"] == lib / "gen.wav" and tr["generated"] and (tr["bpm"], tr["dropAt"], tr["outroAt"]) == (120, 1.0, 1.5)
    assert abs(tr["duration"] - 2.0) < 0.01
    # a file path: dropAt/outroAt from the note, bpm only when the edit writes it (historical rule)
    ed = _edit(tmp_path, {"file": str(lib / "gen.wav"), "license": "gerada", "dropOn": "R1"})
    monkeypatch.setattr(track_catalog, "DEFAULT_DIR", tmp_path / "none")
    tr = ad_sound.music_track(ed, ed.data["music"])
    assert tr["generated"] and tr["bpm"] is None and tr["dropAt"] == 1.0 and tr["outroAt"] == 1.5
    with pytest.raises(ValueError, match="catalog id"):
        ad_sound.music_track(ed, {"file": "nope", "dropOn": "R1"})


@needs_ffmpeg
def test_stage_music_outro_ends_on_the_outro(tmp_path):
    # 6 s of 440 Hz, then the outro (from 6.0 s) of 1 s at 1760 Hz; video total = 4 s
    _tone(tmp_path / "gen.wav", [(440, 6.0), (1760, 1.0)])
    (tmp_path / "gen - licença.txt").write_text(GEN_NOTE.format(outro=6.0), encoding="utf-8")
    ed = _edit(tmp_path, {"file": "gen.wav", "license": "gerada", "dropAt": 1.0, "dropOn": "R1", "ending": "outro"})
    assert abs(ed.total - 4.0) < 1e-9
    ad_sound.stage_music(ed, ed.data["music"], tmp_path)
    a, sr = speech.read_wav(tmp_path / "music.wav")
    assert abs(len(a) / sr - ed.total) < 0.01

    def peak_freq(x):
        spec = np.abs(np.fft.rfft(x * np.hanning(len(x))))
        return np.fft.rfftfreq(len(x), 1 / sr)[spec.argmax()]
    assert abs(peak_freq(a[int(3.2 * sr):int(3.9 * sr)]) - 1760) < 20       # outro at total - 1 s
    assert abs(peak_freq(a[int(1.0 * sr):int(2.8 * sr)]) - 440) < 20


@needs_ffmpeg
def test_stage_music_warns_while_a_generated_track_is_not_approved(tmp_path, capsys):
    # Shiva Labs 0212-v2: a pending musicgen track went into a delivery without any warning
    _tone(tmp_path / "gen.wav", [(440, 6.0), (1760, 1.0)])
    note = tmp_path / "gen - licença.txt"
    note.write_text(GEN_NOTE.format(outro=6.0), encoding="utf-8")
    ed = _edit(tmp_path, {"file": "gen.wav", "license": "gerada", "dropAt": 1.0, "dropOn": "R1", "ending": "outro"})
    assert ad_sound.music_track(ed, ed.data["music"])["approved"] is False
    ad_sound.stage_music(ed, ed.data["music"], tmp_path)
    assert "sem aprovação" in capsys.readouterr().out
    note.write_text(GEN_NOTE.format(outro=6.0).replace("Aprovação: pendente", "Aprovação: Leon, 02/12/2026"), encoding="utf-8")
    assert ad_sound.music_track(ed, ed.data["music"])["approved"] is True
    ad_sound.stage_music(ed, ed.data["music"], tmp_path)
    assert "sem aprovação" not in capsys.readouterr().out


def test_drop_rounded_to_milliseconds_still_lands_on_its_anchor(tmp_path):
    # musicgen --edit writes dropAt with 3 decimals (17.333 for an anchor at 17.3333...): rounding,
    # not a drop before the anchor (Pixel «O chamado que todo T.I. recebe», 07/12/2026)
    ed = _edit(tmp_path, {"file": "t.wav", "license": "x", "dropAt": 1.0, "dropOn": "R1"})
    fc, _ = ad_sound.music_filter(ed, ed.data["music"], _tr(generated=True, dropAt=0.9995, duration=ed.total + 0.02))
    assert "atrim=0.000:" in fc
    with pytest.raises(ValueError, match="earlier than the anchor"):
        ad_sound.music_filter(ed, ed.data["music"], _tr(dropAt=0.99))

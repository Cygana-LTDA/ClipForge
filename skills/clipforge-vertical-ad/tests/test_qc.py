"""qc.py: rhythm from rects.json, colour per take, voice/music gap, glitch count and the compact
summary that review.py --summary prints. Media tests use small synthetic FFmpeg sources."""
import json
import shutil
import subprocess
import types
from pathlib import Path

import numpy as np
import pytest

import build
import qc
import review

needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not on PATH")


def _unit(name, x0, role="ui", text="", y0=300):
    return [name, role, x0, y0, x0 + 300, y0 + 100, text, text]


def _rects(fps, n, schedule):
    """schedule(frame) -> list of units."""
    return {"fps": fps, "frames": n, "rects": {str(f): schedule(f) for f in range(n)}}


# ------------------------------------------------------------------ rhythm

def test_unit_events_entries_changes_and_captions():
    def sched(f):
        u = [["cap", "caption", 300, 1140, 700, 1220, f"w{f}", f"w{f}"]]          # captions never count
        if f >= 10:
            u.append(_unit("panel", 44, text="fila" if f < 40 else "conversa"))      # text change at 40
        if 20 <= f < 50:
            u.append(_unit("chip", 44 + max(0, f - 20) * 2 if f < 25 else 54))        # pops in, settles
        return u
    ev = qc.unit_events(_rects(30, 60, sched))
    assert [(e["t"], e["kind"], e["unit"]) for e in ev] == [
        (0.333, "entry", "panel"), (0.667, "entry", "chip"), (1.333, "change", "panel")]


def test_entry_animation_does_not_count_as_a_change():
    # a card moving for 0.2 s right after its entry is the entry, not a second event
    ev = qc.unit_events(_rects(30, 30, lambda f: [_unit("card", 44 + min(f, 6) * 10)]))
    assert [e["kind"] for e in ev] == ["entry"]


def _timing(end=20.0, total=23.5, glitch=()):
    return {"fps": 30, "endCard": end, "total": total, "glitch": list(glitch),
            "takes": [{"id": "R1", "out": 2.0, "end": 8.0}, {"id": "R2", "out": 8.0, "end": 14.0}, {"id": "R3", "out": 14.0, "end": end}]}


def test_rhythm_warns_on_dense_ui_entries():
    ev = [{"t": 2.5 + 0.8 * i, "kind": "entry", "unit": f"u{i}", "role": "ui"} for i in range(16)]
    rep = qc.rhythm(_timing(), ev)
    assert rep["meanUiGap"] == 0.8 and rep["uiEntries"] == 16
    assert any("0.80 s em média" in w for w in rep["warnings"])


def test_rhythm_warns_on_long_static_gaps_and_ignores_the_end_card():
    ev = [{"t": t, "kind": "entry", "unit": u, "role": "ui"} for u, t in (("a", 3.0), ("b", 5.5), ("c", 10.0))]
    rep = qc.rhythm(_timing(), ev)
    # events: 0, cuts 2/8/14, entries 3/5.5/10, end card 20 -> 14..20 is the only gap over 4 s
    assert rep["longGaps"] == [{"start": 14.0, "end": 20.0, "seconds": 6.0}]
    assert rep["maxGap"] == 6.0 and len(rep["warnings"]) == 1


def test_rhythm_with_a_paced_edit_has_no_warning():
    ev = [{"t": t, "kind": "entry", "unit": f"u{i}", "role": "ui"} for i, t in enumerate([3, 5, 7, 9.5, 11.5, 13, 16, 18])]
    rep = qc.rhythm(_timing(glitch=[[14.0, 14.3]]), ev)
    assert rep["warnings"] == [] and rep["meanUiGap"] == 2.14


def test_anchor_fallback_marks_the_rhythm_as_approximate():
    timing = {**_timing(), "words": {"R1": [["Fora", 2.1, 2.3], ["do", 2.3, 2.4]], "R2": [["fila,", 9.0, 9.4]]}}
    ev = qc.anchor_events(timing, [("R1", "fora", 1), ("R2", "fila", 1), ("R2", "nada", 1)])
    assert [e["t"] for e in ev] == [2.1, 9.0]
    rep = qc.rhythm(timing, ev, source="anchors")
    assert rep["source"] == "anchors" and all("aproximado" in w for w in rep["warnings"])


def test_glitch_is_a_rare_signature():
    assert qc.glitch_warning(2) is None
    assert "3 janelas" in qc.glitch_warning(3)


# ------------------------------------------------------------------ colour

def test_frame_stats_on_known_pixels():
    a = np.zeros((1, 2, 2, 3), np.uint8)
    a[0, 0, 0] = (255, 255, 255)     # white
    a[0, 0, 1] = (255, 0, 0)         # saturated red
    a[0, 1, 0] = (128, 128, 128)     # grey; [0,1,1] stays black
    s = qc.frame_stats(a)
    assert s["blacks"] == 25.0 and s["whites"] == 25.0
    assert s["saturation"] == 0.25
    assert s["luma"] == round((255 + 0.2126 * 255 + 128) / 4, 1)


def test_flag_takes_by_deviation_from_the_median_and_clipping():
    stats = [{"id": "R1", "luma": 70.0, "blacks": 1, "whites": 0, "saturation": 0.26},
             {"id": "R2", "luma": 72.0, "blacks": 1, "whites": 0, "saturation": 0.25},
             {"id": "R3", "luma": 95.0, "blacks": 1, "whites": 3.5, "saturation": 0.18}]
    out = {s["id"]: s["flags"] for s in qc.flag_takes(stats)}
    assert out["R1"] == [] and out["R2"] == []
    assert out["R3"][0].startswith("luma +23") and any("saturação -28%" in f for f in out["R3"])
    assert any("brancos" in f for f in out["R3"])


def test_take_frames_skip_the_cut_edges():
    fr = qc.take_frames([{"id": "R1", "out": 1.0, "end": 2.0}], 30)["R1"]
    assert fr[0] >= 32 and fr[-1] <= 57 and all(n % qc.SAMPLE_EVERY == 0 for n in fr)


@needs_ffmpeg
def test_color_report_flags_a_brighter_take(tmp_path):
    # 2 s at 30 fps: first second dark grey, second second bright grey
    v = tmp_path / "v.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x303030:s=180x320:r=30:d=1",
                    "-f", "lavfi", "-i", "color=c=0xA0A0A0:s=180x320:r=30:d=1", "-filter_complex", "[0][1]concat=n=2:v=1",
                    "-pix_fmt", "yuv420p", str(v)], check=True)
    takes = [{"id": "A", "out": 0.0, "end": 1.0}, {"id": "B", "out": 1.0, "end": 2.0}]
    rep = qc.color_report(v, takes, 30, "base.mp4")
    a, b = rep["takes"]
    assert a["luma"] < 60 < b["luma"] and a["flags"] and b["flags"]      # two takes: both 56 levels from the median


# ------------------------------------------------------------------ audio

def test_voice_music_gap_uses_only_active_voice_steps():
    t = np.arange(50) * 0.1
    voice = np.where((t > 1) & (t < 4), -20.0, -80.0)
    music = np.full(50, -38.0)
    g = qc.voice_music_gap(np.c_[t, voice], np.c_[t, music])
    assert g["music"] and g["activeSteps"] == 29 and g["medianDb"] == 18.0
    assert qc.voice_music_gap(np.c_[t, voice], np.c_[t, np.full(50, -120.0)]) == {"music": False}


@needs_ffmpeg
def test_buses_and_momentary_loudness_measure_the_gap_linearly(tmp_path):
    voice, music = tmp_path / "voice.wav", tmp_path / "music.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=300:r=48000:d=4", "-af", "volume=-12dB",
                    "-ac", "1", "-c:a", "pcm_s16le", str(voice)], check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anoisesrc=c=pink:r=48000:d=4:a=0.2",
                    "-ac", "2", "-c:a", "pcm_s16le", str(music)], check=True)
    gaps = []
    for db in (-5, -11):
        mix = build.mix_settings({"mix": {"musicDb": db}})
        vb, mb = qc.render_buses(voice, music, build.voice_music_filter(mix), tmp_path / "b")
        g = qc.voice_music_gap(qc.momentary(vb), qc.momentary(mb))
        gaps.append(g["medianDb"])
    assert abs((gaps[1] - gaps[0]) - 6.0) < 0.3          # 6 dB less music -> 6 dB more gap


def test_default_music_level_and_mix_graph():
    assert build.MIX_DEFAULTS["musicDb"] == -11
    f = build.mix_filter(build.MIX_DEFAULTS)
    assert f == build.voice_music_filter(build.MIX_DEFAULTS) + ";[2]volume=-3dB[fx];[v1][duck][fx]amix=inputs=3:normalize=0"
    assert "[1]volume=-11dB[mus]" in f
    # an edit that sets its own level keeps it (the approved videos set -5)
    assert build.mix_settings({"mix": {"musicDb": -5}})["musicDb"] == -5


# ------------------------------------------------------------------ summary and review wiring

def test_format_summary_is_short_and_carries_the_numbers():
    rep = {"video": "C:/x/003 - T.mp4", "problems": [], "warnings": ["ritmo: x"], "listening": {"pending": 2},
           "lufs": -14.0, "truePeak": -1.6, "frames": 592, "voiceSimilarity": 0.97,
           "audio": {"voiceMusic": {"music": True, "medianDb": 19.5, "p10Db": 11.0}},
           "style": {"glitches": 2, "variant": "ad"},
           "rhythm": {"source": "rects", "events": 20, "meanUiGap": 1.9, "maxGap": 3.1},
           "color": {"source": "base.mp4", "takes": [{"id": "R1", "luma": 72.6, "blacks": 1.4, "whites": 0.0, "saturation": 0.265, "flags": []}]},
           "safeZones": {"destinations": ["reels"], "violations": []}}
    s = qc.format_summary(rep)
    assert s.splitlines()[0] == "QC 003 - T.mp4: OK, 1 aviso(s), escuta pendente 2"
    assert "trilha 19.5 dB sob a voz" in s and "-14.0 LUFS" in s and "R1" in s and "aviso: ritmo: x" in s
    assert len(s.splitlines()) <= 10


def test_check_style_counts_glitches(tmp_path):
    ed = types.SimpleNamespace(data={"glitch": [{}, {}, {}]}, variant="organic", end_card_mode="none", end_frames=0, fps=30, hook=None)
    report = {"warnings": []}
    review.check_style(ed, report)
    assert report["style"]["glitches"] == 3 and report["style"]["endCard"] == "none"
    assert len(report["warnings"]) == 1


def test_load_rects_prefers_a_fresh_build_file_and_reports_a_missing_overlay(tmp_path):
    ed = types.SimpleNamespace(fps=30, total_frames=10)
    report = {"warnings": []}
    assert review.load_rects(ed, tmp_path, tmp_path, report) is None
    assert "falta overlay/" in report["warnings"][0]
    (tmp_path / "overlay").mkdir()
    (tmp_path / "overlay" / "overlay.html").write_text("<html></html>", encoding="utf-8")
    doc = {"fps": 30, "rects": {"0": []}}
    (tmp_path / "rects.json").write_text(json.dumps(doc), encoding="utf-8")
    assert review.load_rects(ed, tmp_path, tmp_path, {"warnings": []}) == doc

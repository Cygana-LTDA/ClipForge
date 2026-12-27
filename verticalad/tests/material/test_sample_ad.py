"""The ad that runs from start to end with nothing but this repository (sample_ad.py): raws, voices, words and track
made by code, for the fixture and for the examples of the Skill."""
import json
import re
import shutil
import sys

import numpy as np
import pytest

import ad_delivery
import ad_files
import ad_sound
import adlib
import build
import media_tools
import module_home
import speech
import track_catalog
import sample_ad
import take_speech
import words_stage

FIXTURE = module_home.MODULE_DIR / "tests" / "fixtures" / "ad" / "edit.json"
EXAMPLES = sorted((module_home.MODULE_DIR.parent / "skills" / "clipforge-vertical-ad" / "examples").glob("*/edit.json"))
needs_ffmpeg = pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs FFmpeg")


@pytest.fixture
def small(monkeypatch):
    """Tiny grey raws: what these tests check does not depend on the picture."""
    monkeypatch.setattr(sample_ad, "W", 72)
    monkeypatch.setattr(sample_ad, "H", 128)
    monkeypatch.setattr(sample_ad, "SMALL", 1)
    monkeypatch.setattr(sample_ad, "figure", lambda *a: np.full((128, 72, 3), 90.0))
    monkeypatch.setattr(sample_ad, "_ellipse", lambda *a: None)


@pytest.mark.parametrize("edit", [FIXTURE, *EXAMPLES], ids=lambda p: p.parent.name)
def test_an_example_names_no_other_machine_nor_personal_media(edit):
    text = edit.read_text(encoding="utf-8")
    assert not re.search(r"[A-Za-z]:[/\\]|Users|Clips/|IMG_\d", text)
    ed = adlib.load_edit(edit)
    assert all(not (edit.parent / s.file).exists() for s in ed.sources.values())      # made by the command, never committed


def test_words_fill_the_take_in_order():
    words = sample_ad.spaced_words("Tudo por|*código.", 1.2)
    assert [w["text"] for w in words] == ["Tudo", "por", "código."]
    edges = [t for w in words for t in (w["start"], w["end"])]
    assert edges == sorted(edges) and edges[0] >= 0.1 and edges[-1] <= 1.1
    with pytest.raises(ValueError, match="curto demais"):
        sample_ad.spaced_words("Oi", 0.2)


def test_the_voice_sounds_only_where_there_are_words():
    ed = adlib.load_edit(FIXTURE)
    k = ed.take("R1")
    sound = sample_ad.voice([k], 1.9, 118.0)
    at = lambda a, b: speech.db(sound[int(a * sample_ad.SR):int(b * sample_ad.SR)])
    for w in sample_ad.spaced_words(k.text, k.end - k.start):
        assert at(k.start + w["start"], k.start + w["end"]) > -30
    assert at(0, k.start) < -55 and at(k.end, 1.9) < -55


@needs_ffmpeg
def test_every_input_of_the_examples_is_made_and_the_words_need_no_whisper(tmp_path, small, monkeypatch):
    monkeypatch.setattr(speech, "transcribe", lambda *a, **k: pytest.fail("asked for Whisper"))
    for edit in [FIXTURE, *EXAMPLES]:
        before = {p: p.read_bytes() for p in edit.parent.iterdir()}
        out = tmp_path / edit.parent.name
        made = adlib.load_edit(sample_ad.make(edit, out, log=lambda *_: None))
        # the copy keeps the original's choice; only the model of a new ad asks for the colours as written
        assert adlib.overlay_color(made) == adlib.overlay_color(adlib.load_edit(edit)) == ("bt709" if edit == FIXTURE else None)
        work = out / "work"
        work.mkdir()
        assert take_speech.missing_words(made, work / "cache") == []
        words_stage.stage_words(made, work, work / "cache", cache_only=True)
        assert json.loads((work / "words.json").read_text(encoding="utf-8"))["synthetic"] is True
        if made.data.get("music"):
            track = ad_sound.music_track(made, made.data["music"])
            assert track["generated"] and track["approved"] is False and track_catalog.find_note(track["path"])
            ad_sound.music_filter(made, made.data["music"], track)
        assert {p: p.read_bytes() for p in edit.parent.iterdir()} == before


@needs_ffmpeg
def test_it_never_writes_over_a_folder_it_did_not_make(tmp_path, small):
    (tmp_path / "meu").mkdir()
    (tmp_path / "meu" / "bruto-A.mp4").write_bytes(b"gravado")
    with pytest.raises(SystemExit, match="não são deste comando"):
        sample_ad.make(FIXTURE, tmp_path / "meu")
    assert (tmp_path / "meu" / "bruto-A.mp4").read_bytes() == b"gravado"
    with pytest.raises(SystemExit, match="outra pasta"):
        sample_ad.make(FIXTURE, FIXTURE.parent)
    sample_ad.make(FIXTURE, tmp_path / "novo", log=lambda *_: None)
    sample_ad.make(FIXTURE, tmp_path / "novo", log=lambda *_: None)          # its own folder: made again


@pytest.mark.render
@needs_ffmpeg
@pytest.mark.skipif(not module_home.renderer_ready(module_home.MODULE_DIR / "renderer"), reason="renderer without node_modules")
def test_the_sample_ad_runs_from_start_to_end(tmp_path, monkeypatch, final_quality, everyday_browser):
    """The only test of the real command over real media, page and browser: every stage, the delivery and the cover, with
    the encode and the browser of a delivery (quick_media.py)."""
    edit = sample_ad.make(FIXTURE, tmp_path / "ad")
    monkeypatch.setattr(sys, "argv", ["build.py", str(edit), "--work", str(tmp_path / "work"), "--no-whisper", "--allow-synthetic-words"])
    build.main()
    ed = adlib.load_edit(edit)
    out, cover = ad_delivery.output_paths(ed)
    info = media_tools.probe_source(str(out))
    assert (info["width"], info["height"]) == (1080, 1920) and ad_files.count_frames(out) == ed.total_frames
    assert cover.is_file()
    # the interface is in the delivery: the caption's row is not the one of the plate under it
    def row(video, t):
        shot = tmp_path / "row.raw"
        media_tools.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", "-vf",
                         "crop=600:80:240:1140,scale=60:8,format=gray", "-f", "rawvideo", str(shot)])
        return np.frombuffer(shot.read_bytes(), np.uint8).astype(int)

    t = ed.take("R1").out_end - 0.2
    assert np.abs(row(out, t) - row(tmp_path / "work" / "base.mp4", t)).max() > 40
    assert speech.peak_db(speech.read_wav(tmp_path / "work" / "mix.wav")[0]) > -12

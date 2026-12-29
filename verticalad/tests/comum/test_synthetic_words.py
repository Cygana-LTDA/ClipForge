"""A voice take without sound stops with its reason, and words spaced from the text (`synthetic: true`,
written by the Cenário 3D pilot before the recording exists) build a draft but never a delivery nor a
room at N7 (docs/index.html#contratos)."""
import json
import re
import shutil
from types import SimpleNamespace

import pytest

import ad_sound
import adlib
import audio
import base_stage
import build
import build_stages
import overlay_folder
import take_speech
import words_stage
from media import media_cache, media_tools
from test_shared_cache import TAKES, FakeWhisper, write_edit

pytestmark = [pytest.mark.render, pytest.mark.skipif(not shutil.which("ffmpeg") or not shutil.which("ffprobe"), reason="needs FFmpeg")]


@pytest.fixture
def silent(tmp_path):
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=64x64:r=30:d=3",
                     "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "3", "-c:v", "libx264", "-preset", "ultrafast",
                     "-pix_fmt", "yuv420p", "-c:a", "aac", str(tmp_path / "raw.mp4")])
    return write_edit(tmp_path, takes=TAKES[:1]), tmp_path / "work"


def seed(edit, work):
    """What the pilot leaves in the shared cache: words nobody said."""
    ed = adlib.load_edit(edit)
    entry, meta = take_speech.shared_words(ed.takes[0], "", "pt")
    words = [{"text": "Oi", "start": 0.05, "end": 0.25, "p": 1.0}, {"text": "tudo", "start": 0.3, "end": 0.5, "p": 1.0}]
    media_cache.write_entry_json(entry, {**meta, "synthetic": True, "words": words})
    work.mkdir(parents=True, exist_ok=True)
    return ed


def test_a_silent_take_stops_before_whisper_naming_the_take(silent, monkeypatch):
    edit, work = silent
    whisper = FakeWhisper(monkeypatch)
    work.mkdir()
    with pytest.raises(RuntimeError, match=r"o take R1 não tem som.*raw\.mp4.*\"mute\""):
        words_stage.stage_words(adlib.load_edit(edit), work, work / "cache")
    assert whisper.calls == 0


def test_the_audio_stage_names_the_silent_take_too(silent):
    # words cached before the recording was replaced, or the audio stage run alone
    edit, work = silent
    ed = seed(edit, work)
    words_stage.stage_words(ed, work, work / "cache", cache_only=True)
    doc = json.loads((work / "words.json").read_text(encoding="utf-8"))
    del doc["synthetic"]
    (work / "words.json").write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(RuntimeError, match="o take R1 não tem som"):
        ad_sound.stage_audio(ed, work, work / "cache")


def test_synthetic_words_build_a_draft_and_mark_words_json(silent, capsys):
    edit, work = silent
    ed = seed(edit, work)
    words_stage.stage_words(ed, work, work / "cache", cache_only=True)
    doc = json.loads((work / "words.json").read_text(encoding="utf-8"))
    assert doc["synthetic"] is True and [w[0] for w in doc["R1"]] == ["Oi", "tudo"]
    assert "synthetic" not in json.loads((work / "timing.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))["words"]
    ad_sound.stage_audio(ed, work, work / "cache")
    log = capsys.readouterr().out
    assert "take R1 sem som: nível da voz não ajustado" in log and "mixagem sem som nenhum" in log
    assert audio.wav_samples(work / "mix.wav") == audio.wav_samples(work / "voice.wav")


def test_real_words_leave_words_json_as_it_was(tmp_path, monkeypatch):
    media_tools.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=gray:s=64x64:r=30:d=3", "-f", "lavfi", "-i",
                     "sine=frequency=330:sample_rate=48000:duration=3", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                     "-c:a", "aac", "-shortest", str(tmp_path / "raw.mp4")])
    FakeWhisper(monkeypatch)
    work = tmp_path / "work"
    work.mkdir()
    words_stage.stage_words(adlib.load_edit(write_edit(tmp_path)), work, work / "cache")
    assert list(json.loads((work / "words.json").read_text(encoding="utf-8"))) == ["R1", "R2", "R3"]
    assert build_stages.synthetic_refusal(None, work, ["compose"], False) is None


def test_the_cli_refuses_the_delivery_before_rendering(silent, monkeypatch):
    edit, work = silent
    seed(edit, work)
    monkeypatch.setattr(overlay_folder, "stage_overlay", lambda *a, **k: None)
    monkeypatch.setattr(base_stage, "stage_base", lambda *a, **k: pytest.fail("rendered over synthetic words"))
    monkeypatch.setattr("sys.argv", ["build.py", str(edit), "--work", str(work), "--no-whisper"])
    with pytest.raises(SystemExit, match="--allow-synthetic-words"):
        build.main()


def test_a_room_at_n7_is_refused_even_for_a_draft(tmp_path):
    (tmp_path / "words.json").write_text('{"R1": [], "synthetic": true}', encoding="utf-8")

    def ed(profile):
        room = SimpleNamespace(kind="scene3d", scene3d={"profile": profile})
        return SimpleNamespace(sources={"SALA": room}, takes=[SimpleNamespace(video_source="SALA", layers=None)])

    assert re.search("SALA está em N7", build_stages.synthetic_refusal(ed("N7"), tmp_path, ["base"], True))
    assert build_stages.synthetic_refusal(ed("N7"), tmp_path, ["words", "overlay"], True) is None      # nothing rendered
    assert build_stages.synthetic_refusal(ed("N6"), tmp_path, ["base", "compose"], True) is None
    assert "não pode ser entregue" in build_stages.synthetic_refusal(ed("N6"), tmp_path, ["base", "compose"], False)

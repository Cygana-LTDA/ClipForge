"""An effect that is a recording (`sfx[]` with "type": "file"; adlib.validate_sfx_file and scripts/montagem/sfxfile.py)."""
import json
import wave
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

import adlib
import audio
import sfxfile

CASES = json.loads((Path(__file__).parents[1] / "fixtures" / "overlay" / "sfx-file.json").read_text(encoding="utf-8"))["cases"]
EV = {"type": "file", "file": "s.wav", "owner": "livre", "license": "gravação própria"}


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["name"])
def test_the_entry_has_a_safe_path_an_owner_and_a_license(case):
    if case["valid"]:
        adlib.validate_optional_fields({"sfx": case["value"]})
    else:
        with pytest.raises(ValueError, match=r"sfx\[0\]"):
            adlib.validate_optional_fields({"sfx": case["value"]})


def write(path: Path, left, right) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(audio.SR)
        w.writeframes((np.stack([left, right], 1) * 32767).astype(np.int16).tobytes())


def test_the_recording_plays_as_it_is_with_gain_cut_and_both_sides(tmp_path):
    t = np.arange(audio.SR) / audio.SR
    write(tmp_path / "s.wav", .5 * np.sin(2 * np.pi * 440 * t), np.zeros(audio.SR))
    before = (tmp_path / "s.wav").read_bytes()
    ed = SimpleNamespace(path=tmp_path / "edit.json")
    own = sfxfile.samples(ed, EV, 1.0, None)
    assert own.shape == (2, audio.SR) and abs(np.abs(own[0]).max() - .5) < .001 and not own[1].any()
    assert abs(np.abs(sfxfile.samples(ed, {**EV, "gain": .9}, 1.0, None)).max() - .9) < 1e-6
    assert not sfxfile.samples(ed, {**EV, "gain": 0}, 1.0, None).any()
    cut = sfxfile.samples(ed, {**EV, "start": .25, "dur": .5}, 1.0, 1.1)       # the nearest end wins
    assert abs(cut.shape[1] - .1 * audio.SR) < 2 and cut[0, 0] == cut[0, -1] == 0
    audio.render_effects([(1.0, own, 0.0)], 2.5, str(tmp_path / "out.wav"))
    with wave.open(str(tmp_path / "out.wav")) as w:
        out = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, 2)
    assert out[audio.SR:2 * audio.SR, 0].any() and not out[:audio.SR].any() and not out[:, 1].any()
    assert (tmp_path / "s.wav").read_bytes() == before


def test_what_is_not_sound_or_leaves_the_folder_is_refused(tmp_path, monkeypatch):
    home = tmp_path / "ad"
    home.mkdir()
    ed = SimpleNamespace(path=home / "edit.json")
    # a playlist named .wav, which FFmpeg would follow to other files
    (home / "s.wav").write_text("#EXTM3U\n#EXTINF:1,\nfile:///C:/x.wav\n", encoding="utf-8")
    with pytest.raises((ValueError, RuntimeError)):
        sfxfile.samples(ed, EV, 0.0, None)
    # a link inside the folder that leads outside it (resolve() is what follows it, on every system)
    monkeypatch.setattr(Path, "resolve", lambda self, *a: tmp_path / "other" / self.name if self.name == "s.wav" else self)
    with pytest.raises(ValueError, match="fora da pasta"):
        sfxfile.video_file(ed, "s.wav")


def test_a_library_sound_brings_its_own_owner_and_license(monkeypatch):
    card = {"id": "pixelstudio/sound/trovao", "module": "pixelstudio", "kind": "sound", "owner": "livre", "license": "ClipForge",
            "source": "audio/acervo/sons/clima.py"}
    monkeypatch.setattr(sfxfile, "library_cards", lambda: {card["id"]: card, "x/sound/sem": {**card, "license": ""}})
    sfxfile.library_sound.cache_clear()
    assert sfxfile.library_sound("pixelstudio/sound/trovao") == (None, "livre", "ClipForge")
    for ref, why in (("x/sound/sem", "sem licença"), ("pixelstudio/sound/nada", "não é um som")):
        with pytest.raises(ValueError, match=why):
            sfxfile.library_sound(ref)
    sfxfile.library_sound.cache_clear()


def test_the_cards_come_from_the_command_of_the_library_once(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)                                  # the command starts in the root of the repository
    monkeypatch.setenv("CLIPFORGE_LIBRARY_INDEX", str(tmp_path / "index.json"))
    asked, run = [], sfxfile.media_tools.run
    monkeypatch.setattr(sfxfile.media_tools, "run", lambda cmd, **options: asked.append(cmd) or run(cmd, **options))
    sfxfile.library_cards.cache_clear()
    sfxfile.library_sound.cache_clear()
    assert sfxfile.library_sound("pixelstudio/sound/trovao") == sfxfile.library_sound("pixelstudio/sound/patinho:triste") == (None, "livre", "ClipForge")
    with pytest.raises(ValueError, match="não é um som"):
        sfxfile.library_sound("pixelstudio/place/rua")
    assert len(asked) == 1
    sfxfile.library_cards.cache_clear()
    monkeypatch.setattr(sfxfile.media_tools, "run", lambda *a, **k: SimpleNamespace(stdout="aviso de um programa"))
    with pytest.raises(ValueError, match="a biblioteca não respondeu com a lista dela.*aviso de um programa"):
        sfxfile.library_cards()
    sfxfile.library_sound.cache_clear()


def test_a_sound_made_by_code_comes_from_the_audio_module(tmp_path, monkeypatch):
    """The command starts in the root of the repository: from anywhere else there is no `audio` to ask."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(sfxfile, "library_sound", lambda ref: (None, "ClipForge", "própria"))
    sound = sfxfile.samples(SimpleNamespace(path=tmp_path / "edit.json"), {"type": "file", "library": "audio/sound/toque_agudo"}, 0.0, None)
    assert sound.shape[0] == 2 and sound.shape[1] > 100 and np.abs(sound).max() > .01

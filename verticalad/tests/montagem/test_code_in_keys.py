"""The sound and the base kept from another build notice when the code draws them another way, and only then: with the code of today every key
is the one of the builds already made. The filters of the base are in test_ad_color.py."""
import json
import re
from pathlib import Path

import numpy as np
import pytest

import ad_sound
import adlib
import base_stage
import cached_blocks
import plate_filters
import sfx
import sfxfile
import speech
import take_speech

EXAMPLES = Path(__file__).resolve().parents[3] / "backend" / "tests" / "ClipForge.Core.Tests" / "Fixtures" / "vertical-ad"
TRACK = {"path": Path("trilha.wav"), "id": "trilha", "generated": False, "approved": True, "duration": 60.0, "bpm": 120.0, "dropAt": 20.0, "outroAt": 55.0}
# {example: (key of the sound, key of the base, key of the base by blocks)}, made by the program of before the keys looked at the code. A number
# here never changes with a filter: another one means that every sound or every base on every machine is made again.
KEYS = json.loads((Path(__file__).parents[1] / "fixtures" / "edit-v2" / "stage-keys.json").read_text(encoding="utf-8"))["keys"]


def example(name: str, tmp_path: Path, monkeypatch) -> adlib.Edit:
    """An example with its words in place. The files it names are not here: each stamp is its name, and the track and the effects are invented."""
    for module in (ad_sound, base_stage, take_speech):
        monkeypatch.setattr(module, "file_stamp", lambda path: [Path(path).name])
        monkeypatch.setattr(module, "tool_stamp", lambda tool: [tool])
    monkeypatch.setattr(ad_sound, "music_track", lambda ed, m: TRACK)
    monkeypatch.setattr(sfx, "expand", lambda ev, at, until: [(at, np.zeros(4))])
    monkeypatch.setattr(sfxfile, "samples", lambda ed, ev, at, until: np.zeros(4))
    path = tmp_path / "edit.json"
    path.write_text((EXAMPLES / name).read_text(encoding="utf-8"), encoding="utf-8")
    ed = adlib.load_edit(path)
    for k in ed.takes:
        k.words = [{"text": w, "start": k.out + i / 10, "end": k.out + i / 10 + 0.1} for i, w in enumerate(re.split(r"[\s|]+", k.text))]
    return ed


def sound_key(ed: adlib.Edit, tmp_path: Path) -> str:
    return ad_sound.audio_inputs(ed, tmp_path, tmp_path / "cache")[-1].key


@pytest.mark.parametrize("name", KEYS)
def test_with_the_code_of_today_every_key_is_the_one_of_the_builds_already_made(name, tmp_path, monkeypatch):
    ed = example(name, tmp_path, monkeypatch)
    assert [sound_key(ed, tmp_path), *(base_stage.base_receipt(ed, tmp_path, blocks).key for blocks in (False, True))] == KEYS[name]


def another(writes, old, new, seen):
    """The function `writes` of a program where `old` was changed to `new`."""
    def change(value):
        if isinstance(value, str):
            return value.replace(old, new)
        return [change(v) for v in value] if isinstance(value, list) else value

    def other(*args, **more):
        value = writes(*args, **more)
        seen.append(change(value) != value)
        return change(value)
    return other


SOUND = {   # {what is changed: (function that writes it, a piece, another in its place)}
    "the clean-up of the voice": ("voice_chain", "nr=12", "nr=14"), "the voice given back in time": ("voice_chain", ":latency=1", ""),
    "the level of a take": ("take_voice_gain", "volume=10.00dB", "volume=12.00dB"), "the raw level": ("take_voice_gain", "volume=0.00dB", "volume=1.00dB"),
    "the fades and the joining of the takes": ("voice_command", "afade=t=in:d=0.01", "afade=t=in:d=0.02"),
    "how a level is measured": ("loudness_command", "ebur128", "ebur128=peak=true"), "the sound without music": ("silence_command", "stereo", "mono"),
    "the file of the music": ("music_command", "pcm_s16le", "pcm_s24le"), "the ducking": ("voice_music_filter", "attack=25", "attack=20"),
    "the end of the buses": ("bus_filter", "apad[voice]", "apad=pad_dur=1[voice]"), "the sum of the three": ("mix_filter", "normalize=0", "normalize=1"),
    "the length": ("fixed_length", "apad=", "apad=packet_size=1024:"), "the measure of the loudness": ("measure_command", "LRA=11", "LRA=9"),
    "the final loudness": ("mix_command", "linear=true", "linear=false")}


@pytest.mark.parametrize("what", SOUND)
def test_a_filter_of_the_sound_changed_in_the_code_makes_the_sound_again(what, tmp_path, monkeypatch):
    ed = example("edit-v1-irisac.json", tmp_path, monkeypatch)
    before, (name, old, new), seen = sound_key(ed, tmp_path), SOUND[what], []
    with monkeypatch.context() as m:
        m.setattr(ad_sound, name, another(getattr(ad_sound, name), old, new, seen))
        assert sound_key(ed, tmp_path) != before and any(seen)
    assert sound_key(ed, tmp_path) == before == KEYS["edit-v1-irisac.json"][0]


def test_the_effects_the_silence_and_the_cut_of_the_recording_count_too(tmp_path, monkeypatch):
    ed = example("edit-v1-irisac.json", tmp_path, monkeypatch)
    before, render, wav = sound_key(ed, tmp_path), sfx.render, speech.wav_command
    pcm = take_speech.take_pcm_paths
    monkeypatch.setattr(take_speech.media_cache, "source_id", lambda path: "0" * 64)
    recordings = pcm(ed.takes[0], 48000, tmp_path)
    for owner, name, other in ((sfx, "render", lambda evs, *rest: render([(at, x / 2, pan) for at, x, pan in evs], *rest)),
                               (speech, "SILENT_PEAK_DB", speech.SILENT_PEAK_DB + 1), (speech, "wav_command", lambda *a: [*wav(*a), "-dither"])):
        with monkeypatch.context() as m:
            m.setattr(owner, name, other)
            assert sound_key(ed, tmp_path) != before, name
            # the sound cut from the recording is kept by itself, for the words too: only another cut makes it again
            assert set(pcm(ed.takes[0], 48000, tmp_path)).isdisjoint(recordings) == (name == "wav_command")


def test_the_numbers_of_the_edit_are_in_the_key_once():
    """Another default of the mix is another `mix` in the key already, and must not call every sound made with a number of its own."""
    before, defaults = ad_sound.code_sound(), dict(ad_sound.MIX_DEFAULTS)
    ad_sound.MIX_DEFAULTS.update(musicDb=-9, lufs=-16)
    try:
        assert ad_sound.code_sound() == before
    finally:
        ad_sound.MIX_DEFAULTS.update(defaults)


def test_a_new_track_over_a_voice_of_before_says_so(tmp_path, monkeypatch, capsys):
    ad_sound.note_sound(tmp_path)
    assert not ad_sound.kept_sound(tmp_path).exists()                    # the sound of always leaves no note, and no note is the sound of always
    ad_sound.warn_old_sound(tmp_path)
    assert capsys.readouterr().out == ""
    chain = ad_sound.voice_chain
    monkeypatch.setattr(ad_sound, "voice_chain", lambda *a: chain(*a).replace("nr=12", "nr=14"))
    ad_sound.warn_old_sound(tmp_path)
    assert "feitos com o tratamento de antes" in capsys.readouterr().out
    ad_sound.note_sound(tmp_path)                                        # built again
    ad_sound.warn_old_sound(tmp_path)
    assert capsys.readouterr().out == ""
    monkeypatch.setattr(ad_sound, "voice_chain", chain)                  # and the filter of before is another one now
    ad_sound.warn_old_sound(tmp_path)
    assert "feitos com o tratamento de antes" in capsys.readouterr().out
    ad_sound.note_sound(tmp_path)
    assert not ad_sound.kept_sound(tmp_path).exists()


@pytest.mark.parametrize("blocks", [False, True])
def test_the_compression_and_the_joining_of_the_base_count_too(blocks, tmp_path, monkeypatch):
    ed = example("edit-v1-irisac.json", tmp_path, monkeypatch)
    key = lambda: base_stage.base_receipt(ed, tmp_path, blocks).key
    before = key()
    assert before == KEYS["edit-v1-irisac.json"][1 + blocks]
    slower = lambda args: ["11" if a == "12" else a for a in args]
    seen = []
    for owner, name, other in ((plate_filters, "PLATE_X264", slower(plate_filters.PLATE_X264)), (cached_blocks, "BASE_X264", slower(cached_blocks.BASE_X264)),
                               (cached_blocks, "BASE_VUI_BSF", cached_blocks.BASE_VUI_BSF.replace("range_flag=0", "range_flag=1")),
                               (base_stage, "base_command", another(base_stage.base_command, ":v=1:a=0", ":v=1:a=0:unsafe=1", seen)),
                               (cached_blocks, "block_command", another(cached_blocks.block_command, "-an", "-sn", seen))):
        assert other != getattr(owner, name)
        with monkeypatch.context() as m:
            m.setattr(owner, name, other)
            assert key() != before, name
    assert any(seen) and key() == before

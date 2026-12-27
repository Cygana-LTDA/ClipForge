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
# here never changes, not even with a filter: another one means that every sound or every base on every machine is made again.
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


# {what is guarded: (module, the name in it, the digest of when everything on disk was made, the function that draws the code of today)}
ALWAYS = {"the sound": (ad_sound, "SOUND_OF_ALWAYS", "9444d41bb909095cabdb790192ba8170ed3e42be3b88bc40843365a6c048d9a0", "code_sound"),
          "the sound of a recording": (take_speech, "WAV_OF_ALWAYS", "fe56157e830d808f049f58aafc33a1fdc75263bc366ace42dd68c93d3a44ae2b", "code_wav"),
          "the base": (base_stage, "FILTERS_OF_ALWAYS", "2517d6fffc8b4e2e4f49c0a65207fbe94943fe4bafaf8193c2d565dd2c6c67b7", "code_filters")}
# What the code draws today. It is the digest of always until somebody changes a filter, and then that one is written here: {**..., "the sound": "<digest>"}.
TODAY = {what: digest for what, (_, _, digest, _) in ALWAYS.items()}


@pytest.mark.parametrize("what", ALWAYS)
def test_the_digest_of_always_is_never_another(what):
    module, name, digest, _ = ALWAYS[what]
    assert getattr(module, name) == digest, (
        f"{module.__name__}.{name} não se troca: é o resumo do código que fez o que já está guardado em cada máquina. Com outro número ali, o que "
        "foi feito com o filtro de antes volta a valer em silêncio. Mudou um filtro? Deixe este número como está: a chave muda sozinha e o anúncio "
        "é refeito; só escreva o resumo novo em TODAY, neste arquivo. A única exceção é o resumo passar a olhar mais coisas sem nenhum filtro mudar.")


@pytest.mark.parametrize("what", ALWAYS)
def test_a_filter_does_not_change_by_accident(what):
    module, name, _, draws = ALWAYS[what]
    assert (now := getattr(module, draws)()) == TODAY[what], (
        f"um filtro ou comando de {module.__name__}.{draws}() mudou, e tudo o que ele fez será refeito em cada máquina. Se foi de propósito, "
        f"escreva {now!r} em TODAY[{what!r}], neste arquivo, e não mexa em {name}. Se não foi, desfaça.")


@pytest.mark.parametrize("name", KEYS)
def test_with_the_code_of_always_every_key_is_the_one_of_the_builds_already_made(name, tmp_path, monkeypatch):
    for module, _, digest, draws in ALWAYS.values():         # a filter changed on purpose changes every key: here it is what the edit asks that counts
        monkeypatch.setattr(module, draws, lambda digest=digest: digest)
    ed = example(name, tmp_path, monkeypatch)
    assert [sound_key(ed, tmp_path), *(base_stage.base_receipt(ed, tmp_path, blocks).key for blocks in (False, True))] == KEYS[name], (
        "esta chave é a de um anúncio já feito com este edit.json: outra o refaz em cada máquina. Campo novo só entra na chave quando o edit o usa.")


def another(writes, seen=None):
    """The function `writes` of a program where what it writes is another thing, whatever it writes today."""
    def other(*args, **more):
        value = writes(*args, **more)
        if seen is not None:
            seen.append(value)
        return [*value, "<another>"] if isinstance(value, list) else value and f"{value}<another>"
    return other


# {what is changed: the function that writes it}
SOUND = {"the clean-up of the voice": "voice_chain", "the level of a take": "take_voice_gain", "the fades and the joining of the takes": "voice_command",
         "how a level is measured": "loudness_command", "the sound without music": "silence_command", "the file of the music": "music_command",
         "the ducking": "voice_music_filter", "the end of the buses": "bus_filter", "the sum of the three": "mix_filter", "the length": "fixed_length",
         "the measure of the loudness": "measure_command", "the final loudness": "mix_command"}


@pytest.mark.parametrize("what", SOUND)
def test_a_filter_of_the_sound_changed_in_the_code_makes_the_sound_again(what, tmp_path, monkeypatch):
    ed = example("edit-v1-irisac.json", tmp_path, monkeypatch)
    before, seen = sound_key(ed, tmp_path), []
    with monkeypatch.context() as m:
        m.setattr(ad_sound, SOUND[what], another(getattr(ad_sound, SOUND[what]), seen))
        assert sound_key(ed, tmp_path) != before and seen
    assert sound_key(ed, tmp_path) == before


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
    def says(code):
        monkeypatch.setattr(ad_sound, "code_sound", lambda: code)
        ad_sound.warn_old_sound(tmp_path)
        return "feitos com o tratamento de antes" in capsys.readouterr().out

    always = ad_sound.SOUND_OF_ALWAYS
    assert not says(always)
    ad_sound.note_sound(tmp_path)
    assert not ad_sound.kept_sound(tmp_path).exists()                    # the sound of always leaves no note, and no note is the sound of always
    assert says("another")
    ad_sound.note_sound(tmp_path)                                        # built again
    assert not says("another")
    assert says(always)                                                  # and the filter of before is another one now
    ad_sound.note_sound(tmp_path)
    assert not ad_sound.kept_sound(tmp_path).exists()


@pytest.mark.parametrize("blocks", [False, True])
def test_the_compression_and_the_joining_of_the_base_count_too(blocks, tmp_path, monkeypatch):
    ed = example("edit-v1-irisac.json", tmp_path, monkeypatch)
    key = lambda: base_stage.base_receipt(ed, tmp_path, blocks).key
    before = key()
    for owner, name, other in ((plate_filters, "PLATE_X264", [*plate_filters.PLATE_X264, "<another>"]), (cached_blocks, "BASE_X264", [*cached_blocks.BASE_X264, "<another>"]),
                               (cached_blocks, "BASE_VUI_BSF", cached_blocks.BASE_VUI_BSF + ":<another>"),
                               (base_stage, "base_command", another(base_stage.base_command)), (cached_blocks, "block_command", another(cached_blocks.block_command))):
        with monkeypatch.context() as m:
            m.setattr(owner, name, other)
            assert key() != before, name
    assert key() == before

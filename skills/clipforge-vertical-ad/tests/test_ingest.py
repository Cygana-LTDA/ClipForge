"""ingest.py (2026-12-07): first look at a shoot made of many short takes."""
import zipfile

import numpy as np
import pytest

import ingest


def test_clean_parts_strips_trailing_spaces_and_refuses_parent_paths():
    assert ingest.clean_parts("O mesmo problema, 2 chamados /Áudio Elen/IMG_0213.MOV") == \
        ["O mesmo problema, 2 chamados", "Áudio Elen", "IMG_0213.MOV"]
    assert ingest.clean_parts("pasta. /a.mov") == ["pasta", "a.mov"]
    with pytest.raises(ValueError):
        ingest.clean_parts("x/../../evil.mov")


def test_unpack_drops_the_single_top_folder_and_never_overwrites(tmp_path):
    z = tmp_path / "drive.zip"
    with zipfile.ZipFile(z, "w") as f:
        f.writestr("Gravacao /IMG_1.MOV", b"a" * 10)
        f.writestr("Gravacao /Audio Elen/IMG_2.MOV", b"b" * 5)
    dest = tmp_path / "brutos"
    out = ingest.unpack(z, dest)
    assert sorted(p.relative_to(dest).as_posix() for p in out) == ["Audio Elen/IMG_2.MOV", "IMG_1.MOV"]
    assert ingest.unpack(z, dest)            # same sizes: a re-run is a no-op, not an error
    (dest / "IMG_1.MOV").write_bytes(b"other")
    with pytest.raises(FileExistsError):
        ingest.unpack(z, dest)


def _tone(f0, sr=16000, dur=0.4):
    t = np.arange(int(sr * dur)) / sr
    # a few harmonics, like a voice
    return (0.3 * np.sin(2 * np.pi * f0 * t) + 0.15 * np.sin(4 * np.pi * f0 * t) + 0.05 * np.sin(6 * np.pi * f0 * t)).astype(np.float32)


@pytest.mark.parametrize("f0", [110, 150, 230, 290])
def test_median_f0_finds_the_pitch_of_a_voiced_segment(f0):
    got = ingest.median_f0(_tone(f0), 16000)
    assert got == pytest.approx(f0, rel=0.04)


def test_median_f0_is_none_on_silence():
    assert ingest.median_f0(np.zeros(8000, np.float32), 16000) is None


def test_pitch_groups_split_two_voices_and_keep_one_voice_whole():
    two = ingest.pitch_groups([120, 135, 150, 128, 260, 280, 300, 245])
    assert two["split"] and 150 < two["threshold"] < 245
    one = ingest.pitch_groups([120, 135, 150, 128, 160, 142])   # one man's intonation
    assert not one["split"]
    assert not ingest.pitch_groups([120, None, 130])["split"]


def test_measure_words_adds_level_and_pitch():
    sr = 16000
    a = np.concatenate([_tone(130), np.zeros(sr // 5, np.float32), _tone(260)])
    words = [{"text": "oi", "start": 0.0, "end": 0.4}, {"text": "tá", "start": 0.6, "end": 1.0}]
    ingest.measure_words(words, a, sr)
    assert words[0]["f0"] == pytest.approx(130, rel=0.05) and words[1]["f0"] == pytest.approx(260, rel=0.05)
    assert words[0]["db"] > -20

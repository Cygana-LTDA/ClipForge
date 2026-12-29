"""Onde uma narração tem voz, de dez em dez milésimos (audio/analisar/janelas.py)."""
import math
import struct
import wave

import pytest

from audio.analisar.janelas import loudness_windows, speech_windows


def narracao(path, *trechos, largura=2):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(largura); w.setframerate(8000)
        for segundos, forca in trechos:
            w.writeframes(b"".join(struct.pack("<h", int(forca * math.sin(i))) + b"\0" * (largura - 2) for i in range(int(segundos * 8000))))
    return path


def test_a_voz_e_o_que_passa_do_piso_e_um_estalo_nao_conta(tmp_path):
    niveis = loudness_windows(narracao(tmp_path / "n.wav", (.5, 9000), (.2, 0), (.01, 9000), (.2, 0), (.3, 9000)))
    assert len(niveis) == 121 and niveis[60] == -120
    assert [i for i, voz in enumerate(speech_windows(niveis)) if voz] == [*range(50), *range(91, 121)]
    assert speech_windows([]) == []


def test_so_le_o_wav_que_a_narracao_grava(tmp_path):
    with pytest.raises(ValueError, match="16 bits"):
        loudness_windows(narracao(tmp_path / "n.wav", (.1, 9000), largura=3))

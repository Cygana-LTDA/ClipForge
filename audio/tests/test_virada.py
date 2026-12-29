"""O trecho de música com a virada da faixa no segundo da virada do vídeo (audio/editar/virada.py)."""
import shutil

import numpy as np
import pytest

from audio.analisar.volume import loudness
from audio.base.ffmpeg import le_som
from audio.editar.virada import trecho_com_virada
from test_mistura import R, grava, tom

NUMEROS = {"alvo": -20.0, "limite": 0.5, "fade_s": 0.4, "folga_s": 0.6}


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg fora do PATH")
def test_a_virada_cai_no_segundo_pedido_no_volume_de_quem_chama(tmp_path):
    grava(tmp_path / "faixa.wav", np.r_[tom(4, 220, .02), tom(6, 220, .3)])                  # a virada da faixa: 4 s
    r = trecho_com_virada(tmp_path / "faixa.wav", 4.0, 1.5, 5.0, tmp_path / "pasta" / "t.wav", **NUMEROS)
    x = np.abs(le_som(str(r["saida"])))
    assert (r["inicio"], r["fim"]) == (2.5, 7.5) and abs(len(x) / R - 5.6) < .001 and not x[int(5.05 * R):].any()
    assert abs(np.argmax(x > x.max() / 2) / R - 1.5) < .01 and x.max() < .51
    assert abs(loudness(r["saida"]) + 20) < .5 and [p.name for p in (tmp_path / "pasta").iterdir()] == ["t.wav"]


def test_a_virada_que_nao_cabe_e_recusada(tmp_path):
    with pytest.raises(ValueError, match="antes da virada"):
        trecho_com_virada(tmp_path / "faixa.wav", 1.0, 1.5, 5.0, tmp_path / "t.wav", **NUMEROS)

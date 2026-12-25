"""trilha_clima.py: o atalho do carrossel para o clima próprio do musicgen."""
import copy
import json
import sys

import pytest

import trilha_clima as tc


@pytest.fixture(autouse=True)
def _gerador_intacto(monkeypatch):
    mg = tc.musicgen
    monkeypatch.setattr(mg, "MOODS", dict(mg.MOODS))
    monkeypatch.setattr(mg, "CUT_RANGE", dict(mg.CUT_RANGE))
    monkeypatch.setattr(mg, "GENERATOR", mg.GENERATOR)
    monkeypatch.setattr(sys, "argv", ["pytest"])


def test_clima_proprio_completa_com_a_base_e_nao_muda_os_de_fabrica():
    antes = copy.deepcopy(tc.musicgen.MOODS)
    nome, clima, faixa, _ = tc.musicgen.read_mood({"name": "praia", "base": "calm-tech", "bpm": 100, "kick": {"gain": 0.3}, "pluck": None})
    assert (nome, clima["bpm"], faixa) == ("praia", 100, (80.0, 125.0))
    assert clima["kick"] == {**antes["calm-tech"]["kick"], "gain": 0.3} and clima["pluck"] is None
    assert tc.musicgen.MOODS == antes


@pytest.mark.parametrize("dados,campo", [
    ({"name": "punchy", "base": "punchy"}, "clima de fábrica"), ({"name": "Praia", "base": "punchy"}, "name"),
    ({"name": "a", "base": "rock"}, "base"), ({"name": "a", "base": "punchy", "tom": "C"}, "tom"),
    ({"name": "a", "base": "punchy", "bpm": 900}, "bpm"), ({"name": "a", "base": "punchy", "bpm": "128"}, "bpm"),
    ({"name": "a", "base": "punchy", "kick": {"volume": 1}}, "kick"), ({"name": "a", "base": "punchy", "snare": "tarol"}, "snare"),
    ({"name": "a", "base": "punchy", "prog": [0, 1.5, 1, 2]}, "prog"), ({"name": "a", "base": "punchy", "stabs": None}, "stabs")])
def test_clima_invalido_diz_o_campo(dados, campo):
    with pytest.raises(ValueError, match=campo):
        tc.musicgen.read_mood(dados)


def test_faixa_do_clima_proprio_leva_o_clima_na_nota(tmp_path):
    dados = {"name": "praia", "base": "calm-tech", "bpm": 120}
    arquivo = tmp_path / "praia.json"
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    wav = tmp_path / "f.wav"
    assert tc.main([str(arquivo), "--duration", "6", "--drop-at", "2", "--out", str(wav)]) == 0
    nota = (tmp_path / "f - licença.txt").read_text(encoding="utf-8")
    assert "mood=praia" in nota and json.dumps(dados, separators=(",", ":")) in nota
    assert tc.main([str(arquivo), "--mood", "punchy", "--out", str(tmp_path / "g.wav")]) == 2


def test_atalho_da_a_mesma_faixa_do_gerador_e_o_reajuste_dela(tmp_path, monkeypatch):
    arquivo = tmp_path / "praia.json"
    arquivo.write_text(json.dumps({"name": "praia", "base": "calm-tech", "bpm": 120, "impact": 0}), encoding="utf-8")
    atalho, direto, reajuste = (tmp_path / f"{n}.wav" for n in ("atalho", "direto", "reajuste"))
    pedido = ["--duration", "6", "--drop-at", "2", "--out"]
    assert tc.main([str(arquivo), *pedido, str(atalho)]) == 0
    monkeypatch.setattr(sys, "argv", ["musicgen.py", "--mood-file", str(arquivo), *pedido, str(direto)])
    assert tc.musicgen.main() == 0
    assert atalho.read_bytes() == direto.read_bytes()
    assert tc.main([str(arquivo), "--from-track", str(atalho), "--duration", "8", "--out", str(reajuste)]) == 0
    assert "mood=praia" in (tmp_path / "reajuste - licença.txt").read_text(encoding="utf-8")

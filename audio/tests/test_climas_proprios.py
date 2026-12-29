"""O clima próprio de um canal (`python -m audio clima --mood-file`), como o carrossel pede."""
import copy
import json
import sys

import pytest

from audio.comandos import climas as comando
from audio.compor import climas as mg


@pytest.fixture(autouse=True)
def _gerador_intacto(monkeypatch):
    antes = {nome: dict(getattr(mg, nome)) for nome in ("MOODS", "CUT_RANGE", "FAMILY")}
    monkeypatch.setattr(sys, "argv", ["pytest"])
    yield
    for nome, valor in antes.items():      # o clima lido entra nas tabelas do gerador, que são de todos os testes
        getattr(mg, nome).clear()
        getattr(mg, nome).update(valor)


def test_clima_proprio_completa_com_a_base_e_nao_muda_os_de_fabrica():
    antes = copy.deepcopy(mg.MOODS)
    nome, clima, faixa, _ = mg.read_mood({"name": "praia", "base": "calm-tech", "bpm": 100, "kick": {"gain": 0.3}, "pluck": None})
    assert (nome, clima["bpm"], faixa) == ("praia", 100, (80.0, 125.0))
    assert clima["kick"] == {**antes["calm-tech"]["kick"], "gain": 0.3} and clima["pluck"] is None
    assert mg.MOODS == antes


@pytest.mark.parametrize("dados,campo", [
    ({"name": "punchy", "base": "punchy"}, "clima de fábrica"), ({"name": "Praia", "base": "punchy"}, "name"),
    ({"name": "a", "base": "rock"}, "base"), ({"name": "a", "base": "punchy", "tom": "C"}, "tom"),
    ({"name": "a", "base": "punchy", "bpm": 900}, "bpm"), ({"name": "a", "base": "punchy", "bpm": "128"}, "bpm"),
    ({"name": "a", "base": "punchy", "kick": {"volume": 1}}, "kick"), ({"name": "a", "base": "punchy", "snare": "tarol"}, "snare"),
    ({"name": "a", "base": "punchy", "prog": [0, 1.5, 1, 2]}, "prog"), ({"name": "a", "base": "punchy", "stabs": None}, "stabs")])
def test_clima_invalido_diz_o_campo(dados, campo):
    with pytest.raises(ValueError, match=campo):
        mg.read_mood(dados)


def test_faixa_do_clima_proprio_leva_o_clima_na_nota(tmp_path):
    dados = {"name": "praia", "base": "calm-tech", "bpm": 120}
    arquivo = tmp_path / "praia.json"
    arquivo.write_text(json.dumps(dados), encoding="utf-8")
    wav = tmp_path / "f.wav"
    assert comando.main(["clima", "--mood-file", str(arquivo), "--duration", "6", "--drop-at", "2", "--out", str(wav)]) == 0
    nota = (tmp_path / "f - licença.txt").read_text(encoding="utf-8")
    assert "mood=praia" in nota and json.dumps(dados, separators=(",", ":")) in nota
    with pytest.raises(SystemExit) as recusa:
        comando.main(["clima", "--mood-file", str(arquivo), "--mood", "punchy", "--out", str(tmp_path / "g.wav")])
    assert recusa.value.code == 2


def test_atalho_da_a_mesma_faixa_do_gerador_e_o_reajuste_dela(tmp_path, monkeypatch):
    arquivo = tmp_path / "praia.json"
    arquivo.write_text(json.dumps({"name": "praia", "base": "calm-tech", "bpm": 120, "impact": 0}), encoding="utf-8")
    atalho, direto, reajuste = (tmp_path / f"{n}.wav" for n in ("atalho", "direto", "reajuste"))
    pedido = ["--duration", "6", "--drop-at", "2", "--out"]
    assert comando.main(["clima", "--mood-file", str(arquivo), *pedido, str(atalho)]) == 0
    monkeypatch.setattr(sys, "argv", ["musicgen.py", "--mood-file", str(arquivo), *pedido, str(direto)])
    assert comando.main() == 0                                    # sem argumentos: os da linha de comando
    assert atalho.read_bytes() == direto.read_bytes()
    assert comando.main(["clima", "--mood-file", str(arquivo), "--from-track", str(atalho), "--duration", "8", "--out", str(reajuste)]) == 0
    assert "mood=praia" in (tmp_path / "reajuste - licença.txt").read_text(encoding="utf-8")

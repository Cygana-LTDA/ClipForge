"""exemplo_carrossel.py: o modelo monta documentos válidos para o motor atual, sem chamar a API."""
import pytest

import exemplo_carrossel as ex
import motion_base as mb
from test_motion_base import CAMPOS_MOTOR


@pytest.mark.parametrize("fmt", sorted(ex.FMT))
def test_modelo_monta_documento_dentro_dos_limites(fmt):
    a = {"project": "p", "fundo": "f", "logo": "l", "simbolo": "s", "trilha": "t",
         "W": ex.FMT[fmt]["W"], "H": ex.FMT[fmt]["H"]}
    doc = ex.build(fmt, a)
    assert [s["name"] for s in doc["scenes"]] == [c.nome for c in ex.CARDS]
    assert [s["durationFrames"] for s in doc["scenes"]] == [c.quadros for c in ex.CARDS]
    assert [s["transition"] for s in doc["scenes"]] == [c.transicao for c in ex.CARDS]
    assert doc["durationFrames"] == sum(c.quadros for c in ex.CARDS) == 570
    assert ("audio" in doc) == ex.FMT[fmt]["audio"]
    for s in doc["scenes"]:
        assert len(s["layers"]) <= mb.LIMITE_CAMADAS
        assert s["layers"][0]["name"] == "Fundo" and s["layers"][0]["height"] == ex.FMT[fmt]["H"]
        for c in s["layers"]:
            assert set(c) <= CAMPOS_MOTOR, set(c) - CAMPOS_MOTOR
            assert c["startFrame"] < c["endFrame"] <= s["durationFrames"]
            assert all(k["frame"] < c["endFrame"] - c["startFrame"] for k in c["keys"])
    ids = [c["id"] for s in doc["scenes"] for c in s["layers"]]
    assert len(ids) == len(set(ids))
    # o gancho inteiro está no quadro 0 da capa
    capa = doc["scenes"][0]["layers"]
    assert {c["text"] for c in capa if c.get("text")} >= {"Dicionário", "do", "técnico", "O BIDU TRADUZ"}
    assert all(c["startFrame"] == 0 for c in capa if c["kind"] in ("text", "pill"))


def test_modelo_cumpre_a_formula_e_a_trilha_fecha_nos_cortes():
    assert all(r["ok"] for r in mb.tabela_tempos(ex.CARDS, ex.MINIMOS, (ex.SOBRE, "Tradução:")))
    assert mb.bpm_para_cortes(ex.CARDS) == [160.0]
    c = mb.cortes(ex.CARDS)
    assert (float(c["virada"]), float(c["fecho"]), float(c["total"])) == (11.5, 16.0, 19.0)


def test_kit_da_marca_existe():
    for p in ex.MIDIAS.values():
        assert p.is_file(), p

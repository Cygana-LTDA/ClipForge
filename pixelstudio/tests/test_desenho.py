"""Os desenhos aprovados não mudam: cinco salas, elenco e closes, por hash dos pixels (tests/desenhos.json).

Mudou de propósito, com a imagem aprovada de novo? Regrave: python pixelstudio/tests/test_desenho.py grava"""
import hashlib
import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402,F401  abre motor/ e gente/
import gente  # noqa: E402
import rosto  # noqa: E402
import salas  # noqa: E402
from acervo.personagens import cygana  # noqa: E402,F401  quem não tem esqueleto de gente entra no elenco ao ser importado

GUARDADO = Path(__file__).with_name("desenhos.json")
SALAS = ("lotus", "pixel", "atomx", "shiva", "irisac")
VISTAS = (("frente", "parado", 0.0), ("frente", "falar", 0.5), ("lado", "andar", 0.25), ("costas", "em_pe", 0.0), ("3q_costas", "andar", 0.5))


def marca(img, mascara=None):
    h = hashlib.sha1(np.clip(np.round(np.asarray(img) * 255), 0, 255).astype(np.uint8).tobytes())
    if mascara is not None:
        h.update(np.asarray(mascara, bool).tobytes())
    return h.hexdigest()[:16]


def sala_aprovada(nome):
    """A sala com o personagem, na câmera original: a imagem que foi aprovada."""
    modulo = "acervo.lugares.sala_" + nome
    sys.modules.pop(modulo, None)
    salas.NOMES[:] = salas._BASE[0]
    salas.motor.PAL = salas._BASE[1].copy()
    return marca(importlib.import_module(modulo).S.render())


def sala_no_video(nome):
    """A mesma sala como o estúdio a usa: sem personagem, com a câmera andando."""
    s = salas.sala(nome)
    return marca(s.render(cam=s.cam0.mais(x=0.2, z=0.3, giro=8), estavel=True))


def corpo(quem):
    if quem == "gato":
        ds = [gente.desenha(quem, "lado", a, 0.25) for a in ("parado", "andar", "caixa")]
    else:
        ds = [gente.desenha(quem, v, a, t, boca=2 if a == "falar" else 0) for v, a, t in VISTAS] + [gente.desenha(quem, escala=1.6, expressao="surpreso")]
    return [marca(d["img"], d["m"]) for d in ds]


def close(quem):
    ds = [rosto.busto(quem), rosto.busto(quem, boca=2, expressao="feliz")] + ([] if quem == "gato" else [rosto.busto(quem, vista="lado", espelho=True)])
    return [marca(d["img"], d["m"]) for d in ds]


def tudo():
    return dict(
        sala_aprovada={n: sala_aprovada(n) for n in SALAS},
        sala_no_video={n: sala_no_video(n) for n in SALAS},
        corpo={q: corpo(q) for q in gente.QUEM},
        close={q: close(q) for q in sorted(rosto.GENTE) + ["gato", "cygana"]},
    )


@pytest.fixture(scope="module")
def guardado():
    return json.loads(GUARDADO.read_text(encoding="utf8"))


@pytest.mark.parametrize("nome", SALAS)
def test_sala_aprovada_nao_mudou(nome, guardado):
    assert sala_aprovada(nome) == guardado["sala_aprovada"][nome]


@pytest.mark.parametrize("nome", SALAS)
def test_sala_com_a_camera_andando_nao_mudou(nome, guardado):
    assert sala_no_video(nome) == guardado["sala_no_video"][nome]


@pytest.mark.parametrize("quem", gente.QUEM)
def test_personagem_nao_mudou(quem, guardado):
    assert corpo(quem) == guardado["corpo"][quem]


def test_closes_nao_mudaram(guardado):
    assert {q: close(q) for q in guardado["close"]} == guardado["close"]


def test_toda_acao_sai_inteira_para_adulto_e_crianca():
    for quem in ("lotus", "crianca"):
        for acao in gente.ACOES:
            d = gente.desenha(quem, "lado", acao, 0.4)
            assert d["m"].any(), (quem, acao)
            assert np.isfinite(d["img"]).all() and d["img"].min() >= 0 and d["img"].max() <= 1, (quem, acao)


def test_aprovados_de_frente_seguem_o_desenho_original():
    """gente.py redesenha com esqueleto o que e2.py traz pronto; na cabeça, os dois têm de ser a mesma gradinha."""
    from gente_grades import G
    from heads2 import H2

    for quem in gente.CASA:
        assert H2[quem].strip("\n") == G[quem]["frente"].strip("\n")


if __name__ == "__main__" and sys.argv[1:] == ["grava"]:
    GUARDADO.write_text(json.dumps(tudo(), indent=1), encoding="utf8", newline="\n")
    print(GUARDADO.name, "gravado")

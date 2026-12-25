"""Movimento por curva, caminho e tremor (docs/index.html#estudio-pixel): a mesma conta da animação, e posições inteiras na grade."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402  abre motor/ e gente/
import curvas  # noqa: E402
import efeitos  # noqa: E402
import nomes  # noqa: E402
from estudio import Caminho, Plano, Sobre, Texto, Tremor, Video, valor  # noqa: E402

FIXTURE = json.loads((BASE.parent / "animation" / "fixtures" / "curves" / "curves.json").read_text(encoding="utf8"))
QPS = estudio.QPS


def plano(dur=2.0):
    return Plano(None, dur=dur).monta({})


def por_desenho(x, n, p=None):
    p = p or plano()
    return [valor(x, k / QPS, p) for k in range(n)]


# a fixture comum, por igualdade -----------------------------------------------------------------------------------------
def test_curvas_dao_os_numeros_da_fixture():
    for c in FIXTURE["curves"]:
        f = curvas.ler(c["curve"])
        assert [f(k / c["frames"]) for k in c["at"]] == c["values"], c["curve"]
    for c in FIXTURE["extents"]:
        f = curvas.ler(c["curve"])
        assert (f.min, f.max, [dict(u=u, value=v) for u, v in f.viradas]) == (c["min"], c["max"], c["turns"]), c["curve"]
    for c in FIXTURE["fits"]:
        f = curvas.ler(c["curve"]).num_trecho(c["frames"])
        assert f.trechos == c["stretches"] and [f(k / c["frames"]) for k in range(c["frames"] + 1)] == c["values"], (c["curve"], c["frames"])
    assert [curvas.para_pixel(r["value"]) for r in FIXTURE["rounding"]] == [r["pixel"] for r in FIXTURE["rounding"]]


def test_textos_invalidos_sao_recusados_pelo_mesmo_motivo():
    for c in FIXTURE["invalidCurves"]:
        with pytest.raises(curvas.CurvaInvalida) as e:
            curvas.ler(c["curve"])
        assert e.value.codigo == c["code"], repr(c["curve"])


def test_sorteio_do_tremor_e_o_da_animacao():
    """Os valores fixos com tremor da fixture: a parada nas pontas (só da animação) é refeita aqui, o ruído vem do estúdio."""
    conferidos = 0
    for t in FIXTURE["tracks"]:
        w, fixo = t["track"].get("wobble"), t["track"].get("value")
        if not w or fixo is None:
            continue
        eixo = "r" if t.get("prop") == "rotation" else t.get("prop", "x")
        volta = w.get("loopFrames")
        taxa = curvas.para_pixel(4 * w["hz"] * 1000)
        r = curvas.Ruido(w["seed"], eixo, w["hz"], w["smooth"], volta and (volta, curvas.para_pixel(taxa * volta / 30000)))
        ultimo = t["durationFrames"] - 1
        rampa = lambda s: 1 if s >= 1 else s * s * (3 - 2 * s)
        borda = max(1, min(8, ultimo // 3))
        for q, esperado in zip(t["at"], t["values"]):
            if volta:
                d = w["amount"] * r(q)
            else:
                d = 0 if q <= 0 or q >= ultimo else w["amount"] * (rampa(q / borda) * rampa((ultimo - q) / borda)) * r(q)
            assert fixo + d == esperado, (t["name"], q)
        conferidos += 1
    assert conferidos >= 4


# quadros-chave ------------------------------------------------------------------------------------------------------
def test_curva_em_texto_nos_quadros_chave():
    p = plano()
    assert por_desenho([(0, 0.0), (0.5, 40.0, "speed(0.1,0.3)")], 7, p) == [40 * curvas.ler("speed(0.1,0.3)")(k / 6) for k in range(7)]
    for nome, f in estudio.SUAVE.items():      # os nomes de sempre continuam com a conta de sempre
        assert valor([(0, 1.0), (1.0, 5.0, nome)], 0.25, p) == 1.0 + 4.0 * f(0.25), nome
    # a batida cai num desenho inteiro mesmo com o trecho começando fora da grade
    quique = por_desenho([(0.1, 0.0), (1.13, 100.0, "bounce(2,0.25)")], 15, p)
    assert quique.count(100.0) >= 3 and max(quique) == 100.0
    assert max(por_desenho([(0, 0.0), (0.5, 100.0, "elastic(1,0.2)")], 7, p)) == pytest.approx(120.0)
    # passar do ponto não troca antes da hora o que não é número
    assert {valor([(0, dict(a="x", b=0)), (1.0, dict(a="y", b=1), "elastic(2,0.3)")], k / QPS, p)["a"] for k in range(12)} == {"x"}


def test_curva_errada_e_dita_pelo_planos(tmp_path):
    v = Video("cafe", pasta=str(tmp_path))
    v.plano(dur=1.0, camera=dict(x=[(0, 0.0), (0.5, 1.0, "sped(0,1)")], y=[(0, 0.0), (0.5, 1.0, "suav")], z=[(0, 0.0), (0.5, 1.0, "ease-out")]))
    erros = "\n".join(nomes.erros(v))
    assert "Curva desconhecida: «sped(0,1)»" in erros and "Quis dizer 'suave'" in erros and "ease-out" not in erros.split("Use ")[0]


# caminho --------------------------------------------------------------------------------------------------------------
def test_caminho_anda_por_igual_para_nas_paradas_e_sai_inteiro():
    c = Caminho([(10, 50), (58, 86), (58, 110)], fim=1.5, paradas={1: 0.5})      # 60 pixels e depois 24
    q = por_desenho(c, 20)
    assert all(isinstance(v, int) for par in q for v in par)
    assert q[0] == (10, 50) and q[18:] == [(58, 110)] * 2
    assert q.count((58, 86)) == 7      # a chegada e meio segundo parado
    lin = [y for _, y in q[:9]]
    xs = [x for x, _ in q[:9]]
    assert max(np.diff(xs)) - min(np.diff(xs)) <= 1 and min(np.diff(xs)) > 0
    assert all(y == curvas.para_pixel(50 + (x - 10) * 36 / 48) for x, y in zip(xs, lin))      # o eixo menor segue o maior: sem ziguezague
    p = plano()
    assert [valor(c, k / QPS, p) for k in reversed(range(20))] == q[::-1]
    assert por_desenho(c.eixo(0), 20) == [x for x, _ in q]


def test_caminho_no_mundo_com_curva_e_recusas():
    m = Caminho([(0.0, 4.0), (1.0, 4.0)], fim=1.0, mundo=True)
    assert valor(m, 0.5, plano()) == pytest.approx((0.5, 4.0))
    assert max(x for x, _ in por_desenho(Caminho([(0, 0), (40, 0)], fim=1.0, curva="elastic(1,0.2)"), 13)) == 48      # passa da ponta e volta
    for pontos, k in (([(0, 0)], {}), ([(0, 0), (0.2, 0)], {}), ([(0, 0, 0), (1, 1, 1)], {}), ([(0, 0), (9, 0)], dict(paradas={5: 1})), ([(0, 0), (9, 0)], dict(curva="nada"))):
        with pytest.raises(ValueError):
            Caminho(pontos, **k)
    with pytest.raises(ValueError, match="não sobra"):
        valor(Caminho([(0, 0), (9, 0)], fim=0.5, paradas={0: 1.0}), 0.0, plano())


# tremor ---------------------------------------------------------------------------------------------------------------
def test_tremor_repete_com_a_semente_em_qualquer_ordem():
    p = plano(4.0)
    t = Tremor((90, 160), quanto=3, hz=1.5, semente=7)
    q = [valor(t, k / QPS, p) for k in range(48)]
    assert [valor(Tremor((90, 160), 3, 1.5, 7), k / QPS, p) for k in reversed(range(48))] == q[::-1]
    assert all(isinstance(v, int) for par in q for v in par)
    assert all(abs(x - 90) <= 3 and abs(y - 160) <= 3 for x, y in q) and len(set(q)) > 5
    assert all(q[k] == q[k + 1] for k in range(0, 48, 2))      # cada posição fica dois desenhos
    assert [valor(Tremor((90, 160), 3, 1.5, 8), k / QPS, p) for k in range(48)] != q
    assert valor(Tremor(5, 3, 1.0, 1, ini=1.0), 0.5, p) == 5
    for k in (dict(quanto=0), dict(hz=2), dict(semente=1.5), dict(segura=0), dict(maciez=2)):
        with pytest.raises(ValueError):
            Tremor(0, **{**dict(quanto=2, hz=1, semente=1), **k})


# na tela --------------------------------------------------------------------------------------------------------------
def test_desenho_de_largura_impar_nao_engasga(tmp_path):
    """Com o round do Python, uma coluna por desenho viraria 0, 2, 0, 2: o movimento novo anda sempre um pixel."""
    tira = (np.ones((5, 5, 3), np.float32), np.ones((5, 5), bool))
    v = Video("cafe", pasta=str(tmp_path))
    p = v.plano(dur=1.0, legenda=False, sobre=[Sobre(tira, Caminho([(20, 100), (31, 100)], fim=11 / QPS)), Sobre(tira, [(0, (20, 200)), (11 / QPS, (31, 200), "linear")]),
                                               Sobre(tira, [(0, (20.0, 250.0)), (11 / QPS, (31.0, 250.0), "bezier(0,0,1,1)")])])
    v.monta()

    def coluna(linha):
        return [int(np.where(v.cena(p, k / QPS)[linha, :, 0] > 0.9)[0][0]) for k in range(12)]

    assert coluna(100) == coluna(250) == list(range(18, 30))
    assert coluna(200) != list(range(18, 30))      # quem não pede nada continua como sempre foi


def test_texto_cai_com_a_curva_pedida(tmp_path):
    def alto(t, **k):
        i = efeitos.texto(np.zeros((320, 180, 3), np.float32), "A", 90, 150, "g", np.ones(3), None, t, "cai", contorno=False, **k)
        return int(np.where(i.any((1, 2)))[0][0])

    fim = alto(9.0)
    assert [fim - alto(k / QPS) for k in range(3)] == [40, 14, 1]      # a queda de sempre
    v = Video("cafe", pasta=str(tmp_path))
    x = Texto("A", 90, 150, cor="#FFFFFF", entra="cai", contorno=False, curva="bounce(1,0.25)", dura=1.0)
    p = v.plano(dur=1.5, legenda=False, textos=[x, Texto("B", 30, 60, entra="cai")])
    v.monta()
    y = [fim - int(np.where((v.cena(p, k / QPS)[60:200, 70:110] > 0.9).all(2).any(1))[0][0]) - 60 for k in range(14)]
    assert y[0] == 40 and y[6] == 0 and max(y[7:12]) == 10 and y[12:] == [0, 0], y
    assert not hasattr(p.textos[1], "curva") and not hasattr(p.textos[1], "dura")      # sem pedir, o objeto é o de sempre
    for k in (dict(entra="cai_livre", curva="elastic(1,0.1)"), dict(entra="cai_livre", curva="mola"), dict(entra="letras", curva="sai"), dict(entra="cai", curva="x"), dict(entra="cai", dura=0)):
        with pytest.raises(ValueError):
            Texto("A", **k)

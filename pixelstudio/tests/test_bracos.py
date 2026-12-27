"""Os braços são de gente: comprimento fixo, cotovelo e punho dentro do que dobra, e nunca três braços. Só geometria (e o busto sem o braço), sem vídeo.

Um teste verde não diz que a pose é natural: isso só se vê ampliado (ROSTO.md, «Mãos»)."""
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402  abre motor/ e gente/
import atuacao_  # noqa: E402
import gente  # noqa: E402
import rosto  # noqa: E402
import rosto_braco  # noqa: E402
import rosto_mao  # noqa: E402
from acervo.acoes import abracar, deitar  # noqa: E402,F401
from estudio import Ator, Plano, Video  # noqa: E402
from gente_corpo import Esq  # noqa: E402

PESSOAS = [q for q in rosto.GENTE if q != "gato"]
SUBIDA = [round(s, 2) for s in np.linspace(0.05, 1, 20)]


def angulo(a, b):
    return float(np.degrees(np.arccos(np.clip(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)), -1, 1))))


@pytest.mark.parametrize("vista", ["frente", "lado"])
def test_braco_do_close_tem_medida_fixa_e_dobra_como_gente(vista):
    for quem in PESSOAS:
        m = rosto_braco.medidas(quem, vista)
        for pose in rosto_mao.POSES:
            antes = None
            for s in SUBIDA:
                j = rosto_mao.braco_da(quem, vista, dict(pose=pose, sobe=s))
                onde = (quem, vista, pose, s)
                u, v = j["C"] - j["O"], j["H"] - j["C"]
                assert abs(np.linalg.norm(u) - m["braco"]) < 0.5 and abs(np.linalg.norm(v) - m["antebraco"]) < 0.5, onde
                assert -0.5 <= angulo(u, v) <= rosto_braco.FLEXAO + 0.5 and abs(angulo(u, v) - j["flexao"]) < 1, onde
                assert abs(j["lado"]) <= rosto_braco.PUNHO_LADO + 0.5 and j["frente"] <= rosto_braco.PUNHO_FRENTE + 0.5, onde
                if antes:      # 1/20 da subida: o braço gira, não salta
                    assert max(angulo(antes[0], u), angulo(antes[1], v)) < 16, onde
                antes = u, v


@pytest.mark.parametrize("vista", ["frente", "lado"])
def test_mao_do_close_chega_ao_lugar_da_pose(vista):
    for quem in PESSOAS:
        for pose in rosto_mao.POSES:
            for cab in ((0, 0), (4, 3), (-4, -3)):
                j = rosto_mao.braco_da(quem, vista, dict(pose=pose), cab)
                assert np.hypot(*(j["H"][:2] - j["alvo"])) < 4, (quem, vista, pose, cab)      # pose pedida longe ou perto demais do ombro deixaria a mão fora do lugar


@pytest.mark.parametrize("vista,lado", [("frente", "dir"), ("frente", "esq"), ("lado", "dir")])
def test_o_cotovelo_do_close_esta_ligado_ao_ombro(vista, lado):
    """Do ombro ao cotovelo e dali ao punho não há um ponto de fundo: o antebraço nunca fica solto no ar."""
    for quem in ("zelador", "namorada", "encanador", "crianca", "lotus"):
        for pose in rosto_mao.POSES:
            for s in (0.6, 0.8, 1.0):
                mao = dict(pose=pose, lado=lado, sobe=s)
                j, d = rosto_mao.braco_da(quem, vista, mao), rosto.busto(quem, vista=vista, mao=mao)
                e = -1 if lado == "esq" else 1
                for a, b in (("O", "C"), ("C", "H")):
                    for u in np.linspace(0, 0.95, 20):
                        x, y = j[a][:2] + (j[b][:2] - j[a][:2]) * u
                        x, y = int(round(d["ancora"][0] + e * x)), int(round(d["ancora"][1] + y))
                        if 0 <= y < d["m"].shape[0] and 0 <= x < d["m"].shape[1]:
                            assert d["m"][y, x], (quem, vista, pose, s, a + b, round(float(u), 2))


def test_o_braco_que_gesticula_toma_o_lugar_do_que_estava_parado(monkeypatch):
    pedidos = []
    busto = rosto._busto.__wrapped__ if hasattr(rosto._busto, "__wrapped__") else rosto._busto
    monkeypatch.setattr(rosto, "_busto", lambda *a: pedidos.append(a[-1]) or busto(*a))
    for quem in PESSOAS:
        for vista, mao, fora in (("frente", "queixo", {"dir"}), ("frente", dict(pose="peito", lado="esq"), {"esq"}), ("frente", ["punho", dict(pose="punho", lado="esq")], {"dir", "esq"}), ("lado", "queixo", {"dir"})):
            pedidos.clear()
            maos = rosto_mao.normaliza(mao)
            chave = (quem, vista, 0, (0, 0), False, "neutro", (0, 0), (0, 0), 0, False, False, (), (0, 0), 0, 1.0)
            rosto._com_mao.__wrapped__(chave, maos) if hasattr(rosto._com_mao, "__wrapped__") else rosto._com_mao(chave, maos)
            assert set(pedidos[0]) == fora, (quem, vista)
        for vista, lado in (("frente", "dir"), ("frente", "esq"), ("lado", "dir")):      # e o busto sem aquele braço perde mesmo o braço
            c, s = (rosto._corpo(quem, vista, 0, False, "", 1.0, sem) for sem in ((), (lado,)))
            assert (c[1] & ~s[1]).sum() + (np.abs(c[0] - s[0]).sum(-1) > 0.02).sum() > 250, (quem, vista, lado)


def juntas(quem, acao, t, vista="lado", **x):
    c = gente._spec(quem, x)
    p = gente._pose(quem, c, acao, t, dict(x, vista=vista))
    if x.get("segue"):
        p["rumos"] = gente.passa(quem, c, acao, t, x, dict(x, vista=vista))
    return Esq(c, p, gente.TETA[vista], False)


@pytest.mark.parametrize("acao,vista,x", [("abracar_objeto", "frente", dict(objeto="caixa")), ("abracar_objeto", "lado", dict(objeto="gato")), ("abracar_objeto", "frente", {}), ("abracar_movel", "lado", {}), ("abracar_movel", "frente", {}), ("abracar_em_volta", "lado", {}),
                                          ("deitado", "lado", {}), ("deitado", "lado", dict(maos="lado")), ("deitado", "lado", dict(maos="nuca")), ("deitado", "lado", dict(ergue=1.0)), ("deitado_brucos", "lado", {}), ("deitado_brucos", "lado", dict(ergue=1.0))])
def test_braco_do_corpo_inteiro_nas_acoes_novas(acao, vista, x):
    for quem in gente.ELENCO:
        if quem == "gato":
            continue
        for t in np.arange(0, gente.ACOES[acao]["dur"], 0.1):
            e = juntas(quem, acao, float(t), vista, **x)
            for lado, (o, c, h) in e.br.items():
                onde = (quem, acao, x, round(float(t), 1), lado)
                assert abs(np.linalg.norm(c - o) - e.lb[0]) < 0.2 and abs(np.linalg.norm(h - c) - e.lb[1]) < 0.2, onde
                f = angulo(c - o, h - c)
                assert f <= 150, onde
                if acao.startswith("abracar"):
                    assert f >= 30, onde      # ninguém abraça de braço esticado


def test_acao_emendada_leva_o_braco_direto_sem_passar_do_ponto(tmp_path):
    for quem in ("pixel", "crianca", "encanador"):
        u = gente.emenda(quem, "puxar", 1.0, "levantar_objeto", vista="lado")
        alto, antes = [], None
        for t in np.arange(0, 0.75, 1 / 24):
            t = float(t)
            seg = {"segue": ("puxar", 1.0, t)} if t < gente.PASSA else {}
            e = juntas(quem, "levantar_objeto", u + t, **seg)
            o, c, h = e.br["d"]
            assert abs(np.linalg.norm(c - o) - e.lb[0]) < 0.2 and abs(np.linalg.norm(h - c) - e.lb[1]) < 0.2 and angulo(c - o, h - c) <= 150
            assert h[2] - o[2] > 0.4 * sum(e.lb), (quem, t)      # sempre à frente do rosto, nunca por cima da cabeça
            if antes is not None:
                assert np.linalg.norm(h - antes) < 5, (quem, t)
            antes = h
            alto.append(h[1])
        assert max(alto) <= alto[-1] + 1.5 and min(alto) >= alto[0] - 1.5, quem
    v = Video("cafe", falas=[], pasta=str(tmp_path))
    v.plano(Plano("pixel", dur=2.0, atores=Ator("pixel", pos=(0, 3), vista="lado", acao=[(0, "puxar"), (1.0, ("levantar_objeto", "emenda"))])))
    v.monta()
    p = v.planos[0]
    assert [atuacao_._segue(p, p.atores[0], t) is not None for t in (0.5, 1.0, 1.4, 1.6)] == [False, True, True, False]


def test_dedos_do_abraco_so_aparecem_onde_o_braco_chega():
    def borda(quem, larg):
        d = gente.desenha(quem, "lado", "abracar_em_volta", 1.0, espelho=True, larg=larg)
        return abs(d["m"].shape[1] - d["ancora"][0] - 63 * (0.22 + larg)) < 3

    assert borda("lotus", 0.45) and not borda("lotus", 0.55)
    assert borda("crianca", 0.18) and not borda("crianca", 0.45)

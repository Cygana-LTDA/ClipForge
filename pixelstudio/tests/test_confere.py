"""O que `confere`, `movimento` e os erros dizem a quem fez o vídeo: qual plano, o que houve e o que fazer."""
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402,F401  abre motor/ e gente/

import avisos_  # noqa: E402
import folhas_  # noqa: E402
import formato  # noqa: E402
import motor  # noqa: E402
import render_  # noqa: E402
import rosto  # noqa: E402
import salas  # noqa: E402
from estudio import Ator, Close, Plano, Tremor, Video, valor  # noqa: E402
from motor import Sala  # noqa: E402

FALA = [dict(id="f1", quem="florista", texto="Bom dia, tudo bem com você?", dur_s=2.0)]


def video(tmp_path, *planos, **k):
    v = Video("cafe", falas=k.pop("falas", []), pasta=str(tmp_path), **k)
    for p in planos:
        v.plano(p)
    return v.monta()


def sem_processos(monkeypatch, imagem=lambda n: 0):
    """No lugar dos desenhos prontos no disco: um tom por número de desenho."""
    monkeypatch.setattr(render_, "desenhos", lambda v, F, *a, **k: {n: n for n in F})
    monkeypatch.setattr(render_, "le", lambda n: np.full((formato.H, formato.W, 3), imagem(n), np.uint8))


def test_close_que_sai_da_tela_nao_derruba_o_confere(tmp_path, monkeypatch):
    """O plano 23 da «Casa comigo»: o rosto entra correndo e, no primeiro desenho, ainda está todo do lado de fora."""
    def lisa():
        S = Sala(cx=90, horiz=130)
        S.comodo(-2, 2, 4, 3, mat="papel")
        return S
    monkeypatch.setitem(salas.AMBIENTES, "confere_lisa_t", lisa)
    for x, y in ((-120, 180), (320, 180), (90, 700)):
        v = video(tmp_path, Plano("confere_lisa_t", dur=1, legenda=False, close=Close("zelador", x=x, y=y)))
        v.anota = True
        v.cena(v.planos[0], 0.3)
        render_._olha(v.planos[0], v.info, None, lambda a: None)


def test_lista_de_planos_do_confere(tmp_path, monkeypatch, capsys):
    v = video(tmp_path, *[Plano(None, dur=1, legenda=False, textos=[]) for _ in range(5)])
    vistos, pedidos = [], []
    sem_processos(monkeypatch, lambda n: pedidos.append(n) or n * 4)
    monkeypatch.setattr(render_, "_olha", lambda p, *a, **k: vistos.append(p.i + 1))
    render_.confere(v, so=[2, 4])
    assert set(vistos) == {2, 4} and {n // 12 + 1 for n in pedidos} == {2, 4}
    assert avisos_.escolha(["3", "1-2"], 5) == [1, 2, 3] and avisos_.escolha([], 5) is None
    for ruim in ("7", "0", "4-2", "abc"):
        with pytest.raises(SystemExit):
            avisos_.escolha([ruim], 5)
    capsys.readouterr()


def test_confere_e_movimento_dizem_que_planos_olham(tmp_path, monkeypatch, capsys):
    v = video(tmp_path, *[Plano(None, dur=0.5, legenda=False) for _ in range(9)])
    olhados = []
    monkeypatch.setattr(render_, "confere", lambda v, procs, so: olhados.append(so))
    monkeypatch.setattr(folhas_, "movimento", lambda v, so, **k: olhados.append(so))
    for comando in ("confere", "movimento"):
        linha = lambda *a: (render_.main(v, [comando, *a]), capsys.readouterr().out.strip())[1]  # noqa: B023, E731
        assert linha("4", "9") == f"{comando}: só os planos 4 e 9 (do 4 ao 9: {comando} 4-9)" and olhados.pop() == [4, 9]
        assert linha("4-6") == f"{comando}: só os planos 4, 5 e 6" and olhados.pop() == [4, 5, 6]
        assert linha("3") == f"{comando}: só o plano 3" and linha() == f"{comando}: todos os 9 planos" and olhados.pop() is None


def test_aviso_de_proposito_some_da_lista_e_o_que_nao_cala_nada_aparece(tmp_path, capsys):
    v = video(tmp_path, Plano(None, dur=1, legenda=False, de_proposito="fora do quadro"), Plano(None, dur=1, legenda=False, de_proposito=["nunca visto"]))
    a = avisos_.Avisos(v)
    a.poe("plano 1, em 0,2 s: florista está quase todo fora do quadro")
    a.poe("plano 1: outra coisa")
    a.poe("plano 1: outra coisa")
    fim = a.fecha()
    assert fim[0] == "plano 1: outra coisa" and len(fim) == 2 and "plano 2" in fim[1] and "nunca visto" in fim[1]
    assert "2 avisos (1 de propósito, calado)" in capsys.readouterr().out
    b = avisos_.Avisos(v, so=[2])
    b.poe("plano 1: outra coisa")
    b.poe("duração total: 90 s")
    assert list(b) == ["duração total: 90 s"]
    capsys.readouterr()


def test_plano_sem_a_opcao_guarda_o_mesmo_de_sempre():
    """A chave do cache sai do que o plano guarda: opção nova que se anotasse sozinha refaria o desenho de todos os vídeos."""
    p = Plano(None, dur=1)
    assert not {"de_proposito", "sombras"} & set(vars(p)) and "luz_de" not in Close("zelador").extra


def test_expressao_registrada_pela_historia_existe(tmp_path, monkeypatch):
    monkeypatch.setitem(rosto.EXPR, "cara_da_historia", dict(rosto.EXPR["neutro"]))
    v = video(tmp_path, Plano(None, dur=1, legenda=False, close=Close("zelador", expressao="cara_da_historia")))
    assert not [a for a in render_.revisa(v) if "cara_da_historia" in a]
    v = video(tmp_path, Plano(None, dur=1, legenda=False, close=Close("zelador", expressao="cara_que_ninguem_fez")))
    assert [a for a in render_.revisa(v) if "cara_que_ninguem_fez" in a]


def test_fala_que_estica_o_plano_avisa(tmp_path):
    v = video(tmp_path, Plano(None, dur=1.0, falas=["f1"], close=Close("florista")), falas=FALA)
    assert v.planos[0].dur > 2
    aviso = avisos_.esticado(v.planos[0])
    assert "pediu dur=1 s" in aviso and "a fala só acaba em" in aviso
    v = video(tmp_path, Plano(None, dur=4.0, falas=["f1"], close=Close("florista")), falas=FALA)
    assert avisos_.esticado(v.planos[0]) is None


def test_nome_do_close_vale_para_a_fala_e_os_efeitos(tmp_path):
    import atuacao_
    c = Close("zelador", nome="florista")
    v = video(tmp_path, Plano(None, falas=["f1"], close=c), falas=FALA)
    assert c.nome == "florista" and "nome" not in c.extra and any(atuacao_._boca(v.planos[0], t / 12, c)[0] for t in range(20))
    assert Close("zelador").nome == "zelador"


def test_video_fora_do_arquivo_que_roda_diz_a_causa(tmp_path):
    """Num processo só, antes de abrir os outros: neles o erro saía como «processo encerrado de repente»."""
    (tmp_path / "feito.py").write_text("from estudio import *\ndef faz():\n    q=Video('cafe',falas=[],nome='x'); q.plano(None,dur=.5,legenda=False); return q\n", encoding="utf-8")
    (tmp_path / "video.py").write_text("import feito\nif __name__=='__main__': feito.faz().main()\n", encoding="utf-8")
    r = subprocess.run([sys.executable, "-X", "utf8", "video.py", "folha", "procs=2"], cwd=tmp_path, env={**os.environ, "PYTHONPATH": str(BASE)}, stdin=subprocess.DEVNULL, capture_output=True,
                       text=True, encoding="utf-8", timeout=60)
    assert r.returncode and "não achei o vídeo numa variável `v`" in r.stderr and "feito.py" in r.stderr and "encerrado de repente" not in r.stderr


def test_script_solto_desenha_a_sala_e_diz_quando_falta_montar(tmp_path):
    S = Sala(cx=90, horiz=130)
    S.comodo(-2, 2, 4, 3, mat="papel")
    S.guarda_paleta()
    g = S.geometria(S.cam0, True)      # sem `_aplica` antes
    assert S.compoe(g).max() > 0.2 and np.isfinite(g["prof"]).any()
    v = Video("cafe", falas=[], pasta=str(tmp_path))
    p = v.plano(None, dur=1)
    with pytest.raises(AttributeError, match=r"v\.monta\(\)"):
        p.trechos  # noqa: B018
    with pytest.raises(AttributeError, match="nada_disso"):
        p.nada_disso  # noqa: B018


def test_final_diz_antes_o_nome_que_vai_usar(tmp_path, monkeypatch, capsys):
    v = video(tmp_path, Plano(None, dur=1, legenda=False), nome="conto")
    (tmp_path / "conto.mp4").write_bytes(b"x")
    monkeypatch.setattr(render_, "mp4", lambda v, a, **k: print("GRAVOU", a))
    render_.main(v, ["final"])
    linhas = capsys.readouterr().out.splitlines()
    i = next(i for i, l in enumerate(linhas) if "vai gravar" in l)
    assert "conto.mp4 já existe" in linhas[i] and i < next(i for i, l in enumerate(linhas) if l.startswith("GRAVOU"))


def test_letra_tela_com_a_largura_da_peca():
    """q.w e q.h vêm um número por ponto: era o erro interno do NumPy."""
    from acervo.objetos.letras import letra_tela
    from moveis import rampas
    rampas()
    S = Sala(cx=90, horiz=130)
    S.comodo(-2, 2, 4, 3, mat="papel")
    S.caixa(0, 1.0, 3.8, 1.2, 0.5, 0.1, "alvo", tex=lambda q: letra_tela(q, q.face == "frente", ["ABERTO"], ("preto", 0), q.w, q.h))
    S.guarda_paleta()
    com = S.render(estavel=True)
    assert com[60:200].min() < 0.2 < com[60:200].max()


def test_python_sem_numpy_diz_qual_usar():
    """Um Python isolado (-I -S) não vê o NumPy: o mesmo que chamar com o do sistema."""
    r = subprocess.run([sys.executable, "-I", "-S", "-X", "utf8", str(BASE / "comandos" / "acervo.py"), "listar"], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", timeout=30)
    assert r.returncode == 1 and "falta o NumPy neste Python" in r.stderr and ".venv" in r.stderr and "Traceback" not in r.stderr


def sala_larga(**k):
    S = Sala(cx=60, horiz=130)
    S.comodo(-2, 3.4, 4, 3, mat="papel", **k)
    S.guarda_paleta()
    return S


def test_parede_direita_de_sala_larga():
    S = sala_larga()
    cam = S.cam0.com(giro=25)
    g = S.geometria(cam, True)
    S.compoe(g)
    assert "parede_dir" not in S.grupos and avisos_.sem_parede(S, cam, g["prof"]) > 400
    S = sala_larga(parede_dir=True)
    g = S.geometria(cam, True)
    S.compoe(g)
    assert "parede_dir" in S.grupos and avisos_.sem_parede(S, cam, g["prof"]) == 0
    S = Sala()
    S.comodo(-2, 2, 4, 3, mat="papel", parede_dir=False)
    assert "parede_dir" not in S.grupos


def test_luz_fraca_nao_faz_curva_na_parede_lisa():
    def tons(luz_fraca, forca):
        S = Sala(cx=90, horiz=160, limpa=True, luz_fraca=luz_fraca)
        S.comodo(-2.4, 2.4, 5, 2.9, mat="papel")
        S.lampada(0.6, 2.2, 4.3, forca, 2.5)
        S.guarda_paleta()
        img = S.render(estavel=True)
        return len(np.unique((img[100:180, 5:175] * 255).round().astype(int).reshape(-1, 3), axis=0))
    assert tons(0.0, 0.3) == 2 and tons(0.35, 0.3) == 1      # a curva some
    assert tons(0.35, 0.9) >= 2                                # e a luz forte continua


def test_tremor_de_mao_nervosa(tmp_path):
    p = video(tmp_path, Plano(None, dur=2, legenda=False)).planos[0]
    volta = lambda t: sum(a * b < 0 for a, b in zip(np.diff(t), np.diff(t)[1:]))  # noqa: E731
    lento = [valor(Tremor(0, 3, 1.5, 7), k / 12, p) for k in range(24)]
    rapido = [valor(Tremor(0, 3, 3, 7, segura=1), k / 12, p) for k in range(24)]
    assert volta(rapido) > volta([a for a in lento[::2]]) and max(map(abs, rapido)) <= 3 + 1e-6
    for k in (dict(hz=2), dict(hz=3.2, segura=1)):
        with pytest.raises(ValueError, match="hz"):
            Tremor(0, 3, semente=1, **k)


def test_folha_de_movimento_mostra_todos_os_desenhos(tmp_path, monkeypatch):
    pedidos = []
    sem_processos(monkeypatch, lambda n: pedidos.append(n) or 10 * min(n, 14))
    v = video(tmp_path, Plano(None, dur=1, legenda=False), Plano(None, dur=0.5, legenda=False), nome="conto")
    a, = folhas_.movimento(v, [2], procs=1)
    assert Path(a).name == "conto-movimento-p02.png" and set(pedidos) == set(range(12, 18))      # todos, e só os desse plano
    folhas_.movimento(v, [2], saida=str(tmp_path / "zoom.png"), procs=1, corte="10,20,60,90")
    largura = lambda x: int.from_bytes(x.read_bytes()[16:20], "big")  # noqa: E731
    assert largura(tmp_path / "zoom-p02.png") % 6 == 0
    for ruim in ("1,2,3", "0,0,4,4"):
        with pytest.raises(SystemExit, match="corte"):
            folhas_._corte(ruim)

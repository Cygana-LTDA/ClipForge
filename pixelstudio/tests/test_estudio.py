"""Regras do estúdio: qualquer canal, fecho, conferência, folha de quadros e chave do cache."""
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pytest

BASE = Path(__file__).resolve().parents[1]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))
import estudio  # noqa: E402  abre motor/ e gente/
import efeitos  # noqa: E402
import logo  # noqa: E402
import render_  # noqa: E402
from estudio import Ator, Balao, Close, Efeito, Plano, Texto, Video, cartao_final  # noqa: E402

FALAS = [dict(id="a", quem="florista", texto="O café já está pronto?", dur_s=1.6), dict(id="b", quem="zelador", texto="Quase, falta a água.", dur_s=1.2)]


def video(tmp_path, *planos, **k):
    v = Video("cafe", falas=[dict(f) for f in FALAS], pasta=str(tmp_path), **k)
    for p in planos:
        v.plano(p)
    return v.monta()


# canal --------------------------------------------------------------------------------------------------------------
def test_canal_qualquer_tem_estilo_e_as_cinco_marcas_seguem_iguais(tmp_path):
    e = Video("cafe", pasta=str(tmp_path), estilo=dict(cor="#F0E0A0")).estilo
    assert (e["cor"], e["bloco"], e["sobre"]) == ("#F0E0A0", "#F0E0A0", "#111219")
    assert estudio.estilo_de("cafe", dict(cor="#302060"))["sobre"] == "#FFFFFF"
    assert estudio.estilo_de("nunca visto") == estudio.NEUTRO
    assert {m: estudio.estilo_de(m) for m in estudio.MARCA} == estudio.MARCA
    with pytest.raises(ValueError, match="fonte"):
        estudio.estilo_de("cafe", dict(fonte="x"))


def test_falas_por_nome_de_arquivo_e_pelo_nome_do_video(tmp_path):
    (tmp_path / "x.json").write_text(json.dumps(dict(falas=FALAS)), encoding="utf8")
    (tmp_path / "v1.falas.json").write_text(json.dumps(FALAS[:1]), encoding="utf8")
    assert list(Video("cafe", falas="x.json", pasta=str(tmp_path)).tab) == ["a", "b"]
    assert list(Video("cafe", nome="v1", pasta=str(tmp_path)).tab) == ["a"]


def test_logotipos_vem_do_repositorio_e_quem_nao_tem_sai_escrito():
    assert all(logo.tem(m) for m in ("pixel", "atomx", "shiva", "irisac")) and not logo.tem("cafe")
    for nome in ("Café", "Mercearia Constantinopla", "Otorrinolaringologistas Associados da Praça"):
        _, m = efeitos.logotipo("cafe", "#FFFFFF", nome=nome)
        assert m.any() and m.shape[1] <= 164


# fecho ----------------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("dur", (0.8, 1.2, 1.8, 2.2, 3.0))
def test_linha_do_fecho_fica_meio_segundo_inteira(dur):
    linha = "Aberto todo dia, das 6h às 20h"
    x = cartao_final("cafe", dur=dur, linha=linha, nome="Café").textos[0]
    pronta = x.ini + (0 if x.entra == "corta" else len(linha) / 28)
    assert dur - pronta >= 0.5 - 1e-9


def test_linha_do_fecho_se_le_em_fundo_claro(tmp_path):
    v = video(tmp_path, cartao_final("cafe", dur=2.4, linha="Desde 1950", fundo="#EFE7CB", nome="Café"))
    faixa = v.cena(v.planos[0], 2.3)[185:210]
    assert len(np.unique((faixa * 255).round().astype(int).reshape(-1, 3), axis=0)) == 2      # fundo e letra: sem contorno escuro em letra escura


def test_maiuscula_com_acento_nao_encosta_na_borda_da_placa():
    def folga(s):
        i = efeitos.texto(np.zeros((320, 180, 3), np.float32), s, 90, 100, "g", np.ones(3), (1.0, 0, 0), entra="corta")
        return np.where((i[..., 1] > 0.9).any(1))[0][0] - np.where((i[..., 0] > 0.9).any(1))[0][0]

    assert folga("ÁGUA") >= 2 and folga("AGUA") == 4


# conferência ------------------------------------------------------------------------------------------------------------
def avisos(v, p, t):
    r = []
    v.anota, v._leg = True, None
    img = v.cena(p, t)
    v.legenda(img, p, t)
    render_._olha(p, v.info, v._leg, r.append)
    return r


def test_confere_acusa_texto_balao_e_legenda_sobre_o_rosto(tmp_path):
    rosto = dict(close=Close("zelador", expressao="feliz"))
    v = video(tmp_path, Plano(dur=1.0, textos=[Texto("CAFÉ", 90, 130, fundo="#111219", entra="corta")], **rosto), Plano(dur=1.0, baloes=[Balao("Olha só isso aqui agora", (90, 175))], **rosto),
              Plano(falas=["b"], legenda=dict(y=120), **rosto), Plano(dur=1.0, textos=[Texto("CAFÉ", 90, 30, fundo="#111219", entra="corta")], **rosto))
    r = [avisos(v, p, 0.8) for p in v.planos]
    assert "o texto 'CAFÉ' cobre o rosto de zelador" in r[0] and any("o balão" in a for a in r[1]) and any("a legenda cobre" in a for a in r[2]) and r[3] == []


def test_confere_acusa_corte_e_movel_mas_cala_o_que_e_de_proposito(tmp_path):
    cam = dict(z=2.4, y=0.6)
    corte = dict(atores=Ator("pixel", pos=(0, 3.6)), camera=cam, dur=1.0)
    v = video(tmp_path, Plano("pixel", **corte), Plano("pixel", corte_ok=True, **corte), Plano("pixel", dur=1.0, camera=cam, atores=Ator("pixel", pos=(0, 3.6), entra_em_cena=True)))
    a, b, c = (avisos(v, p, 0.5) for p in v.planos)
    assert any("cabeça de pixel está cortada" in x for x in a) and b == c == []

    ator = dict(nome="x", quem="pixel", p=(0, 0, 4.0), ancora=(10, 60), cabeca=(10, 12), m=np.ones((60, 20), bool), ppm=63.0, vista="frente", dz=0.0)
    longe = np.full((320, 180), 9.0)
    perto = longe.copy()
    perto[:] = 2.0
    info = dict(atores=[ator], cam=estudio.Camera(cx=90, hz=165), letras=[], movel=perto)
    r = []
    render_._olha(v.planos[0], info, None, r.append)
    assert r == ["um móvel cobre o rosto de x (100%)"]
    r.clear()
    render_._olha(v.planos[0], dict(info, movel=longe), None, r.append)
    assert r == []


def test_revisa_acusa_sem_desenhar(tmp_path):
    v = video(tmp_path, Plano("pixel", falas=["a"], atores=Ator("lotus", expressao=[(0, "feliz"), (1, "eufórico")], acao="voar")), Plano("lua", dur=1.0), alvo=(35, 50))
    r = "\n".join(render_.revisa(v))
    for pedaco in ("fora do alvo de 35 a 50", "fala b não aparece", "'eufórico' de lotus não existe", "'voar'", "'lua' não existe"):
        assert pedaco in r
    assert not any("alvo" in a for a in render_.revisa(video(tmp_path, Plano(dur=1.0))))


def test_personagem_registrado_pelo_video_vale_e_entra_no_cache(tmp_path, monkeypatch):
    import gente

    v = video(tmp_path, Plano("pixel", dur=1.0, atores=Ator("so_meu")))
    antes = render_.chaves(v)
    monkeypatch.setitem(gente.ELENCO, "so_meu", dict(gente.ELENCO["zelador"]))
    v.monta()._K = None
    assert not any("so_meu" in a for a in render_.revisa(v)) and render_.chaves(v) != antes


# folha de quadros ---------------------------------------------------------------------------------------------------------
def test_instante_escolhido_tem_fala_e_foge_da_transicao(tmp_path):
    v = video(tmp_path, Plano("pixel", dur=1.0), Plano("pixel", falas=["a"], folga=2.0, entra=("iris", 0.6)), Plano("pixel", dur=2.0, chave=0.25), Plano("pixel", dur=2.0, chave="50%"))
    t = render_.instante(v, v.planos[1])
    assert t >= 0.3 and v.planos[1].falando(t)
    assert render_.instante(v, v.planos[0]) < 0.7
    assert [render_.instante(v, p) for p in v.planos[2:]] == [0.25, 1.0]


# cache ----------------------------------------------------------------------------------------------------------------------
def carrega(pasta, efeito="0.5", peca="1.0", extra=""):
    """Um vídeo em arquivo, com efeito próprio registrado e função num arquivo vizinho, como os vídeos de verdade."""
    (pasta / "vizinho_t.py").write_text(f"def valor(t): return {peca}\n", encoding="utf8")
    (pasta / "video.py").write_text(
        "import vizinho_t, efeitos\nfrom estudio import *\n"
        f"def e_meu(img,t,d,pt,info,**k): return img*{efeito}\n"
        "efeitos.EFEITOS['meu_t']=e_meu\n"
        "v=Video('cafe')\nv.plano(dur=1.,efeitos=Efeito('meu_t'))\nv.plano(dur=1.,camera=dict(z=lambda t: vizinho_t.valor(t)))\nv.plano(dur=1.)\n" + extra, encoding="utf8")
    sys.modules.pop("vizinho_t", None)
    sys.path.insert(0, str(pasta))
    try:
        s = importlib.util.spec_from_file_location("video_t", pasta / "video.py")
        m = importlib.util.module_from_spec(s)
        sys.modules["video_t"] = m
        s.loader.exec_module(m)
    finally:
        sys.path.remove(str(pasta))
    return m.v


def pasta(tmp_path, nome):
    (tmp_path / nome).mkdir()
    return tmp_path / nome


def test_chave_muda_so_no_plano_que_usa_o_que_mudou(tmp_path):
    k = render_.chaves(carrega(pasta(tmp_path, "a")))
    igual = render_.chaves(carrega(pasta(tmp_path, "b")))
    outro_efeito = render_.chaves(carrega(pasta(tmp_path, "c"), efeito="0.7"))
    outra_peca = render_.chaves(carrega(pasta(tmp_path, "d"), peca="2.0"))
    muda = lambda x: [a != b for a, b in zip(k, x)]  # noqa: E731
    assert muda(igual) == [False] * 3
    assert muda(outro_efeito) == [True, False, False]
    assert muda(outra_peca) == [False, True, False]
    efeitos.EFEITOS.pop("meu_t")


def test_video_na_pasta_do_repositorio_produz_fora_dele():
    s = importlib.util.spec_from_file_location("demo_t", BASE / "demo.py")
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    assert BASE not in Path(m.v.pasta).resolve().parents and Path(m.v.pasta).resolve() != BASE
    assert BASE not in Path(render_.TRAVA).resolve().parents


def test_final_nunca_escreve_por_cima(tmp_path):
    a = tmp_path / "v.mp4"
    assert render_._livre(str(a)) == str(a)
    a.write_bytes(b"x")
    (tmp_path / "v-2.mp4").write_bytes(b"x")
    assert Path(render_._livre(str(a))).name == "v-3.mp4"


def test_base_sem_caminho_de_maquina():
    for f in BASE.rglob("*"):
        if f.suffix in (".py", ".md", ".json") and "tests" not in f.parts:
            assert not re.search(r"[A-Za-z]:[\\/]+Users|/c/Users|/home/", f.read_text(encoding="utf8")), f.name


# do começo ao fim, com processos e FFmpeg -----------------------------------------------------------------------------------
def test_quadros_confere_e_final_pela_linha_de_comando(tmp_path):
    import subprocess

    (tmp_path / "video.py").write_text(
        f"import sys; sys.path.insert(0,{str(BASE)!r})\nfrom estudio import *\n"
        f"v=Video('cafe',estilo=dict(cor='#2E9A8A'),falas={FALAS!r})\n"
        "v.plano('pixel',falas=['a'],atores=Ator('florista',pos=(0,3.6),acao='apontar'))\nv.plano(cartao_final('cafe',dur=1.,nome='Café'))\n"
        "if __name__=='__main__': v.main()\n", encoding="utf8")

    def roda(*a):
        return subprocess.run([sys.executable, "-X", "utf8", str(tmp_path / "video.py"), *a], capture_output=True, text=True, encoding="utf8", stdin=subprocess.DEVNULL, timeout=240, check=True).stdout

    assert "faltam 2 de 2 desenhos (0 já prontos); 1 processo\n" in roda("quadros", "procs=1")
    assert (tmp_path / "cafe-quadros.png").exists()
    assert "faltam" not in roda("quadros")
    assert "aviso" in roda("confere", "procs=2")
    roda("final", "procs=2")
    roda("final", "procs=2")
    assert (tmp_path / "cafe.mp4").exists() and (tmp_path / "cafe-2.mp4").exists()
    tempos = json.loads((tmp_path / "cafe-tempos.json").read_text(encoding="utf8"))
    assert [p["plano"] for p in tempos["planos"]] == [1, 2] and tempos["falas"][0]["id"] == "a"


# escuro em volta e closes -------------------------------------------------------------------------------------------
def test_sombra_de_cima_segue_o_em(tmp_path):
    """Com em=, o claro fica em volta do ponto; sem ele, no meio de sempre."""
    import acervo.efeitos.extras as extras

    claro = lambda im: tuple(int(round(np.where(im.min(-1) > 0.99)[e].mean())) for e in (1, 0))
    tela = lambda pt: extras.sombra_de_cima(np.ones((320, 180, 3), np.float32), 0.0, 1.0, pt, {}, r=60)
    assert claro(tela(None)) == (90, 150) and claro(tela((60, 90, 0.0))) == (60, 90)


def test_dois_closes_escurecem_o_fundo_uma_vez(tmp_path, monkeypatch):
    """O segundo close não escurece o primeiro, e o fundo mais escuro pedido vale para os dois."""
    import salas
    from comandos.acervo import Cenario

    def lisa():
        c = Cenario()
        sala = c.nova()
        c.fundo(sala)
        return sala

    monkeypatch.setitem(salas.AMBIENTES, "_lisa", lisa)  # só paredes: montar uma sala de verdade leva um segundo
    a, b = Close("pixel", x=45, y=190, fundo=0), Close("atomx", x=140, y=230, fundo=2)
    v = video(tmp_path, *(Plano("_lisa", dur=1, legenda=False, close=c) for c in ([a, b], [a])))
    juntos, sozinho = (v.cena(p, 0.5) for p in v.planos)
    rosto, alto = np.s_[110:150, 35:55], np.s_[:60]
    assert np.array_equal(juntos[rosto], sozinho[rosto]) and juntos[alto].mean() < 0.7 * sozinho[alto].mean()

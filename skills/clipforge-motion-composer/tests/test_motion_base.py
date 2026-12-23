"""motion_base.py: tempos, contagem, BPM pelos cortes, pasta de entrega, camadas e área segura.

Os casos vêm dos dois carrosséis de 10/12/2026 (IRISAC «Onde o pedido se perde» e Shiva Labs
«Dicionário do técnico»), cujas NOTAS trazem a tabela de tempos e o BPM das trilhas."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

import motion_base as mb

needs_ffmpeg = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="ffmpeg fora do PATH")

SHIVA = [
    ("Capa", "Dicionário do técnico", 105, "cut"),
    ("Verbete 1 · Oxidou", "«Oxidou» caiu café aí, né?", 120, "slide"),
    ("Verbete 2 · Deu curto", "«Deu curto» a energia foi pro lugar errado.", 120, "slide"),
    ("Verbete 3 · Gambiarra", "«Gambiarra» o que a gente desfaz primeiro.", 120, "slide"),
    ("Verbete 4 · Formatar", "«Formatar» apagar tudo e começar do zero.", 120, "slide"),
    ("Virada · Sobrou parafuso", "«Sobrou parafuso» no seu, nunca. Os do Bidu somem.", 135, "cut"),
    ("Fecho", "Que verbete faltou? Comenta.", 90, "cut"),
]
IRISAC = [
    ("Capa", "Ranking: onde o pedido se perde", 105, "cut"),
    ("5º lugar", "No grupo da equipe. «Pega esse?» Ninguém.", 120, "slide"),
    ("4º lugar", "No «já vou ver». Foi ver. Não voltou.", 105, "slide"),
    ("3º lugar", "Na troca de turno. Chegou 17h59. De quem era?", 120, "slide"),
    ("2º lugar", "Embaixo de 40 conversas. Rolou e sumiu.", 120, "slide"),
    ("1º lugar", "Na conversa já lida. Abriu, saiu. O aviso de não lida sumiu.", 150, "cut"),
    ("Fecho", "Qual tem aí? Comenta o número.", 90, "cut"),
]

# Campos de camada que o motor atual (MotionDocument.cs em b0ac54a) conhece.
CAMPOS_MOTOR = {"id", "name", "kind", "startFrame", "endFrame", "width", "height", "fill", "radius", "fontSize",
                "text", "assetId", "sourceStartFrame", "keys", "anchorX", "anchorY", "fontFamily", "fontWeight",
                "align", "color", "padding"}
CAMPOS_NOVOS = {"strokeColor", "strokeWidth", "letterSpacing"}


# ---------------------------------------------------------------- fórmula e contagem

@pytest.mark.parametrize("chars,seg", [(0, 3.0), (21, 3.0), (30, 3.0), (31, 3.5), (37, 3.5), (41, 4.0),
                                       (45, 4.0), (46, 4.5), (48, 4.5), (60, 5.0), (61, 5.5), (90, 7.0)])
def test_tempo_formula(chars, seg):
    """1,0 s + máx(1,5 s; caracteres ÷ 15), para cima em 0,5 s, mínimo 3,0 s."""
    assert mb.tempo_formula(chars) == seg


def test_contagem_sem_aspas_sobretitulo_e_rotulo():
    assert mb.contar_caracteres("«Oxidou» caiu café aí, né?") == 24
    assert mb.contar_caracteres("“Oxidou” caiu café aí, né?") == 24
    assert mb.contar_caracteres('"Oxidou" caiu ‘café’ aí, né?') == 24
    assert mb.contar_caracteres("DICIONÁRIO DO TÉCNICO «Oxidou» Tradução: caiu café aí, né?",
                                ignorar=("DICIONÁRIO DO TÉCNICO", "Tradução:")) == 24
    assert mb.contar_caracteres("o que a gente\ndesfaz primeiro.") == len("o que a gente desfaz primeiro.")
    assert mb.contar_caracteres("d'água") == 6                     # apóstrofo não é aspa


def test_tabela_de_tempos_do_dicionario_bate_com_as_notas():
    linhas = mb.tabela_tempos(SHIVA, {0: 3.5, 5: 4.0, 6: 3.0})
    assert [r["caracteres"] for r in linhas] == [21, 24, 41, 40, 39, 48, 28]
    assert [r["precisa"] for r in linhas] == [3.5, 3.0, 4.0, 4.0, 4.0, 4.5, 3.0]
    assert all(r["ok"] for r in linhas)
    curto = mb.tabela_tempos([("Virada", "x" * 60, 120, "cut")])
    assert curto[0]["precisa"] == 5.0 and not curto[0]["ok"]


def test_contagem_com_aspas_mudaria_um_degrau():
    """Com aspas, «Sobrou parafuso» teria 50 caracteres e pediria 4,5 s; sem aspas são 48 (4,5 s).
    Um texto de 44 + 2 aspas passaria de 4,0 s para 4,5 s: por isso a regra é contar sem aspas."""
    assert mb.tempo_card("«" + "x" * 44 + "»") == 4.0
    assert mb.tempo_formula(46) == 4.5


def test_quadros_para():
    assert mb.quadros_para("Dicionário do técnico", 3.5) == 105
    assert mb.quadros_para("Na conversa já lida. Abriu, saiu. O aviso de não lida sumiu.") == 150


def test_leitura_imprime_e_acusa_card_curto(capsys):
    assert mb.leitura(SHIVA, {0: 3.5, 5: 4.0, 6: 3.0}) is True
    out = capsys.readouterr().out
    assert "total 810 quadros = 27 s" in out and "160" in out and "--cuts 19.5,24 --hit-at 24" in out
    assert mb.leitura([("Capa", "x" * 80, 90, "cut"), ("Fecho", "ok", 90, "cut")]) is False
    assert "CURTO" in capsys.readouterr().out


# ---------------------------------------------------------------- BPM pelos cortes

def test_bpm_para_cortes_dos_dois_carrosseis():
    assert mb.bpm_para_cortes(SHIVA) == [160.0]                 # a 128 BPM o fecho caía fora da batida
    assert mb.bpm_para_cortes(IRISAC) == [120.0]
    c = mb.cortes(SHIVA)
    assert (float(c["virada"]), float(c["fecho"]), float(c["total"])) == (19.5, 24.0, 27.0)


def test_bpm_para_cortes_sem_solucao_e_sem_virada():
    cards = [("Capa", "a", 105, "cut"), ("Virada", "b", 121, "cut"), ("Fecho", "c", 90, "cut")]
    assert mb.bpm_para_cortes(cards) == []
    assert "nenhum (ajuste a duração de um card)" in mb.resumo_bpm(cards)
    with pytest.raises(ValueError):
        mb.cortes([("Capa", "a", 90, "cut"), ("Miolo", "b", 90, "slide")])


def test_bpm_para_cortes_e_a_mesma_conta_do_musicgen():
    sys.path.insert(0, str(mb.REPO / "verticalad" / "scripts" / "trilha"))
    mg = pytest.importorskip("musicgen")
    if not hasattr(mg, "bpm_for_cuts"):
        pytest.skip("musicgen sem --cuts")
    for cards, mood in ((SHIVA, "punchy"), (IRISAC, "tech-pulse")):
        c = mb.cortes(cards)
        lo, hi = mg.CUT_RANGE[mood]
        _, ok = mg.bpm_for_cuts(float(c["total"]), float(c["virada"]), [float(x) for x in c["cortes"]], lo, hi, 120)
        assert [round(b, 6) for b in ok] == [round(b, 6) for b in mb.bpm_para_cortes(cards, lo, hi)]


# ---------------------------------------------------------------- pasta de entrega

@pytest.mark.parametrize("braco,pasta,prefixo", [
    ("Shiva Labs", "Shiva", "Shiva Labs"), ("shiva", "Shiva", "Shiva Labs"), ("SHIVA LABS", "Shiva", "Shiva Labs"),
    ("IRISAC", "Irisac", "IRISAC"), ("irisac", "Irisac", "IRISAC"), ("AtomX", "AtomX", "AtomX"),
    ("atomx", "AtomX", "AtomX"), ("Pixel", "Pixel", "Pixel"), ("cygana", "Cygana", "Cygana")])
def test_pasta_entrega_por_braco(_clips_isolado, braco, pasta, prefixo):
    p = mb.pasta_entrega(braco, "Dicionário do técnico")
    assert p == _clips_isolado.resolve() / "Prontos" / pasta / f"{prefixo} - Dicionário do técnico (carrossel motion)"
    assert p.is_dir()


def test_pasta_entrega_recusa_braco_desconhecido():
    for braco in ("Lotus", "Lotus Squad", "", "Shiva Lab"):
        with pytest.raises(ValueError, match="braço desconhecido"):
            mb.pasta_entrega(braco, "Qualquer")


def test_pasta_entrega_nunca_em_testes(_clips_isolado, monkeypatch):
    p = mb.pasta_entrega("IRISAC", "Testes de rede")          # «Testes» no título não é a pasta Testes
    assert "Testes" not in p.parts[:-1] and p.parent.name == "Irisac"
    for titulo in (r"..\Testes\x", "../Testes/x", "Testes/x", "a:b", "..", "  "):
        with pytest.raises(ValueError):
            mb.pasta_entrega("IRISAC", titulo)
    testes = _clips_isolado / "Testes"
    testes.mkdir()
    monkeypatch.setenv("CLIPFORGE_CLIPS", str(testes))
    with pytest.raises(ValueError, match="Testes"):
        mb.pasta_entrega("Shiva", "Dicionário")
    assert not (testes / "Prontos").exists()


def test_pasta_entrega_raiz_pela_variavel_ou_pelo_repositorio(tmp_path, monkeypatch):
    outra = tmp_path / "OutroClips"
    outra.mkdir()
    monkeypatch.setenv("CLIPFORGE_CLIPS", str(outra))
    assert mb.pasta_entrega("Pixel", "X").parents[2] == outra.resolve()
    monkeypatch.setenv("CLIPFORGE_CLIPS", str(tmp_path / "nao-existe"))
    with pytest.raises(FileNotFoundError, match="CLIPFORGE_CLIPS"):
        mb.pasta_entrega("Pixel", "X")
    monkeypatch.delenv("CLIPFORGE_CLIPS")
    if not (mb.REPO / "Clips").is_dir():
        with pytest.raises(FileNotFoundError):
            mb.raiz_clips()
    else:
        assert mb.raiz_clips() == (mb.REPO / "Clips").resolve()
    assert mb.pasta_entrega("Pixel", "X", clips=outra, criar=False).parents[2] == outra.resolve()


CORES_DA_AREIA = dict(fonte="Arial", fundo="#F4E9D8", texto="#1B2A41", destaque="#F2A541", acao="#1B6CA8", tinta="#1B2A41",
                      branco="#1B2A41", cinza="#5B6472", grafite="#1B2A41", brilho="#F4E9D8")


def test_tema_de_outro_canal_nao_herda_cor_fonte_nem_enfeite():
    with pytest.raises(ValueError, match="Tema sem fundo, acao: "):
        mb.Tema(**CORES_DA_AREIA | {"fundo": "", "acao": ""})
    with pytest.raises(ValueError, match="fonte, fundo, texto, destaque, acao, tinta, branco, cinza, grafite, brilho"):
        mb.Tema()
    t = mb.Tema(**CORES_DA_AREIA)
    assert (t.grade, t.alfa_brilho, t.curvas, t.rotulo) == (0, 0, False, None)


def test_canal_que_esquece_definir_tema_usa_o_dele_e_nao_o_inicial(monkeypatch, tmp_path):
    monkeypatch.setattr(mb, "req", lambda *a, **k: pytest.fail("não devia chamar a API"))
    canal = mb.Canal("Areia", tema=mb.Tema(**CORES_DA_AREIA))
    kw = dict(titulo="Regras", cards=[mb.Card("Capa", "Oi", 105, "cut")], fmt={}, build=lambda n, a: {}, argv=["create"], script=False)
    assert mb.executar(braco=canal, **kw) == 0 and mb.TEMA == canal.tema
    escolhido = mb.definir_tema(mb.TEMA_IRISAC)                     # o que o script escolheu vale
    assert mb.executar(braco=canal, **kw) == 0 and mb.TEMA is escolhido


def test_perfil_da_lotus_continua_o_mesmo():
    """Peça aprovada não muda: os valores de antes de a paleta sair de `Tema` (23/12/2026)."""
    assert mb.TEMA_ECOSSISTEMA == mb.Tema(
        fonte="Exo 2", peso_titulo=600, peso_texto=400, fundo="#0A0A0A", texto="#DDDDDD", destaque="#EB7B88", acao="#BE1622",
        tinta="#0A0A0A", branco="#FFFFFF", cinza="#AAAAAA", grafite="#272727", brilho="#BE1622", curvas=False, grade=72,
        alfa_brilho=80, rotulo="Tradução:", entrada="sobe")
    i = mb.TEMA_IRISAC
    assert (i.fundo, i.tinta, i.branco, i.grade, i.alfa_brilho, i.rotulo) == ("#0A0A0A", "#0A0A0A", "#FFFFFF", 72, 80, "Tradução:")


def test_canal_proprio_tem_pasta_prefixo_e_tema(_clips_isolado, tmp_path):
    canal = mb.Canal("Vôlei na areia", tema=mb.Tema(**CORES_DA_AREIA))
    assert mb.pasta_entrega(canal, "Regras") == (
        _clips_isolado.resolve() / "Prontos" / "Vôlei na areia" / "Vôlei na areia - Regras (carrossel motion)")
    assert mb.nome_pasta(mb.Canal("Areia", "Vôlei"), "Regras") == "Vôlei - Regras (carrossel motion)"
    assert mb.tema_do_braco(canal).fonte == "Arial"
    with pytest.raises(ValueError, match="tema"):
        mb.tema_do_braco(mb.Canal("Areia"))
    for nome in ("", "..", "a/b", r"..\Testes", " a"):
        with pytest.raises(ValueError):
            mb.Canal(nome)
    with pytest.raises(ValueError, match="Testes"):
        mb.pasta_entrega(mb.Canal("Testes"), "Regras")


def test_titulo_com_sufixo_nao_duplica():
    assert mb.nome_pasta("Shiva", "Dicionário (carrossel motion)") == "Shiva Labs - Dicionário (carrossel motion)"
    assert mb.nome_pasta("irisac", "  Onde  o pedido se perde. ") == "IRISAC - Onde o pedido se perde (carrossel motion)"


def test_organizacao_da_pasta():
    p = mb.Pastas.de("Shiva Labs", "Dicionário do técnico")
    for sub in ("trabalho", "trabalho/conferencia", "scripts"):
        assert (p.raiz / sub).is_dir()
    assert p.slug == "Shiva Labs - Dicionário do técnico"
    assert p.mp4(2) == p.raiz / "Shiva Labs - Dicionário do técnico - 9x16 (v2).mp4"
    assert p.capa == p.raiz / "capa.jpg"
    assert p.feed() == p.raiz / "feed-4x5" and p.card("4x5", 3, 1) == p.raiz / "feed-4x5" / "card-03-v1.mp4"
    assert p.documento("9x16").parent == p.trabalho and p.plano("4x5", 1).parent == p.trabalho
    assert p.prancha("9x16", "rev1").parent == p.trabalho and p.estado.parent == p.trabalho
    assert p.fundo("4x5") == p.scripts / "fundo-4x5.png"


# ---------------------------------------------------------------- camadas

F = dict(W=1080, H=1920, X=120, TW=840, HEAD=300, TITLE=400, CARD_Y=760, CW=660)


def chaves(camadas):
    return set().union(*(set(c) for c in camadas))


def test_camadas_sem_campos_novos_so_usam_o_que_o_motor_conhece():
    L = [mb.text("T", 0, 30, 120, 400, 840, 96, "Título"),
         mb.pill("P", "pílula", 120, 500, 840, 72, 0, 30, mb.pulse(120, 500, 10)),
         mb.shape("S", 0, 30, 0, 0, 10, 10, "#111111", 2),
         mb.image("I", 0, 30, 0, 0, 10, 10, "asset")]
    L += mb.overline(F, 30, "Dicionário do técnico") + mb.translation_card(F, 30, "caiu café aí, né?")
    assert chaves(L) <= CAMPOS_MOTOR
    assert all(c["fill"].startswith("#") and len(c["fill"]) == 7 for c in L)
    p = L[1]
    assert (p["anchorX"], p["anchorY"], p["align"], p["height"], p["radius"]) == (0, 0.5, "left", 130, 65)
    assert p["fontFamily"] == "Exo 2" and p["fontWeight"] == 600 and p["color"] == "#0A0A0A"
    assert L[0]["height"] == round(2 * 1.2 * 96)                    # uma linha de folga


def test_camadas_repassam_os_campos_novos_quando_pedidos():
    p = mb.pill("P", "x", 0, 0, 100, 72, 0, 30, stroke_color="#FFFFFF1A", stroke_width=2, letter_spacing=4)
    assert (p["strokeColor"], p["strokeWidth"], p["letterSpacing"]) == ("#FFFFFF1A", 2, 4)
    s = mb.shape("S", 0, 30, 0, 0, 10, 10, mb.cor("#FFFFFF", 0.03), 24, stroke_color=mb.cor("#FFFFFF", 0.1),
                 stroke_width=2)
    assert (s["fill"], s["strokeColor"], s["strokeWidth"]) == ("#FFFFFF08", "#FFFFFF1A", 2)
    t = mb.text("T", 0, 30, 0, 0, 100, 32, "X", letter_spacing=3)
    assert t["letterSpacing"] == 3 and "strokeColor" not in t
    o = mb.overline(F, 30, "sobre", letter_spacing=6)
    assert o[1]["letterSpacing"] == 6 and o[1]["text"] == "SOBRE" and "letterSpacing" not in o[0]


def test_estrela_do_irisac_so_entra_quando_pedida(monkeypatch):
    traco = mb.overline(F, 30, "sobre")
    monkeypatch.setattr(mb, "TEMA", mb.TEMA_IRISAC)
    assert mb.overline(F, 30, "sobre")[0]["kind"] == traco[0]["kind"] == "shape"      # script aprovado: mesmo traço
    estrela, texto = mb.overline(F, 30, "sobre", estrela="asset")
    assert (estrela["kind"], estrela["width"], estrela["height"]) == ("image", 40, 40)
    assert estrela["name"] == "Sobretítulo: estrela" and texto["text"] == "SOBRE" and chaves([estrela, texto]) <= CAMPOS_MOTOR
    centro = lambda c: c["keys"][0]["y"] + c["height"] / 2
    assert centro(estrela) == centro(traco[0]) and texto["keys"] == traco[1]["keys"]


def test_cores_validadas():
    assert mb.cor("#be1622") == "#be1622" and mb.cor("#BE1622", 1) == "#BE1622FF" and mb.cor("#BE1622", 0) == "#BE162200"
    for ruim in ("BE1622", "#BE16", "#GG1622", "#BE1622F"):
        with pytest.raises(ValueError):
            mb.cor(ruim)
    with pytest.raises(ValueError):
        mb.shape("S", 0, 30, 0, 0, 10, 10, "vermelho")
    with pytest.raises(ValueError):
        mb.cor("#FFFFFF", 1.5)
    assert mb.misturar("#FFFFFF", "#0A0A0A", 0.10) == "#232323" and mb.misturar("#FFFFFF", "#0A0A0A", 0.03) == "#111111"


def test_translation_card_solido_por_padrao_e_translucido_quando_pedido():
    solido = mb.translation_card(F, 120, "a energia foi pro\nlugar errado.")
    formas = [c for c in solido if c["kind"] == "shape"]
    assert [c["fill"] for c in formas] == ["#232323", "#111111"]   # borda a 10 % e fundo a 3 % sobre #0A0A0A
    assert formas[0]["height"] == 40 * 2 + 40 + 16 + 2 * round(64 * 1.2)
    assert [c["startFrame"] for c in solido] == [10, 10, 10, 14]   # rótulo com o card, texto com o stagger
    assert solido[2]["text"] == "Tradução:" and solido[3]["text"] == "a energia foi pro\nlugar errado."
    assert chaves(solido) <= CAMPOS_MOTOR
    tr = mb.translation_card(F, 120, "texto", translucido=True)
    card = tr[0]
    assert card["fill"] == "#FFFFFF08" and card["strokeColor"] == "#FFFFFF1A" and card["strokeWidth"] == 2
    assert len([c for c in tr if c["kind"] == "shape"]) == 1
    virada = mb.translation_card(F, 135, "no seu, nunca.\nOs do Bidu", keyword="somem.", start=0, punch_kw=True)
    assert all(c["startFrame"] == 0 for c in virada)
    assert virada[-1]["kind"] == "pill" and virada[-1]["keys"][0]["scale"] == 1.14
    sem_rotulo = mb.translation_card(F, 120, "x", rotulo=None)
    assert not any(c.get("text") == "Tradução:" for c in sem_rotulo)


def test_rotulo_e_entrada_vem_do_tema():
    padrao = mb.translation_card(F, 90, "a")
    assert "Tradução:" in [c.get("text") for c in padrao] and padrao[0]["keys"] == mb.rise(F["X"], F["CARD_Y"])
    mb.definir_tema(rotulo="Regra:", entrada="aparece")
    c = mb.translation_card(F, 90, "a")
    assert "Regra:" in [x.get("text") for x in c] and {k["y"] for k in c[0]["keys"]} == {F["CARD_Y"]}
    assert "Regra:" not in [x.get("text") for x in mb.translation_card(F, 90, "a", rotulo=None)]
    mb.definir_tema(rotulo=None, entrada=lambda x, y: [mb.key(0, x - 40, y)])
    c = mb.translation_card(F, 90, "a")
    assert [x["text"] for x in c if x.get("text")] == ["a"] and c[0]["keys"][0]["x"] == F["X"] - 40
    mb.definir_tema(entrada="gira")
    with pytest.raises(ValueError, match="sobe"):
        mb.translation_card(F, 90, "a")


def test_fundo_pronto_do_canal_e_audio_com_fades(tmp_path):
    p = mb.Pastas(tmp_path / "entrega").criar()
    f = dict(F, W=8, H=10)
    meu = mb.salvar_png(tmp_path / "meu.png", np.full((10, 8, 3), 200))
    with pytest.raises(ValueError, match="1080"):
        mb.garantir_fundo(p, "9x16", F, None, meu)
    assert mb.garantir_fundo(p, "4x5", f, None, meu).read_bytes() == meu.read_bytes()
    doc = mb.documento(F, [mb.cena("A", 60, "cut", [])], trilha="t", audio={"volume": 0.4, "fadeOutFrames": 15})
    assert (doc["audio"]["volume"], doc["audio"]["fadeInFrames"], doc["audio"]["fadeOutFrames"]) == (0.4, 0, 15)


def test_tema_irisac():
    mb.definir_tema(mb.TEMA_IRISAC)
    p = mb.pill("P", "pedido", 0, 0, 100, 110, 0, 30)
    assert p["fontFamily"] == "Urbanist" and p["fontWeight"] == 700 and p["fill"] == "#F07A8D"
    assert mb.text("T", 0, 90, 0, 0, 10, 10, "x")["fill"] == "#D6D6DA"          # Cinza 200 do manual do IRISAC
    assert (mb.TEMA_IRISAC.cinza, mb.TEMA_IRISAC.grafite) == ("#A3A3A8", "#131314")
    assert mb.tema_do_braco("irisac") is mb.TEMA_IRISAC and mb.tema_do_braco("Shiva Labs") is mb.TEMA_ECOSSISTEMA


def test_fundo_do_irisac_troca_a_grade_por_curvas(tmp_path):
    import hashlib
    import fundo_marca as fm
    padrao = fm.desenhar(1080, 1350, "#BE1622")
    with pytest.raises(ValueError, match="cor do brilho"):
        fm.desenhar(8, 8)                                                       # sem cor, erro: nunca a de uma marca
    assert (fm.desenhar(8, 8, alfa=0, base="#F4E9D8", grade=0) == (0xF4, 0xE9, 0xD8)).all()
    assert hashlib.sha256(padrao.tobytes()).hexdigest()[:16] == "a8536ecb74097b80"      # peça aprovada não muda de pixel
    curvas = fm.desenhar(1080, 1350, "#0A0A0A", curvas=True)                    # sem brilho: só as linhas
    luz = curvas[..., 0].astype(int) - 0x0A
    assert 0.06 * 245 <= luz.max() <= 0.08 * 245                                # 6 a 8 % de branco, também no cruzamento
    assert (luz[:, 72] > 0).mean() < 0.1 and (luz > 0).mean() < 0.02            # nenhuma coluna de grade
    assert (curvas == curvas[::-1]).all() and (curvas == curvas[:, ::-1]).all()


def test_garantir_fundo_segue_o_tema_e_nao_refaz_o_que_existe(monkeypatch):
    import fundo_marca as fm
    pedidos = []
    monkeypatch.setattr(fm, "gerar", lambda p, *a, **k: pedidos.append(k["curvas"]) or p.write_bytes(b"png"))
    p = mb.Pastas.de("IRISAC", "Fila")
    f = dict(F, H=1350)
    mb.definir_tema(mb.TEMA_IRISAC)
    mb.garantir_fundo(p, "4x5", f, None)
    mb.garantir_fundo(p, "4x5", f, None)
    mb.definir_tema(mb.TEMA_ECOSSISTEMA)
    mb.garantir_fundo(p, "9x16", F, None)
    assert pedidos == [True, False]


def test_documento_e_limites():
    c = mb.cena("C", 90, "slide", [mb.text("T", 0, 90, 0, 0, 10, 10, "x")])
    assert c["transitionFrames"] == mb.SLIDE and mb.cena("D", 90, "cut", [])["transitionFrames"] == 0
    doc = mb.documento(F, [c, mb.cena("D", 60, "cut", [])])
    assert doc["durationFrames"] == 150 and doc["version"] == 2 and "audio" not in doc
    assert (doc["width"], doc["height"]) == (1080, 1920)
    com = mb.documento(F, [c], trilha="t")
    assert com["audio"]["assetId"] == "t" and com["audio"]["endFrame"] == 90
    with pytest.raises(ValueError):
        mb.cena("X", 30, "wipe", [])
    with pytest.raises(ValueError):
        mb.cena("X", 30, "cut", [mb.shape(f"s{i}", 0, 30, 0, 0, 1, 1, "#000000") for i in range(25)])
    with pytest.raises(ValueError):
        mb.documento(F, [mb.cena("X", 30, "cut", []) for _ in range(13)])
    with pytest.raises(ValueError):
        mb.documento(F, [mb.cena("X", 901, "cut", [])])
    assert mb.quadros_de_transicao(doc) == set(range(0, 10))


# ---------------------------------------------------------------- área segura

def test_area_segura_com_imagens_sinteticas():
    fundo = np.full((100, 80, 3), 10, np.int16)
    zonas = [(10, 10, 70, 50), (10, 50, 40, 90)]
    img = fundo.copy()
    img[20:30, 20:60] = 220                                         # dentro da primeira zona
    assert mb.fora_da_area(img, fundo, zonas) == (0, (20, 20, 59, 29))
    img[60:70, 45:55] = 220                                         # x 45-54 passa da segunda zona (até 40)
    n, box = mb.fora_da_area(img, fundo, zonas)
    assert n == 100 and box == (20, 20, 59, 69)
    sutil = fundo.copy()
    sutil[0:5, 0:5] = 10 + 18                                       # brilho/grade do fundo: abaixo do limiar
    assert mb.fora_da_area(sutil, fundo, zonas) == (0, None)
    m = mb.mascara_fora(80, 100, zonas)
    assert not m[10, 10] and m[9, 10] and not m[89, 39] and m[89, 40]


@needs_ffmpeg
def test_area_segura_lendo_png(tmp_path):
    fundo = np.full((60, 40, 3), 10, np.uint8)
    img = fundo.copy()
    img[5:10, 0:3] = 255
    pf, pi = mb.salvar_png(tmp_path / "fundo.png", fundo), mb.salvar_png(tmp_path / "q.png", img)
    assert mb.png_tamanho(pf) == (40, 60)
    assert np.array_equal(mb.png_rgb(pi), img.astype(np.int16))
    assert mb.outside_safe(pi, pf, [(5, 5, 35, 55)]) == (15, (0, 5, 2, 9))


@needs_ffmpeg
def test_varrer_video_pula_transicao_e_le_quadro_0(tmp_path):
    w, h = 64, 48
    fundo = np.full((h, w, 3), 10, np.uint8)
    pf = mb.salvar_png(tmp_path / "fundo.png", fundo)
    quadros = []
    for i in range(4):
        q = fundo.copy()
        q[10:20, 10:30] = 240                                       # título dentro da zona
        if i == 2:
            q[0:4, 0:4] = 240                                       # sai da zona no quadro 2
        quadros.append(mb.salvar_png(tmp_path / f"q{i}.png", q))
    mkv = tmp_path / "v.mkv"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-framerate", "30", "-i", str(tmp_path / "q%d.png"),
                    "-c:v", "ffv1", "-pix_fmt", "bgr0", str(mkv)], check=True)
    zonas = [(8, 8, 56, 40)]
    r = mb.varrer_video(mkv, pf, zonas)
    assert r["quadros"] == 4 and r["pior"] == (16, 2) and r["quadro0"] == (10, 10, 29, 19)
    assert mb.varrer_video(mkv, pf, zonas, pular={2})["pior"] == (0, -1)


def test_avaliar_som():
    assert mb.avaliar_som(-14.3, -1.1) == [] and mb.avaliar_som(-13.8, -1.7) == []
    assert len(mb.avaliar_som(-16.2, -1.1)) == 1 and "pico real" in mb.avaliar_som(-14, -0.4)[0]


@needs_ffmpeg
def test_loudness_le_o_resumo_do_ebur128(tmp_path):
    wav = tmp_path / "s.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=3:sample_rate=48000",
                    "-af", "volume=-12dB", str(wav)], check=True)
    lufs, tp = mb.loudness(wav)
    assert -45 < lufs < -20 and -40 < tp < -20      # o sine do lavfi tem amplitude 1/8


# ---------------------------------------------------------------- fluxo sem API (req trocado)

def test_executar_create_grava_estado_formatos_e_documento(monkeypatch, tmp_path):
    chamadas = []

    def fake_req(method, path, body=None, headers=None, raw=False, timeout=600):
        chamadas.append((method, path))
        if (method, path) == ("POST", "/motion/projects"):
            assert body["document"]["color"] == "bt709"
            return {"project": {"id": f"p{len(chamadas)}", "revisionId": "r0"}}
        if method == "PUT":
            assert body["expectedRevisionId"] == "r0" and body["document"]["version"] == 2
            assert body["document"]["color"] == "bt709"           # carrossel novo nasce com a cor pedida
            return {"project": {"revisionId": "r1"}}
        raise AssertionError(path)

    monkeypatch.setattr(mb, "req", fake_req)
    monkeypatch.setattr(mb, "upload", lambda pid, path, name=None: f"asset:{name or Path(path).name}")
    vistos = []
    monkeypatch.setattr(mb, "frames", lambda pastas, nome, f, pid, rev, doc, tag: vistos.append((nome, rev, tag)))
    trilha = tmp_path / "t.wav"
    trilha.write_bytes(b"RIFF")
    fmt = {"9x16": dict(W=1080, H=1920, X=120, audio=True, safe=mb.ZONAS_9X16),
           "4x5": dict(W=1080, H=1350, X=80, audio=False, safe=mb.ZONAS_4X5)}
    cards = [mb.Card("Capa", "Gancho curto", 105, "cut"), mb.Card("Fecho", "Comenta.", 90, "cut")]

    def build(nome, a):
        f = fmt[nome]
        L = [mb.background(a, 105), mb.text("Gancho", 0, 105, f["X"], 400, 840, 96, "Gancho curto")]
        return mb.documento(f, [mb.cena("Capa", 105, "cut", L), mb.cena("Fecho", 90, "cut", [mb.background(a, 90)])],
                            trilha=a.get("trilha") if f["audio"] else None)

    rc = mb.executar(braco="Pixel", titulo="Teste do fluxo", cards=cards, fmt=fmt, build=build, trilha=trilha,
                     argv=["create"], script=Path(__file__))
    assert rc == 0
    p = mb.Pastas(mb.pasta_entrega("Pixel", "Teste do fluxo", criar=False))
    st = json.loads(p.estado.read_text(encoding="utf-8"))
    assert st["9x16"]["trilha"] == "asset:trilha.wav" and "trilha" not in st["4x5"]
    assert st["4x5"]["fundo"] == "asset:fundo-4x5.png"
    assert mb.png_tamanho(p.fundo("9x16")) == (1080, 1920) and mb.png_tamanho(p.fundo("4x5")) == (1080, 1350)
    forms = json.loads(p.formatos.read_text(encoding="utf-8"))
    assert forms["9x16"]["safe"] == [list(z) for z in mb.ZONAS_9X16] and forms["9x16"]["audio"] is True
    doc = json.loads(p.documento("9x16").read_text(encoding="utf-8"))
    assert doc["audio"]["assetId"] == "asset:trilha.wav" and doc["scenes"][0]["layers"][0]["height"] == 1920
    assert vistos == [("9x16", "r1", "rev1"), ("4x5", "r1", "rev1")]
    assert (p.scripts / Path(__file__).name).exists()             # o script do carrossel vai para scripts\
    assert sorted(x.name for x in p.raiz.iterdir()) == ["scripts", "trabalho"]   # nada solto no topo
    # create de novo não recria projetos
    n = len(chamadas)
    assert mb.executar(braco="Pixel", titulo="Teste do fluxo", cards=cards, fmt=fmt, build=build, argv=["create"],
                       script=Path(__file__)) == 0
    assert len(chamadas) == n


@pytest.mark.parametrize("vigente, do_script, esperada", [
    (None, None, None), ("bt709", None, "bt709"), (None, "bt709", "bt709")],
    ids=["antigo não ganha", "novo mantém", "pedido no script"])
def test_revisao_segue_a_cor_do_projeto(monkeypatch, tmp_path, vigente, do_script, esperada):
    enviados = []

    def fake_req(method, path, body=None, **k):
        if method == "PUT":
            enviados.append(body["document"])
            return {"project": {"revisionId": "r2"}}
        return {"project": {"revisionId": "r1"}, "document": {"color": vigente} if vigente else {}}

    monkeypatch.setattr(mb, "req", fake_req)
    p = mb.Pastas(tmp_path).criar()
    doc = mb.documento(F, [mb.cena("A", 60, "cut", [])])
    assert "color" not in doc                                   # o documento do script é o de sempre
    doc |= {"color": do_script} if do_script else {}
    assert mb.salvar_revisao(p, "9x16", "p1", "r1", doc) == "r2"
    assert enviados[0].get("color") == esperada and ("color" in enviados[0]) == bool(esperada)
    assert json.loads(p.documento("9x16").read_text(encoding="utf-8")) == enviados[0]


def test_executar_recusa_card_curto_e_comando_invalido(monkeypatch):
    monkeypatch.setattr(mb, "req", lambda *a, **k: pytest.fail("não devia chamar a API"))
    cards = [mb.Card("Capa", "x" * 80, 90, "cut"), mb.Card("Fecho", "ok", 90, "cut")]
    kw = dict(braco="Pixel", titulo="Curto", cards=cards, fmt={}, build=lambda n, a: {}, script=False)
    assert mb.executar(argv=["create"], **kw) == 2
    assert mb.executar(argv=["publicar"], **kw) == 2


def test_executar_tempos_nao_toca_na_api_nem_cria_pasta(monkeypatch, capsys, _clips_isolado):
    monkeypatch.setattr(mb, "req", lambda *a, **k: pytest.fail("não devia chamar a API"))
    kw = dict(braco="Shiva", titulo="Só tempos", fmt={}, build=lambda n, a: {}, script=False)
    assert mb.executar(argv=["tempos"], cards=SHIVA, minimos={0: 3.5, 5: 4.0, 6: 3.0}, **kw) == 0
    assert "--cuts 19.5,24" in capsys.readouterr().out
    assert not (_clips_isolado / "Prontos").exists()
    assert mb.executar(argv=["tempos"], cards=[("Capa", "x" * 80, 90, "cut"), ("Fecho", "y", 90, "cut")], **kw) == 1

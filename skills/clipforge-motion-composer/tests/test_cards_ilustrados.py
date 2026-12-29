"""Padrão de 14/12/2026: cards ilustrados, manual da marca e trilha do banco com o drop na virada."""
from pathlib import Path

import pytest

import ilustracao as il
import modelo_checklist as mc
import modelo_ilustracoes as mi
import motion_base as mb
import trilha_banco as tb
from test_motion_base import CAMPOS_MOTOR, CAMPOS_NOVOS


def _assets(fmt):
    return {k: f"asset-{k}" for k in mc.midias()} | {"project": "p", "fundo": "f", "trilha": "t",
                                                     "W": mc.FMT[fmt]["W"], "H": mc.FMT[fmt]["H"]}


# ---------------------------------------------------------------- trilha
@pytest.mark.parametrize("bpm, quadros", [(130, 125), (128, 127), (160, 124), (120, 120)])
def test_virada_fecha_na_batida(bpm, quadros):
    assert tb.quadros_virada(bpm) == quadros
    batidas = quadros / 30 / (60 / bpm)
    assert abs(batidas - round(batidas)) < 0.05          # o corte do fecho cai na batida
    assert quadros >= 120                                # nunca abaixo do piso de 4,0 s da virada


def test_cortar_recusa_drop_antes_da_virada(tmp_path):
    with pytest.raises(ValueError, match="antes da virada"):
        tb.cortar(tmp_path / "x.mp3", drop=10.0, virada_s=19.0, duracao_s=26.0, saida=tmp_path / "t.wav")


def test_achar_faixa_no_banco(_clips_isolado):
    pasta = _clips_isolado / "Banco de Musicas" / "Eletronica" / "Artista - Faixa"
    pasta.mkdir(parents=True)
    (pasta / "Artista - Faixa.mp3").write_bytes(b"")
    assert tb.achar_faixa("Eletronica/Artista - Faixa").name == "Artista - Faixa.mp3"
    with pytest.raises(FileNotFoundError):
        tb.achar_faixa("Eletronica/Nao existe")


# ---------------------------------------------------------------- componentes
def test_cabecalho_item_pilula_secundaria_e_sobretitulo_espacado():
    f = mc.FMT["9x16"]
    L = mb.cabecalho_item(f, 90, 3, "5 sinais no rack")
    num, traco, sobre = L
    assert num["kind"] == "pill" and num["text"] == "03" and num["color"] == "#EB7B88"
    assert num["strokeColor"] == "#FFFFFF40" and num["fill"] == "#FFFFFF08"      # contorno a 25 %, fundo a 3 %
    assert sobre["text"] == "5 SINAIS NO RACK" and sobre["letterSpacing"] == 8
    assert traco["keys"][0]["x"] == sobre["keys"][0]["x"] - 56 == f["X"] + 96
    assert all(c["keys"][0]["y"] < 368 for c in L)                               # na faixa da marca (288–368)


def test_ilustracao_parada_no_quadro_0_ou_subindo():
    f = mc.FMT["9x16"]
    parada = mb.ilustracao_camada(f, 100, "a", 1000, 240, start=0)
    assert parada["startFrame"] == 0 and parada["keys"] == mb.static(f["X"], 1000)
    sobe = mb.ilustracao_camada(f, 100, "a", f["IMG_Y"])
    assert sobe["startFrame"] == mb.SEC_AT + mb.STAGGER and sobe["keys"][0]["opacity"] == 0
    assert (sobe["width"], sobe["height"]) == (640, round(640 * 380 / 660))


@pytest.mark.parametrize("fmt", ["9x16", "4x5"])
def test_ilustracao_dos_itens_cabe_na_area_segura_durante_a_subida(fmt):
    f = mc.FMT[fmt]
    c = mb.ilustracao_camada(f, 90, "a", f["IMG_Y"])
    base = f["IMG_Y"] + c["height"] + mb.RISE_DY
    x1 = f["X"] + c["width"]
    zona = [z for z in f["safe"] if z[1] <= f["IMG_Y"] < z[3]][0]
    assert base <= zona[3] and x1 <= zona[2]


def test_assinatura_respeita_o_minimo_do_logotipo():
    f = mc.FMT["9x16"]
    card, logo, slogan, site = mb.assinatura(f, 90, "logo", mc.LOGO_AR, f["ASSIN_Y"], "O X da questão", "site")
    assert logo["height"] >= 80 and logo["keys"][0]["x"] - card["keys"][0]["x"] == 40
    assert card["fill"] == "#FFFFFF08" and card["strokeColor"] == "#FFFFFF1A" and card["radius"] == 24
    assert slogan["keys"][0]["x"] + slogan["width"] <= f["X"] + card["width"]
    assert card["keys"][0]["y"] + card["height"] <= 1248


def _primitivas():
    return "".join([il.t(0, 0, 9, "x"), il.anotacao(90, 9, "x", 90), il.patch_panel()[0], il.etiqueta_q(1, 1, 1),
                    il.check(1, 1, True), il.cronometro(200, 200), il.lupa(90, 90)])


def test_ilustracao_de_outro_canal_nao_sai_com_as_cores_da_lotus(monkeypatch, tmp_path):
    for nome in ("PALETA", "PRETO", "G1", "G2", "G3", "G4", "VERM", "ROSA", "BRANCO"):
        monkeypatch.setattr(il, nome, getattr(il, nome))                         # devolve a paleta no fim do teste
    monkeypatch.setattr(il, "html_para_png", lambda html, png, w, h, **k: png)
    lotus = _primitivas()
    assert all(c in lotus for c in ("#EB7B88", "#BE1622", "rgba(190,22,34,.35)", "rgba(10,10,10,.85)"))
    ilus, fonte = {"01": lambda: (_primitivas(), 660, 380)}, ("Arial", tmp_path / "arial.ttf")
    with pytest.raises(ValueError, match="kit da marca ou a fonte"):
        il.gerar(ilus, tmp_path)
    with pytest.raises(ValueError, match="definir_paleta"):
        il.gerar(ilus, tmp_path, fonte=fonte)
    cores = dict(zip(il.PAPEIS, ("#F4E9D8", "#E0D2B8", "#C9B896", "#5B6472", "#1B2A41", "#1B6CA8", "#F2A541", "#1B2A41")))
    with pytest.raises(ValueError, match="sem acao e com nome desconhecido: vermelho"):
        il.definir_paleta(**{("vermelho" if k == "acao" else k): v for k, v in cores.items()})
    il.definir_paleta(**cores)
    il.gerar(ilus, tmp_path, fonte=fonte)
    pagina = (tmp_path / "01.html").read_text(encoding="utf-8")
    assert "rgba(27,42,65,.03)" in pagina and "#F2A541" in pagina
    assert not any(c in pagina for c in (*il.PALETA_LOTUS, "rgba(190,22,34", "rgba(10,10,10", "rgba(255,255,255"))


# ---------------------------------------------------------------- modelo
@pytest.mark.parametrize("fmt", sorted(mc.FMT))
def test_modelo_tem_ilustracao_em_todo_card(fmt):
    doc = mc.build(fmt, _assets(fmt))
    assert doc["durationFrames"] == 785 and ("audio" in doc) == mc.FMT[fmt]["audio"]
    for s in doc["scenes"]:
        assert len(s["layers"]) <= mb.LIMITE_CAMADAS
        ilus = [c for c in s["layers"] if c["name"].startswith("Ilustração")]
        assert len(ilus) == 1, s["name"]
        for c in s["layers"]:
            assert set(c) <= CAMPOS_MOTOR | CAMPOS_NOVOS
            assert c["startFrame"] < c["endFrame"] <= s["durationFrames"]
    # capa e virada entram com tudo no quadro 0, ilustração inclusive
    for i in (0, 6):
        ilus = next(c for c in doc["scenes"][i]["layers"] if c["name"].startswith("Ilustração"))
        assert ilus["startFrame"] == 0 and ilus["keys"][0]["opacity"] == 1


def test_modelo_cumpre_a_formula():
    assert all(r["ok"] for r in mb.tabela_tempos(mc.CARDS, mc.MINIMOS, (mc.SOBRE,)))
    assert mc.CARDS[6].quadros == tb.quadros_virada(130)


def test_logo_toda_vermelha(tmp_path):
    svg = mc.logo_toda_vermelha(tmp_path / "logo.svg").read_text(encoding="utf-8")
    assert "#DDDDDD" not in svg and "#BE1622" in svg


# ---------------------------------------------------------------- ilustrações
def test_ilustracoes_do_modelo_tem_tamanho_padrao_e_paleta():
    assert set(mi.ILUS) == set(mc.ILUS)
    for nome, fn in mi.ILUS.items():
        svg, w, h = fn()
        assert w == il.ILUS_W and h == mc.ILUS_H.get(nome, 380)
        assert svg.count("<") > 5 and "<script" not in svg


def test_card_html_usa_a_fonte_do_kit_e_o_card_do_manual():
    familia, arquivo = il.fonte_do_kit("atomx")
    assert familia == "Exo 2" and Path(arquivo).exists()
    html = il.card_html("<rect/>", 660, 380, familia, arquivo)
    assert "rgba(255,255,255,.03)" in html and "rgba(255,255,255,.10)" in html and "border-radius: 24px" in html
    assert Path(arquivo).resolve().as_uri() in html and "background: transparent" in html


def test_conversa_usa_as_iniciais_do_contato():
    assert ">QC<" in il.conversa("Quem cuida do rack", "t", "m")


def test_estrela_do_irisac_vem_do_logotipo(tmp_path, monkeypatch):
    monkeypatch.setattr(il, "html_para_png", lambda html, png, w, h, escala, chrome: (png, w, h, escala))
    png, w, h, escala = il.estrela_irisac(tmp_path)
    assert (png.name, w, h, escala) == ("estrela-irisac.png", 40, 40, 4)
    pagina = (tmp_path / "estrela-irisac.html").read_text(encoding="utf-8")
    assert pagina.count('<path') == 1 and 'fill="url(#g)"' in pagina and "#DA4A61" in pagina and "#FF8FA3" in pagina
    assert 'viewBox="193.25 245.25 33.0 33.0"' in pagina        # as quatro pontas, sem folga nem corte


# ---------------------------------------------------------------- navegador
def test_o_navegador_de_chrome_path_vem_primeiro_e_o_do_path_por_ultimo(tmp_path, monkeypatch):
    meu = tmp_path / "chrome.exe"
    meu.write_bytes(b"")
    monkeypatch.setenv("CHROME_PATH", str(meu))
    assert il.achar_chrome() == str(meu)
    monkeypatch.setattr(il.browser, "find", lambda: None)
    monkeypatch.setattr(il.browser.shutil, "which", lambda nome: f"/x/{nome}" if nome == "chromium" else None)
    assert il.achar_chrome() == "/x/chromium"
    monkeypatch.setattr(il.browser.shutil, "which", lambda nome: None)
    with pytest.raises(FileNotFoundError, match="Chrome ou Edge não encontrado"):
        il.achar_chrome()


def test_a_pagina_vira_png_transparente_no_dobro_do_tamanho(tmp_path):
    try:
        il.achar_chrome()
    except FileNotFoundError:
        pytest.skip("sem Chrome nem Edge nesta máquina")
    pagina = tmp_path / "a.html"
    pagina.write_text("<body style='margin:0'><div style='width:40px;height:40px;background:#f00'></div>", encoding="utf-8")
    png = il.html_para_png(pagina, tmp_path / "a.png", 600, 400).read_bytes()
    assert png.startswith(b"\x89PNG") and int.from_bytes(png[16:20], "big") == 1200 and int.from_bytes(png[20:24], "big") == 800
    assert png[25] == 6                                  # com alfa: o fundo do card é transparente

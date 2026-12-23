"""Ilustrações dos cards em HTML/SVG para os carrosséis em motion (padrão de 14/12/2026).

O Leon pediu em 14/12/2026, no carrossel da AtomX «Ninguém acha o cabo?»: «só texto fica paia». Desde então, todo
card leva uma ilustração do assunto (não só do tema principal: capa, itens, virada e fecho). Cada ilustração é um
SVG dentro de um card translúcido do manual (branco a 3 %, borda a 10 %, cantos de 24 px), com fundo transparente,
exportado em PNG 2x pelo Chrome headless e posto na zona de conteúdo com `motion_base.ilustracao_camada()`.

Regras:
- Desenhe com ILUS_W = 660 px de largura: 380 px de altura nos itens e na virada, 240 px na capa e no fecho
  (abaixo do gancho e da CTA). O PNG sai em 1320 px.
- Só a paleta do canal: a do manual da Lotus (PALETA) nos braços dela, ou a de `definir_paleta(...)` em outro canal.
  Cor fora dela só quando a cor é o assunto (cabos coloridos em «cores sem regra»).
- Texto dentro da ilustração na fonte do kit, curto, como rótulo ou anotação em rosa. Sem emoji: as fontes não têm.
- Números e nomes são ilustrativos. Nunca dados, telas ou nomes de cliente.
- Desenho vetorial feito no código, nunca imagem de IA. Foto real, quando houver, segue a regra das fotos.
- Mostre a prancha das ilustrações ao Leon antes de montar o vídeo (`prancha()`).

Uso como módulo (ver `modelo_ilustracoes.py`):

    import ilustracao as il
    def capa(): return svg, 660, 240
    il.gerar({"01-capa": capa, ...}, pasta / "ilustracoes", kit="atomx")
    il.prancha(pasta / "ilustracoes", pasta / "trabalho" / "prancha-ilustracoes.png")
"""
from __future__ import annotations

import json
import random
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable

SCRIPTS_DIR = Path(__file__).resolve().parent
BRANDS = SCRIPTS_DIR.parents[1] / "clipforge-vertical-ad" / "brands"
ILUS_W = 660

KITS_LOTUS = ("atomx", "cygana", "irisac", "pixel", "shiva-labs")
PRETO, G1, G2, G3, G4 = "#0A0A0A", "#272727", "#494949", "#AAAAAA", "#DDDDDD"
VERM, ROSA, BRANCO = "#BE1622", "#EB7B88", "#FFFFFF"
PALETA = PALETA_LOTUS = (PRETO, G1, G2, G3, G4, VERM, ROSA, BRANCO)          # manual 2027 do ecossistema (Lotus e braços)
PAPEIS = ("fundo", "grafite", "contorno", "apoio", "texto", "acao", "destaque", "branco")       # na ordem de PALETA


def definir_paleta(**cores: str) -> tuple[str, ...]:
    """Troca as cores das primitivas pelas de outro canal: uma cor `#RRGGBB` para cada nome de PAPEIS. Chame antes de
    desenhar. Os tons escuros fixos dos equipamentos (rack, tela) não fazem parte da paleta."""
    global PALETA, PRETO, G1, G2, G3, G4, VERM, ROSA, BRANCO
    faltam, sobram = [p for p in PAPEIS if not cores.get(p)], [c for c in cores if c not in PAPEIS]
    if faltam or sobram:
        raise ValueError("paleta " + " e ".join([f"sem {', '.join(faltam)}"] * bool(faltam)
                                                + [f"com nome desconhecido: {', '.join(sobram)}"] * bool(sobram)))
    PALETA = PRETO, G1, G2, G3, G4, VERM, ROSA, BRANCO = tuple(cores[p] for p in PAPEIS)
    return PALETA


def _rgba(hexa: str, alfa: str) -> str:
    return f"rgba({','.join(str(int(hexa[i:i + 2], 16)) for i in (1, 3, 5))},{alfa})"

CHROMES = (r"C:\Program Files\Google\Chrome\Application\chrome.exe",
           r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
           r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")


def achar_chrome() -> str:
    for c in CHROMES:
        if Path(c).exists():
            return c
    for nome in ("chrome", "google-chrome", "chromium", "msedge"):
        if shutil.which(nome):
            return shutil.which(nome)
    raise FileNotFoundError("Chrome ou Edge não encontrado para exportar as ilustrações")


def fonte_do_kit(kit: str) -> tuple[str, Path]:
    """(família, arquivo) da fonte do kit em skills/clipforge-vertical-ad/brands/<kit>/brand.json."""
    pasta = BRANDS / kit
    dados = json.loads((pasta / "brand.json").read_text(encoding="utf-8"))
    return dados["font"]["family"], pasta / dados["font"]["file"]


def card_html(svg: str, w: int, h: int, familia: str, arquivo_fonte: Path, card: bool = True) -> str:
    """Página com o SVG no card translúcido do manual, fundo transparente e a fonte do kit."""
    estilo_card = (f"background: {_rgba(BRANCO, '.03')}; border: 2px solid {_rgba(BRANCO, '.10')};" if card else "")
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: '{familia}'; src: url('{Path(arquivo_fonte).resolve().as_uri()}'); font-weight: 100 900; }}
html, body {{ margin: 0; background: transparent; width: {w}px; height: {h}px; overflow: hidden; }}
.card {{ position: absolute; inset: 0; box-sizing: border-box; border-radius: 24px; overflow: hidden; {estilo_card} }}
svg {{ position: absolute; inset: 0; font-family: '{familia}'; }}
</style></head><body><div class="card"><svg width="{w}" height="{h}" viewBox="0 0 {w} {h}">{svg}</svg></div></body></html>"""


def html_para_png(html: Path, png: Path, w: int, h: int, escala: int = 2, chrome: str | None = None) -> Path:
    """Exporta a página em PNG com fundo transparente (Chrome headless, `escala`x)."""
    subprocess.run([chrome or achar_chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    f"--screenshot={png}", f"--window-size={w},{h}", f"--force-device-scale-factor={escala}",
                    "--default-background-color=00000000", "--virtual-time-budget=2000", Path(html).resolve().as_uri()],
                   check=True, capture_output=True)
    return png


def gerar(ilus: dict[str, Callable[[], tuple[str, int, int]]], pasta: Path, kit: str | None = None,
          chrome: str | None = None, fonte: tuple[str, Path] | None = None) -> list[Path]:
    """Gera `<nome>.html` e `<nome>.png` para cada função de `ilus` (cada uma devolve (svg, w, h)). A fonte vem do
    `kit` ou de `fonte` = (família, arquivo). Fora dos kits da Lotus, a paleta tem de ter sido trocada antes."""
    if not kit and not fonte:
        raise ValueError("diga o kit da marca ou a fonte do canal: fonte=(família, arquivo)")
    if kit not in KITS_LOTUS and PALETA is PALETA_LOTUS:
        raise ValueError("as cores ainda são as da Lotus: chame definir_paleta(...) com as do canal antes de desenhar")
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    familia, arquivo = fonte or fonte_do_kit(kit)
    saida = []
    for nome, fn in ilus.items():
        svg, w, h = fn()
        arq = pasta / f"{nome}.html"
        arq.write_text(card_html(svg, w, h, familia, arquivo), encoding="utf-8")
        saida.append(html_para_png(arq, pasta / f"{nome}.png", w, h, chrome=chrome))
    return saida


def estrela_irisac(pasta: Path, chrome: str | None = None) -> Path:
    """`estrela-irisac.png` (fundo transparente): a estrela de quatro pontas do logotipo do IRISAC, com o degradê
    dele, para o sobretítulo (`motion_base.overline(..., estrela=...)`). O desenho sai do `logo-symbol.svg` do kit."""
    logo = (BRANDS / "irisac" / "logo-symbol.svg").read_text(encoding="utf-8")
    defs = re.search(r"<defs>.*?</defs>", logo, re.S)
    caminho = re.search(r'<path fill="url\(#g\)" d="M([\d.]+) ([\d.]+)[^"]*"/>', logo)
    if defs is None or caminho is None:
        raise ValueError("logo-symbol.svg do IRISAC sem a estrela em degradê")
    cx, topo, raio = float(caminho[1]), float(caminho[2]), 16.5          # a ponta de cima e o raio do vetor do manual
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    html = pasta / "estrela-irisac.html"
    html.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>
html, body {{ margin: 0; background: transparent; overflow: hidden; }} svg {{ display: block; }}
</style></head><body><svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"
 viewBox="{cx - raio} {topo} {2 * raio} {2 * raio}">{defs[0]}{caminho[0]}</svg></body></html>""", encoding="utf-8")
    return html_para_png(html, pasta / "estrela-irisac.png", 40, 40, escala=4, chrome=chrome)


def prancha(pasta: Path, destino: Path, colunas: int = 2, fundo: str | None = None) -> Path:
    """Junta os PNGs da pasta numa prancha (ffmpeg) para o Leon aprovar antes do render."""
    pngs = sorted(Path(pasta).glob("*.png"))
    if not pngs:
        raise FileNotFoundError(f"nenhum PNG em {pasta}")
    cel_w, cel_h, gap = 1320, 760, 20
    linhas = -(-len(pngs) // colunas)
    fundo = fundo or PRETO.replace("#", "0x")
    W, H = colunas * (cel_w + gap) + gap, linhas * (cel_h + gap) + gap
    entradas, filtro, ultimo = [], [f"color=c={fundo}:s={W}x{H}[b0]"], "b0"
    for i, p in enumerate(pngs):
        entradas += ["-i", str(p)]
        x, y = gap + (i % colunas) * (cel_w + gap), gap + (i // colunas) * (cel_h + gap)
        filtro.append(f"[{ultimo}][{i}:v]overlay={x}:{y}[b{i + 1}]")
        ultimo = f"b{i + 1}"
    filtro.append(f"[{ultimo}]scale={W // 2}:-1[out]")
    subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *entradas, "-filter_complex", ";".join(filtro),
                    "-map", "[out]", "-frames:v", "1", str(destino)], check=True)
    return Path(destino)


# ---------------------------------------------------------------- primitivas de desenho (SVG)
def t(x, y, s, txt, fill=None, peso=600, anchor="start", extra="") -> str:
    """Texto SVG na fonte da página (a do kit)."""
    return (f'<text x="{x}" y="{y}" font-size="{s}" font-weight="{peso}" fill="{fill or G4}" text-anchor="{anchor}" '
            f'{extra}>{txt}</text>')


def anotacao(cx, y, txt, largura, s=22) -> str:
    """Pílula de anotação em rosa (contorno rosa, fundo preto a 85 %), centrada em `cx`."""
    return (f'<rect x="{cx - largura / 2:.0f}" y="{y}" width="{largura}" height="44" rx="22" fill="{_rgba(PRETO, '.85')}" '
            f'stroke="{ROSA}" stroke-width="2"/>' + t(cx, y + 30, s, txt, ROSA, 600, "middle"))


def trilhos(h=380, xs=(24, 618)) -> str:
    """Trilhos do rack com furação, dos lados da ilustração."""
    s = ""
    for x in xs:
        s += f'<rect x="{x}" y="16" width="18" height="{h - 32}" rx="3" fill="{G1}"/>'
        s += "".join(f'<rect x="{x + 6}" y="{y}" width="6" height="6" fill="{PRETO}"/>' for y in range(28, h - 28, 22))
    return s


def patch_panel(y=36, n=12, etiquetas=True) -> tuple[str, list[tuple[int, int]]]:
    """Patch panel com `n` portas; devolve o SVG e a saída de cada porta (x, y). `etiquetas` desenha as
    janelas de etiqueta vazias, tracejadas em rosa."""
    s = f'<rect x="54" y="{y}" width="552" height="86" rx="8" fill="#161616" stroke="#333" stroke-width="2"/>'
    portas = []
    for i in range(n):
        px = 78 + i * 43
        if etiquetas:
            s += (f'<rect x="{px - 2}" y="{y + 10}" width="34" height="18" rx="3" fill="none" stroke="{ROSA}" '
                  f'stroke-width="2" stroke-dasharray="5 4"/>')
        s += f'<rect x="{px}" y="{y + 38}" width="30" height="28" rx="3" fill="{PRETO}" stroke="{G2}" stroke-width="2"/>'
        portas.append((px + 15, y + 66))
    return s, portas


def cabo(x0, y0, x1, y1, cor, w=9, curva=60, rnd: random.Random | None = None) -> str:
    """Cabo (curva de Bézier) da porta até a borda; `rnd` com semente para o desenho sair igual."""
    rnd = rnd or random.Random(0)
    c1 = (x0 + rnd.uniform(-20, 20), y0 + curva + rnd.uniform(0, 60))
    c2 = (x1 + rnd.uniform(-80, 80), y1 - rnd.uniform(60, 140))
    return (f'<path d="M{x0},{y0} C{c1[0]:.0f},{c1[1]:.0f} {c2[0]:.0f},{c2[1]:.0f} {x1},{y1}" fill="none" '
            f'stroke="{cor}" stroke-width="{w}" stroke-linecap="round"/>')


def etiqueta_q(x, y, rot) -> str:
    """Etiqueta pendurada com «?» em vermelho."""
    return (f'<g transform="translate({x},{y}) rotate({rot})"><rect x="-22" y="-16" width="44" height="32" rx="5" '
            f'fill="{G4}"/><circle cx="-14" cy="0" r="3" fill="{PRETO}"/>' + t(4, 10, 26, "?", VERM, 800, "middle") + "</g>")


def check(x, y, marcado: bool, tam=34) -> str:
    """Caixa de checklist: marcada em vermelho com visto branco, ou vazia em grafite."""
    if marcado:
        return (f'<rect x="{x}" y="{y}" width="{tam}" height="{tam}" rx="7" fill="{VERM}"/>'
                f'<path d="M{x + 8},{y + 18} l7,8 l13,-16" fill="none" stroke="#FFF" stroke-width="5" '
                f'stroke-linecap="round" stroke-linejoin="round"/>')
    return f'<rect x="{x + 1}" y="{y + 1}" width="{tam - 2}" height="{tam - 2}" rx="7" fill="none" stroke="{G2}" stroke-width="3"/>'


def cronometro(cx, cy, r=96, fracao=0.66) -> str:
    """Cronômetro com o tempo decorrido em vermelho translúcido e o ponteiro em rosa."""
    import math
    s = f'<rect x="{cx - 16}" y="{cy - r - 30}" width="32" height="20" rx="4" fill="{G4}"/>'
    s += f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="#121212" stroke="{G4}" stroke-width="10"/>'
    for k in range(12):
        a = k * math.pi / 6
        r1, r2 = (r - 26, r - 12) if k % 3 else (r - 34, r - 12)
        s += (f'<line x1="{cx + r1 * math.sin(a):.0f}" y1="{cy - r1 * math.cos(a):.0f}" x2="{cx + r2 * math.sin(a):.0f}" '
              f'y2="{cy - r2 * math.cos(a):.0f}" stroke="{G2 if k % 3 else G3}" stroke-width="4"/>')
    a = 2 * math.pi * fracao
    rr = r - 16
    x2, y2 = cx + rr * math.sin(a), cy - rr * math.cos(a)
    grande = 1 if fracao > 0.5 else 0
    s += f'<path d="M{cx},{cy} L{cx},{cy - rr} A{rr},{rr} 0 {grande},1 {x2:.0f},{y2:.0f} Z" fill="{_rgba(VERM, '.35')}"/>'
    s += f'<line x1="{cx}" y1="{cy}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="{ROSA}" stroke-width="6" stroke-linecap="round"/>'
    return s + f'<circle cx="{cx}" cy="{cy}" r="9" fill="{ROSA}"/>'


def conversa(contato: str, titulo_card: str, mensagem: str, hora: str = "09:12", w: int = ILUS_W) -> str:
    """Conversa encaminhando o carrossel (fecho «manda para quem…»): cabeçalho com o contato e um balão com a
    miniatura do card, o título, a mensagem e o visto duplo em rosa. Desenho de 660 × 240."""
    inicial = "".join(p[0] for p in contato.split()[:2]).upper()
    s = f'<rect x="0" y="0" width="{w}" height="58" fill="#161616"/>'
    s += f'<circle cx="40" cy="29" r="18" fill="{G2}"/>' + t(40, 36, 16, inicial, G4, 700, "middle")
    s += t(72, 36, 20, contato, G4, 600)
    s += f'<rect x="238" y="78" width="398" height="140" rx="20" fill="{G1}"/>'
    s += f'<rect x="256" y="94" width="62" height="108" rx="8" fill="{PRETO}" stroke="#3a3a3a" stroke-width="2"/>'
    s += f'<rect x="264" y="112" width="40" height="5" rx="2" fill="{G4}"/><rect x="264" y="122" width="30" height="5" rx="2" fill="{G4}"/>'
    s += f'<rect x="264" y="134" width="34" height="12" rx="6" fill="{ROSA}"/>'
    s += t(336, 118, 17, titulo_card, G3, 600) + t(336, 158, 24, mensagem, G4, 600)
    s += t(560, 200, 15, hora, G3, 400, "end")
    for dx in (0, 9):
        s += (f'<path d="M{572 + dx},193 l5,6 l10,-12" fill="none" stroke="{ROSA}" stroke-width="3" '
              f'stroke-linecap="round" stroke-linejoin="round"/>')
    return s


def espaguete(w=ILUS_W, h=240, n=14, semente=7, vermelhos=2) -> str:
    """Emaranhado de cabos atravessando a ilustração (capa de «ninguém acha o cabo»)."""
    r = random.Random(semente)
    cores = [G2, G3, "#7a7a7a", G4, "#5e5e5e", "#8c8c8c", "#6a6a6a"]
    s = ""
    for i in range(n):
        c = VERM if i % (n // max(vermelhos, 1)) == n // max(vermelhos, 1) - 1 else r.choice(cores)
        y0, y1 = r.uniform(20, h - 20), r.uniform(20, h - 20)
        p = (f'M-20,{y0:.0f} C{r.uniform(80, 260):.0f},{r.uniform(-60, h + 60):.0f} '
             f'{r.uniform(300, 520):.0f},{r.uniform(-60, h + 60):.0f} {w + 20},{y1:.0f}')
        s += f'<path d="{p}" fill="none" stroke="{c}" stroke-width="{r.choice([6, 7, 8])}" stroke-linecap="round"/>'
    return s


def lupa(cx, cy, r=72, simbolo="?") -> str:
    """Lupa em rosa com um símbolo no centro."""
    return (f'<line x1="{cx + r * .7:.0f}" y1="{cy + r * .67:.0f}" x2="{cx + r * 1.6:.0f}" y2="{cy + r * 1.53:.0f}" '
            f'stroke="{G4}" stroke-width="16" stroke-linecap="round"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{_rgba(PRETO, '.82')}" stroke="{ROSA}" stroke-width="9"/>'
            + t(cx, cy + 26, 76, simbolo, ROSA, 700, "middle"))

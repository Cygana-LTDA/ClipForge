"""Fundo das peças no padrão de motion: preto #0A0A0A, grade sutil de 72 px e brilho radial suave num canto.

Substitui o `fundo_marca.ps1` copiado de pasta em pasta (que vinha de `lotus-brain\\tools\\gerar_fundo_lotus.ps1`,
só 1080 × 1350 e só em vermelho). Em Python não há a colisão de `$gr` com `$Gr` do PowerShell (nomes de
variável sem diferença de maiúsculas), e o resultado é o mesmo em qualquer máquina: só numpy e zlib.

O brilho segue o PathGradientBrush do script antigo: alfa = `alfa` × curva(posição), em que a posição vai
de 0 na borda do círculo a 1 no centro e a curva é a do Blend (0; 0,04; 0,12; 0,25; 0,42; 0,62; 0,85; 1).
A grade é uma linha de 1 px a cada 72 px em branco com alfa 8 de 255 (cerca de 3 %).
Com `curvas` (IRISAC), curvas finas que se cruzam, em branco a 7 %, entram no lugar da grade, como manda o
manual do IRISAC (branco de 6 a 8 %). Sem a opção, o fundo sai igual ao de antes, byte a byte.

    python fundo_marca.py --saida fundo-9x16.png --largura 1080 --altura 1920 --cor "#BE1622"
           [--centro 1080,1920] [--raio 900] [--alfa 80] [--base "#0A0A0A"] [--grade 72] [--curvas]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from motion_base import cor as _cor, salvar_png  # noqa: E402

POSICOES = (0, 0.15, 0.3, 0.45, 0.6, 0.75, 0.9, 1)
FATORES = (0, 0.04, 0.12, 0.25, 0.42, 0.62, 0.85, 1)
GRADE, ALFA_GRADE = 72, 8
ALFA_CURVAS = 18                     # 7 % de 255: o manual do IRISAC pede de 6 a 8 %
CURVAS, PASSO_CURVAS, TRACO_CURVAS = 3, 44, 2.0


def _rgb(hexa: str) -> np.ndarray:
    h = _cor(hexa)
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def _curvas(largura: int, altura: int) -> np.ndarray:
    """Cobertura (0 a 1) de dois feixes de curvas espelhados que se cruzam nas laterais e abrem uma íris
    no meio. Onde duas se cruzam vale a maior, para o branco nunca passar do alfa pedido."""
    x = np.arange(largura) + 0.5
    y = (np.arange(altura) + 0.5)[:, None]
    fase = np.pi * (x - largura / 2) / (0.84 * largura)
    c = np.zeros((altura, largura))
    for i in range(CURVAS):
        amplitude = 0.27 * altura - i * PASSO_CURVAS
        inclinacao = np.hypot(1, amplitude * np.pi / (0.84 * largura) * np.sin(fase))
        for lado in (-1, 1):
            distancia = np.abs(y - (altura / 2 + lado * amplitude * np.cos(fase))) / inclinacao
            c = np.maximum(c, np.clip(TRACO_CURVAS / 2 + 0.5 - distancia, 0, 1))
    return c


def desenhar(largura: int = 1080, altura: int = 1350, cor: str | None = None, centro: tuple[float, float] | None = None,
             raio: float = 900, alfa: int = 80, base: str = "#0A0A0A", grade: int = GRADE,
             alfa_grade: int = ALFA_GRADE, curvas: bool = False) -> np.ndarray:
    """Matriz (altura, largura, 3) uint8 do fundo. Centro do brilho padrão: canto inferior direito.
    `curvas` troca a grade pelas curvas do IRISAC. `cor` só pode faltar sem brilho (`alfa=0`)."""
    if not cor and alfa:
        raise ValueError("diga a cor do brilho (--cor), ou --alfa 0 para um fundo sem brilho")
    if largura < 1 or altura < 1 or raio <= 0 or not 0 <= alfa <= 255:
        raise ValueError("largura, altura e raio positivos; alfa de 0 a 255")
    gx, gy = centro if centro is not None else (largura, altura)
    ys, xs = np.mgrid[0:altura, 0:largura]
    r = np.hypot(xs + 0.5 - gx, ys + 0.5 - gy)
    pos = np.clip(1 - r / raio, 0, 1)
    a = np.interp(pos, POSICOES, FATORES) * (alfa / 255)
    img = _rgb(base)[None, None, :] * (1 - a[..., None]) + _rgb(cor or base)[None, None, :] * a[..., None]
    if curvas:
        a = _curvas(largura, altura)[..., None] * (ALFA_CURVAS / 255)
        img = img * (1 - a) + 255 * a
    elif grade and alfa_grade:
        g = alfa_grade / 255
        linhas = np.zeros((altura, largura), bool)
        linhas[:, grade::grade] = True
        linhas[grade::grade, :] = True
        img[linhas] = img[linhas] * (1 - g) + 255 * g
    return np.round(img).astype(np.uint8)


def gerar(saida: Path, largura: int = 1080, altura: int = 1350, cor: str | None = None, **kw) -> Path:
    """Grava o PNG do fundo e devolve o caminho."""
    saida = Path(saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    return salvar_png(saida, desenhar(largura, altura, cor, **kw))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--saida", required=True, help="PNG de saída")
    ap.add_argument("--largura", type=int, default=1080)
    ap.add_argument("--altura", type=int, default=1350)
    ap.add_argument("--cor", help="cor do brilho (#RRGGBB); obrigatória, a não ser com --alfa 0")
    ap.add_argument("--centro", help="x,y do centro do brilho (padrão: canto inferior direito)")
    ap.add_argument("--raio", type=float, default=900)
    ap.add_argument("--alfa", type=int, default=80, help="alfa do centro do brilho, 0 a 255")
    ap.add_argument("--base", default="#0A0A0A", help="cor lisa do fundo")
    ap.add_argument("--grade", type=int, default=GRADE, help="passo da grade em px; 0 tira a grade")
    ap.add_argument("--curvas", action="store_true", help="curvas finas no lugar da grade (IRISAC)")
    a = ap.parse_args(argv)
    centro = tuple(float(v) for v in a.centro.split(",")) if a.centro else None
    try:
        p = gerar(Path(a.saida), a.largura, a.altura, a.cor, centro=centro, raio=a.raio, alfa=a.alfa, base=a.base,
                   curvas=a.curvas, grade=a.grade)
    except ValueError as e:
        print(f"erro: {e}", file=sys.stderr)
        return 2
    print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main())

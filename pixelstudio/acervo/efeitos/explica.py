"""O que um vídeo que explica põe por cima da cena: painel de medida, título com número e resposta, etiqueta com linha-guia, cota de um vão pequeno e selo.
Texto e cor são de quem chama: cores=dict(fundo=, letra=, destaque=, linha=, apagado=), só com as que mudam. As funções soltas desenham em `im` (a tela inteira, em 0..1) e
servem a quem monta o quadro por conta própria; os efeitos de mesmo assunto, no fim, servem a `efeitos=[Efeito(...)]`. As medidas são da tela em pé."""
import numpy as np
import fonte, formato
from motor import H, W
from efeitos import C, EFEITOS, XX, YY

FICHAS=[
 {'id': 'placa_titulo', 'nome': 'título em placa', 'resumo': 'título em moldura no alto, com número e resposta pendurada; só na vertical', 'canal': 'livre', 'exemplo': {'kw': {'linhas': ['QUEM GIRA?'], 'numero': 1, 'resposta': 'O MOTOR'}}},
 {'id': 'painel_medida', 'nome': 'painel de medida', 'resumo': 'faixa no alto com um texto, uma escada de barras e um número; só na vertical', 'canal': 'livre', 'exemplo': {'kw': {'esquerda': '8X LENTO', 'direita': '900 RPM', 'acesos': 8}}},
 {'id': 'etiqueta_guia', 'nome': 'etiqueta com linha-guia', 'resumo': 'nome de uma peça, com um fio que cresce da peça até ele; só na vertical', 'canal': 'livre', 'exemplo': {'kw': {'texto': 'LANTERNA', 'x': 12, 'y': 60}}},
 {'id': 'vao_setas', 'nome': 'cota de vão', 'resumo': 'dois traços e duas setas que apertam um vão pequeno', 'canal': 'livre'},
 {'id': 'selo', 'resumo': 'texto curto e solto, com casca escura, que pisca ao entrar; só na vertical', 'canal': 'livre', 'exemplo': {'kw': {'texto': '2X', 'x': 130, 'y': 60}}},
]
PADRAO = dict(fundo='#08090D', letra='#F3F4F5', destaque='#BE1622', linha='#8C9097', apagado='#34363C')
ACENTO = 'ÁÀÂÃÉÊÍÓÔÕÚ'
VIZINHOS = ((1, 0), (-1, 0), (0, 1), (0, -1))
BAYER = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])[YY % 4, XX % 4] / 16 + 1 / 32


class Cores:
    """As cinco cores prontas para pintar: c.fundo, c.letra, c.destaque, c.linha, c.apagado."""
    def __init__(s, cores=None):
        if ruim := set(cores or ()) - set(PADRAO): raise ValueError(f'cor desconhecida: {", ".join(sorted(ruim))}; use {", ".join(PADRAO)}')
        for k, v in {**PADRAO, **(cores or {})}.items(): setattr(s, k, C(v))
def tinta(cores): return cores if isinstance(cores, Cores) else Cores(cores)


# ------------------------------------------------------------------ traço, caixa e letra
def letra(im, s, x, y, tam='p', cor=None):
    """O alto da maiúscula fica na linha y."""
    m = fonte.escreve(s, tam); y -= {'p': 3, 'g': 6, 'gg': 9}[tam]; h, w = m.shape; a, b = max(0, -y), max(0, -x)
    k = m[a:max(H - y, 0), b:max(W - x, 0)]; im[y + a:y + a + k.shape[0], x + b:x + b + k.shape[1]][k] = tinta(None).letra if cor is None else cor
def caixa(im, x0, y0, x1, y1, fundo, borda):
    im[y0:y1 + 1, x0:x1 + 1] = borda; im[y0 + 1:y1, x0 + 1:x1] = fundo
def linha(im, a, b, cor):
    n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]))) + 1
    for x, y in zip(np.round(np.linspace(a[0], b[0], n)).astype(int), np.round(np.linspace(a[1], b[1], n)).astype(int)):
        if 0 <= x < W and 0 <= y < H: im[y, x] = cor
def casca(m):
    """A máscara com 1 px em volta: o filete escuro que separa o desenho de um fundo claro."""
    c = m.copy()
    for e in VIZINHOS: c |= np.roll(m, e, (0, 1))
    return c


# ------------------------------------------------------------------ as peças
def painel(im, esquerda, direita, acesos, pisca=False, degraus=11, cores=None):
    """acesos = quantas barras estão ligadas; a última delas sai em destaque. pisca=True: tudo em destaque, por um desenho, quando a medida muda."""
    c = tinta(cores); caixa(im, 10, 23, 169, 41, c.fundo, c.apagado); v = c.destaque if pisca else c.letra; x0 = 79 + 3 * (11 - degraus) // 2
    letra(im, esquerda, 15, 29, 'p', v)
    for i in range(degraus):
        h = 3 + i * 7 // max(degraus - 1, 1); im[37 - h:37, x0 + 3 * i:x0 + 2 + 3 * i] = (v if i < acesos - 1 else c.destaque) if i < acesos else c.apagado
    letra(im, direita, 166 - fonte.largura(direita), 29, 'p', v)


def placa(im, linhas, numero=None, resposta=None, pisca=False, realce=None, cores=None):
    """Título em 1 ou 2 linhas, da linha 45 para baixo; a resposta fica pendurada nele. realce = palavra em destaque. Devolve a caixa (x0, y0, x1, y1)."""
    c = tinta(cores); L = [fonte.largura(l, 'g') for l in linhas]; w = max(L); x0 = W // 2 - w // 2 - 5 + (4 if numero and w < 134 else 0); x1 = x0 + w + 9; sobe = 3 if any(a in ACENTO for a in linhas[0]) else 0
    y0 = 45; y = y0 + 4 + sobe * 2; y1 = y + 14 + 19 * (len(linhas) - 1) + 3 + (3 if 'Ç' in linhas[-1] else 0); caixa(im, x0, y0, x1, y1, c.fundo, c.letra)
    for i, (l, q) in enumerate(zip(linhas, L)):
        x = (x0 + x1 + 1) // 2 - q // 2; letra(im, l, x, y + 19 * i, 'g', c.destaque if pisca else c.letra)
        if realce and realce in l: letra(im, realce, x + fonte.largura(l[:l.index(realce)] + '.', 'g') - fonte.largura('.', 'g'), y + 19 * i, 'g', c.destaque)
    if numero:
        a = max(2, x0 - 11); caixa(im, a, y0 - 1, a + 12, y0 + 12, c.destaque, c.destaque); letra(im, str(numero), a + 7 - fonte.largura(str(numero)) // 2 - 1, y0 + 2, 'p', c.letra)
    if resposta: pendura(im, resposta, y1, cores=c)
    return x0, y0, x1, y1
def pendura(im, texto, y1, pisca=False, cores=None):
    """A resposta, presa por dois fios embaixo da linha y1."""
    c = tinta(cores); w = fonte.largura(texto); x0 = W // 2 - w // 2 - 4; y0 = max(y1 + 3, 91) if y1 > 70 else y1 + 3
    for x in (x0 + 8, W - x0 - 9): im[y1:y0, x] = c.letra
    caixa(im, x0, y0, x0 + w + 7, y0 + 14, c.fundo, c.linha); letra(im, texto, x0 + 4, y0 + 5, cor=c.destaque if pisca else c.letra)


def etiqueta(im, texto, x, y, ponto, cores=None):
    """Canto de cima à esquerda em (x, y); a linha-guia vai até `ponto`, na peça, com casca escura para aparecer sobre o que é claro."""
    c = tinta(cores); w = fonte.largura(texto); a = 2 * any(q in ACENTO for q in texto); x1, y1 = x + w + 9, y + 12 + a; px, py = (int(round(q)) for q in ponto)
    s = (min(max(px, x + 4), x1 - 4), y if py < y else y1) if not y <= py <= y1 else (x if px < x else x1, (y + y1) // 2)
    for d in VIZINHOS: linha(im, (s[0] + d[0], s[1] + d[1]), (px + d[0], py + d[1]), c.fundo)
    linha(im, s, (px, py), c.letra); caixa(im, px - 2, py - 2, px + 2, py + 2, c.letra, c.fundo); caixa(im, x, y, x1, y1, c.fundo, c.letra); im[y + 1:y1, x + 1:x + 4] = c.destaque; letra(im, texto, x + 6, y + 3 + a, cor=c.letra)
    return x, y, x1, y1
def etiqueta_cresce(im, i, texto, x, y, ponto, cores=None):
    """A etiqueta no desenho i desde que entrou: em dois desenhos o fio cresce a partir da peça, e só então o nome aparece."""
    if i < 0: return
    if i >= 2: etiqueta(im, texto, x, y, ponto, cores); return
    c = tinta(cores); w = fonte.largura(texto); fim = (min(max(ponto[0], x + 4), x + w + 5), y if ponto[1] < y else y + 12); u = (.45, 1.)[i]; m = tuple(a + (b - a) * u for a, b in zip(ponto, fim))
    for d in VIZINHOS: linha(im, (ponto[0] + d[0], ponto[1] + d[1]), (m[0] + d[0], m[1] + d[1]), c.fundo)
    linha(im, ponto, m, c.letra); caixa(im, *(int(round(q)) + s for q, s in ((ponto[0], -2), (ponto[1], -2), (ponto[0], 2), (ponto[1], 2))), c.letra, c.fundo)


def selo(im, texto='2X', x=147, y=248, pisca=False, cores=None):
    """Texto curto e solto, com casca escura de 2 px. O alto da letra fica na linha y."""
    c = tinta(cores); m = np.pad(fonte.escreve(texto, 'g')[6:20], 2); k = m.copy()
    for a in range(-2, 3):
        for b in range(-2, 3): k |= np.roll(m, (a, b), (0, 1))
    h, w = m.shape; q = im[y - 2:y - 2 + h, x - 2:x - 2 + w]; k, m = k[:q.shape[0], :q.shape[1]], m[:q.shape[0], :q.shape[1]]; q[k] = c.fundo; q[m] = c.destaque if pisca else c.letra


def vao(im, x, y0, y1, w=5, cores=None):
    """Cota de um vão pequeno: um traço em cada borda (y0 e y1) e duas setas, de fora para dentro."""
    c = tinta(cores); y0, y1, x = max(int(round(y0)), 5), min(int(round(y1)), H - 6), min(max(int(round(x)), w), W - 1 - w); m = np.zeros((H, W), bool); m[y0, x - w:x + w + 1] = m[y1, x - w:x + w + 1] = True
    for i in range(1, 5): k = min(i - 1, 3); m[y0 - 1 - i, x - k:x + k + 1] = m[y1 + 1 + i, x - k:x + k + 1] = True
    im[casca(m)] = c.fundo; im[m] = c.destaque


# ------------------------------------------------------------------ os efeitos
def e_placa_titulo(img, t, d, pt, info, linhas=('TÍTULO',), numero=None, resposta=None, responde=0., realce=None, cores=None):
    """O título pisca em destaque no primeiro desenho; a resposta entra `responde` segundos depois dele, do mesmo jeito."""
    formato.so_vertical('placa_titulo', 'use Texto'); q = placa(img, list(linhas), numero, None, int(t * 12 + .5) == 0, realce, cores); i = int((t - responde) * 12 + .5)
    if resposta and t >= responde - 1e-6: pendura(img, resposta, q[3], i == 0, cores)
    return img
def e_painel_medida(img, t, d, pt, info, esquerda='', direita='', acesos=1, degraus=11, pisca=False, cores=None):
    formato.so_vertical('painel_medida'); painel(img, esquerda, direita, acesos, pisca and t < 2 / 12 - 1e-6, degraus, cores); return img
def e_etiqueta_guia(img, t, d, pt, info, texto='PEÇA', x=12, y=240, cores=None):
    """O fio nasce no ponto de `em` e a etiqueta fica em (x, y)."""
    formato.so_vertical('etiqueta_guia', 'use Texto')
    if pt: etiqueta_cresce(img, int(t * 12 + .5), texto, x, y, (pt[0], pt[1]), cores)
    return img
def e_vao_setas(img, t, d, pt, info, alt=8, larg=5, cores=None):
    """Aperta um vão de `alt` pixels com o meio no ponto de `em`; nos dois primeiros desenhos as setas chegam de fora."""
    x, y = (pt[0], pt[1]) if pt else (formato.CX, formato.CY); k = {0: 7, 1: 3}.get(int(t * 12 + .5), 0); vao(img, x, y - alt / 2 - k, y + alt / 2 + k, larg, cores); return img
def e_selo(img, t, d, pt, info, texto='2X', x=147, y=248, cores=None): formato.so_vertical('selo', 'use Texto'); selo(img, texto, x, y, int(t * 12 + .5) == 0, cores); return img
EFEITOS.update(placa_titulo=e_placa_titulo, painel_medida=e_painel_medida, etiqueta_guia=e_etiqueta_guia, vao_setas=e_vao_setas, selo=e_selo)

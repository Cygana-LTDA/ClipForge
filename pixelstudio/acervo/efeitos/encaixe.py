"""O gesto de uma peça que encaixa, e o que quebra: clarão na junta, anel fino, anel grande, contorno, estilhaços e as setas de voltar a fita.
Cada um dura poucos desenhos e se conta por eles: passo=0 é o desenho do encaixe. Sem `passo`, o efeito anda com o tempo. As cores são opção."""
import numpy as np
import formato
from motor import H, W
from efeitos import C, EFEITOS, XX, YY
from acervo.efeitos.explica import BAYER, casca, tinta

FICHAS=[
 {'id': 'encaixe_junta', 'nome': 'clarão do encaixe', 'resumo': 'clarão pontilhado só na junta e um anel fino que se abre, em três desenhos', 'canal': 'livre', 'exemplo': {'kw': {'passo': 0}}},
 {'id': 'anel_grande', 'nome': 'anel que toma a tela', 'resumo': 'anel que nasce no meio e sai pela borda em quatro desenhos, na virada de velocidade', 'canal': 'livre', 'exemplo': {'kw': {'passo': 1}}},
 {'id': 'estilhacos', 'nome': 'estilhaços', 'resumo': 'lascas grossas de duas cores que saltam de uma batida, com casca escura', 'canal': 'livre', 'exemplo': {'kw': {'passo': 2}}},
 {'id': 'volta_fita', 'nome': 'voltando a fita', 'resumo': 'duas setas para a esquerda, piscando, enquanto a cena anda para trás', 'canal': 'livre', 'exemplo': {'kw': {'passo': 0, 'x': 20, 'y': 40}}},
]
RAMPA = ('#17181C', '#34363C', '#5C5F66', '#8C9097', '#BFC3C8', '#F0F2F4')      # do escuro ao claro: as cores por onde o clarão sobe


def anel(im, x, y, r, grosso=1., cor=None, pontos=0, filete=False, so=None, cores=None):
    """filete = traço escuro dos dois lados, para aparecer sobre o que é claro; pontos = tracejado; so = máscara de onde ele pode cair."""
    c = tinta(cores); k = np.abs(np.hypot(XX - x, YY - y) - r); d = k < grosso / 2 + .1
    if filete: im[k < grosso / 2 + 1.2] = c.fundo
    if so is not None: d &= so
    if pontos: d &= np.floor(np.arctan2(YY - y, XX - x) / (2 * np.pi) * pontos * 2) % 2 == 0
    im[d] = c.letra if cor is None else cor
def clareia(im, quanto, rampa=RAMPA):
    """Empurra a imagem para as cores mais claras da rampa, com pontilhado; quanto = 0..1 por pixel."""
    P = np.array([C(h) for h in rampa]); n = quanto * len(P); k = np.clip(np.floor(n + BAYER).astype(int), 0, len(P)); m = k > 0
    novo = P[np.maximum(k, 1) - 1]; im[m] = np.where((novo[m].sum(-1) > im[m].sum(-1))[:, None], novo[m], im[m])
def clarao(im, x, y, rx, ry, rampa=RAMPA):
    """O brilho do encaixe, só na junta: uma lente clara com a borda pontilhada."""
    clareia(im, np.clip(1.25 - np.hypot((XX - x) / rx, (YY - y) / ry), 0, 1) ** 1.3, rampa)
def junta(im, i, x, y, larg=22, raio=20, rampa=RAMPA, cores=None):
    """O desenho i do encaixe (0, 1 ou 2); fora disso, nada."""
    if i == 0: clarao(im, x, y, larg * 1.35, larg * .85, rampa); anel(im, x, y, raio * .45, filete=True, cores=cores)
    elif i == 1: clarao(im, x, y, larg * .55, larg * .33, rampa); anel(im, x, y, raio * .75, filete=True, cores=cores)
    elif i == 2:      # escuro sobre o claro e claro sobre o escuro
        claro = im.sum(-1) > 1.5; anel(im, x, y, raio, cor=C(rampa[0]), pontos=raio, so=claro); anel(im, x, y, raio, pontos=raio, so=~claro, cores=cores)
def contorno(im, m, cor):
    """1 px na borda da máscara, por dentro: a peça que virou só contorno."""
    p = np.pad(m, 1); d = m & ~(p[:-2, 1:-1] & p[2:, 1:-1] & p[1:-1, :-2] & p[1:-1, 2:]); im[d] = cor
def estilhacos(im, x, y, abre=1., cores=None):
    """Lascas soltas, cada uma num ponto do voo. Saem para cima e para os lados; abre = quanto já se espalharam."""
    c = tinta(cores); claro = np.zeros((H, W), bool); vivo = claro.copy()
    for a, r0, r1, g, v in ((-172, 12, 21, 3., 1), (-152, 8, 26, 3.4, 0), (-131, 17, 27, 3., 1), (-112, 7, 19, 3., 0), (-93, 15, 33, 3.6, 0), (-74, 8, 17, 3., 1), (-52, 14, 25, 3.2, 0)):
        a = np.radians(a); u = (XX - x) * np.cos(a) + (YY - y) * np.sin(a); w = np.abs(-(XX - x) * np.sin(a) + (YY - y) * np.cos(a)); t = (u / abre - r0) / (r1 - r0)
        m = (t >= 0) & (t <= 1) & (w <= g / 2 * np.minimum(1, np.minimum(t * 1.5 + .12, (1 - t) * 2.6 + .12)))      # a parte grossa vai na frente, o rabo atrás
        if v: vivo |= m
        else: claro |= m
    for dx, dy in ((-27, -19), (-8, -31), (17, -26)): a, b = int(y + dy * abre), int(x + dx * abre); claro[max(a, 0):max(a + 2, 0), max(b, 0):max(b + 2, 0)] = True
    claro |= np.abs(XX - x) + np.abs(YY - y) <= 3; m = claro | vivo; k = m.copy()
    for i in (-1, 0, 1):
        for j in (-1, 0, 1): k |= np.roll(m, (i, j), (0, 1))
    im[k] = c.fundo; im[vivo] = c.destaque; im[claro] = c.letra
def volta_fita(im, x=14, y=250, cores=None):
    c = tinta(cores)
    for k in (0, 10):
        for i in range(9): h = i // 2 + 1; im[y + 5 - h - 1:y + 5 + h + 1, x + k + i] = c.fundo
        for i in range(9): h = i // 2; im[y + 5 - h:y + 5 + h + 1, x + k + i] = c.letra


# ------------------------------------------------------------------ os efeitos
def _i(t, passo): return int(t * 12 + .5) if passo is None else passo
def _ponto(pt): return (pt[0], pt[1]) if pt else (formato.CX, formato.CY)
def e_encaixe_junta(img, t, d, pt, info, larg=22, raio=20, rampa=RAMPA, cores=None, passo=None): junta(img, _i(t, passo), *_ponto(pt), larg, raio, rampa, cores); return img
def e_anel_grande(img, t, d, pt, info, cores=None, passo=None):
    i = _i(t, passo); k = np.hypot(W, H) / np.hypot(180, 320)
    if 0 <= i < 4: anel(img, *_ponto(pt), (26, 74, 132, 198)[i] * k, (3., 2.4, 2., 1.6)[i], cores=cores)
    return img
def e_estilhacos(img, t, d, pt, info, cores=None, passo=None):
    i = _i(t, passo)
    if 0 <= i < 6: estilhacos(img, *_ponto(pt), (.7, 1., 1.15, 1.3, 1.45, 1.6)[i], cores)
    return img
def e_volta_fita(img, t, d, pt, info, x=14, y=None, cores=None, passo=None):
    """Pisca de dois em dois desenhos. y=None: perto do pé da tela."""
    if _i(t, passo) // 2 % 2 == 0: volta_fita(img, x, formato.escolhe(250, 200) if y is None else y, cores)
    return img
EFEITOS.update(encaixe_junta=e_encaixe_junta, anel_grande=e_anel_grande, estilhacos=e_estilhacos, volta_fita=e_volta_fita)

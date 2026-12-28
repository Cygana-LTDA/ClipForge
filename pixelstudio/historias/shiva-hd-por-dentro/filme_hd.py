"""O filme inteiro, desenho a desenho: quadro(n) devolve o desenho n (12 por segundo, 336 ao todo) e serve ao video.py.
Um plano só: a câmera, o HD e a letra são funções do tempo. Os tempos são os do roteiro.md; tudo entra em múltiplo de 0,25 s = 3 desenhos."""
import numpy as np
import fonte, logo
from salas import *
from efeitos import C, XX, YY
from acervo.efeitos.encaixe import anel, contorno, estilhacos, junta, volta_fita
from acervo.efeitos.explica import BAYER, Cores, caixa, etiqueta_cresce, painel as faixa, pendura, placa, selo, vao
from acervo.objetos import fio_de_cabelo as cabelo, hd_aberto as hd
from acervo.objetos.hd_aberto import (EIXO, G_BORDA, G_DENTRO, G_FORA, G_MEIO, GIRO_LADO, L_BRACO, PIVO, SOLTAS, Y_BRACO, Y_DISCO, acesas, giro_braco, ponta)

_c = Cores(); PRETO, BRANCO, VERM, APAGADO = _c.fundo, _c.letra, _c.destaque, _c.apagado
FUNDO, PONTO = '#08090D', '#1B1D27'
PASSOS = ['TEMPO REAL'] + [f'{2 ** k}X LENTO' for k in range(1, 11)]
RPM = ['7.200', '3.600', '1.800', '900', '450', '225', '112', '56', '28', '14', '7']


@ambiente('hd')
def _():
    """O HD no vazio, com o motor em corte e o fio de cabelo, que só aparecem quando o estado pede."""
    S = Sala(cx=90, horiz=160, limpa=True); hd.cores(); cabelo.cores()
    S.amb, S.forca, S.alcance = .26, .60, 1.2; S.chave = np.array([-.52, .74, -.42]); S.chave /= np.linalg.norm(S.chave)
    hd.hd_aberto(S, corte=True); p = ponta(G_MEIO, 0)
    with S.nome('fio'): cabelo.fio_de_cabelo(S, p[0], p[2], Y_DISCO + .032, GIRO_LADO)
    c = C(FUNDO); S.ceu = lambda x, y: np.broadcast_to(c, x.shape + (3,)).copy(); return S


def camera(alvo, dist, incl=-50., giro=0., col=90, lin=179):
    """Câmera que olha para o ponto `alvo` a `dist` metros e o põe na coluna e na linha ditas."""
    c = Camera(0, 0, 0, giro, incl, 252., col, lin); o = np.asarray(alvo, float) - c.R @ np.array([0, 0, dist]); return c.com(x=o[0], y=o[1], z=o[2])


FECHADA = {k: dict(visivel=False) for k in ('tampa', 'parafusos_tampa')}
def some(*n): return {k: dict(visivel=False) for k in n}
def braco(g, **k): return dict(braco=dict(giro=g), cabeca=dict(giro=g), bobina_braco=dict(giro=g, **k))


class Quadro:
    """O HD numa câmera e num estado: im (a imagem), vazio (onde não há peça) e em(x, y, z), o ponto da tela. fantasma = peças que só aparecem em contorno."""
    def __init__(s, cam, estado, fantasma=()):
        estado = {**some('fio', 'bobinas_meio', 'anel_ima'), **estado}; s.S = S = sala('hd'); s.cam = cam; S.ativa(); desfaz = S._aplica(estado)
        try: g = S.geometria(cam, True); s.im = S.compoe(g).copy(); s.vazio = ~np.isfinite(g['prof']); s.G = g['I'].reshape(320, 180)
        finally: desfaz()
        s.pontos()
        for nome, est in fantasma: contorno(s.im, s.mascara(nome, est), BRANCO)
    def pontos(s):
        """Grade de pontos bem apagada, num plano atrás do HD: só existe para o andar da câmera aparecer."""
        c = s.cam; R = c.R
        for i in range(-14, 15):
            for j in range(-14, 15):
                X, Y, z = c.ve((i * .6, -1.6, j * .6 + 1.))
                if z > .3 and 0 <= X < 180 and 0 <= Y < 320 and s.vazio[int(Y), int(X)]: s.im[int(Y), int(X)] = C(PONTO)
    def mascara(s, nome, est=None):
        """Onde a peça cai na tela, sem nada na frente."""
        S = s.S; antes = [p.some for p in S.pecas]; desfaz = S._aplica({nome: est or {}}); meus = S.grupos[nome].pecas
        for p in S.pecas: p.some = not any(p is q for q in meus)
        try: return (S._raios(s.cam)[3] >= 0).reshape(320, 180)
        finally:
            desfaz()
            for p, a in zip(S.pecas, antes): p.some = a
    def em(s, x, y, z): X, Y, _ = s.cam.ve((x, y, z)); return X, Y


CENTRO = (0., .20, 0.)
FRASE_RISCO = 'PODE RISCAR O DISCO'
QPS, TOTAL = 12, 336
D = lambda t: int(round(t * QPS))      # segundo -> desenho
lerp = lambda a, b, u: a + (b - a) * u
def suave(u): u = min(max(u, 0.), 1.); return u * u * (3 - 2 * u)
def passa(T, a, b, f=suave): return f(min(max((T - a) / (b - a), 0.), 1.))


# ------------------------------------------------------------------ velocidade: quantas vezes foi cortada ao meio, desde quando
VELOCIDADE = [(0, 0), (.75, 1), (1, 2), (1.25, 3), (2, 4), (2.5, 5), (3, 6), (3.25, 7), (3.5, 8), (3.75, 9), (4, 10), (5, 9), (6, 8), (8, 7), (10, 6), (12, 5), (16, 4), (18, 3), (20, 2), (24, 1), (25, 0)]
DOBRAS = [t for t, _ in VELOCIDADE if t >= 5]
def passo_em(T): return [k for t, k in VELOCIDADE if t <= T + 1e-6][-1]
def desde(T): return [t for t, _ in VELOCIDADE if t <= T + 1e-6][-1]

# giro do disco na tela, graus por desenho: até 120 RPM é o de verdade; acima disso a marca borrada só sugere, porque a 12 desenhos por segundo ela andaria para trás
GRAUS = {10: 3.75, 9: 7.5, 8: 15, 7: 30, 6: 60, 5: 75, 4: 95, 3: 110}
PERTO = 6.      # com a câmera colada no disco (10,25 a 16 s) ela o acompanha: os pontos passam devagar o bastante para se ver um a um
ARCO = {5: 60, 4: 90, 3: 140}
def _giros():
    a = np.zeros(TOTAL + 1)
    for n in range(TOTAL): T = n / QPS; a[n + 1] = a[n] + (0 if 17.5 <= T < 18.25 else PERTO if 10.25 <= T < 16 else GRAUS.get(passo_em(T), 0))
    return a
GIRO = _giros()
def _varridas():
    """Fase da varrida do braço, em voltas: uma ida ou uma vinda a cada 0,25 s em tempo real; freia com o disco na abertura e volta a tempo de emendar em 28,0 s."""
    a = np.zeros(TOTAL + 1)
    for n in range(36): a[n + 1] = a[n] + 2 / QPS / 2 ** (passo_em(n / QPS) * .75)
    a[D(25):] = 2 * (np.arange(D(25), TOTAL + 1) / QPS - 28); return a
VARRE = _varridas()


# ------------------------------------------------------------------ câmera: poses e trechos; fora dos trechos ela fica parada
P1, P1B = (CENTRO, 4.7, -50, 0, 90, 179), ((0, .25, -.10), 3.7, -50, 0, 90, 193)
PM = ((0, .2, .42), 1.12, -58, 0, 90, 179)
P4, P4B = ((0, .25, .10), 4.0, -50, 0, 90, 184), ((-.30, .33, -.12), 1.35, -50, 0, 90, 186)
_p = ponta(G_MEIO); P5 = ((_p[0], Y_DISCO + .06, _p[2]), .55, -4, GIRO_LADO, 112, 200)
P6 = ((.10, .25, -.30), 3.6, -50, 0, 94, 194)
P7 = ((0, 1.55, 0), 6.75, -37, 24, 88, 173)
P8 = (CENTRO, 5.0, -50, 14, 86, 180)
P9 = ((0, .20, -.05), 4.4, -50, 5, 91, 186)
P11 = (CENTRO, 4.7, -50, 5, 90, 183)
P12 = ((.35, .2, .1), 4.7, -50, 10, 90, 106)
V0 = -.22      # velocidade da aproximação no quadro 0 (ln da distância por segundo): a emenda chega com a mesma
TRECHOS = [(0, 1.75, P1, P1B, V0, -.13), (3, 4, P1B, PM, 0, 0), (7.5, 8, PM, P4, 0, 0), (10, 11.5, P4, P4B, 0, 0), (12.75, 13.5, P4B, P5, 0, 0), (15.5, 16, P5, P6, 0, 0),
           (17.5, 18, P6, P7, 0, 0), (20, 20.5, P7, P8, 0, 0), (21.5, 22, P8, P9, 0, 0), (25, 25.5, P9, P11, 0, 0), (25.5, 26, P11, P12, 0, 0), (27.5, 28, P12, P1, 0, V0)]


def _vetor(p): return np.array([*p[0], np.log(p[1]), *p[2:]], float)
def pose(T):
    a = TRECHOS[0]
    for tr in TRECHOS:
        if tr[0] <= T + 1e-9: a = tr
    t0, t1, A, B, v0, v1 = a; u = min((T - t0) / (t1 - t0), 1.); A, B = _vetor(A), _vetor(B)
    s = suave(u ** 1.9) if a[2] is P1B else suave(u); x = A + (B - A) * s
    if v0 or v1:      # Hermite na distância: a velocidade da ponta do trecho não é zero
        h = t1 - t0; x[3] = (2 * u ** 3 - 3 * u * u + 1) * A[3] + (u ** 3 - 2 * u * u + u) * h * v0 + (3 * u * u - 2 * u ** 3) * B[3] + (u ** 3 - u * u) * h * v1
    return x
def cam(T): x = pose(T); return camera(x[:3], float(np.exp(x[3])), x[4], x[5], x[6], x[7])


# ------------------------------------------------------------------ o gesto do encaixe, contado em desenhos a partir do tempo exato
def altura(n, t, solto, px):
    """Altura da peça no desenho n: parada no ar, dois desenhos caindo cada vez mais rápido, no lugar em t, 1 a 2 px além e de volta. px = metros de um pixel."""
    d = n - D(t); return solto if d < -2 else {-2: solto * .80, -1: solto * .34, 0: 0., 1: -1.4 * px}.get(d, 0.)
def saida(n, t, longe):
    """O encaixe ao contrário, sem o branco: afunda 1 px, solta e vai embora. None = já saiu do quadro."""
    d = n - D(t); return {0: -.015, 1: .10 * longe, 2: .42 * longe, 3: longe}.get(d) if d >= 0 else 0.
def junta_acesa(im, n, t, x, y, larg=22, raio=20): junta(im, n - D(t), x, y, larg, raio)


# ------------------------------------------------------------------ o HD em cada instante
G_SOLTO = G_FORA - 50
MONTA = [(18.25, ('disco',)), (18.5, ('anel',)), (18.75, ('parafusos_anel',)), (19., ('braco', 'cabeca', 'bobina_braco')), (19.25, ('ima_braco',)), (19.5, ('tampa',)), (19.75, ('parafusos_tampa',))]
PULOS = [(16.5, .84), (16.75, .56), (17., .74), (17.25, .46), (17.5, .66)]
# P03: o anel anda de 40 em 40 graus; a bobina acesa é a do lugar aonde ele vai (motor de três fases). (acende, começa a andar, chega, quantos 40 graus), em desenhos
PASSOS_MOTOR = [(51, 55, 60, 1), (60, 63, 69, 2), (72, 74, 76, 2), (78, 80, 82, 2), (84, 86, 88, 2), (90, 92, 94, 2)]
def motor_em(n):
    """Giro do anel, fase acesa (None = tudo apagado) e há quantos desenhos acendeu."""
    k = 1; g = 40.; fase = None; idade = 99
    for a, b, c, d in PASSOS_MOTOR:
        if n < a: break
        fase, idade = (k + d) % 3, n - a; u = min(max((n - b + 1) / (c - b + 1), 0), 1); g = 40 * (k + d * u ** 2.2) + (3 if n == c + 1 else 0); k += d      # acelera, passa 3 graus e volta
    return g, fase, idade
def estado_motor(n):
    g, fase, idade = motor_em(n); puxa = any(a <= n < c for a, b, c, d in PASSOS_MOTOR)      # clara enquanto puxa, normal quando o ímã chegou
    e = {**FECHADA, 'bobinas_meio': dict(visivel=True), 'anel_ima': dict(visivel=True, giro=g)}
    if fase is not None: e.update({b: dict(cores={'hd_metal': 'hd_viva'}, tom=.80 if idade == 0 else .46 if puxa else .20) for b in acesas(fase)})
    return e


MOTOR_SO = ('ima_braco', 'rampa', 'carcaca')
def queda(t):
    """P09 no segundo t: quanto o HD desceu (px), o risco aberto e a idade das faíscas em desenhos. O P10 passa por aqui de trás para a frente."""
    n = D(t - 23); cai = 0 if t < 22.75 else {-3: 1, -2: 4, -1: 8}.get(n, 10); treme = {0: (0, 2), 1: (-2, -1), 2: (1, 1), 3: (-1, 0)}.get(n, (0, 0))
    return cai, treme, 0. if n < 0 else min(.12 + n * .147, 1.), n if 0 <= n < 6 else None


def disco(n):
    Tm = n / QPS; k = passo_em(Tm); e = {}
    if 17.5 <= Tm < 18.25: e.update(marca=GIRO[n] % 360, arco=max(0, 90 - 30 * (n - D(17.5)))); return e      # solto no ar, ele para
    if k <= 2: e.update(liso=1, fase=n % 4)
    else: e.update(marca=GIRO[n] % 360, arco=ARCO.get(k, 0))
    return e


def estado(n):
    Tm = n / QPS; e = {k: dict(v) for k, v in FECHADA.items()}; k = passo_em(Tm); d = disco(n); px = np.exp(pose(Tm)[3]) / 252
    gira = GIRO[n] % 360; claro = 6 <= k <= 10 or 10 <= Tm < 16 or 17.5 <= Tm < 18.25; e['anel'] = dict(giro=gira if claro else 0, borrao=0 if claro else 1); e['parafusos_anel'] = dict(giro=gira, visivel=claro); e['eixo'] = dict(giro=gira if claro else 0); e['furos_eixo'] = dict(giro=gira, visivel=claro)
    g = lerp(G_DENTRO, G_BORDA, .5 + .5 * np.sin(2 * np.pi * VARRE[n])) if VARRE[n] or Tm < 4 or Tm >= 25 else G_MEIO; g += (G_MEIO - lerp(G_DENTRO, G_BORDA, .5)) * (1 if Tm < 4 or Tm >= 25 else 0) * abs(np.cos(2 * np.pi * VARRE[n])) ** 4; dy = 0.; extra = {}
    fora = lambda *N: [e.__setitem__(x, dict(e.get(x, {}), visivel=False)) for x in N]
    if Tm < 4:
        dy = saida(n, 3, 2.2); y = saida(n, 3.25, 2.2); z = saida(n, 3.5, 2.6)
        if y is None: fora('anel', 'parafusos_anel')
        else: e['anel']['y'] = y; e['parafusos_anel']['y'] = y
        if z is None: d['visivel'] = False
        else: d['y'] = z
    elif Tm < 8:      # P03: o motor em corte
        fora('anel', 'parafusos_anel'); dy = None; h = altura(n, 8, 2.4, px)
        if n < D(8) - 2: d['visivel'] = False
        else: d['y'] = h
        if Tm < 7.75: fora('eixo', 'furos_eixo', *MOTOR_SO); e.update({a: b for a, b in estado_motor(n).items() if a not in FECHADA})
    elif Tm < 12:
        dy = None; d['y'] = altura(n, 8, 0, px)
        for nome, t in [('anel', 9)] + [(f'parafuso{i}', 9.5 + .25 * i) for i in range(3)]:
            if n < D(t) - 2: fora(nome)
            else: e[nome] = dict(e.get(nome, {}), y=altura(n, t, 1.3, px))
        if Tm >= 10: v = passa(Tm, 10.25, 11.25, lambda u: u); d.update(trilhas=v, passa=GIRO[n] - GIRO[D(10.25)]) if v else None
        if Tm >= 10.5: d.update(marca=None)
    elif Tm < 16:      # P05: o braço entra pela direita, girando no próprio eixo, e para seco sobre a trilha
        g = lerp(G_MEIO - 62, G_MEIO, passa(Tm, 12 - 1 / 12, 12.75)); dy = 0.; d.update(trilhas=1 - .8 * passa(Tm, 12.75, 13.5) - .2 * passa(Tm, 15.5, 15.9), passa=GIRO[n] - GIRO[D(10.25)], marca=None, poucos=1)      # de lado, poucos pontos: só para o disco correr
        if 13.375 <= Tm < 15.54: fora('eixo', 'furos_eixo', 'anel', 'parafusos_anel')
    elif Tm < 18:
        r = .66; aceso = .16
        for t, novo in PULOS:
            i = n - D(t)
            if i >= 0: r = novo; aceso = .42 if i < 2 else .16; d['alvo'] = r if i < 2 else None
        g = giro_braco(r); u = passa(Tm, 17.5, 18)
        if Tm >= 16.25 and Tm < 17.75: extra = dict(cores={'hd_metal': 'hd_viva'}, tom=aceso)
        if u:
            g = lerp(g, G_SOLTO, u); dy = SOLTAS['braco'] * u; d['y'] = SOLTAS['disco'] * u; e['ima_braco'] = dict(y=SOLTAS['ima_braco'] * u); e['anel']['y'] = SOLTAS['anel'] * u; e['parafusos_anel']['y'] = SOLTAS['parafusos_anel'] * u; extra = dict(extra) or dict(tom=.22 * u)
            for x in ('tampa', 'parafusos_tampa'): e[x] = dict(y=SOLTAS[x] + 3.2 * (1 - u))
    elif Tm < 20.5:
        for t, N in MONTA:
            for x in N: h = altura(n, t, SOLTAS[N[0]], px); (d if x == 'disco' else e.setdefault(x, {})).update(y=h)
        for x in ('tampa', 'parafusos_tampa'): e[x]['visivel'] = True
        i = n - D(19); g = lerp(G_SOLTO, G_BORDA, {-2: .3, -1: .75}.get(i, 0. if i < 0 else 1.)); dy = e['braco']['y']; extra = dict(tom=.22 if n < D(19.5) - 1 else 0.)
        if n < D(18.25): pass
        elif n >= D(18.75) - 2: e['parafusos_anel']['visivel'] = True; e['parafusos_anel']['giro'] = gira if n < D(18.75) + 2 else 0
        if n < D(18.75): e['parafusos_anel']['visivel'] = True; e['anel']['borrao'] = 0
    elif Tm < 22: g = lerp(G_BORDA, G_FORA, passa(Tm, 20.75, 21.25)); dy = .02 * passa(Tm, 20.9, 21.15)
    elif Tm < 24: g = lerp(G_FORA, G_MEIO, passa(Tm, 22.25, 22.6)); _risca(d, queda(Tm)[2])
    elif Tm < 25: g = G_MEIO; _risca(d, queda(_volta(Tm))[2])
    if 25 <= Tm < 27.5: d['brilho'] = .10 * passa(Tm, 25, 25.5) * (1 - passa(Tm, 26.5, 27.5))
    if d.get('alvo') is None: d.pop('alvo', None)
    e['disco'] = d
    for x in ('braco', 'cabeca', 'bobina_braco'): e[x] = dict(visivel=False) if dy is None else dict(giro=g, y=dy, **(extra if x == 'bobina_braco' or 'cores' not in extra else {}))
    return e


def _risca(d, v):
    if v: p = ponta(G_MEIO); d.update(risco=v, risco_larg=1.35, risco_em=np.degrees(np.arctan2(p[0] - EIXO[0], p[2] - EIXO[1])) % 360)
def _volta(Tm): return 24 - (Tm - 24) * 1.67      # o P10 desfaz em 0,75 s o que o P09 fez em 1,25 s


# ------------------------------------------------------------------ a letra
TITULOS = [(0, 1.25, ['COMO FUNCIONA', 'UM HD?'], None, 'HD', 'BORDA A 129 KM/H', 0), (1.25, 3, ['RÁPIDO DEMAIS', 'PRA VER'], None, None, None, 0), (4, 8, ['QUEM GIRA?'], 1, None, 'BOBINAS PUXAM UM ÍMÃ', 6),
           (8, 12, ['ONDE FICA', 'O ARQUIVO?'], 2, None, 'EM PONTINHOS MAGNÉTICOS', 10), (12, 16, ['QUEM LÊ?'], 3, None, 'VOA A 5 NANÔMETROS', 13.5), (16, 18, ['QUEM MOVE', 'O BRAÇO?'], 4, None, 'UM ÍMÃ E UMA BOBINA', 17),
           (18, 20, ['TUDO JUNTO'], None, None, None, 0), (20, 22, ['ONDE ELE', 'DESCANSA?'], 5, None, 'FORA DO DISCO', 21.25), (22, 24, ['E SE CAIR', 'LIGADO?'], None, None, FRASE_RISCO, 23), (25, 26, ['120 VOLTAS', 'POR SEGUNDO'], None, None, None, 0),
           (27.75, 28, ['COMO FUNCIONA', 'UM HD?'], None, 'HD', 'BORDA A 129 KM/H', 27.75)]      # a placa do fim sai em três desenhos, e só então o título entra


def painel(im, n):
    Tm = n / QPS; k = passo_em(Tm); t = desde(Tm); i = n - D(t); sobe = t in DOBRAS
    faixa(im, PASSOS[k], RPM[k] + ' RPM', 11 - k, sobe and i < 2)
    if t and i < 2:      # os números do RPM rolam: o velho sai por cima, o novo chega por baixo, e no terceiro desenho param
        velho = passo_em(t - .01); im[25:40, 118:168] = PRETO; tira = im[25:40, 118:168].copy(); alto = np.concatenate([tira] * 3)
        for j, q in enumerate((velho, k)): s = RPM[q] + ' RPM'; m = fonte.escreve(s); y = 1 + 15 * j; x = 48 - m.shape[1]; alto[y:y + m.shape[0], x:x + m.shape[1]][m] = VERM if sobe else BRANCO
        o = (5, 10)[i]; im[25:40, 118:168] = alto[o:o + 15]


def titulo(im, n):
    for a, b, L, num, realce, resp, tr in TITULOS:
        if D(a) <= n < D(b):
            q = placa(im, L, num, None, n == D(a) and a not in (0,), realce)
            if resp and n >= D(tr): pendura(im, resp, q[3], n == D(tr) and tr not in (0,))


def etiqueta(q, n, t0, t1, texto, x, y, ponto):
    if D(t0) <= n < D(t1): etiqueta_cresce(q.im, n - D(t0), texto, x, y, ponto)


def dobra(q, n):
    for t in DOBRAS:
        i = n - D(t)
        if 0 <= i < 4: anel(q.im, 90, 166, (26, 74, 132, 198)[i], (3., 2.4, 2., 1.6)[i], so=q.vazio)
def dois_x(q, n):
    for t in DOBRAS:
        i = n - D(t)
        if 0 <= i < 6: selo(q.im, '2X', pisca=i == 0)


def placa_final(im, dx, n):
    """A placa do fim, dx pixels para a direita do lugar. No tempo, o botão pisca invertido por um desenho."""
    b = im[:, :].copy(); B = np.concatenate([b, b], 1); X = lambda x: x + dx
    if dx >= 170: return
    caixa(B, X(12), 148, X(167), 262, PRETO, BRANCO); caixa(B, X(15), 151, X(164), 259, PRETO, APAGADO)
    def esc(s, x, y, tam='p', c=BRANCO): m = fonte.escreve(s, tam); y -= {'p': 3, 'g': 6}[tam]; B[y:y + m.shape[0], X(x):X(x) + m.shape[1]][m] = c
    for i, l in enumerate(('O QUE A GENTE', 'ABRE AGORA?')): esc(l, 90 - fonte.largura(l, 'g') // 2, 161 + 20 * i, 'g')
    w = fonte.largura('COMENTA AQUI'); inv = n in (D(26.5), D(27)); caixa(B, X(84 - w // 2), 203, X(95 + w // 2), 217, *((BRANCO,) * 2 if inv else (VERM,) * 2)); esc('COMENTA AQUI', 90 - w // 2, 207, c=VERM if inv else BRANCO)
    m = logo.simbolo('shiva', 14); h = m.shape[0]; w = fonte.largura('SHIVA LABS'); a = 90 - (w + 20) // 2; B[239 - h // 2:239 - h // 2 + h, X(a):X(a) + 14][m] = BRANCO; esc('SHIVA LABS', a + 20, 236); im[:] = B[:, :180]


# ------------------------------------------------------------------ o desenho
LADO_SEM = ('carcaca', 'copo', 'rampa', 'ima_braco')
def cena(n):
    Tm = n / QPS; e = estado(n); c = cam(Tm); fant = []
    if 20.5 <= Tm < 22: fant = [('tampa', None)]
    if 4 <= Tm < 7.75: fant = [('eixo', None)]
    if 13.25 <= Tm < 15.5: e.update(some(*LADO_SEM))
    q = Quadro(c, e, fant)
    if D(3.75) <= n < D(4) or D(7.75) <= n < D(8):      # a carcaça se apaga em pontos, e só o motor fica; na volta, o contrário
        u = (n - D(3.75) + 1) / 4 if Tm < 4 else (D(8) - n) / 4; so = Quadro(c, {**e, **some(*MOTOR_SO)}); m = BAYER < u; q.im[m] = so.im[m]
    for a, b, vem in ((4, 4.25, 0), (7.75, 7.84, 1)):      # o cubo vira contorno em 4,00 e fecha em 7,75, com o mesmo pontilhado da tampa
        i = n - D(a)
        if 0 <= i < 2 - vem:
            e2 = {**e, **some(*MOTOR_SO)}
            if vem: e2.update(some('eixo', 'furos_eixo', 'disco')); e2.update({x: y for x, y in estado_motor(n).items() if x not in FECHADA})
            else: e2.update({x: dict(giro=GIRO[n]) for x in ('eixo', 'furos_eixo')}, **some('bobinas_meio', 'anel_ima'))
            so = Quadro(c, e2); m = BAYER < ((.6, .25)[i] if not vem else .5); q.im[m] = so.im[m]
    if 13.0 <= Tm < 13.25 or 15.5 <= Tm < 15.75:      # de lado, só o disco, o braço e o fio: a carcaça se apaga em pontos no meio da descida e volta na subida
        u = (n - D(13) + 1) / 4 if Tm < 14 else 1 - (n - D(15.5) + 1) / 4; so = Quadro(c, {**e, **some(*LADO_SEM)}); m = BAYER < u; q.im[m] = so.im[m]
    i, j = n - D(14.25), n - D(15.25)
    if i >= 0 and j < 2:      # o fio cresce da esquerda para a direita, no lugar dele, e volta por onde veio; assim nunca passa atrás do texto
        x = {0: 70, 1: 138}.get(i, 190) if j < 0 else (112, 40)[j]; so = Quadro(c, {**e, 'fio': dict(visivel=True)}); m = XX + .5 * (YY - 150) < x; q.im[m] = so.im[m]
    if D(20.5) <= n < D(20.5) + 2:      # a tampa também não some de uma vez: dois desenhos de pontilhado até o contorno
        so = Quadro(c, {**e, 'tampa': {}, 'parafusos_tampa': {}}); m = BAYER < (.6, .25)[n - D(20.5)]; q.im[m] = so.im[m]
    return q


def quadro(n):
    n = n % TOTAL; Tm = n / QPS; q = cena(n); im = q.im; eixo = q.em(EIXO[0], Y_DISCO + .06, EIXO[1])
    dobra(q, n)
    # clarões das juntas
    if 8 <= Tm < 12:
        junta_acesa(im, n, 8, *eixo, 26); junta_acesa(im, n, 9, eixo[0], eixo[1] + 2, 26)
        for i in range(3): a = np.radians(120 * i + GIRO[n]); junta_acesa(im, n, 9.5 + .25 * i, *q.em(EIXO[0] + .155 * np.sin(a), Y_DISCO + .09, EIXO[1] + .155 * np.cos(a)), 9, 11)
    if 18 <= Tm < 20.25:
        for t, l in ((18.25, 20), (18.5, 16), (18.75, 11)): junta_acesa(im, n, t, *eixo, l, 20 if t < 18.7 else 15)
        junta_acesa(im, n, 19, *q.em(PIVO[0], Y_BRACO + .05, PIVO[1]), 14); junta_acesa(im, n, 19.25, *q.em(.55, .28, -1.08), 13, 18)
        if n in (D(19.5), D(19.5) + 1):      # a tampa encosta na carcaça inteira: a junta é a volta toda
            m = q.mascara('tampa', dict(y=0.)); p = np.pad(m, 2); d = (XX, YY); gr = m & ~(p[:-4, 2:-2] & p[4:, 2:-2] & p[2:-2, :-4] & p[2:-2, 4:]); im[gr if n == D(19.5) else gr & (BAYER > .5)] = BRANCO; anel(im, *q.em(0, .55, 0), (62, 84)[n - D(19.5)], 1.6, so=q.vazio)
        for x in (-.91, .91):
            for z in (-1.36, 1.36): junta_acesa(im, n, 19.75, *q.em(x, .62, z), 8, 9)
    if 21 <= Tm < 21.75: junta_acesa(im, n, 21.25, *q.em(*ponta(G_FORA, .37)), 9, 13)
    if 22 <= Tm < 25:
        t = Tm if Tm < 24 else _volta(Tm); cai, tr, v, idade = queda(t); X, Y = q.em(*ponta(G_MEIO))
        if idade is not None: estilhacos(im, X, Y, (.7, 1., 1.15, 1.3, 1.45, 1.6)[idade])
        dx, dy = tr if Tm < 24 else (0, 0); dy += cai
        if dx or dy: q.im[:] = np.roll(im, (dy, dx), (0, 1)); im[:max(dy, 0)] = PRETO
    if D(22.75) + 1 <= n < D(23):      # riscos de vento por cima do HD: ele está caindo
        for x, y, h in ((52, 104, 9), (84, 97, 13), (121, 101, 11)): im[y + 2 * (n % 2):y + h, x] = BRANCO
    if 0 <= n - D(23) < 3:      # a pancada no chão: três traços de cada lado da base, que se abrem
        k = n - D(23)
        for y, x, w in ((258, 20, 7), (263, 14, 5), (268, 25, 9)):
            for s in (-1, 1): a0 = 90 + s * (62 + x // 2 + 5 * k); a, b = sorted((int(a0), int(a0 + s * (w - 2 * k)))); im[y, max(a, 0):b] = BRANCO
    if 13.5 <= Tm < 15.5: p = ponta(G_MEIO); k = {0: 7, 1: 3}.get(n - D(13.5), 0); vao(im, q.em(*ponta(G_MEIO, L=L_BRACO + .055))[0] - 9, q.em(p[0], Y_DISCO + .051, p[2])[1] - k, q.em(p[0], Y_DISCO + .030, p[2])[1] + k)      # as setas chegam de fora e apertam o vão
    # etiquetas, letra e painel
    a = np.radians(80); etiqueta(q, n, 4.5, 6.5, 'BOBINA', 126, 112, q.em(EIXO[0] + .135 * np.sin(a), .27, EIXO[1] + .135 * np.cos(a))); etiqueta(q, n, 5, 6.5, 'ÍMÃ', 12, 240, q.em(EIXO[0] + .222 * np.sin(4.05), .28, EIXO[1] + .222 * np.cos(4.05)))
    X, Y = q.em(*(ponta(G_MEIO) + [0, .04, 0])); etiqueta(q, n, 12.75, 15.5, 'CABEÇA', 114, 112, (X + 8 * passa(Tm, 12.75, 13.5), Y)); etiqueta(q, n, 13.25, 14.25, 'DISCO', 12, 152, (34, min(q.em(*(ponta(G_MEIO) + [0, 0, 0]))[1] + 16, 230))); etiqueta(q, n, 14.5, 15.25, 'FIO DE CABELO', 12, 246, (24, 150))
    etiqueta(q, n, 8.5, 10, 'DISCO', 12, 238, q.em(-.55, .33, 0.)); etiqueta(q, n, 20.75, 22, 'RAMPA', 12, 240, q.em(*ponta(G_FORA, .30)))
    if 25.5 <= Tm: placa_final(im, int(round(182 * (1 - passa(Tm, 25.5, 26) + passa(Tm, 27.5 - 1 / 12, 27.75, lambda u: u * u)))), n)
    painel(im, n); titulo(im, n)
    if 24.25 <= Tm < 25 and (n // 2) % 2 == 0: volta_fita(im)
    dois_x(q, n); return q.im

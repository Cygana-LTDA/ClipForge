"""O HD de mesa aberto e o motor dele em corte, em peças com nome para o vídeo mover, girar, esconder e acender.
Grupos do HD: carcaca copo eixo furos_eixo disco anel parafusos_anel (parafuso0 a 2) braco cabeca ima_braco bobina_braco rampa tampa parafusos_tampa (parafuso_t0 a 3).
O disco aceita, no estado: marca (graus), arco (borrão), trilhas (0 a 1), passa, liso, fase, brilho, alvo (raio) e risco (0 a 1). SOLTAS tem a altura de cada peça na vista explodida.
Nove bobinas e doze polos é uma combinação usada em motor de HD (patente US7518823); não foi conferida num HD de mesa aberto. O vão entre a cabeça e o disco está fora de escala."""
import numpy as np
from salas import *
from acervo.tecnicas.forma_livre import circ, forma, gota, grosso, menos, ret, setor, uniao

FICHAS=[
 {'id':'hd_aberto','nome':'HD aberto','resumo':'HD de mesa por dentro, gigante: disco, braço, ímã, tampa e parafusos, cada um com nome','canal':'livre','cores':'hd_aberto.cores','exemplo':{'kw':{'tampa':False},'args':[],'sala':[],'camera':{'x':0.0,'y':3.8,'z':-3.0,'incl':-50}}},
 {'id':'motor_de_hd','nome':'motor de HD em corte','resumo':'motor em corte: nove bobinas paradas e o anel de ímãs que gira em volta','canal':'livre','cores':'hd_aberto.cores','exemplo':{'args':[0,3],'sala':[],'camera':{'y':2.2,'z':1.6,'incl':-55}}},
]
METAL = ('#17181C', '#34363C', '#5C5F66', '#8C9097', '#BFC3C8', '#F0F2F4')
DESTAQUE = ('#2B070C', '#5A0C14', '#8C111B', '#BE1622', '#D43A45', '#E8747C')
ESCURO = ('#08090D', '#111219', '#1B1D27', '#24262F', '#34363C', '#5C5F66')
def cores(metal=METAL, destaque=DESTAQUE, escuro=ESCURO):
    """As três rampas, de seis tons cada, do escuro ao claro. Chame antes de pôr a peça; destaque é o que se acende: polo do ímã, faixa da etiqueta, risco."""
    rampa('hd_metal', *metal); rampa('hd_viva', *destaque); rampa('hd_escuro', *escuro)


EIXO = (0., .42)                # centro do disco (x, z)
PIVO = (.34, -.74)              # onde o braço gira
R_DISCO, R_EIXO, L_BRACO = .95, .25, 1.10
Y_PISO, Y_DISCO, Y_BRACO, Y_BORDA = .14, .30, .41, .52
LARG, COMP = 2.03, 2.94


def giro_braco(r):
    """Giro (graus) que põe a cabeça a r metros do centro do disco."""
    dx, dz = EIXO[0] - PIVO[0], EIXO[1] - PIVO[1]; D = np.hypot(dx, dz)
    return float(np.degrees(np.arctan2(dx, dz)) - np.degrees(np.arccos((L_BRACO ** 2 + D * D - r * r) / (2 * L_BRACO * D))))


def ponta(g, y=Y_DISCO + .03, L=L_BRACO):
    a = np.radians(g); return np.array([PIVO[0] + L * np.sin(a), y, PIVO[1] + L * np.cos(a)])


FORA = 1.06                     # raio em que a cabeça descansa, fora do disco
G_FORA, G_BORDA, G_MEIO, G_DENTRO = (giro_braco(r) for r in (FORA, .88, .66, .40))
GIRO_LADO = G_MEIO + 90         # câmera de perfil para o braço: a ponta à esquerda, o pivô à direita
MEIO_IMA = (G_FORA + G_DENTRO) / 2 + 180      # para onde a traseira do braço aponta, no meio do caminho


def _polar(q, cx, cz):
    x, z = q.x - cx, q.z - cz; return np.hypot(x, z), np.degrees(np.arctan2(x, z)) % 360
def _entre(a, m, l): return np.abs((a - m + 180) % 360 - 180) < l


# ------------------------------------------------------------------ texturas
def t_disco(q):
    """Espelho: o reflexo em cunha fica parado; o que gira é a marca (estado marca= graus, arco= graus de borrão). trilhas= liga anéis e pontinhos."""
    topo = q.face == 'topo'; r, a = _polar(q, *EIXO); px = q.fu
    q.pinta(topo, soma=.10)
    for m, l, s in ((318, 26, .17), (318, 13, .17), (138, 20, .17), (138, 8, .17), (52, 34, -.12), (232, 30, -.12)): q.pinta(topo & _entre(a, m, l), soma=s)
    q.pinta(topo & (r > R_DISCO - .035), nivel=-1); q.pinta(topo & (r < R_EIXO + .09), nivel=-1)
    e = q.est; m, arco = e.get('marca'), e.get('arco', 0)
    v = e.get('trilhas', 0)      # 0 a 1: quantos traços magnéticos já apareceram; passa= graus que eles andaram
    if v:
        k = np.floor((r - .34) / .052); meio = .34 + (k + .5) * .052; n = np.maximum(np.round(2 * np.pi * meio / .13), 1); dentro = topo & (r > .34) & (r < .91)
        if v > .5 or not e.get('poucos'): q.pinta(dentro & (np.mod(r - .34, .052) < np.maximum(px, .007)), nivel=-1)
        c = np.mod(a - e.get('passa', 0), 360) / 360 * n; g = np.floor(c); f = c - g; h = acaso_v(k, g, 3); faixa = dentro & (np.mod(r - .34, .052) > .017) & (np.mod(r - .34, .052) < .044) & (acaso_v(k, g, 8) < v)
        for w, x in ((f < .34, h), ((f > .5) & (f < .78), 1 - h)): q.pinta(faixa & w & (x > .5), cor=('hd_metal', 5)); q.pinta(faixa & w & (x < .5), cor=('hd_metal', 1)); q.pinta(faixa & w & (x > .90), cor=('hd_viva', 3))
    if m is not None:
        larg = np.maximum(np.degrees(.022 / np.maximum(r, .1)), arco / 2); f = topo & (r > .36) & (r < R_DISCO - .05)
        if arco > 8: b = f & (np.mod(r - .36, .11) < .055); q.pinta(b & _entre(a, m - arco / 2, larg), nivel=-1); q.pinta(b & _entre(a, m - 4, 5), nivel=-2)
        else: q.pinta(f & _entre(a, m, larg), cor=('hd_viva', 3) if e.get('marca_viva') else ('hd_metal', 1))
    if e.get('liso'):
        for x, n in ((.44, -1), (.60, 1), (.77, -1)): q.pinta(topo & (np.abs(r - x) < .012), nivel=n)
    if e.get('fase') is not None:      # disco rápido: três lampejos curtos que trocam de lugar a cada desenho; o reflexo grande não se mexe
        for x, w in ((.50, 0), (.68, 130), (.84, 245)): q.pinta(topo & (np.abs(r - x) < .012) & _entre(a, w + 97 * e['fase'], 24), nivel=1)
    if e.get('brilho'): q.pinta(topo, soma=e['brilho'])
    if e.get('alvo'): q.pinta(topo & (np.abs(r - e['alvo']) < np.maximum(px * .7, .010)), cor=('hd_viva', 3))
    v = e.get('risco', 0)      # 0 a 1: o risco vermelho que a cabeça abre, a partir de onde ela encostou
    if v:
        a0 = e.get('risco_em', 220.); L = e.get('risco_larg', 1.); w = (a0 - a) % 360; rr = .70 + .018 * np.sign(np.sin(np.radians(w * 9)))
        q.pinta(topo & (np.abs(r - rr) < .020 * L) & (w < 300 * v), cor=('hd_viva', 3)); q.pinta(topo & (np.abs(r - rr - .035 * L) < .011 * L) & (w < 300 * v), cor=('hd_metal', 1))


def t_anel(q):
    """Rápido, os três parafusos viram uma faixa (estado borrao=1)."""
    r, _ = _polar(q, *EIXO); q.est.get('borrao') and q.pinta((q.face == 'topo') & (np.abs(r - .155) < .030), nivel=-1)


def t_carcaca(q):
    topo = q.face == 'topo'; r, a = _polar(q, *EIXO)
    q.pinta(topo & (np.abs(q.x) > 0) & (r < 1.0) & (r > .97), nivel=-1); q.pinta(topo & (r < .72) & (r > .70), nivel=1); q.pinta(topo & (r < .42) & (r > .40), nivel=1)


def t_frente(q):
    """A ponta de perto: as duas tomadas (dados e energia) com os contatos."""
    f = (q.z < -COMP / 2 + .02) & (q.face != 'topo')
    for x0, x1 in ((-.62, -.30), (-.22, .34)):
        m = f & (q.x > x0) & (q.x < x1) & (q.y > .12) & (q.y < .32); q.pinta(m, cor=('hd_escuro', 1)); q.pinta(m & (q.y > .17) & (q.y < .23) & (np.mod(q.x - x0, .056) < .03) & (q.x > x0 + .02), cor=('hd_metal', 4))
    lado = (np.abs(q.x) > LARG / 2 - .02) & (q.face != 'topo')
    for z in (-1.0, 0., 1.0): q.pinta(lado & (np.hypot(q.z - z, q.y - .24) < .05), cor=('hd_escuro', 0))


def t_tampa(q, etiqueta='HD'):
    topo = q.face == 'topo'; r, a = _polar(q, *EIXO)
    q.pinta(topo & (np.abs(r - .93) < .018), nivel=-1); q.pinta(topo & (np.abs(r - .90) < .014), nivel=1)
    et = topo & (np.abs(q.x) < .62) & (np.abs(q.z - .42) < .46); q.pinta(et, cor=('hd_metal', 5)); q.pinta(et & (q.z > .70), cor=('hd_viva', 3)); q.pinta(et & ((np.abs(q.x) > .60) | (np.abs(q.z - .42) > .44)), cor=('hd_metal', 3))
    if etiqueta: letreiro(q, et, etiqueta, ('hd_metal', 0), .34, x=LARG / 2, y=COMP / 2 + .42)
    b = et & (q.z < .16) & (q.z > .05) & (np.abs(q.x) < .5); q.pinta(b & (acaso_v(np.floor(q.x / .035), 0, 5) > .45), cor=('hd_metal', 0))


def t_bobina_braco(q):
    x, z = q.x - PIVO[0], q.z - PIVO[1]; r = np.hypot(x, z); q.pinta((q.face == 'topo') & (np.mod(_BB(x, z), .030) < .012), nivel=-1)


def _BB(x, z): return 1 + setor(x, z, .30, .54, 19, 180)      # o giro do braço já saiu: q.x e q.z são os da peça parada


def t_ima_braco(q):
    a = np.degrees(np.arctan2(q.x - PIVO[0], q.z - PIVO[1])); d = (a - MEIO_IMA + 180) % 360 - 180
    q.pinta(d > 0, 'hd_viva'); q.pinta(d <= 0, 'hd_metal', soma=.16)


# ------------------------------------------------------------------ as peças
def _bolso(x, z):
    """O vão da carcaça: a cuba do disco e o canto do braço."""
    return uniao(circ(x, z, .985, *EIXO), ret(x, z, .90, .60, .10, 0, -.77))


def hd_aberto(S, etiqueta='HD', tampa=True, corte=False):
    """O HD inteiro na origem da sala, com 2 m de largura (1 cm = 0,2 m): é peça de vídeo de perto, e quem anda é a câmera. etiqueta = o texto da tampa ('' = nenhum);
    tampa=False já nasce aberto; corte=True põe também o motor em corte (bobinas_meio, anel_ima), que ocupa o lugar do eixo: mostre um ou outro, com estado={'eixo': dict(visivel=False)}."""
    ex, ez = EIXO; px, pz = PIVO
    cantos = [(sx * .91, sz) for sx in (-1, 1) for sz in (-1.36, 1.36)]
    with S.nome('carcaca'), S.junto():
        h = Y_PISO / 2; forma(S, 0, h, 0, (LARG / 2, h, COMP / 2), lambda x, y, z: grosso(ret(x, z, LARG / 2, COMP / 2, .10), y, h, .02), 'hd_metal', tom=-.42, tex=lambda q: (t_carcaca(q), t_frente(q)))
        hp = (Y_BORDA - Y_PISO) / 2; yp = Y_PISO + hp
        def parede(x, y, z):
            d = menos(ret(x, z, LARG / 2, COMP / 2, .10), _bolso(x, z)); e = grosso(d, y, hp, .018)
            for cx, cz in cantos: e = np.maximum(e, -np.maximum(circ(x, z, .045, cx, cz), .30 - y - hp + .12))
            return e
        forma(S, 0, yp, 0, (LARG / 2, hp, COMP / 2), parede, 'hd_metal', tom=-.20, tex=t_frente)
        forma(S, -.55, Y_PISO + .05, -1.14, (.22, .05, .16), lambda x, y, z: grosso(ret(x, z, .22, .16, .03), y, .05, .012), 'hd_metal', tom=-.26)      # conector interno
    with S.nome('copo'), S.junto():      # o copo do motor: na carcaça ele é só a borda; no corte, aparece inteiro
        S.cilindro(ex, Y_PISO - .02, ez, .30, .02, 'hd_metal', tom=-.42); S.cilindro(ex, Y_PISO, ez, .30, .07, 'hd_metal', tom=-.1, furo=.262)
    with S.nome('eixo', pivo=(ex, 0, ez)), S.junto():
        S.cilindro(ex, Y_PISO + .02, ez, R_EIXO, .13, 'hd_metal', tom=-.04)
        S.cilindro(ex, Y_PISO + .15, ez, R_EIXO - .06, .10, 'hd_metal', tom=-.02)
        S.cilindro(ex, Y_PISO + .25, ez, .045, .05, 'hd_metal', tom=.12)
    with S.nome('furos_eixo', pivo=(ex, 0, ez)), S.junto():      # grupo à parte: rápido, os três furos viram faixa e somem
        for k in range(3):
            a = np.radians(120 * k); S.cilindro(ex + .155 * np.sin(a), Y_PISO + .248, ez + .155 * np.cos(a), .026, .006, 'hd_escuro')
    with S.nome('disco', pivo=(ex, 0, ez)): S.cilindro(ex, Y_DISCO, ez, R_DISCO, .03, 'hd_metal', tex=t_disco, furo=R_EIXO - .05)
    with S.nome('anel', pivo=(ex, 0, ez)), S.junto():
        S.cilindro(ex, Y_DISCO + .03, ez, R_EIXO, .035, 'hd_metal', tom=-.10, furo=.07); S.cilindro(ex, Y_DISCO + .065, ez, R_EIXO - .02, .012, 'hd_metal', tom=.02, tex=t_anel, furo=.07, r2=R_EIXO - .035)
    with S.nome('parafusos_anel', pivo=(ex, 0, ez)):
        for k in range(3):
            a = np.radians(120 * k)
            with S.nome(f'parafuso{k}'): _parafuso(S, ex + .155 * np.sin(a), Y_DISCO + .077, ez + .155 * np.cos(a), .042)
    pv = (px, 0, pz)
    with S.nome('ima_braco'), S.junto():
        with S.em(px, pz, Y_PISO):
            m = MEIO_IMA
            forma(S, 0, .02, 0, (.72, .02, .72), lambda x, y, z: grosso(setor(x, z, .22, .66, 44, m), y, .02, .008), 'hd_metal', -.05, passo=.8)
            forma(S, 0, .085, 0, (.66, .045, .66), lambda x, y, z: grosso(setor(x, z, .26, .62, 41, m), y, .045, .012), 'hd_metal', 0, t_ima_braco, passo=.8)
    with S.nome('braco', pivo=pv), S.junto():
        with S.em(px, pz, Y_BRACO):
            def corpo(x, y, z):
                d = uniao(gota(x, z, .175, .050, 0, .86), menos(setor(x, z, .10, .40, 36, 180), setor(x, z, .18, .60, 25, 180)))
                d = menos(d, gota(x, z, .066, .040, .30, .46), gota(x, z, .036, .020, .60, .73)); return grosso(d, y, .035, .014)
            forma(S, 0, 0, .20, (.30, .035, .72), lambda x, y, z: corpo(x, y, z + .20), 'hd_metal', .02)
            S.cilindro(0, -.27, 0, .10, .235, 'hd_metal', tom=-.1); S.cilindro(0, .035, 0, .105, .03, 'hd_metal', tom=.05); S.cilindro(0, .065, 0, .055, .012, 'hd_escuro', tom=.1)
            forma(S, 0, -.022, .965, (.045, .008, .135), lambda x, y, z: grosso(gota(x, z, .040, .022, -.09, .11), y, .008, .003), 'hd_metal', .10)
    with S.nome('cabeca', pivo=pv), S.junto():
        with S.em(px, pz, 0): forma(S, 0, Y_DISCO + .069, L_BRACO, (.046, .019, .055), lambda x, y, z: grosso(ret(x, z, .046, .055, .008), y, .019, .005), 'hd_metal', -.14, lambda q: q.pinta((q.z - PIVO[1] > L_BRACO + .036), cor=('hd_viva', 3)))
    with S.nome('bobina_braco', pivo=pv):
        with S.em(px, pz, Y_BRACO - .055): forma(S, 0, 0, -.42, (.32, .045, .21), lambda x, y, z: grosso(np.abs(setor(x, z - .42, .30, .54, 19, 180)) - .042, y, .045, .022), 'hd_metal', -.20, t_bobina_braco, passo=.8)
    with S.nome('rampa'), S.junto():
        p = ponta(G_FORA, 0)
        with S.em(p[0], p[2], Y_PISO, G_FORA + 90):
            forma(S, 0, .10, .02, (.075, .10, .13), lambda x, y, z: np.maximum(grosso(ret(x, z, .075, .13, .02), y, .10, .012), (y - .10 + .55 * np.maximum(0, .02 - z)) * .85), 'hd_metal', .16)
    if tampa:
        with S.nome('tampa'), S.junto():
            with S.em(0, 0, Y_BORDA): forma(S, 0, .035, 0, (LARG / 2, .035, COMP / 2), lambda x, y, z: grosso(ret(x, z, LARG / 2, COMP / 2, .10), y, .035, .022), 'hd_metal', -.16, lambda q: t_tampa(q, etiqueta))
        with S.nome('parafusos_tampa'):
            for i, (cx, cz) in enumerate(cantos):
                with S.nome(f'parafuso_t{i}'): _parafuso(S, cx, Y_BORDA + .07, cz, .055)
    if corte: motor_de_hd(S, ex, ez, Y_PISO)


def _parafuso(S, x, y, z, r):
    """Cabeça redonda com a estrela, e a rosca embaixo (aparece quando está solto)."""
    def t(q):
        d = np.hypot(q.x - x, q.z - z); topo = q.face == 'topo'; q.pinta(topo & (d < r * .45), cor=('hd_escuro', 1))
    with S.junto(): S.cilindro(x, y, z, r, r * .55, 'hd_metal', tom=.14, tex=t); S.cilindro(x, y - r * 2.6, z, r * .5, r * 2.6, 'hd_metal', tom=-.12, tex=lambda q: q.pinta(np.mod(q.y, r * .55) < r * .25, nivel=-1))


# ------------------------------------------------------------------ o motor em corte
N_BOBINAS, N_POLOS = 9, 12
MARCA = 180                          # o polo com o ponto claro, para o olho seguir a volta
def acesas(fase):
    """Motor de três fases: as bobinas ligadas juntas, a 120 graus uma da outra. fase = 0, 1 ou 2."""
    return [f'meio{i}' for i in range(fase % 3, N_BOBINAS, 3)]


def giro_puxado(fase):
    """Giro do anel com um polo vermelho em frente a cada bobina acesa (vale de 60 em 60 graus com 12 polos)."""
    return 360 / N_BOBINAS * (fase % 3) % (720 / N_POLOS)
def motor_de_hd(S, x, z, y=0.):
    """Motor visto em corte, com o anel de 50 cm: bobinas paradas no meio (grupos meio0 a meio8), com o dente para fora, e o anel de ímãs (anel_ima) girando em volta.
    No giro 0 há um polo colorido para longe. Quem acende e quanto o anel anda: acesas(fase) e giro_puxado(fase)."""
    n = N_BOBINAS; ex, ez = x, z
    def fios(q): r = np.hypot(q.x - ex, q.z - ez); q.pinta(np.mod(r, .024) < .009, nivel=-1)
    def polos(q):
        a = np.degrees(np.arctan2(q.x - ex, q.z - ez)) + 180 / N_POLOS; k = np.floor(a / (360 / N_POLOS)) % 2 == 0; q.pinta(k, 'hd_viva'); q.pinta(~k, 'hd_metal', soma=.16)
        e = np.mod(a, 360 / N_POLOS); r = np.hypot(q.x - ex, q.z - ez); q.pinta(np.minimum(e, 360 / N_POLOS - e) * np.pi / 180 * r < .0035, cor=('hd_metal', 0))
        d = np.hypot(q.x - ex - .222 * np.sin(np.radians(MARCA)), q.z - ez - .222 * np.cos(np.radians(MARCA))); topo = q.face == 'topo'; q.pinta(topo & (d < .021), cor=('hd_metal', 0)); q.pinta(topo & (d < .015), cor=('hd_metal', 5))
    with S.nome('bobinas_meio', pivo=(ex, 0, ez)):
        for i in range(n):
            t = np.tan(np.pi / n)
            with S.nome(f'meio{i}'), S.em(ex, ez, y, 360 / n * i), S.junto():
                forma(S, 0, .075, .125, (.062, .055, .036), lambda x, y, z: grosso(ret(x, z, .125 * t * .92 + z * t * .8, .034, .010), y, .052, .014), 'hd_metal', -.14, fios, passo=.8)
                forma(S, 0, .075, .176, (.062, .050, .014), lambda x, y, z: grosso(ret(x, z, .176 * t * .80, .012, .005), y, .048, .006), 'hd_metal', .10)
        with S.nome('miolo'), S.junto(): S.cilindro(ex, y, ez, .080, .10, 'hd_metal', tom=-.10); S.cilindro(ex, y + .10, ez, .040, .07, 'hd_metal', tom=.10)
    with S.nome('anel_ima', pivo=(ex, 0, ez)):
        with S.em(ex, ez, y): forma(S, 0, .070, 0, (.25, .070, .25), lambda x, y, z: grosso(np.abs(np.hypot(x, z) - .222) - .026, y, .068, .010), 'hd_metal', 0, polos)


# ------------------------------------------------------------------ para a câmera e o estado
SOLTAS = dict(ima_braco=.45, disco=.80, anel=1.28, parafusos_anel=1.52, braco=1.80, cabeca=1.80, bobina_braco=1.80, tampa=2.82, parafusos_tampa=3.02)

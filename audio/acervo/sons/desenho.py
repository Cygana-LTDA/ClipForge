"""Sons de desenho animado: borracha, piscada e coisa que gruda. Som por código: audio/compor/pecas.py. Ouvir: python -m audio gerar."""
import numpy as np

from audio.base.sinal import SR, curva, modal, papel, poe, ruido, sopro, tempo, u
from audio.compor.pecas import S, atrito, bolha, fecha, no_lugar, varre

FICHAS=[
 {'id': 'patinho', 'resumo': 'patinho de borracha: quec mínimo, triste ou baixo', 'cena': 'piada com boia ou banho, desânimo cômico', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'minimo': {'semente': 3017, 'arg': 'minimo', 'ataque': 0.01, 'dura': 0.27, 'volume_db': -16.0, 'soa': 'médio'},
     'triste': {'semente': 3153, 'arg': 'triste', 'ataque': 0.01, 'dura': 0.74, 'volume_db': -8.0, 'soa': 'médio'},
     'baixo': {'semente': 3578, 'arg': 'baixo', 'ataque': 0.01, 'dura': 0.39, 'volume_db': -10.0, 'soa': 'médio'},
  }},
 {'id': 'borracha_estica', 'resumo': 'rangido curto de borracha empurrada, com ou sem o toque da mão', 'cena': 'mão ou corpo empurra boia, bola ou balão', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'com_toque': {'semente': 3034, 'arg': 0, 'ataque': 0.006, 'dura': 0.69, 'volume_db': -6.0, 'soa': 'médio'},
     'so_estica': {'semente': 3051, 'arg': 1, 'ataque': 0.012, 'dura': 0.36, 'volume_db': -8.0, 'soa': 'médio'},
  }},
 {'id': 'piscada', 'resumo': 'piscada de olho grande: só fecha, só abre, inteira ou lenta', 'cena': 'personagem de olho grande, ou a tela que pisca', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'variantes': {
     'fecha': {'semente': 3085, 'arg': 'fecha', 'ataque': 0.18, 'dura': 0.4, 'volume_db': -8.5, 'soa': 'médio'},
     'abre': {'semente': 3119, 'arg': 'abre', 'ataque': 0.006, 'dura': 0.36, 'volume_db': -16.5, 'soa': 'médio'},
     'inteira_1': {'semente': 3340, 'arg': 'pisca', 'ataque': 0.17, 'dura': 0.55, 'volume_db': -11.5, 'soa': 'médio'},
     'inteira_2': {'semente': 3544, 'arg': 'pisca', 'ataque': 0.17, 'dura': 0.55, 'volume_db': -11.5, 'soa': 'médio'},
     'lenta': {'semente': 3816, 'arg': 'fim', 'ataque': 0.36, 'dura': 0.76, 'volume_db': -9.0, 'soa': 'médio'},
  }},
 {'id': 'boia_veste', 'resumo': 'boia desce raspando na roupa e para na cintura', 'cena': 'alguém se prepara para a água, fantasia', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3170, 'ataque': 0.26, 'dura': 0.58, 'volume_db': -8.5, 'soa': 'médio'},
 {'id': 'pisa_grudento', 'resumo': 'pé pisa em coisa grudenta', 'cena': 'tropeço, chão sujo', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3187, 'ataque': 0.006, 'dura': 0.42, 'volume_db': -7.5, 'soa': 'médio'},
 {'id': 'chiclete', 'resumo': 'chiclete descola da sola, estica e balança; para tocar no silêncio', 'cena': 'coisa que gruda e não larga, pausa constrangida', 'canal': 'livre', 'direitos': 'código próprio, sem amostra', 'semente': 3612, 'ataque': 0.012, 'dura': 1.12, 'volume_db': -4.5, 'soa': 'forte'},
]


def patinho(rng, tipo):
    """Patinho de borracha: o ar passa pela palheta do apito e a barriga oca ressoa."""
    dur = {"minimo": .13, "triste": .60, "baixo": .25}[tipo]
    n = S(dur + .14)
    p = {"minimo": [(0, 560), (.03, 790), (.085, 830), (.13, 640)],
         "triste": [(0, 520), (.05, 800), (.13, 830), (.24, 690), (.40, 520), (.60, 330)],
         "baixo": [(0, 300), (.04, 415), (.13, 395), (.25, 255)]}[tipo]
    e = {"minimo": [(0, 0), (.010, 1), (.08, .8), (.13, 0)],
         "triste": [(0, 0), (.014, 1), (.15, .9), (.24, .62), (.32, .74), (.46, .45), (.60, 0)],
         "baixo": [(0, 0), (.012, 1), (.14, .85), (.25, 0)]}[tipo]
    t = tempo(n)
    f = curva(n, *p) * (1 + .012 * np.sin(2 * np.pi * 27 * t)) * (1 + .010 * np.interp(t * 60, np.arange(64), rng.standard_normal(64)))
    a = curva(n, *e)
    ph = 2 * np.pi * np.cumsum(f) / SR
    palheta = sum(np.sin(k * ph + .7 * k * k) / k ** .55 for k in range(1, 16))
    ar = ruido(rng, n, 900, 6500) * (.55 + .45 * np.sin(ph))
    boca = curva(n, (0, .75), (dur * .3, 1.08), (dur, .72))
    x = varre((palheta + .55 * ar) * a, [(1150 * boca, 4, 1), (2250 * boca, 6, .8), (3500, 6, .35), (520, 3, .5)], .12)
    x = u(x)
    poe(x, modal(S(.09), [(240, .05, 1), (460, .035, .7)], .002, rng), 0, .10)      # a borracha cedendo
    return fecha(no_lugar(np.tanh(1.4 * x), "estudio", {"minimo": -.5, "triste": .15, "baixo": 0}[tipo], 1.2)), .010


def borracha_estica(rng, v):
    """A palma encosta no arco de borracha e empurra: um rangido curto que sobe com ele."""
    d, sobe = ((.17, .36), (.0, .20))[v]
    n = S(d + sobe + .16)
    t0 = .006
    a = curva(n, (0, 0), (d, 0), (d + .04, .8), (d + sobe * .7, 1), (d + sobe, 0))
    f = curva(n, (0, 95), (d, 95), (d + sobe, (215, 170)[v]))
    x = u(varre(atrito(rng, f, a, .13), [(curva(n, (d, 520), (d + sobe, 980)), 5, 1), (curva(n, (d, 1350), (d + sobe, 2100)), 7, .7), (3100, 5, .2)]) + 1e-9)
    x += .012 * ruido(rng, n, 500, 3000) * a
    if v == 0:
        poe(x, modal(S(.12), [(165, .06, .7), (290, .05, 1), (480, .035, .7), (860, .02, .3)], .003, rng), t0, .75)
    return fecha(no_lugar(x, "perto", -.5, .9)), t0 if v == 0 else .012


def piscada(rng, tipo):
    """A piscada: ar macio que desce e fecha com um toque fofo; na abertura, o contrário, com um estalinho úmido."""
    antes, depois = {"fecha": (.18, .16), "abre": (.0, .30), "pisca": (.17, .32), "fim": (.36, .34)}[tipo]
    n = S(antes + depois + .06)
    t = tempo(n)
    x = np.zeros(n)
    if antes:
        e = np.clip(t / antes, 0, 1) ** 1.6 * (t < antes) + (t >= antes) * np.exp(-(t - antes) / .018)
        c = np.clip(t / antes, 0, 1)
        x += .30 * e * (ruido(rng, n, 700, 2300) * (1 - c) + ruido(rng, n, 260, 900) * c * 1.3)
        poe(x, modal(S(.2), [(128, .09, .8), (196, .085, 1), (305, .06, .8), (520, .035, .5), (900, .02, .2)], .0045, rng), antes, 1.0)
    if tipo in ("abre", "pisca"):
        a = antes + (.075 if antes else .006)
        poe(x, bolha(760, .07, .8, .035), a, .22)
        poe(x, sopro(rng, S(.04), 1200, 5200, .001, .010), a, .09)
        w = np.clip((t - a) / .20, 0, 1)
        x += .20 * np.sin(np.pi * w) ** 1.2 * (ruido(rng, n, 300, 1000) * (1 - w) + ruido(rng, n, 900, 3000) * w)
    return fecha(no_lugar(x, "perto", 0, .7)), antes if antes else .006


def boia_veste(rng):
    """A boia desce raspando na roupa e para na cintura: plástico cheio de ar."""
    n, t0 = S(.58), .26
    a = curva(n, (0, 0), (.05, .5), (.20, 1), (.26, .3), (.30, 0))
    x = .30 * u(varre(atrito(rng, curva(n, (0, 190), (.26, 120)), a, .3), [(curva(n, (0, 1500), (.26, 900)), 4, 1), (2700, 5, .4)]) + 1e-9)
    x += .035 * ruido(rng, n, 500, 3200) * a
    poe(x, modal(S(.3), [(168, .10, .5), (276, .10, .8), (432, .08, 1), (690, .055, .9), (1080, .035, .5)], .0017, rng), t0, 1)
    poe(x, sopro(rng, S(.12), 350, 2200, .003, .05), t0, .12)
    poe(x, bolha(430, .16, .35, .10), t0 + .075, .16)
    return fecha(no_lugar(x, "estudio", .5, 1.3), denso=3), t0


def pisa_grudento(rng):
    """O pé pousa em cima de uma coisa mole: baque macio e um miolinho grudento."""
    n, t0 = S(.42), .006
    x = np.zeros(n)
    poe(x, modal(S(.3), [(142, .10, .4), (225, .10, .7), (352, .08, 1), (560, .055, .9), (900, .035, .6)], .0016, rng), t0, 1)
    poe(x, sopro(rng, S(.1), 250, 1900, .002, .035), t0, .16)
    m = S(.16)
    a = curva(m, (0, 0), (.015, 1), (.07, .5), (.15, 0))
    gruda = u(varre(atrito(rng, curva(m, (0, 260), (.15, 120)), a, .4), [(curva(m, (0, 1500), (.15, 700)), 5, 1), (2600, 6, .5)]) + 1e-9)
    poe(x, gruda, t0 + .028, .30)
    return fecha(no_lugar(x, "estudio", .1, 1.2), denso=4), t0


def chiclete(rng):
    """A estrela do silêncio. Descola da sola, prende um instante, estica subindo e balança.
    É borracha que prende e solta, com a cavidade abrindo como um «nhéc»; sem voz de gente."""
    n = S(1.12)
    t0 = .012
    x = np.zeros(n)
    # 1. o descolar: estalinhos grudentos e um «nh» grave (o pé sai do chão, t=0 a .20)
    a1 = curva(n, (0, 0), (.02, .8), (.10, 1), (.17, .45), (.24, .16), (.33, .12))
    # 2. o esticar (.35 a .62): sobe e aperta; 3. a volta (.62 a .95), pequena, balançando
    a2 = curva(n, (.30, 0), (.37, .45), (.50, .85), (.595, 1), (.640, .55), (.665, 0))
    a3 = curva(n, (.70, 0), (.73, .22), (.79, .15), (.84, .02), (.88, .09), (.95, 0))
    f = curva(n, (0, 74), (.10, 92), (.20, 78), (.33, 88), (.45, 128), (.60, 236), (.66, 262), (.70, 190), (.79, 150), (.88, 172), (.95, 140))
    a = a1 + a2 + a3
    corda = atrito(rng, f, a, .17, .00030) + .35 * atrito(rng, f * .5, a, .22, .0005)
    c1 = curva(n, (0, 300), (.10, 430), (.30, 310), (.48, 560), (.60, 760), (.66, 480), (.73, 520), (.95, 360))
    c2 = curva(n, (0, 1050), (.10, 1300), (.30, 1120), (.48, 1720), (.60, 2150), (.66, 1500), (.95, 1200))
    x += u(varre(corda, [(c1, 5, 1), (c2, 8, .85), (2900, 7, .30), (205, 3, .30)], .02))
    # os fios finos: bolhinhas de cola arrebentando
    x += papel(rng, n, 900 * a1 + 500 * a2 + 260 * a3, 900, 4800, 2.6, (.002, .006)) * .026
    for t, g in ((t0, .55), (t0 + .055, .32), (.118, .40), (.655, .42), (.681, .18)):      # os beijinhos da cola
        poe(x, bolha(rng.uniform(520, 820), .08, 1.1, .035), t, g)
        poe(x, sopro(rng, S(.03), 900, 5200, .0005, .009), t, .30 * g)
    return fecha(no_lugar(np.tanh(2.4 * x), "perto", .05, .7), .06), t0

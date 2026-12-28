"""Peça de forma livre: um sólido dito por uma função de distância, para o que tem furo, canto redondo ou curva e não sai da caixa nem do cilindro do motor.
Entra na Sala como uma caixa (a que a contém) e herda dela luz, sombra, contorno, contato e estado.
Coordenadas locais em metros, origem no centro da peça: x direita, y cima, z para longe. A função devolve negativo dentro e positivo fora."""
import numpy as np
from motor import Peca
FICHAS=[
 {'id':'forma_livre','nome':'peça de forma livre','resumo':'peça com furo, canto redondo ou curva, descrita por uma função de distância','canal':'livre','onde':'acervo/tecnicas/forma_livre.py','exemplo':{'chamada':"from acervo.tecnicas.forma_livre import circ, forma, gota, grosso, menos\n@ambiente('peca_furada')\ndef peca_furada():\n    S = Sala(cx=90, horiz=160, limpa=True)\n    S.comodo(esq=-3, dir=3, fundo=6, teto=4)\n    alavanca = lambda x, y, z: grosso(menos(gota(x, z, .5, .2, -.5, .6), circ(x, z, .25, 0, -.5)), y, .1, .03)\n    forma(S, 0, .3, 3.2, (.5, .1, 1.0), alavanca, 'creme')\n    return S\nv.plano('peca_furada', dur=2, camera=dict(y=2.2, z=1.0, incl=-40))"}},
]


# ------------------------------------------------------------------ desenho chato (x, z) e o que se faz com ele
def circ(x, z, r, cx=0., cz=0.): return np.hypot(x - cx, z - cz) - r
def ret(x, z, a, b, r=0., cx=0., cz=0.):
    """Retângulo de meias medidas a e b, cantos de raio r."""
    p, q = np.abs(x - cx) - a + r, np.abs(z - cz) - b + r
    return np.minimum(np.maximum(p, q), 0) + np.hypot(np.maximum(p, 0), np.maximum(q, 0)) - r
def gota(x, z, r0, r1, z0, z1):
    """Duas bolas de raios r0 (em z0) e r1 (em z1), com a pele esticada entre elas."""
    h = z1 - z0; x = np.abs(x); z = z - z0; b = (r0 - r1) / h; a = np.sqrt(1 - b * b); k = -b * x + a * z
    return np.where(k < 0, np.hypot(x, z) - r0, np.where(k > a * h, np.hypot(x, z - h) - r1, x * a + z * b - r0))
def setor(x, z, r0, r1, ang, meio=0.):
    """Pedaço de anel entre os raios r0 e r1, `ang` graus para cada lado de `meio` (0 = para longe, 90 = para a direita)."""
    r = np.hypot(x, z); t = np.degrees(np.arctan2(x, z)) - meio; t = np.abs((t + 180) % 360 - 180)
    return np.maximum(np.abs(r - (r0 + r1) / 2) - (r1 - r0) / 2, np.radians(t - ang) * np.maximum(r, r0 * .6))
def uniao(*d): return np.minimum.reduce(d)
def menos(a, *b):
    for q in b: a = np.maximum(a, -q)
    return a
def grosso(d, y, h, r=.012):
    """Dá espessura (meia altura h) ao desenho d, com a quina arredondada em r."""
    p, q = d + r, np.abs(y) - h + r
    return np.minimum(np.maximum(p, q), 0) + np.hypot(np.maximum(p, 0), np.maximum(q, 0)) - r


class Forma(Peca):
    def _grad(s, P):
        e = 1e-3; g = np.empty(P.shape); x, y, z = P[..., 0], P[..., 1], P[..., 2]
        g[..., 0] = s.sdf(x + e, y, z) - s.sdf(x - e, y, z); g[..., 1] = s.sdf(x, y + e, z) - s.sdf(x, y - e, z); g[..., 2] = s.sdf(x, y, z + e) - s.sdf(x, y, z - e)
        return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)

    def hit(s, o, d, longe=None, eps=1e-4):
        forma = np.broadcast_shapes(np.shape(o), np.shape(d))
        ol = np.broadcast_to((o - s.c) @ s.R, forma).reshape(-1, 3); dl = np.broadcast_to(d @ s.R, forma).reshape(-1, 3); q = np.where(np.abs(dl) < 1e-9, 1e-9, dl)
        h = np.array(s.med) + 1e-3; a, b = (-h - ol) / q, (h - ol) / q; tn = np.maximum(np.minimum(a, b).max(-1), eps); tf = np.maximum(a, b).min(-1)
        t = np.full(len(ol), np.inf); f = np.zeros(len(ol), int); k = np.where(tn < tf)[0]; u = tn[k]; n = np.linalg.norm(dl[k], axis=1); ocl = len(forma) == 3      # três dimensões = os raios curtos de contato
        fino = 4e-3 if ocl else 6e-4 * max(1., float(np.median(n[:1])) if len(n) else 1.)
        for _ in range(9 if ocl else 70):
            if not len(k): break
            P = ol[k] + u[:, None] * dl[k]; r = s.sdf(P[:, 0], P[:, 1], P[:, 2]); bate = r < fino
            t[k[bate]] = u[bate]; u = u + np.maximum(r, 5e-4) * s.passo / n; vivo = ~bate & (u < tf[k]); k, u, n = k[vivo], u[vivo], n[vivo]
        if not ocl:
            k = np.where(np.isfinite(t))[0]
            if len(k): y = s._grad(ol[k] + t[k][:, None] * dl[k])[:, 1]; f[k] = np.where(y > .72, 3, np.where(y < -.72, 2, 4))
        return t.reshape(forma[:-1]), f.reshape(forma[:-1])

    def coords(s, P, f):
        u, v, _, w, h = Peca.coords(s, P, f)
        return u, v, s._grad((P - s.c) @ s.R) @ s.R.T, w, h


def forma(S, x, y, z, meia, sdf, mat='cinza', tom=0., tex=None, passo=.95, **k):
    """Põe a peça com o centro em (x, y, z). meia = meias medidas da caixa que a contém; passo < 1 quando a função exagera a distância."""
    p = S.caixa(x, y - meia[1], z, *(2 * m for m in meia), mat, tom, tex, **k) or S.pecas[-1]
    p.__class__ = Forma; p.sdf = sdf; p.passo = passo
    return p


# ------------------------------------------------------------------ fio que faz curva
def curva_lisa(P, n=6):
    """Catmull-Rom pelos pontos."""
    P = np.array(P, float); P = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); L = []
    for a, b, c, d in zip(P, P[1:], P[2:], P[3:]):
        for t in np.arange(n) / n: L.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(L + [P[-2]])


def corda(x, y, z, L):
    """Distância à linha L, quanto já se andou nela e o ângulo em volta dela."""
    p = np.stack([x, y, z], -1); d = np.full(p.shape[:-1], 9.); s = np.zeros_like(d); f = np.zeros_like(d); anda = 0.
    for a, b in zip(L, L[1:]):
        v = b - a; c = np.linalg.norm(v); v = v / c; t = np.clip((p - a) @ v, 0, c); w = p - a - t[..., None] * v; r = np.linalg.norm(w, axis=-1); k = r < d
        lado = np.cross(v, (0, 1, 0)); lado /= np.linalg.norm(lado); d = np.where(k, r, d); s = np.where(k, anda + t, s); f = np.where(k, np.arctan2(w[..., 1], w @ lado), f); anda += c
    return d, s, f


def forma_livre():
    """O plano que mostra a técnica na folha do acervo."""
    from estudio import Plano, Sala, ambiente
    from salas_ import AMBIENTES
    if '_forma_livre' not in AMBIENTES:
        @ambiente('_forma_livre')
        def _():
            S = Sala(cx=90, horiz=160, limpa=True); S.comodo(esq=-3, dir=3, fundo=6, teto=4)
            forma(S, 0, .3, 3.2, (.5, .1, 1.0), lambda x, y, z: grosso(menos(gota(x, z, .5, .2, -.5, .6), circ(x, z, .25, 0, -.5)), y, .1, .03), 'creme'); return S
    return Plano('_forma_livre', dur=1.5, camera=dict(y=2.2, z=1.0, incl=-40), legenda=False)

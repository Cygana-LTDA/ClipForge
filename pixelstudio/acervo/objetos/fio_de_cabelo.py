"""Um fio de cabelo visto de muito perto, grosso como um cano: serve para comparar tamanho com o que é minúsculo."""
import numpy as np
from salas import *
from acervo.tecnicas.forma_livre import corda, curva_lisa, forma

FICHAS=[
 {'id':'fio_de_cabelo','nome':'fio de cabelo','resumo':'fio de cabelo gigante, com escamas, que desce em curva e deita no chão','canal':'livre','cores':'fio_de_cabelo.cores','exemplo':{'args':[0,3],'sala':[]}},
]
CABELO = ('#131417', '#1F2026', '#2C2D33', '#3B3C43', '#4C4E55', '#63656D')
def cores(cabelo=CABELO):
    """A rampa do fio, de seis tons, do escuro ao claro."""
    rampa('cabelo_perto', *cabelo)
RAIO = .072
# (x para a direita, y acima do chão, z para o fundo): entra pelo alto, à esquerda, e deita
CAMINHO = ((-.80, .40, .16), (-.45, .245, .16), (-.22, .155, .16), (0, .092, .17), (.20, RAIO, .19), (.45, RAIO, .20), (.80, RAIO, .16))


def fio_de_cabelo(S, x, z, y=0., giro=0., caminho=CAMINHO, raio=RAIO):
    """caminho = pontos por onde o fio passa, contados de (x, y, z); a curva entre eles é lisa. Para o fio crescer na tela, desenhe a cena com e sem ele e junte por uma máscara."""
    L = curva_lisa(caminho); a, b = L.min(0) - raio, L.max(0) + raio; m, h = (a + b) / 2, (b - a) / 2
    ex, ey, ez = S._pil[-1][1] + S._pil[-1][0] @ np.array([x, y, z], float); g = np.radians(-giro)
    def escamas(q):
        """Beiradas finas e tortas, de tamanhos diferentes e interrompidas; nunca uma volta inteira."""
        X, Z = q.x - ex, q.z - ez; _, s, f = corda(X * np.cos(g) + Z * np.sin(g), q.y - ey, -X * np.sin(g) + Z * np.cos(g), L)
        k = s / .042 + .42 * np.sin(f + 1.3 * np.sin(s * 17)) + .16 * np.sin(4 * f + s * 29) + .06 * np.sin(11 * f + 2); n = np.floor(k); e = (k - n) * .042; px = np.maximum(q.fu, q.fv)
        v = acaso_v(n, np.floor(f * 1.5 + n * .7), 11); perto = px < .009; q.pinta(perto & (e < np.maximum(px, .003)) & (v > .30), nivel=-1); q.pinta(perto & (e > px) & (e < 3 * px) & (v > .72), nivel=1)
    with S.em(x, z, y, giro): forma(S, *m, tuple(h), lambda x, y, z: corda(x + m[0], y + m[1], z + m[2], L)[0] - raio, 'cabelo_perto', .04, escamas)

"""Som comprido sem encher a memória: guardado em disco e trabalhado em janelas. Até INTEIRO a janela é o som todo, e cada conta é a
de sempre, amostra por amostra: o que já foi aprovado não muda. Acima disso, os filtros andam em janelas com folga dos dois lados, e a
diferença para a conta inteira é menor que o último bit de um WAV. Só as pontas diferem mais: na conta inteira, a FFT emenda o fim da
música no começo dela, e aqui não. Um som aqui é uma função le(i, j) -> (2, j - i)."""
import numpy as np

from audio.base import medida, sinal as B

SR = B.SR
INTEIRO = SR * 90      # as músicas do acervo foram conferidas até 90 s
PASSO = SR * 30      # múltiplo de 64 e de 48, os blocos do limitador e da procura de cliques


def passo(n):
    return INTEIRO + SR if n <= INTEIRO else PASSO      # um segundo a mais: a cauda da sala e o volume por trecho passam do fim da música


def janelas(n, p, folga=0):
    """(a, b, i, j): o pedaço a..b que vale e a janela i..j em que ele é calculado."""
    return [(a, min(n, a + p), max(0, a - folga), min(n, a + p + folga)) for a in range(0, n, p)]


def janelas_de_filtro(n, p, folga):
    """As mesmas, passando das pontas do som, onde a fita lê silêncio. Numa conta por FFT o fim da janela encosta no começo dela:
    sem isso, a música do fim da primeira janela apareceria no segundo zero."""
    return [(0, n, 0, n)] if n <= p else [(a, min(n, a + p), a - folga, min(n, a + p) + folga) for a in range(0, n, p)]


def so_dentro(x, i, n):
    """Silêncio no que a janela, que começa em i, tem fora de 0..n: o que um filtro adianta para antes do começo não entra na sala."""
    if i < 0:
        x[..., :-i] = 0
    if i + x.shape[-1] > n:
        x[..., n - i:] = 0
    return x


class Fita:
    """n amostras de `canais` canais num arquivo provisório, que nasce em silêncio. Sem n, abre um que já existe."""

    def __init__(s, a, canais=2, n=None, tipo=np.float32):
        s.arquivo, s.canais, s.tipo, s.q = str(a), canais, tipo, canais * np.dtype(tipo).itemsize
        s.f = open(a, "rb" if n is None else "x+b")
        s.n = s.f.seek(0, 2) // s.q if n is None else n
        if n is not None:
            s.f.truncate(n * s.q)

    def le(s, i, j):
        """As amostras i a j; o que passa das pontas é silêncio."""
        u, v = min(max(i, 0), s.n), min(max(j, 0), s.n)
        s.f.seek(u * s.q)
        x = np.ascontiguousarray(np.frombuffer(s.f.read((v - u) * s.q), s.tipo).reshape(-1, s.canais).T)
        return x if (u, v) == (i, j) else np.pad(x, ((0, 0), (u - i, j - v)))

    def poe(s, x, i):
        s.f.seek(i * s.q)
        s.f.write(np.ascontiguousarray(np.atleast_2d(x)[:, :max(0, s.n - i)].T, s.tipo).data)

    def soma(s, x, i):
        x = np.atleast_2d(x)[:, :max(0, s.n - i)]
        if x.shape[1]:
            s.poe(s.le(i, i + x.shape[1]) + x, i)

    def __enter__(s):
        return s

    def __exit__(s, *_):
        s.f.close()


def maior(le, n, p):
    return max(np.abs(le(i, j)).max() for i, j, _, _ in janelas(n, p))


def volume(le, n, p):
    return medida.lufs(le(0, n)) if n <= p else medida.lufs_aos_poucos(le, n, p // SR)


def potencia(le, i, j, p):
    """A média do quadrado, com o peso do ouvido, do trecho i..j."""
    s = 0.0
    for a, b, u, v in janelas(j - i, p, SR):
        s += (medida._k(le(i + u, i + v))[:, a - u:b - u] ** 2).sum()
    return s / (2 * (j - i))


def pico_real(le, n, p):
    p = min(p, SR * 10)      # quatro vezes mais amostras: a música inteira de uma vez seria o maior gasto de memória de todos
    if n <= p:
        return medida.true_peak(le(0, n))
    return max(float(np.abs(_quatro(le(i, j))[:, (a - i) * 4:(b - i) * 4]).max()) for a, b, i, j in janelas(n, p, SR))


def _quatro(x):
    """O som com quatro vezes mais amostras, como em medida.true_peak."""
    return np.fft.irfft(np.fft.rfft(x, axis=1), x.shape[1] * 4, axis=1) * 4


class Limitador:
    """medida.limiter andando pelo som: a mesma conta, bit a bit, sem precisar dele inteiro. O pico de cada bloco é medido uma vez só."""

    def __init__(s, le, n, p):
        s.le, s.n, s.p, s.b = le, n, p, 64
        s.pico = np.concatenate([np.pad(np.abs(le(a, b)).max(0), (0, -(b - a) % s.b)).reshape(-1, s.b).max(1) for a, b, _, _ in janelas(n, p)])

    def __call__(s, ganho, teto, look=.004, release=.09):
        """le(i, j) do som vezes `ganho`, com os picos em `teto`."""
        nb, la = len(s.pico), max(1, int(look * SR / s.b))
        precisa = np.minimum(1.0, teto / np.maximum(s.pico * ganho, 1e-9))
        adiante = np.pad(precisa, (0, la), constant_values=2.0)
        adiante = np.min([adiante[k:k + nb] for k in range(la + 1)], axis=0)
        coef, g, atual = 1 - np.exp(-s.b / (release * SR)), np.empty(nb), 1.0
        for i in range(nb):
            atual = adiante[i] if adiante[i] < atual else atual + (adiante[i] - atual) * coef
            g[i] = atual
        onde = np.arange(nb) * s.b + s.b / 2
        solto = lambda i, j: s.le(i, j) * ganho * np.interp(np.arange(i, j), onde, g)
        passa = maior(solto, s.n, s.p)
        return (lambda i, j: solto(i, j) * (teto / passa)) if passa > teto else solto

"""Onde a voz está: colada ao ouvido, numa sala, na rua ou numa estação, perto ou longe, de um lado ou do outro.

Um lugar é {"lugar": "rua", "distancia": "longe", "lado": -0.4}. Só «lugar» é obrigatório:
  lugar      ouvido, sala pequena, sala média, rua, estação; «nenhum» = a voz como foi gravada
  distancia  perto (padrão), média, longe ou um número em metros; o ouvido não tem distância
  lado       de -1 (esquerda) a 1 (direita); some no alto-falante do celular, que é mono
Longe não é só mais eco: a voz perde volume, agudo e corpo. O volume de cada distância é uma conta (`longe`), e
não o que a sala por acaso der, porque `sala()` devolve o som direto sempre em ~1 e, longe, as paredes ainda somariam por cima.
A primeira amostra que entra é a primeira que sai: boca e legenda não mudam de tempo."""
import math
import unicodedata
from functools import lru_cache

import numpy as np

from audio.base import medida, sinal as B
from audio.base.erros import Erro

SR = B.SR
# metros = perto, média, longe e o máximo aceito, que ainda cabe na sala; o resto são os parâmetros de base.sala()
LUGARES = {
    "sala_pequena": dict(metros=(.8, 1.7, 3.5, 3.5), rt60=.32, tamanho=(4., 5., 2.6), difuso=.22),
    "sala_media": dict(metros=(.9, 2.5, 5., 5.), rt60=.65, tamanho=(8.4, 6.6, 3.5), difuso=.3),
    "rua": dict(metros=(1., 3.5, 10., 15.), rt60=.55, tamanho=(16., 34., 14.), difuso=.2),
    "estacao": dict(metros=(1.2, 4., 10., 15.), rt60=1.7, tamanho=(22., 40., 9.), difuso=.3),
}
NOMES = ("nenhum", "ouvido", *LUGARES)
DISTANCIAS = ("perto", "media", "longe")
# O que «longe» tira da voz, em dB: volume, agudo e corpo. Menos que no ar livre: com 9 dB a menos de volume, embaixo de música, o Whisper perdia mais palavras.
VOLUME, AGUDO, CORPO = 7.5, 6., 4.
BLOCO = SR * 8


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _id(x):
    """«sala média» e «sala_media» são o mesmo lugar."""
    return "".join(c for c in unicodedata.normalize("NFD", x) if not unicodedata.combining(c)).strip().lower().replace(" ", "_") if isinstance(x, str) else x


def confere(v, herda=None):
    """O lugar pronto para `poe`: {lugar, metros, lado}, ou None para a voz como foi gravada. `herda` é o do personagem, ainda como
    foi escrito: a fala que diz o lugar vale sozinha; a que não diz completa o do personagem. Valor torto é recusado."""
    if not isinstance(v, dict) or not v or set(v) - {"lugar", "distancia", "lado"}:
        raise Erro("voz é {lugar, distancia, lado}")
    if "lugar" not in v:
        if not herda:
            raise Erro(f"falta «lugar»: {', '.join(NOMES)}")
        v = {**herda, **v}
    lugar, d, lado = _id(v["lugar"]), _id(v.get("distancia", "perto")), v.get("lado", 0)
    if lugar not in NOMES:
        raise Erro(f"não conheço o lugar {v['lugar']!r}; há {', '.join(NOMES)}")
    if not _num(lado) or abs(lado) > 1:
        raise Erro("lado é um número de -1 (esquerda) a 1 (direita)")
    if lugar not in LUGARES:
        if "distancia" in v or lugar == "nenhum" and "lado" in v:
            raise Erro(f"o lugar «{lugar}» não tem {'distância' if 'distancia' in v else 'lado'}")
        return None if lugar == "nenhum" else dict(lugar=lugar, metros=0., lado=float(lado))
    m = LUGARES[lugar]["metros"]
    if d in DISTANCIAS:
        d = m[DISTANCIAS.index(d)]
    if not _num(d) or not .3 <= d <= m[3]:
        raise Erro(f"distancia é perto, média, longe ou um número de 0,3 a {m[3]:g} metros neste lugar".replace(".", ","))
    return dict(lugar=lugar, metros=float(d), lado=float(lado))


def longe(lugar, metros):
    """De 0, no «perto» do lugar, a 1, no «longe» dele e daí em diante; a cada dobro da distância, o mesmo tanto."""
    perto, _, fim, _ = LUGARES[lugar]["metros"]
    return min(1., max(0., math.log(metros / perto) / math.log(fim / perto)))


# ------------------------------------------------------------------ filtros
def _minima(db, n):
    """Resposta de fase mínima com esse ganho (dB em cada frequência de rfft(n)): colore sem atrasar nem soar antes da hora."""
    c = np.fft.irfft(db * math.log(10) / 20, n)
    c[1:n // 2] *= 2
    c[n // 2 + 1:] = 0
    return np.fft.irfft(np.exp(np.fft.rfft(c)), n)


def _sino(f, hz, oitavas):
    return np.exp(-.5 * (np.log2(np.maximum(f, 1) / hz) / oitavas) ** 2)


def _peso(n):
    """Potência por frequência de uma fala comum, já com o peso do ouvido (K): diz quanto um filtro muda o volume de qualquer voz."""
    f = np.fft.rfftfreq(n, 1 / SR)
    fala = 1 / (1 + (90 / np.maximum(f, 1)) ** 6) / (1 + (f / 500) ** 2)
    d = np.zeros(n)
    d[0] = 1
    return fala * np.abs(np.fft.rfft(medida._k(d))) ** 2


@lru_cache(maxsize=32)
def resposta(lugar, metros, lado):
    """O lugar como resposta (2, amostras), com o som direto na amostra 0 e o volume que `longe` manda, no meio entre o que o fone e o alto-falante mono dão."""
    q = LUGARES[lugar]
    a = math.radians(50 * lado)
    x = max(-(q["tamanho"][0] / 2 - .4), min(q["tamanho"][0] / 2 - .4, metros * math.sin(a)))      # dentro das paredes
    h = B.sala((x, math.sqrt(metros ** 2 - x ** 2)), q["rt60"], q["tamanho"], difuso=q["difuso"]).copy()
    # sala() põe o som direto a 0,3 m da distância no chão, e a boca está 45 cm abaixo dos microfones: de perto, isso atrasa mais.
    direto = int((math.hypot(metros, .45) - metros + .3) / 343 * SR)
    # O som direto chega aos dois microfones em amostras diferentes, e em mono isso cavaria o timbre. Junta os dois na mesma: o lado fica na força.
    k = direto + 13
    h[:, direto], h[:, direto + 1:k] = h[:, :k].sum(1), 0
    h = h[:, direto:]
    n = B._fft_n(h.shape[1] + 4096)
    f = np.fft.rfftfreq(n, 1 / SR)
    parte = longe(lugar, metros)
    db = -AGUDO * parte * f ** 2 / (f ** 2 + 3000 ** 2) - CORPO * parte / (1 + (f / 200) ** 2)
    H = np.fft.rfft(h, n) * np.fft.rfft(_minima(db, n))
    w = _peso(n)
    mono, fone = ((w * p).sum() / w.sum() for p in (np.abs(H.mean(0)) ** 2, (np.abs(H) ** 2).mean(0)))
    H *= 10 ** (-VOLUME * parte / 20) / (mono * fone) ** .25      # o eco dos dois lados se cancela em parte no mono: o erro fica dividido
    out = np.fft.irfft(H, n)[:, :h.shape[1]]
    out.flags.writeable = False
    return out


@lru_cache(maxsize=1)
def _proxima():
    """O timbre de quem fala a um palmo: corpo embaixo e presença em cima."""
    f = np.fft.rfftfreq(8192, 1 / SR)
    return _minima(2.5 * _sino(f, 170, .7) + 3 * _sino(f, 3800, .8) - 1.5 * _sino(f, 450, .6), 8192)[:4096]


def _forca(x):
    return math.sqrt((medida._k(x) ** 2).mean())


def _ouvido(x):
    """Seca, próxima e presente, e não mais alta: o timbre de perto, as sílabas fracas mais juntas das fortes e o volume da gravação."""
    y = _aplica(x, _proxima()[None])[0, :len(x)]
    p = SR // 100
    q = np.convolve((np.pad(y, (0, -len(y) % p)).reshape(-1, p) ** 2).mean(1), np.ones(3) / 3, "same")
    db = 10 * np.log10(q + 1e-12)
    meio = 10 * math.log10(q[q > q.max() * 1e-3].mean())
    g = -.5 * np.clip(db - (meio - 8), 0, 16)      # 2:1 acima de 8 dB abaixo do meio
    g = np.convolve(np.pad(g, 4, "edge"), np.hanning(11)[1:-1] / np.hanning(11).sum(), "valid")
    y *= 10 ** (np.interp(np.arange(len(y)) / p - .5, np.arange(len(g)), g) / 20)
    return y * _forca(x) / _forca(y)


def _aplica(x, h):
    """x em cada linha de h, com o fim do eco: (linhas, len(x) + len(h) - 1). Em blocos, para uma fala de minutos não pesar."""
    m = h.shape[1] - 1
    y = np.zeros((len(h), len(x) + m))
    for a in range(0, len(x), BLOCO):
        b = np.pad(x[a:a + BLOCO], (0, m))
        for c in range(len(h)):
            y[c, a:a + len(b)] += B.conv(b, h[c])
    return y


def poe(x, v):
    """A fala (uma linha só de amostras) no lugar `v`, que `confere` devolveu: (amostras, 2), mais comprida que ela pelo eco."""
    if v["lugar"] == "ouvido":
        y = _ouvido(np.asarray(x, float))
        return np.stack([y * (1 - .6 * v["lado"]), y * (1 + .6 * v["lado"])], 1).astype(np.float32)      # a soma dos dois não muda: em mono é a mesma
    return _aplica(np.asarray(x, float), resposta(v["lugar"], v["metros"], v["lado"])).T.astype(np.float32)

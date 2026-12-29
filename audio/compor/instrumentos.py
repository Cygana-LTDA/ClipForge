"""Instrumentos acústicos sintetizados do zero (só numpy, sem amostra nem soundfont).

Cordas dedilhadas e percutidas: o laço de Karplus-Strong estendido (atraso, perda por frequência,
dispersão, posição do ataque) resolvido direto na frequência. O laço realimentado, amostra a amostra,
seria lento em Python; na frequência ele tem forma fechada, a afinação sai exata e a perda é livre.
Arco e sopro: fonte harmônica com fase contínua (vibrato, portamento, tremor humano) mais ruído preso
ao ciclo, passando por um corpo com modos fixos. É o corpo parado, com a nota oscilando por cima dele,
que dá vida ao vibrato.
"""
import numpy as np

from audio.base.sinal import SR, _fft_n, ruido

CR = 1000  # taxa das curvas de controle (Hz)
NOMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def midi(nota) -> float:
    if not isinstance(nota, str):
        return float(nota)
    resto = nota[1:]
    acid = resto.count("#") - resto.count("b")
    return NOMES[nota[0]] + acid + 12 * (int(resto.lstrip("#b")) + 1)


def hz(m):
    return 440.0 * 2 ** ((np.asarray(m, float) - 69) / 12)


# ------------------------------------------------------------------ corpos
# modos: (Hz, Q, ganho); env: (Hz, dB); semente fixa = o mesmo instrumento em toda nota.
CORPOS = {
    "violao": dict(modos=[(98, 14, 1.5), (190, 18, 1.5), (232, 22, .7), (385, 24, .8), (510, 26, .7)],
                   env=[(50, -16), (90, -2), (200, 1), (500, 0), (1200, -1), (2500, -3), (5000, -6), (10000, -13)], semente=7),
    "selmer": dict(modos=[(112, 12, 1.0), (205, 16, 1.4), (262, 18, .9), (430, 20, 1.1), (610, 22, 1.0)],
                   env=[(60, -18), (110, -5), (250, 0), (700, 2), (1500, 2), (2600, 0), (5000, -4), (10000, -12)], semente=11),
    "cavaco": dict(modos=[(255, 14, 1.0), (440, 18, 1.4), (610, 20, 1.0), (890, 22, .9)],
                   env=[(120, -20), (250, -3), (500, 1), (1200, 1), (2500, -1), (5000, -4), (10000, -12)], semente=23),
    "harpa": dict(modos=[(150, 10, .8), (240, 12, .9), (420, 14, .8)],
                  env=[(40, -8), (100, -1), (400, 0), (1500, -1), (4000, -5), (9000, -13)], semente=31),
    "baixo": dict(modos=[(62, 10, 1.0), (98, 14, 1.4), (118, 14, 1.0), (165, 16, .9), (230, 16, .7)],
                  env=[(30, -10), (60, 0), (120, 1), (300, 1), (800, 1), (2000, -5), (5000, -18)], semente=41),
    "violino": dict(modos=[(275, 14, 1.0), (395, 20, .5), (462, 28, 1.2), (545, 30, 1.3), (690, 20, .6), (860, 22, .7)],
                    env=[(150, -22), (240, -5), (290, 1), (550, 2), (1000, -2), (1600, -2), (2500, 2), (3400, 0), (5000, -5), (9000, -17)], semente=53),
    "viola": dict(modos=[(220, 14, 1.0), (330, 20, .6), (375, 26, 1.2), (440, 28, 1.2), (600, 20, .7)],
                  env=[(110, -18), (200, 0), (450, 2), (900, 0), (1800, -1), (2600, -2), (4500, -9), (9000, -22)], semente=59),
    "cello": dict(modos=[(102, 12, 1.0), (175, 20, 1.2), (205, 22, 1.2), (300, 18, .7), (420, 20, .7)],
                  env=[(55, -10), (100, 0), (220, 2), (500, 1), (1000, 0), (2000, -2), (4000, -9), (9000, -24)], semente=61),
    "nylon": dict(modos=[(98, 13, 1.3), (188, 17, 1.4), (235, 20, .7), (390, 22, .9), (520, 24, .8)],
                  env=[(50, -16), (90, -2), (200, 1), (500, 0), (1200, 0), (2500, 0), (5000, -1), (10000, -6)], semente=7),
    "captador": dict(modos=[(210, 3, .3), (420, 3, .3), (900, 3, .3)],
                     env=[(60, -8), (120, 0), (500, 0), (1500, 1), (3200, 5), (5000, 1), (8000, -7), (14000, -20)], semente=83),
    "baixo2": dict(modos=[(62, 9, 1.0), (98, 12, 1.4), (118, 12, 1.0), (165, 14, .9), (230, 14, .8)],
                   env=[(30, -12), (60, -1), (120, 1), (300, 3), (800, 3), (2000, 0), (5000, -8), (10000, -20)], semente=41),
    "tampo": dict(modos=[(75, 10, .8), (112, 12, 1.0), (170, 14, 1.0), (260, 14, .8)],
                  env=[(30, -12), (70, -2), (150, 0), (600, 0), (2000, -1), (5000, -7), (10000, -18)], semente=71),
}
_corpo_cache: dict = {}


def _corpo_ir(nome: str) -> np.ndarray:
    """Resposta ao impulso do corpo, de fase mínima (causal): modos soltos, média levada à curva do
    instrumento e ressonância domada."""
    c = CORPOS[nome]
    rng = np.random.default_rng(c["semente"])
    n = 1 << 16
    f = np.fft.rfftfreq(n, 1 / SR)
    topo = c["modos"][-1][0] * 1.2
    fk = topo * (9000 / topo) ** ((np.arange(70) + rng.uniform(-.4, .4, 70)) / 70)
    modos = list(c["modos"]) + [(a, q, g) for a, q, g in
                                zip(fk, rng.uniform(14, 34, 70), rng.uniform(.5, 1.1, 70) * rng.choice([-1, 1], 70))]
    B = np.full(len(f), .25 + 0j)
    for a, q, g in modos:
        x = 1j * f / (a * q)
        B += g * q ** .5 * x / (1 - (f / a) ** 2 + x)
    lf = np.log2(np.maximum(f, 20))
    grade = np.arange(np.log2(20), lf[-1], 1 / 48)
    p = np.interp(grade, lf, np.abs(B) ** 2)
    k = np.hanning(51)[1:-1]
    media = np.sqrt(np.convolve(np.pad(p, 24, mode="edge"), k / k.sum(), "valid"))
    db = np.interp(grade, np.log2([e[0] for e in c["env"]]), [e[1] for e in c["env"]])
    m = np.maximum(np.abs(B) * np.interp(lf, grade, 1 / media), .05)
    # sem domar, uma nota do tema sai 10 dB mais forte que a vizinha
    m = m ** .42 * np.interp(lf, grade, 10 ** (db / 20))
    cep = np.fft.irfft(np.log(m), n)
    cep[1:n // 2] *= 2
    cep[n // 2 + 1:] = 0
    ir = np.fft.irfft(np.exp(np.fft.rfft(cep)), n)[:SR // 4]
    return ir * np.minimum(1, (len(ir) - np.arange(len(ir))) / 2400)


def corpo(nome: str, n: int) -> np.ndarray:
    """Resposta complexa do corpo na grade da FFT de tamanho n."""
    if (nome, n) not in _corpo_cache:
        if nome not in _corpo_cache:
            _corpo_cache[nome] = _corpo_ir(nome)
        _corpo_cache[nome, n] = np.fft.rfft(_corpo_cache[nome], n)
    return _corpo_cache[nome, n]


def com_corpo(x, nome):
    m = _fft_n(len(x) + SR // 4)
    return np.fft.irfft(np.fft.rfft(x, m) * corpo(nome, m), m)[:len(x)]


# ------------------------------------------------------------------ cordas dedilhadas e percutidas
# perda: taxa de queda (1/s) = a + b*f + c*f² com f em kHz. B: rigidez. pos: ponto do ataque.
# fc: corte do ataque (Hz) com força 0 e 1. inclina: 1 = dedilhada (1/n), 0.35 = martelo.
# glide: centésimos acima da nota no ataque forte. solta: tempo do abafamento (s).
CORDAS = {
    "violao7": dict(corpo="violao", perda=(1.3, 1.9, .9), B=4e-5, pos=.19, fc=(1500, 6000), inclina=1, ruido=.10, glide=4, solta=.05),
    "violao6": dict(corpo="violao", perda=(1.5, 1.7, .8), B=4e-5, pos=.16, fc=(1900, 6800), inclina=1, ruido=.09, glide=3, solta=.06),
    "guitarra": dict(corpo="selmer", perda=(2.6, 1.3, .35), B=9e-5, pos=.12, fc=(2600, 8800), inclina=1, ruido=.22, glide=5, solta=.028),
    "guitarra2": dict(corpo="selmer", perda=(1.7, 1.0, .30), B=9e-5, pos=.17, fc=(2000, 8000), inclina=1, ruido=.13, glide=5, solta=.05),
    "cavaquinho": dict(corpo="cavaco", perda=(3.2, 1.2, .30), B=1.1e-4, pos=.15, fc=(2500, 7600), inclina=1, ruido=.16, glide=4, solta=.03),
    "harpa": dict(corpo="harpa", perda=(1.6, 1.4, .7), B=5e-5, pos=.42, fc=(1100, 4400), inclina=1, ruido=.03, glide=2, solta=.18),
    "contrabaixo": dict(corpo="baixo", perda=(2.3, 7.0, 9.0), B=7e-5, pos=.27, fc=(620, 2600), inclina=1, ruido=.10, glide=14, solta=.06),
    "pizz_violino": dict(corpo="violino", perda=(8.5, 7.0, 2.0), B=4e-5, pos=.24, fc=(1500, 4600), inclina=1, ruido=.10, glide=8, solta=.05),
    "pizz_viola": dict(corpo="viola", perda=(7.0, 7.0, 2.0), B=4e-5, pos=.24, fc=(1300, 3900), inclina=1, ruido=.10, glide=8, solta=.06),
    "pizz_cello": dict(corpo="cello", perda=(5.0, 7.0, 2.5), B=4e-5, pos=.24, fc=(1000, 3300), inclina=1, ruido=.10, glide=8, solta=.08),
    "nylon": dict(corpo="nylon", perda=(1.4, 1.35, .42), B=4e-5, pos=.15, fc=(2700, 9500), inclina=1, ruido=.13, glide=3, solta=.05),
    "cavaco": dict(corpo="cavaco", perda=(3.4, 1.0, .20), B=1.1e-4, pos=.13, fc=(3600, 11000), inclina=1, ruido=.20, glide=4, solta=.028),
    "surf": dict(corpo="captador", perda=(1.6, .55, .16), B=8e-5, pos=.10, fc=(3000, 9500), inclina=1, ruido=.16, glide=6, solta=.03),
    "baixo": dict(corpo="baixo2", perda=(2.2, 5.0, 4.5), B=7e-5, pos=.22, fc=(1000, 4200), inclina=1, ruido=.16, glide=14, solta=.05),
    "piano": dict(corpo="tampo", perda=(1.1, 1.0, .55), B=4.5e-4, pos=.125, fc=(560, 2100), inclina=.35, ruido=.03, glide=0, solta=.09),
}


def corda(inst: str, f0: float, dur: float, forca: float, rng, brilho: float = 1.0) -> np.ndarray:
    p = CORDAS[inst]
    a, b, c = p["perda"]
    alt = (f0 / 220) ** .45
    solta = p["solta"] * (1.5 if f0 < 110 else 1)
    T = min(dur + solta * 7, 6.9 / (a * alt) + .3, 5.4)
    n = _fft_n(int(T * SR) + 2400)
    f = np.fft.rfftfreq(n, 1 / SR)
    fk = f / 1000
    # a queda extra (sigma) impede a cauda de dar a volta na FFT; é desfeita no fim
    sigma = np.log(3e4) / (n / SR)
    B = p["B"] * (f0 / 200) ** (1.6 if inst == "piano" else .8)
    f0c = f0 / np.sqrt(1 + B)
    fc = (p["fc"][0] + (p["fc"][1] - p["fc"][0]) * forca ** 1.4) * brilho * (max(f0, 110) / 220) ** .35
    # filtros causais: o que escapasse para antes do zero daria a volta e seria amplificado no fim
    fonte = (1 / (.5 + 1j * f / f0c)) ** p["inclina"] / (1 + 1j * f / fc) ** 2
    k = int(.006 * SR)
    ataque = np.zeros(n)
    ataque[:k] = rng.standard_normal(k) * np.hanning(2 * k)[k:]
    R = np.fft.rfft(ataque) / np.sqrt(k) * (1j * f / 1800) / (1 + 1j * f / 2600) ** 2 * p["ruido"] * (.5 + forca)
    pos = p["pos"] * rng.uniform(.9, 1.1)
    Y = np.zeros(len(f), complex)
    # duas polarizações: a vertical cai rápido, a horizontal fica; o batimento é menor que 1 centésimo
    for peso, rapido, cents in ((1.0, 1.35, 0.0), (.42, .62, rng.uniform(.2, .7) * rng.choice([-1, 1]))):
        fo = f0c * 2 ** (cents / 1200)
        nn = np.sqrt((-1 + np.sqrt(1 + 4 * B * (f / fo) ** 2)) / (2 * B))
        taxa = (a * alt + b * fk + c * fk ** 2) * rapido + sigma
        laco = 1 / (1 - np.exp(-taxa / fo - 2j * np.pi * nn))
        pente = 1 - np.exp(-2j * np.pi * nn * pos)
        Y += peso * laco * pente * (fonte + R * .5)
    Y = (Y + R * 1.2) * corpo(p["corpo"], n) * (1j * f / (28 + 1j * f)) ** 2 / (1 + 1j * f / 16000) ** 2
    t = np.arange(n) / SR
    y = (np.fft.irfft(Y, n) * np.exp(sigma * t))[:int(T * SR)]
    t = t[:len(y)]
    if p["glide"]:  # a corda puxada com força começa um pouco acima e assenta
        g = p["glide"] * forca * np.log(2) / 1200
        y = np.interp(t + g * .05 * (1 - np.exp(-t / .05)), t, y, right=0)
    y *= np.exp(-1.6 * np.clip((t - dur) / solta, 0, None)) * np.clip((t[-1] - t) / .02, 0, 1)
    y[:24] *= np.linspace(0, 1, 24)
    y /= np.sqrt((y[:int(.12 * SR)] ** 2).mean()) + 1e-12
    return y * .12 * forca ** 1.25


def guincho(rng, dur=.09):
    """Dedo correndo na corda enrolada, bem baixo."""
    n = int(dur * SR)
    t = np.arange(n) / SR
    fase = 2 * np.pi * np.cumsum(np.linspace(1100, 1900, n) * (1 + .02 * ruido(rng, n, 5, 60))) / SR
    return (np.sin(fase) * .3 + ruido(rng, n, 900, 3500) * .7) * np.sin(np.pi * t / dur) ** 2 * .012


# ------------------------------------------------------------------ curvas de quem toca (arco e sopro)
def _lento(rng, n, fc):
    """Passeio lento com rms 1 na taxa de controle."""
    m = n + 4 * CR
    f = np.fft.rfftfreq(m, 1 / CR)
    x = np.fft.irfft(np.fft.rfft(rng.standard_normal(m)) / (1 + (f / fc) ** 2), m)[:n]
    return np.clip(x / (np.sqrt((x ** 2).mean()) + 1e-9), -2.5, 2.5)


def curvas(notas, cfg, rng, cauda):
    """notas: dicts t0,t1,m,forca e, se quiser, liga, porta, vib, desafina, solta.
    Devolve tempo, f0, amplitude, vibrato, ataques e aspereza na taxa CR."""
    ini = notas[0]["t0"]
    n = int((notas[-1]["t1"] - ini + cauda) * CR) + 1
    t = np.arange(n) / CR + ini
    m = np.full(n, notas[0]["m"], float)
    amp, vib, arranque, aspero = (np.zeros(n) for _ in range(4))
    for i, k in enumerate(notas):
        d = k["t1"] - k["t0"]
        if i:
            ant = notas[i - 1]
            w = k.get("porta") or min(cfg["passa"], .35 * min(d, ant["t1"] - ant["t0"]))
            m += (k["m"] - ant["m"]) / (1 + np.exp(-np.clip((t - k["t0"] + w * .15) / (w / 6), -50, 50)))
        # cada nota respira: nasce, incha e cede
        u = np.clip((t - k["t0"]) / max(d, .01), 0, 1)
        folego = 1 + cfg["incha"] * np.sin(np.pi * u ** .8) * min(1, d / .5) - .12 * u * min(1, d / .4)
        dentro = (t >= k["t0"]) & (t < k["t1"])
        amp[dentro] = (k["forca"] * folego)[dentro]
        if d > cfg["vib_min"]:
            sobe = np.clip((t - k["t0"] - min(cfg["vib_atraso"], d * .4)) / .22, 0, 1)
            vib += np.where(dentro, sobe * np.clip((k["t1"] - t) / .08, 0, 1), 0) * k.get("vib", 1)
        arranque += np.where(t >= k["t0"], np.exp(-np.clip(t - k["t0"], 0, 9) / .035), 0) * (.35 if i and k.get("liga") else 1)
    fim = notas[-1]["t1"]
    amp[t >= fim] = amp[max(0, np.searchsorted(t, fim) - 1)]
    j = np.hanning((int(cfg["liga_ms"]) | 1) + 2)[1:-1]
    amp = np.convolve(np.pad(amp, len(j) // 2, mode="edge"), j / j.sum(), "valid")[:n]
    for k in notas[1:]:  # troca de arco ou golpe de língua
        amp *= 1 - cfg["corte"] * (.25 if k.get("liga") else 1) * np.exp(-((t - k["t0"]) / .016) ** 2)
    at = cfg["ataque"] * (1.35 - .7 * notas[0]["forca"])
    amp *= np.sin(np.pi / 2 * np.clip((t - ini) / at, 0, 1)) ** 1.5
    so = notas[-1].get("solta", cfg["solta"])
    amp *= np.where(t < fim, 1, np.cos(np.pi / 2 * np.clip((t - fim) / so, 0, 1)) ** 2)
    fase = 2 * np.pi * np.cumsum(cfg["vib_hz"] * (1 + .05 * _lento(rng, n, 1.5))) / CR + rng.uniform(0, 6)
    onda = np.sin(fase)
    cents = cfg["vib_cents"] * vib * onda * (1 + .15 * _lento(rng, n, 2)) + cfg["deriva"] * _lento(rng, n, 1.2)
    cents -= cfg["escorrega"] * np.exp(-(t - ini) / .03)
    for k in notas:
        if "curva" in k:
            q = np.array(k["curva"], float)
            cents += np.interp(t, q[:, 0], q[:, 1])
            aspero += np.interp(t, q[:, 0], np.abs(q[:, 1])) / 260
        if "desafina" in k:  # {t: começo, cents: queda até o fim da nota}
            q = k["desafina"]
            u = np.clip((t - q["t"]) / max(k["t1"] - q["t"], .02), 0, 1)
            cents += q["cents"] * u ** 1.15
            aspero += u
            amp *= 1 + .25 * u
    amp *= 1 + .05 * _lento(rng, n, 5) + cfg["vib_amp"] * vib * onda
    return t, hz(m + cents / 100), np.clip(amp, 0, None), vib, arranque, aspero


def _harmonicos(fr, amp, n, tabela, rng, brilho, desvio, tremor):
    """Soma de parciais. tabela(k, f0) dá o ganho; brilho: quanto a força abre os agudos."""
    ta = np.arange(n) * CR / SR
    xc = np.arange(len(fr))
    f = np.interp(ta, xc, fr) * (1 + tremor * ruido(rng, n, 25, 220))
    fase = 2 * np.pi * np.cumsum(f) / SR + rng.uniform(0, 6)
    y = np.zeros(n)
    for k in range(1, int(min(70, 11500 / np.median(fr))) + 1):
        g = tabela(k, fr)
        if not np.any(g):
            break
        g = g * np.clip(amp, 1e-6, None) ** (1 + brilho * min(1, np.log2(k) / 4))
        g = g * (1 + desvio * _lento(rng, len(fr), 5)) * (k * fr < 15000)
        y += np.interp(ta, xc, g) * np.sin(k * fase)
    return y, fase, np.interp(ta, xc, amp)


ARCO = dict(passa=.022, incha=.22, vib_min=.24, vib_atraso=.16, vib_hz=5.7, vib_cents=17, vib_amp=.05, deriva=2.5,
            escorrega=18, liga_ms=45, corte=.42, ataque=.075, solta=.10)
CORDA_ARCO = {
    "violino": dict(ARCO, corpo="violino", corte_fonte=5200, chiado=.050),
    "viola": dict(ARCO, corpo="viola", corte_fonte=3900, chiado=.045, vib_hz=5.4, vib_cents=14),
    "cello": dict(ARCO, corpo="cello", corte_fonte=2900, chiado=.045, vib_hz=5.2, vib_cents=14, ataque=.09),
}


def arco(inst, notas, rng):
    c = CORDA_ARCO[inst]
    _, fr, amp, _, arr, asp = curvas(notas, c, rng, .5)
    n = int(len(fr) * SR / CR)
    beta = rng.uniform(.10, .13)

    def tab(k, f0):
        return (1 / k) / (1 + (k * f0 / c["corte_fonte"]) ** 2) ** .5 * (.45 + .55 * abs(np.sin(np.pi * k * beta)) ** .5)
    y, fase, a = _harmonicos(fr, amp, n, tab, rng, .55, .10, .0012)
    # a crina agarra e solta uma vez por ciclo: o chiado vem em pulsos, não contínuo
    ciclo = (fase / (2 * np.pi)) % 1
    x, xc = np.arange(n), np.arange(len(fr)) * SR / CR
    extra = 1 + 3.5 * np.interp(x, xc, arr) + 9 * np.interp(x, xc, asp)
    y += ruido(rng, n, 700, 6500) * a ** .8 * (.35 + 1.3 * ciclo ** 3) * c["chiado"] * extra
    return com_corpo(y, c["corpo"]) * .34


SOPRO = dict(passa=.022, incha=.16, vib_min=.30, vib_atraso=.18, vib_hz=5.0, vib_cents=7, vib_amp=.11, deriva=2.0,
             escorrega=22, liga_ms=24, corte=.55, ataque=.045, solta=.075)
_FL_GRAVE = [0, -5, -11, -20, -27, -34, -41, -47, -53, -58]
_FL_AGUDO = [0, -13, -23, -33, -43, -52, -60, -66, -72, -78]


def flauta(notas, rng):
    _, fr, amp, _, arr, asp = curvas(notas, SOPRO, rng, .35)
    n = int(len(fr) * SR / CR)

    def tab(k, f0):
        if k > 10:
            return np.zeros_like(f0)
        x = np.clip(np.log2(f0 / 294) / 1.6, 0, 1)
        return 10 ** ((_FL_GRAVE[k - 1] * (1 - x) + _FL_AGUDO[k - 1] * x) / 20)
    y, fase, a = _harmonicos(fr, amp, n, tab, rng, 1.0, .06, .0006)
    x, xc = np.arange(n), np.arange(len(fr)) * SR / CR
    ar, ap = np.interp(x, xc, arr), np.interp(x, xc, asp)
    # ar largo e baixo, mais ar «afinado» pelo tubo (ruído que acompanha a nota)
    y += ruido(rng, n, 1, 45) * np.sin(fase) * a * (.030 + .16 * ar + .3 * ap)
    y += ruido(rng, n, 1, 90) * np.sin(2 * fase) * a * (.018 + .22 * ar + .45 * ap)
    y += ruido(rng, n, 900, 5200, 1) * a ** .7 * (.0085 + .040 * ar + .05 * ap)
    if asp.any():  # a nota quebra: o som pula entre registros
        y += a * ap * .5 * np.sin(1.503 * fase) + a * ap ** 2 * .35 * np.sin(2.97 * fase)
    return y * .22


CLARINETE = dict(SOPRO, vib_cents=3, vib_amp=.02, ataque=.040, escorrega=8, corte=.6, incha=.2)


def clarinete(notas, rng):
    _, fr, amp, _, arr, _ = curvas(notas, CLARINETE, rng, .35)
    n = int(len(fr) * SR / CR)

    def tab(k, f0):
        # tubo fechado: os pares quase somem no grave e voltam acima de ~1,5 kHz (corte dos furos)
        x = np.clip(np.log2(f0 / 200) / 1.6, 0, 1)
        par = 1.0 if k % 2 else 10 ** ((-30 + 15 * x + np.clip((k * f0 - 1300) / 1500, 0, 1) * 13) / 20)
        return par * k ** -.95 / (1 + (k * f0 / 1900) ** 3.2) ** .5
    y, fase, a = _harmonicos(fr, amp, n, tab, rng, .9, .05, .0004)
    ar = np.interp(np.arange(n), np.arange(len(fr)) * SR / CR, arr)
    y += ruido(rng, n, 1, 40) * np.sin(fase) * a * (.012 + .10 * ar)
    y += ruido(rng, n, 800, 4000, 1) * a ** .7 * (.0045 + .02 * ar)
    return y * .22


# ------------------------------------------------------------------ percussão e teclas de metal
def pandeiro(golpe: str, forca: float, rng) -> np.ndarray:
    """golpe: 'grave' (polegar), 'preso' (polegar abafado), 'tapa', 'plat' (só platinelas)."""
    n = int(.5 * SR)
    t = np.arange(n) / SR
    y = np.zeros(n)
    f0 = 92 * rng.uniform(.99, 1.01)
    pele = {"grave": (.9, .13), "preso": (.55, .035), "tapa": (.5, .03), "plat": (.06, .03)}[golpe]
    for r, g in ((1, 1), (1.59, .6), (2.14, .42), (2.30, .3), (2.65, .25), (2.92, .2), (3.6, .15)):
        fm = f0 * r * (1 + .06 * np.exp(-t / .02) * forca)
        y += pele[0] * g * np.sin(2 * np.pi * np.cumsum(fm) / SR + rng.uniform(0, .5)) * np.exp(-t / (pele[1] / r ** .7))
    y += ruido(rng, n, 250, 2200) * np.exp(-t / .007) * {"grave": .10, "preso": .16, "tapa": .5, "plat": .05}[golpe]
    ganho = {"grave": .08, "preso": .10, "tapa": .22, "plat": .22}[golpe]
    for _ in range(5):  # cinco pares de platinelas, cada um bate e quica
        atraso = rng.uniform(0, .010)
        for q in range(3):
            i = int((atraso + q * rng.uniform(.011, .024)) * SR)
            s = np.arange(n - i) / SR
            p = sum(np.sin(2 * np.pi * h * s + rng.uniform(0, 6)) for h in rng.uniform(3900, 10500, 6))
            y[i:] += ganho * .22 * .5 ** q * p * np.exp(-s / rng.uniform(.018, .045)) * np.clip(s / .0006, 0, 1)
    y *= np.clip(t / .0008, 0, 1) * (1 - np.clip((t - .45) / .05, 0, 1))
    return y * .17 * forca ** 1.3


def celesta(f0, dur, forca, rng):
    """Barra de metal com martelo de feltro: modos 1, 2.756, 5.404 e o tubo reforçando a fundamental."""
    n = int(1.8 * SR)
    t = np.arange(n) / SR
    y = np.sin(2 * np.pi * f0 * t) * np.exp(-t / .55)
    y += .22 * forca * np.sin(2 * np.pi * 2.756 * f0 * t + 1) * np.exp(-t / .16)
    y += .06 * forca * np.sin(2 * np.pi * 5.404 * f0 * t + 2) * np.exp(-t / .05) * (5.4 * f0 < 14000)
    y += .10 * np.sin(2 * np.pi * 2.0 * f0 * t) * np.exp(-t / .25)
    y += ruido(rng, n, 500, 2500) * np.exp(-t / .004) * .06
    y *= np.clip(t / .0015, 0, 1) * np.exp(-np.clip(t - max(dur, .5), 0, None) / .12) * np.clip((1.8 - t) / .03, 0, 1)
    return y * .10 * forca ** 1.2


# ------------------------------------------------------------------ percussão, vibrafone, metais, videogame e guitarra ligada
def _modos(n, lista, rng, solto=.008):
    """lista: (Hz, tempo de queda em s, ganho)."""
    t = np.arange(n) / SR
    return sum(g * (1 + .1 * rng.standard_normal()) * np.sin(2 * np.pi * f * (1 + solto * rng.standard_normal()) * t) * np.exp(-t / d) for f, d, g in lista)


def _pontas(y, sai=.02):
    a, b = 16, min(int(sai * SR), len(y) // 2)
    y[:a] *= np.linspace(0, 1, a)
    y[len(y) - b:] *= .5 + .5 * np.cos(np.linspace(0, np.pi, b))
    return y


def _tambor(n, f0, queda, desce, rng):
    """Pele: o tom cai logo depois da batida; a saturação cria os harmônicos que um celular consegue tocar."""
    t = np.arange(n) / SR
    y = 0
    for r_, g in ((1, 1), (1.59, .45), (2.14, .28), (2.65, .16)):
        f = f0 * r_ * (1 + desce * np.exp(-t / .022))
        y = y + g * np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / (queda / r_ ** .8))
    return np.tanh(1.9 * y) * .62


def percussao(inst, golpe, forca, rng):
    q = rng.uniform(.97, 1.03)
    if inst == "surdo":
        n = int((.6 if golpe == "solto" else .16) * SR)
        y = _tambor(n, 66 * q, .24 if golpe == "solto" else .045, .22, rng) + .10 * ruido(rng, n, 150, 1500) * np.exp(-np.arange(n) / SR / .008)
        y *= .55
    elif inst == "bumbo":
        n = int(.32 * SR)
        y = _tambor(n, 58 * q, .11, 1.3, rng) + .16 * ruido(rng, n, 900, 5000) * np.exp(-np.arange(n) / SR / .003)
        y *= .5
    elif inst == "tom":
        n = int(.4 * SR)
        y = _tambor(n, {"alto": 175, "medio": 130, "baixo": 92}[golpe] * q, .12, .35, rng) * .45
    elif inst == "tamborim":
        n = int(.14 * SR)
        t = np.arange(n) / SR
        y = _modos(n, [(640 * q, .022, 1), (1010 * q, .018, .8), (1530 * q, .012, .6), (2300 * q, .008, .45), (3700 * q, .005, .3)], rng) * .22
        y += ruido(rng, n, 2200, 12000) * np.exp(-t / .004) * .16
    elif inst == "ganza":
        n = int(.12 * SR)
        t = np.arange(n) / SR
        d = {"vai": .020, "volta": .012, "longo": .034}[golpe]
        y = ruido(rng, n, 5200, 14500, 3) * np.sin(np.pi * np.clip(t / (d * 2.6), 0, 1)) ** 1.6 * (.75 + .25 * ruido(rng, n, 40, 400)) * .11
    elif inst == "escova":
        if golpe == "gira":      # a escova rodando na pele: sopro que incha e cede
            n = int(.42 * SR)
            u = np.arange(n) / n
            y = ruido(rng, n, 1700, 10500, 1) * np.sin(np.pi * u ** .8) ** 1.5 * (.8 + .25 * ruido(rng, n, 12, 90)) * .034
        else:
            n = int(.26 * SR)
            t = np.arange(n) / SR
            y = _modos(n, [(196 * q, .035, .7), (331 * q, .028, .5), (520 * q, .015, .3)], rng) * .10
            y += ruido(rng, n, 1500, 12500, 1) * (np.exp(-t / .030) + .35 * np.exp(-t / .085)) * np.clip(t / .0025, 0, 1) * .085
    elif inst == "caixa":
        n = int(.3 * SR)
        t = np.arange(n) / SR
        y = _modos(n, [(188 * q, .060, 1), (328 * q, .040, .7), (512 * q, .022, .4)], rng) * .20
        y += ruido(rng, n, 1300, 13000, 1) * (np.exp(-t / .018) * .8 + np.exp(-t / .075) * .55) * .17
    elif inst == "prato":
        n = int((1.7 if golpe == "conduz" else .09 if golpe == "fecha" else 2.2) * SR)
        t = np.arange(n) / SR
        y = np.zeros(n)
        for f in np.geomspace(620, 13500, 46) * rng.uniform(.97, 1.03, 46):
            y += rng.uniform(.4, 1) * np.sin(2 * np.pi * f * t + rng.uniform(0, 6)) * np.exp(-t / (1.1 * (1500 / max(f, 1500)) ** .5))
        y = y * .010 + ruido(rng, n, 5500, 15000) * np.exp(-t / .16) * .03
        if golpe == "conduz":
            y += _modos(n, [(3150, .05, .5), (4720, .035, .4)], rng) * .05
        elif golpe == "fecha":
            y = ruido(rng, n, 6500, 14500, 2) * np.exp(-t / .016) * .085
        else:
            y = (y * 1.6 + ruido(rng, n, 2500, 14500) * np.exp(-t / .5) * .05) * np.clip(t / .004, 0, 1)
    elif inst == "estalo":       # três pessoas estalam quase juntas
        n = int(.09 * SR)
        t = np.arange(n) / SR
        y = np.zeros(n)
        for _ in range(3):
            i = int(rng.uniform(0, .007) * SR)
            f = rng.uniform(1650, 2500)
            z = _modos(n, [(f, .0065, 1), (f * 1.62, .004, .7), (f * 2.7, .003, .6), (f * .52, .007, .35)], rng, .03) + .5 * ruido(rng, n, 1500, 11000) * np.exp(-t / .0025)
            y[i:] += z[:n - i] * rng.uniform(.6, 1)
        y *= .17
    else:
        raise KeyError(inst)
    return _pontas(y) * forca ** 1.3


def raspa(rng, dur=.24):
    """A palheta corre pela corda enrolada: um chiado cheio de dentes, que desce e trava."""
    n = int(dur * SR)
    u = np.arange(n) / n
    f = 2600 * (1 - .62 * u ** .7)
    dente = (np.cumsum(f / 11) / SR) % 1
    y = (ruido(rng, n, 1200, 9000, 1) * (1 - dente) ** 2 + .5 * np.sin(2 * np.pi * np.cumsum(f) / SR) * (1 - dente)) * np.sin(np.pi * u ** .6) ** .6
    return _pontas(y, .008) * .11


def vibrafone(f0, dur, forca, rng):
    """Lâmina de alumínio afinada em 1 : 4 : 10, tubo com hélice girando e feltro que abafa no fim da nota."""
    q = 2.4 * (330 / max(f0, 200)) ** .5
    n = int(min(dur + .5, 4.5) * SR)
    t = np.arange(n) / SR
    helice = 1 - .30 * (.5 + .5 * np.sin(2 * np.pi * 5.1 * t + rng.uniform(0, 6))) * np.clip(t / .15, 0, 1)
    y = np.sin(2 * np.pi * f0 * t) * np.exp(-t / q) * helice
    y += (.10 + .26 * forca) * np.sin(2 * np.pi * 4.0 * f0 * t + 1) * np.exp(-t / (q * .16))
    y += (.03 + .16 * forca) * np.sin(2 * np.pi * 10.1 * f0 * t + 2) * np.exp(-t / .055) * (10.1 * f0 < 17000)
    y += ruido(rng, n, 900, 6500) * np.exp(-t / .004) * (.03 + .10 * forca)
    y *= np.exp(-np.clip(t - dur, 0, None) / .07)
    return _pontas(y, .03) * .13 * forca ** 1.15


METAL = dict(passa=.020, incha=.14, vib_min=.34, vib_atraso=.22, vib_hz=5.3, vib_cents=9, vib_amp=.05, deriva=2.5, escorrega=45, liga_ms=20,
             corte=.55, ataque=.032, solta=.055)


def metal_surdina(inst, notas, rng):
    """Trompete ou trombone com surdina: o miolo grave some e sobra um bico entre 1,5 e 3 kHz. `wah` abre e fecha a mão."""
    _, fr, amp, _, arr, _ = curvas(notas, METAL, rng, .3)
    n = int(len(fr) * SR / CR)
    tc = np.arange(len(fr)) / CR + notas[0]["t0"]
    abre = np.full(len(fr), .75)
    for k in notas:
        if "wah" in k:
            u = np.clip((tc - k["t0"]) / max(k["t1"] - k["t0"], .05), 0, 1)
            abre = np.where((tc >= k["t0"]) & (tc < k["t1"]), .08 + .92 * np.sin(np.pi * u ** .75) ** 1.1, abre)
    abre = np.convolve(np.pad(abre, 15, mode="edge"), np.ones(31) / 31, "valid")
    base = 1.0 if inst == "trompete" else .62

    def tab(k, f0):
        f = k * f0
        c1, c2 = base * (520 + 900 * abre), base * (1500 + 1500 * abre)
        form = .10 + 1.0 * np.exp(-(np.log2(f / c1) / .55) ** 2) + (.30 + .9 * abre) * np.exp(-(np.log2(f / c2) / .5) ** 2)
        return form * k ** -.55 / (1 + (f / 7500) ** 2)
    y, fase, a = _harmonicos(fr, amp, n, tab, rng, 1.3, .07, .0009)
    ar = np.interp(np.arange(n), np.arange(len(fr)) * SR / CR, arr)
    y += ruido(rng, n, 1500, 9500, 1) * a * (.012 + .07 * ar)
    return y * .30


def assobio(notas, rng):
    """Assobio de gente: quase só a fundamental, com sopro afinado em volta e escorregão entre as notas."""
    cfg = dict(SOPRO, passa=.055, escorrega=90, vib_hz=5.6, vib_cents=26, vib_amp=.10, deriva=5, ataque=.05, corte=.25, vib_min=.22)
    _, fr, amp, _, arr, _ = curvas(notas, cfg, rng, .3)
    n = int(len(fr) * SR / CR)

    def tab(k, f0):
        return np.full_like(f0, {1: 1, 2: .045, 3: .016}.get(k, 0))
    y, fase, a = _harmonicos(fr, amp, n, tab, rng, .8, .05, .0010)
    ar = np.interp(np.arange(n), np.arange(len(fr)) * SR / CR, arr)
    y += ruido(rng, n, 1, 120) * np.sin(fase) * a * (.05 + .15 * ar)
    y += ruido(rng, n, 2500, 11000, 1) * a * (.012 + .03 * ar)
    return y * .20


# ------------------------------------------------------------------ console de 8 bits
QUADRO = 60.0      # o chip só muda volume e altura 60 vezes por segundo
_ESCADA = np.concatenate([np.arange(15, -1, -1), np.arange(0, 16)]) / 7.5 - 1
_TRI = [(k, 2 * np.abs(c) / 32 * np.sinc(k / 32), np.angle(c)) for k, c in ((k, np.fft.fft(np.tile(_ESCADA, 8))[(k * 8) % 256] / 8) for k in range(1, 100))]
_TRI = [(k, a, p) for k, a, p in _TRI if a > .002]


def chip(voz, nota, dur, forca, rng, op):
    """voz: pulso (op duty) ou triangulo. arp: semitons trocados a cada quadro; vib; desliza: semitons até o fim;
    cai: quadros até o volume pousar em `fica` (0 a 1)."""
    m0 = midi(nota)
    n = max(64, int(dur * SR))
    q = np.minimum((np.arange(n) / SR * QUADRO).astype(int), int(dur * QUADRO))
    qs = np.arange(q[-1] + 1)
    m = np.full(len(qs), m0, float)
    if op.get("arp"):
        a = np.array(op["arp"], float)
        m += a[(qs // op.get("arp_q", 1)) % len(a)]
    if op.get("vib"):
        m += op["vib"] * np.sin(2 * np.pi * 6.2 * qs / QUADRO) * (qs > op.get("vib_q", 12))
    if op.get("desliza"):
        m += op["desliza"] * (qs / max(1, len(qs) - 1)) ** 1.3
    f = hz(m)[q]
    fase = 2 * np.pi * np.cumsum(f) / SR
    y = np.zeros(n)
    fmin = f.min()
    if voz == "triangulo":
        for k, a, p in _TRI:
            if k * fmin < 15000:
                y += a * np.sin(k * fase + p) * (k * f < 15000)
        y *= 1.25
        vol = np.ones(len(qs))
    else:
        d = op.get("duty", .5)
        for k in range(1, int(15000 / fmin) + 1):
            a = 2 / (np.pi * k) * np.sin(np.pi * k * d)
            if abs(a) > 1e-4:
                y += a * np.cos(k * fase) * (k * f < 15000)
        fica = op.get("fica", .55)
        vol = np.round(15 * forca * (fica + (1 - fica) * np.exp(-qs / op.get("cai", 7)))) / 15
        if op.get("some"):       # apaga em degraus até o fim da nota
            vol = np.round(vol * 15 * (1 - qs / len(qs)) ** .8) / 15
    v = np.convolve(np.pad(vol[q], 24, mode="edge"), np.ones(49) / 49, "valid")
    y *= v
    k = min(48, n // 4)      # 1 ms nas pontas: o degrau do chip sem o estalo digital
    y[:k] *= np.linspace(0, 1, k)
    y[n - k:] *= np.linspace(1, 0, k)
    return y * (.20 if voz == "triangulo" else .16) * (forca if voz == "triangulo" else 1)


def chip_ruido(golpe, forca, rng):
    dur, taxa0, taxa1, cai = {"bumbo": (.11, 2600, 900, .030), "caixa": (.16, 21000, 15000, .045), "chimbal": (.04, 44000, 44000, .012), "aberto": (.13, 44000, 40000, .05),
                              "baque": (.38, 9000, 1500, .11), "onda": (.55, 30000, 7000, .22)}[golpe]
    n = int(dur * SR)
    t = np.arange(n) / SR
    passo = np.cumsum(np.geomspace(taxa0, taxa1, n)) / SR
    y = rng.choice([-1., 1.], int(passo[-1]) + 2)[passo.astype(int)]
    v = np.exp(-t / cai) if golpe != "onda" else np.sin(np.pi * t / dur) ** 1.5
    v = np.round(15 * v[(t * QUADRO * 4).astype(int) * SR // int(QUADRO * 4)]) / 15
    y = y * v * .30
    if golpe in ("bumbo", "baque"):
        f = np.geomspace(260, 48, n)
        y = y * .45 + np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * .0 + np.arcsin(np.sin(2 * np.pi * np.cumsum(f) / SR)) * .42 * np.exp(-t / (cai * 2))
    y = np.convolve(y, [.25, .5, .25], "same")
    return _pontas(y, .004) * forca


# ------------------------------------------------------------------ guitarra ligada no amplificador
def mola(semente=3, dur=1.5):
    """Reverberação de mola: cada volta chega com o grave antes do agudo, e por isso «pinga»."""
    n = 1 << 17
    f = np.fft.rfftfreq(n, 1 / SR)
    rng = np.random.default_rng(semente)
    out = []
    for lado in range(2):
        H = np.zeros(len(f), complex)
        for t0, fc in ((.0331 + .0012 * lado, 4300), (.0412 - .0011 * lado, 3700)):
            for k in range(1, 26):
                atraso = t0 * k * (1 + .55 * np.minimum(f / fc, 1.25) ** 2)
                H += (.80 ** k) * rng.choice([1, -1]) * np.exp(-2j * np.pi * f * atraso)
        H *= 1 / np.sqrt(1 + (180 / np.maximum(f, 1)) ** 4) / np.sqrt(1 + (f / 4800) ** 8)
        h = np.fft.irfft(H, n)[:int(dur * SR)]
        out.append(h * np.clip((len(h) - np.arange(len(h))) / 4800, 0, 1))
    h = np.stack(out)
    return h / np.sqrt((h ** 2).sum(1).mean())


def amplificador(y, ganho=2.2, trem_hz=6.4, trem=.0, inicio=0.0, pico=None, a=0):
    """Uma janela de um som maior diz o pico dele inteiro e a amostra `a` em que ela começa."""
    p = (np.abs(y).max() if pico is None else pico) + 1e-9
    y = np.tanh(ganho * y / p) / np.tanh(ganho) * p
    if trem:
        t = np.arange(a, a + len(y)) / SR + inicio
        y = y * (1 - trem * (.5 + .5 * np.tanh(2.2 * np.sin(2 * np.pi * trem_hz * t))))
    return y


def mergulha(y, semitons, dur):
    """A alavanca solta as cordas: a altura cai `semitons` ao longo da nota."""
    n = min(len(y), int(dur * SR))
    raz = 2 ** (semitons / 12 * np.clip(np.arange(n) / n, 0, 1) ** 1.4)
    return _pontas(np.interp(np.cumsum(raz), np.arange(len(y)), y, right=0), .05)

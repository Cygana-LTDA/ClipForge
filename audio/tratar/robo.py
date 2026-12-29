"""Toque de robô numa voz gravada, só com numpy (docs/index.html#audio). Quem lê e grava o arquivo é audio/tratar/voz.py; o corte de um bloco também o usa (audio/editar/corte.py).
A voz original continua por baixo, para as palavras ficarem claras. O robô é a mesma fala com a altura presa numa nota só (a fase é zerada a cada
período), mais dois ecos de milissegundos, como som que sai de uma caixa de metal. O volume e a duração não mudam: legenda e boca seguem valendo.
dose vai de 0 (a voz como veio) a 1 (quase só robô) e é escolha de cada história."""
import numpy as np

SR = 48000
ECO = ((.0031, .30), (.0073, .22))      # segundos e força: curtos demais para soar como eco, soam como metal


def _rms(x):
    return float(np.sqrt((x ** 2).mean())) + 1e-9


def altura(x):
    """A altura mediana da voz, em Hz; 120 quando não há trecho com nota clara."""
    n, achadas = SR // 20, []
    a, b = SR // 260, SR // 70
    for i in range(0, len(x) - n, n):
        q = x[i:i + n] - x[i:i + n].mean()
        if _rms(q) < .03:
            continue
        r = np.fft.irfft(np.abs(np.fft.rfft(q, 2 * n)) ** 2)[:n]
        k = a + int(np.argmax(r[a:b]))
        if r[k] > .45 * r[0]:
            achadas.append(SR / k)
    return float(np.median(achadas)) if achadas else 120.


def _uma_nota(x, hz):
    passo, n = int(round(SR / hz)), 1536
    w, y, X = np.hanning(n), np.zeros(len(x) + 2 * n), np.pad(x, (n // 2, 2 * n))
    for a in range(0, len(x), passo):
        y[a:a + n] += np.roll(np.fft.irfft(np.abs(np.fft.rfft(X[a:a + n] * w)), n), n // 2) * w
    return y[n // 2:n // 2 + len(x)]


def robo(x, dose, hz=None):
    """x é mono, em 48 kHz. Devolve o mesmo número de amostras, com a mesma força. hz = a nota em que a voz fica presa; sem ela, a altura da própria voz."""
    if not 0 <= dose <= 1:
        raise ValueError(f'dose vai de 0 a 1, e veio {dose}')
    x = np.asarray(x, float)
    if not dose or not len(x):
        return x.copy()
    r = _uma_nota(x, hz or altura(x))
    y = x * (1 - .65 * dose) + r * (_rms(x) / _rms(r)) * dose
    for s, g in ECO:
        k = int(s * SR)
        y = y + np.concatenate([np.zeros(k), y])[:len(y)] * g * min(1, dose * 1.6)
    # um pouco mais de brilho acima de 2,2 kHz, para o robô não abafar as consoantes, e nada abaixo de 80 Hz
    n = 1 << int(np.ceil(np.log2(len(y))))
    f = np.fft.rfftfreq(n, 1 / SR)
    ganho = 10 ** (np.clip((f - 2200) / 2500, 0, 1) * 3.5 * min(1, dose * 2) / 20) / np.sqrt(1 + (80 / np.maximum(f, 1)) ** 6)
    y = np.fft.irfft(np.fft.rfft(y, n) * ganho, n)[:len(y)]
    return y * (_rms(x) / _rms(y))

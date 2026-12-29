"""O que os dois motores de música usam: os marcos do vídeo, o encaixe dos blocos, a mesa de som e os processos paralelos.

Fica num arquivo próprio para nenhum motor importar o outro: partitura.py escolhe quem toca, e continuo.py não sabe dela."""
import itertools
import math
import multiprocessing
import os
import threading
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from functools import lru_cache

import numpy as np

from audio.base import sinal as B
from audio.base.erros import Erro
from audio.base.fita import Fita, Limitador, janelas, maior, passo, pico_real, potencia, volume
from audio.compor import instrumentos as S

SR = B.SR


def quadro(t):
    """O desenho anda a 12 poses por segundo num vídeo de 30 quadros: a ação pedida em t aparece aqui."""
    return math.ceil(2.5 * math.ceil(12 * t - 1e-6) - 1e-6) / 30


def seg(T, m) -> float:
    """O segundo do vídeo de um marco da partitura."""
    if "fim_video" in m:
        return T.dur + m["fim_video"]
    if "fala" in m:
        f = T.fala(m["fala"])
        t = f["ini"] + f["dur"] + m["fim"] if "fim" in m else f["ini"] + f["dur"] * m.get("parte", 0) + m.get("em", 0)
    else:
        t = T.plano(m["plano"])["ini"] + m.get("em", 0)
    if "teto" in m:
        t = min(t, seg(T, m["teto"]))
    return quadro(t) if m.get("quadro") else t


def entre(T, t):
    """(começo, fim) de um trecho, conferidos: um plano que encolheu demais pode deixar um marco depois do outro."""
    de, ate = seg(T, t["de"]), seg(T, t["ate"])
    if ate - de < .02:
        raise Erro(f"a música não cabe: o trecho {t['id']!r} começaria em {de:.2f} s e acabaria em {ate:.2f} s. Alongue esse plano ou mude o marco na partitura")
    return de, ate


def escolhe(blocos, dt, alvo, faixa):
    """Quantas vezes entra cada bloco elástico para o andamento ficar perto do alvo e dentro da faixa."""
    if "se" in blocos[0]:
        blocos = next(b["blocos"] for b in blocos if dt >= b["se"])
    opcoes = [range(b.get("min", 1), b.get("max", 1) + 1) for b in blocos]
    melhor = None
    for q in itertools.product(*opcoes):
        fila = []
        for b, n in zip(blocos, q):
            fila += b["cauda"][len(b["cauda"]) - n:] if "cauda" in b else [b] * n
        r = dt / sum(b["tam"] for b in fila)
        custo = abs(np.log(r / alvo)) + (10 if not faixa[0] <= r <= faixa[1] else 0)
        if melhor is None or custo < melhor[0]:
            melhor = (custo, fila, r)
    return melhor[1], melhor[2]


def balanca(e, fase, razao):
    """Atrasa a segunda metade de cada batida: razao .5 = reto, .67 = tercina."""
    b, r = divmod(e - fase, 2)
    return fase + 2 * b + (r * razao / .5 if r < 1 else 2 * razao + (r - 1) * (2 - 2 * razao))


def frases(ks):
    """Junta notas vizinhas de um instrumento melódico: fase, arco e sopro continuam entre elas."""
    fila = []
    for k in ks:
        k = dict(k, m=S.midi(k["nota"]))
        if fila and k["t0"] - fila[-1][-1]["t1"] < .045:
            fila[-1][-1]["t1"] = k["t0"]
            fila[-1].append(k)
        else:
            fila.append([k])
    for fr in fila:
        fr[:] = [k for k in fr if k["t1"] - k["t0"] > .015]
    return [f for f in fila if f]


class Faixa:
    """Um instrumento tocado, guardado em disco, com os ganhos por aplicar: curvas(i, j) no tempo do vídeo, na ordem em que entram."""

    def __init__(s, fita, ganho, *curvas):
        s.fita, s.ganho, s.curvas = fita, ganho, list(curvas)

    def le(s, i, j):
        x = s.fita.le(i, j) * s.ganho
        for c in s.curvas:
            x = x * c(i, j)
        return x


curva = lru_cache(maxsize=1)      # a mesma janela é pedida por um instrumento depois do outro


def soma(faixas):
    """le(i, j) da soma, sempre na mesma ordem: a soma de números de ponto flutuante depende dela."""
    return lambda i, j: sum(v.le(i, j) for v in faixas.values())


def _guarda(a, le, n):
    """O som calculado e posto em disco, para não refazer a cada leitura."""
    f = Fita(a, 2, n, np.float64)
    for i, j, _, _ in janelas(n, passo(n)):
        f.poe(le(i, j), i)
    return f


def _mao(mapa, ganhos, n):
    """Curva de fader: um ganho (dB) por trecho, com passagem suave de 0,24 s."""
    k = np.hanning(int(.24 * SR) + 2)[1:-1]
    cai = [(int(a["ini"] * SR), ganhos.get(a["id"], 0)) for a in mapa]

    def janela(a, b):
        u, v = (0, n) if n <= passo(n) else (max(0, a - SR), min(n, b + SR))
        g = np.zeros(v - u)
        antes = max((q for q, (i, _) in enumerate(cai) if i <= u), default=0)      # o que veio antes é coberto por este
        for i, db in cai[antes:]:
            g[max(0, i - u):] = db
        m = 1 << int(np.ceil(np.log2(v - u + 2 * len(k))))
        y = np.fft.irfft(np.fft.rfft(np.pad(g, len(k) // 2, mode="edge"), m) * np.fft.rfft(k / k.sum(), m), m)[len(k) - 1:][:v - u]
        return 10 ** (y[a - u:b - u] / 20)
    return curva(janela)


def realca(faixas, mapa, canta, n, pasta, lo=2.5, hi=6.5, sobe=9):
    """Quem canta o tema fica de `lo` a `hi` dB acima do acompanhamento, com quaisquer tempos; o fader sobe no máximo `sobe`."""
    por, p = {}, passo(n)
    q = lambda le, i, j: 10 * np.log10(potencia(le, i, j, p) + 1e-12)
    with _guarda(os.path.join(pasta, "soma-1"), soma(faixas), n) as tudo:
        for a in mapa:
            if a["id"] in canta:
                i, j = int(a["ini"] * SR), min(n, int(a["fim"] * SR))
                m = soma({k: faixas[k] for k in canta[a["id"]]})
                d = q(m, i, j) - q(lambda u, v: tudo.le(u, v) - m(u, v), i, j)
                por[a["id"]] = float(np.clip(np.clip(d, lo, hi) - d, -6, sobe))
    os.remove(tudo.arquivo)
    for k in {i for v in canta.values() for i in v}:
        faixas[k].curvas.append(_mao(mapa, {t: g for t, g in por.items() if k in canta[t]}, n))


def automacao(le, n, mapa):
    """Aproxima 40% o volume de cada trecho da média, para a noite não sumir no celular."""
    p, por = passo(n), {}
    geral = volume(le, n, p)
    for a in mapa:
        i, j = int(a["ini"] * SR), min(n, int(a["fim"] * SR))

        def com_silencio(u, v):
            x = le(i + min(u, j - i), i + min(v, j - i))
            return np.pad(x, ((0, 0), (0, v - u - x.shape[1])))
        L = volume(com_silencio, j - i + SR // 2, p)
        por[a["id"]] = a["ganho_db"] = round(float(np.clip(-.4 * (L - geral), -3, 4)), 1)
    return _mao(mapa, por, n)


def eq(x, lado, ar):
    """Tira o grave inútil, abre `lado` dB entre 1 e 4 kHz para a voz e devolve `ar` dB acima de ~5 kHz."""
    return B.filtra(x, lambda n: _curva_eq(n, lado, ar))


@lru_cache(maxsize=1)      # na orquestra, a mesma para todos os instrumentos
def _curva_eq(n, lado, ar):
    f = np.fft.rfftfreq(n, 1 / SR)
    o = np.log2(np.maximum(f, 1) / 2100)
    g = 10 ** (-lado * np.exp(-(o / .95) ** 2) / 20) / np.sqrt(1 + (34 / np.maximum(f, 1)) ** 6)
    g *= 10 ** (ar / 20 / (1 + (5000 / np.maximum(f, 1)) ** 4))
    g.flags.writeable = False
    return g


@contextmanager
def acaba(faixas, mapa, n, pasta, alvo, teto_db, voltas, folga, margem):
    """A soma das faixas no volume pedido: o limitador tira um pouco, e as voltas repõem. Devolve le(i, j) da música e as medidas."""
    p = passo(n)
    with _guarda(os.path.join(pasta, "soma-2"), soma(faixas), n) as x:
        mao = automacao(x.le, n, mapa)
    os.remove(x.arquivo)
    for f in faixas.values():
        f.curvas.append(mao)
    with _guarda(os.path.join(pasta, "soma-3"), soma(faixas), n) as x:
        teto = 10 ** (teto_db / 20)
        ganho = 10 ** ((alvo - volume(x.le, n, p)) / 20)
        limita = Limitador(x.le, n, p)
        for _ in range(voltas):
            mix = limita(ganho, teto * folga, release=.09)
            alto = volume(mix, n, p)
            ganho *= 10 ** ((alvo - alto) / 20)
        tp = pico_real(mix, n, p)
        if tp > teto * margem:
            cheia, baixa = mix, teto * margem / tp
            mix = lambda i, j: cheia(i, j) * baixa
            alto, tp = volume(mix, n, p), pico_real(mix, n, p)
        reduz = 20 * np.log10(maior(x.le, n, p) * ganho / maior(mix, n, p))
        for f in faixas.values():
            f.curvas.append(lambda i, j: ganho)
        yield mix, dict(lufs=round(alto, 2), pico_real_db=round(20 * np.log10(tp), 2), limitador_max_db=round(float(max(0, reduz)), 1), trechos=mapa)


def _com_o_pai():
    """O processo acaba junto com quem o criou, como os que desenham o vídeo: morto o principal, ele seguiria tocando com a memória presa."""
    pai = multiprocessing.parent_process()
    if pai:
        threading.Thread(target=lambda: (pai.join(), os._exit(1)), daemon=True).start()


def em_processos(f, tarefas, proc):
    if proc <= 1:
        return dict(map(f, tarefas))
    with ProcessPoolExecutor(proc, initializer=_com_o_pai) as ex:
        try:
            return dict(ex.map(f, tarefas))
        except BaseException:      # cancelado: sem isto, a saída esperaria todos os instrumentos que faltam
            filhos = list((ex._processes or {}).values())
            ex.shutdown(wait=False, cancel_futures=True)
            for p in filhos:
                p.terminate()
            for p in filhos:
                p.join(10)      # os arquivos deles precisam estar fechados para a pasta provisória sair
            raise

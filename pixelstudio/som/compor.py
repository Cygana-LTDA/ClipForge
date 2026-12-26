"""Compõe a trilha de um vídeo sobre os tempos dele: o motor por trechos, e o que os dois motores usam em comum.

Uma partitura é só notas (acervo/musicas/). Cada trecho vai de um marco do vídeo a outro, e nada é esticado:
  corta  = andamento fixo, toca até o marco e para onde estiver (as paradas da piada);
  ajusta = escolhe quantos blocos cabem e acerta o andamento dentro da faixa (os encontros);
  livre  = tempo em segundos, para um gesto só.
Trechos ligados por fim «segue» soam juntos; «seco» corta tudo com a sala; «sala» deixa a cauda morrer.
Marcos: {plano, em, teto}, {fala, parte, em} ou {fala, fim}, {fim_video}; com quadro=1, o desenho em que a ação aparece.
A outra forma, som/compor_continuo.py, é uma sala só do começo ao fim, com silêncios marcados: a da orquestra.
"""
import copy
import itertools
import json
import math
import multiprocessing
import os
import re
import shutil
import tempfile
import threading
from concurrent.futures import ProcessPoolExecutor
from contextlib import contextmanager
from functools import lru_cache

import numpy as np

from som import base as B
from som import instrumentos as S
from som.fita import Fita, Limitador, janelas, janelas_de_filtro, maior, passo, pico_real, potencia, so_dentro, volume
from som.pista import Erro

SR = B.SR
ALVO = -16.0      # LUFS da música pronta, antes de ir para baixo da voz
SOPROS = {"flauta": S.flauta, "assobio": S.assobio, "trompete": lambda f, r: S.metal_surdina("trompete", f, r), "trombone": lambda f, r: S.metal_surdina("trombone", f, r)}
PELES = {"surdo", "bumbo", "tom", "tamborim", "ganza", "escova", "caixa", "prato", "estalo", "pandeiro"}
CHIP = {"pulso1", "pulso2", "triangulo", "ruido"}
LIGADA = {"surf": "surf", "surf2": "surf"}      # guitarras de amplificador


# ------------------------------------------------------------------ comum aos dois motores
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
    """O processo acaba junto com quem o criou, como os de motor/render_.py: morto o principal, ele seguiria tocando com a memória presa."""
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


PASTA = "pixelstudio-musica-"


def _limpa_mortas(onde=None):
    """Apaga as pastas provisórias de quem foi morto antes de apagar a sua. O Windows não deixa mudar o nome do arquivo `dono`
    enquanto o processo que o abriu vive; noutro sistema isso não prova nada, e a limpeza não roda."""
    if os.name != "nt":
        return
    onde = onde or tempfile.gettempdir()
    for a in [os.path.join(onde, q) for q in os.listdir(onde) if q.startswith(PASTA)]:
        try:
            os.rename(os.path.join(a, "dono"), os.path.join(a, "sem-dono"))
        except OSError:
            pass      # viva, ainda nascendo, ou já marcada por uma limpeza que não acabou
        if os.path.exists(os.path.join(a, "sem-dono")):
            shutil.rmtree(a, ignore_errors=True)


def motor(part):
    """O módulo que toca esta partitura."""
    from som import compor_continuo
    import sys
    return compor_continuo if part.get("motor") == "continuo" else sys.modules[__name__]


@contextmanager
def composta(part, T, alvo=ALVO, teto_db=-1.5, proc=2, semente=1):
    """(le, n, {instrumento: le}, medidas e trechos), com le(i, j) dando as amostras i a j. O som mora numa pasta provisória, que some no fim.
    A mesma partitura com os mesmos tempos dá sempre o mesmo som."""
    part = json.loads(json.dumps(part))
    m, n = motor(part), int(round(T.dur * SR))
    ev, mapa, avisos = m.agenda(part, T, semente)
    _limpa_mortas()
    with tempfile.TemporaryDirectory(prefix=PASTA) as pasta, open(os.path.join(pasta, "dono"), "x"):
        precisa, livre = n * 8 * (len(ev) + 8), shutil.disk_usage(pasta).free      # as faixas prontas, duas em obra e as somas
        if livre < precisa:
            raise Erro(f"faltam {(precisa - livre) / 1e9:.1f} GB livres em {os.path.dirname(pasta)} para compor {T.dur:.0f} s de música")
        abertas = []
        try:
            fitas = {}
            for i, a in m.toca_tudo(part, ev, mapa, n, pasta, proc, semente).items():
                fitas[i] = Fita(a)
                abertas.append(fitas[i])
            faixas = m.mesa_de_som(part, fitas, mapa, n, pasta)
            with acaba(faixas, mapa, n, pasta, alvo, teto_db, *m.FIM) as (mix, info):
                yield mix, n, {i: f.le for i, f in faixas.items()}, dict(info, nome=part["nome"], avisos=avisos)
        finally:
            for f in abertas:
                f.f.close()


def compor(part, T, **k):
    """O mesmo que `composta`, já na memória: (música, {instrumento: faixa}, medidas e trechos). Para trechos curtos."""
    with composta(part, T, **k) as (mix, n, faixas, info):
        return mix(0, n), {i: le(0, n) for i, le in faixas.items()}, info


def plano_da_musica(part, T, semente=1):
    """O que o outro som precisa saber, sem gerar nada: trechos, entradas, paradas, acentos e o pulso de cada trecho."""
    part = json.loads(json.dumps(part))
    m = motor(part)
    ev, mapa, avisos = m.agenda(part, T, semente)
    return dict(m.quebras(part, T, mapa), avisos=avisos, notas=sum(map(len, ev.values())))


EM_PORTUGUES = dict(estalo="estalo de dedos", escova="bateria com escovinha", prato="prato", caixa="caixa", bumbo="bumbo", surf="guitarra surf", surf2="guitarra surf", vibrafone="vibrafone",
                    baixo="contrabaixo", contrabaixo="contrabaixo", trompete="trompete com surdina", trombone="trombone com surdina", violino="violino", violinos1="cordas", violinos2="cordas", violas="cordas",
                    cellos="cordas", pizz_violino="pizzicato", pizz_viola="pizzicato", pizz_cello="pizzicato", clarinete="clarinete", harpa="harpa", piano="piano", celesta="celesta",
                    nylon="violão", violao6="violão", violao7="violão", cavaco="cavaquinho", cavaquinho="cavaquinho", flauta="flauta", assobio="assobio", pandeiro="pandeiro", surdo="surdo", tamborim="tamborim",
                    ganza="ganzá", tom="tambor", guitarra="violão cigano", guitarra2="violão cigano", pulso1="videogame", pulso2="videogame", triangulo="videogame", ruido="videogame")
_TONS = "Dó Dó# Ré Mib Mi Fá Fá# Sol Láb Lá Sib Si".split()
_PERFIL = {"maior": [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88], "menor": [6.33, 2.68, 3.52, 5.38, 2.6, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]}      # Krumhansl e Kessler


def tom(notas):
    """O tom de um punhado de notas: a escala cujo perfil mais se parece com o tempo que cada nota soa."""
    h = np.zeros(12)
    for k in notas:
        for q in k["nota"] if isinstance(k["nota"], list) else [k["nota"]]:
            if q[:1] in S.NOMES and q[-1:].isdigit():
                h[S.midi(q) % 12] += min(2, k["t1"] - k["t0"])
    return max((float(np.corrcoef(np.roll(v, i), h)[0, 1]), f"{_TONS[i]} {m}") for m, v in _PERFIL.items() for i in range(12))[1]


def retrato(part, T, semente=1):
    """O que se sabe de uma música sem ouvir: sai das notas e dos tempos do vídeo. É o `medido` da ficha dela."""
    part = json.loads(json.dumps(part))
    m = motor(part)
    ev, mapa, _ = m.agenda(part, T, semente)
    trechos = {}
    for q in m.quebras(part, T, mapa)["trechos"]:
        toca = sorted({EM_PORTUGUES[i] for i, L in ev.items() for k in L if q["ini"] - .05 <= k["t0"] < q["fim"] - .05})
        trechos[q["trecho"]] = [round(q["ini"], 1), round(q["fim"], 1), round(60 / q["pulso_s"]) if q["pulso_s"] else None, toca]
    longos = [b for a, z, b, _ in trechos.values() if b and z - a >= 2]
    texto = json.dumps(part, ensure_ascii=False)
    return dict(duracao_s=round(T.dur, 1), volume_lufs=ALVO, tom=tom([k for L in ev.values() for k in L]), bpm=[min(longos), max(longos)], instrumentos=sorted({EM_PORTUGUES[i] for i in ev}), trechos=trechos,
                presa_a=dict(planos=len(set(re.findall(r'"plano": (\d+)', texto))), falas=sorted(set(re.findall(r'"fala": "(\w+)"', texto)))))


def estica(doc, rng, lo=.7, hi=1.35):
    """Tempos inventados, com cada fala de `lo` a `hi` vezes a duração dela: para provar uma partitura antes de haver voz.
    O plano da fala cresce ou encurta junto, com um piso de 1 s, e tudo depois anda."""
    d = copy.deepcopy(doc)
    anda = 0.0
    for p, o in zip(d["planos"], doc["planos"]):
        cresce = 0.0
        for f, fo in zip(d["falas"], doc["falas"]):
            if o["ini"] - .001 <= fo["ini"] < o["ini"] + o["dur"] - .001:
                f["dur"] = round(fo["dur"] * rng.uniform(lo, hi), 3)
                f["ini"] = round(fo["ini"] + anda, 3)
                cresce += f["dur"] - fo["dur"]
        # o estúdio só deixa plano começar em 1/12 s
        novo = max(1.0, round((o["dur"] + cresce) * 12) / 12)
        p["ini"], p["dur"] = round(o["ini"] + anda, 3), novo
        anda += novo - o["dur"]
    d["dur"] = round(doc["dur"] + anda, 3)
    return d


# ------------------------------------------------------------------ o motor por trechos
def abafa(ev):
    """Corda solta que ficaria a um semitom de uma nota nova e longa é abafada, como faria a mão."""
    novas = [(k["t0"], S.midi(n)) for ks in ev.values() for k in ks if isinstance(k["nota"], list) or k["nota"][0] in S.NOMES
             if k["t1"] - k["t0"] > .2 for n in (k["nota"] if isinstance(k["nota"], list) else [k["nota"]])]
    for inst, ks in ev.items():
        ks = [k for k in ks if k["nota"] != "raspa"]
        if inst in SOPROS or inst == "vibrafone":
            continue
        for k in ks:
            ns = k["nota"] if isinstance(k["nota"], list) else [k["nota"]]
            fim = []
            for n in ns:
                m = S.midi(n)
                cortes = [t + .02 for t, q in novas if k["t0"] + .08 < t < k["t1"] - .06 and abs(m - q) in (1, 13)]
                fim.append(min([k["t1"], *cortes]))
            if len(set(fim)) == 1:
                k["t1"] = fim[0]
            else:
                k["fins"] = fim  # num acorde, só a corda que atrita para antes


def agenda(part, T, semente=1):
    """({instrumento: notas com começo e fim em segundos}, trechos, avisos)."""
    rng = np.random.default_rng([semente, ord(part["letra"])])
    ev, mapa, avisos = {}, [], []
    for t in part["trechos"]:
        de, ate = entre(T, t)
        raz = t.get("balanco", .5)
        if t["modo"] == "ajusta":
            fila, r = escolhe(t["blocos"], ate - de, t["e_s"], t["faixa"])
            lo, hi = t["faixa"]
            if not lo <= r <= hi:
                avisos.append(f"{t['id']}: {r:.3f} s por e, fora de {lo}-{hi}")
        else:
            r = 1.0 if t["modo"] == "livre" else t["e_s"]
            fila, volta = list(t["blocos"]), t.get("volta", 0)
            while t["modo"] == "corta" and sum(b["tam"] for b in fila) * r < ate - de:
                fila += t["blocos"][volta:]
        mapa.append(dict(id=t["id"], o_que=t["o_que"], ini=round(de, 3), fim=round(ate, 3), e_s=round(r, 4), pulso_e=t.get("pulso_e", 2), modo=t["modo"], sai=t["sai"], morre=round(seg(T, t["morre"]), 3) if "morre" in t else None,
                         tom=t.get("tom", ""), efeito=t.get("efeito", ""), canta=t.get("canta", [])))
        pos = 0
        for b in fila:
            for inst, e, d, nota, f, op in b["notas"]:
                if t["modo"] == "livre":
                    t0 = de + e
                    t1 = ate + float(d[3:] or 0) if isinstance(d, str) else t0 + d
                else:
                    t0 = de + balanca(pos + e, 0, raz) * r
                    t1 = ate + float(d[3:] or 0) if isinstance(d, str) else de + balanca(pos + e + d, 0, raz) * r
                if t0 >= ate - .03 or t0 < -.01:
                    continue
                if "de" in op and t0 < seg(T, op["de"]) - .02:
                    continue
                if "ate" in op:
                    lim = seg(T, op["ate"])
                    if t0 >= lim - .03:
                        continue
                    t1 = min(t1, lim)
                if t["sai"] == "sala" or inst in CHIP:
                    t1 = min(t1, ate)
                elif t["sai"] == "seco":
                    t1 = min(t1, ate + .1)
                if t1 <= t0 + .012:
                    continue
                k = {x: y for x, y in op.items() if x not in ("de", "ate", "curva")}
                k.update(t0=t0, t1=t1, forca=f, nota=nota, trecho=len(mapa) - 1, marco=pos + e == 0)
                if op.get("mergulho"):
                    k["desafina"] = {"t": t0 + .02, "cents": -650}
                if "curva" in op:
                    k["curva"] = [[seg(T, m), c] for m, c in op["curva"]]
                ev.setdefault(inst, []).append(k)
            pos += b["tam"]
    abafa({i: [k for k in ks] for i, ks in ev.items() if i not in PELES | CHIP})
    # gente tocando erra pouco, e nunca no primeiro tempo do trecho, que bate no quadro; o console não erra
    for inst, ks in ev.items():
        ks.sort(key=lambda k: k["t0"])
        if inst in CHIP:
            continue
        sig = .0035 if inst in PELES or inst == "baixo" else .006
        for k in ks:
            if not k["marco"]:
                k["t0"] = max(0, k["t0"] + float(np.clip(rng.normal(.002 if inst in SOPROS else 0, sig), -.012, .014)))
            k["forca"] = float(np.clip(k["forca"] * (1 + rng.normal(0, .07)), .06, 1))
    return ev, mapa, avisos


def grupos(mapa):
    """Trechos que soam juntos: [(primeiro, último)]."""
    out, a = [], 0
    for i, m in enumerate(mapa):
        if m["sai"] != "segue":
            out.append((a, i))
            a = i + 1
    return out


def toca(inst, ks, ini, y, semente):
    """Sinal seco de um instrumento num grupo de trechos que começa em `ini`, somado na fita `y`, nota por nota."""
    rng = np.random.default_rng([semente, sum(map(ord, inst)), int(ini * 1000)])

    def soma(x, t):
        i = int(round((t - ini) * SR))
        if i < 0:
            x, i = x[-i:], 0
        y.soma(x, i)
    if inst in SOPROS:
        for fr in frases(ks):
            soma(SOPROS[inst](fr, rng), fr[0]["t0"])
        return
    for k in ks:
        if inst in PELES:
            soma(S.pandeiro(k["nota"], k["forca"], rng) if inst == "pandeiro" else S.percussao(inst, k["nota"], k["forca"], rng), k["t0"])
        elif inst == "ruido":
            soma(S.chip_ruido(k["nota"], k["forca"], rng), k["t0"])
        elif inst in CHIP:
            soma(S.chip("triangulo" if inst == "triangulo" else "pulso", k["nota"], k["t1"] - k["t0"], k["forca"], rng, k), k["t0"])
        elif k["nota"] == "raspa":
            soma(S.raspa(rng, k["t1"] - k["t0"]) * k["forca"], k["t0"])
        else:
            notas = k["nota"] if isinstance(k["nota"], list) else [k["nota"]]
            ms = k.get("rasga", 0)
            pares = list(zip(notas, k.get("fins", [k["t1"]] * len(notas))))
            for i, (nn, t1) in enumerate(pares if ms >= 0 else pares[::-1]):
                at = i * abs(ms) / 1000 * rng.uniform(.85, 1.15)
                f0 = float(S.hz(S.midi(nn) + rng.normal(0, .012)))
                d = max(.03, t1 - k["t0"] - at * .5)
                fo = k["forca"] * rng.uniform(.93, 1) * len(notas) ** -.35
                if inst == "vibrafone":
                    x = S.vibrafone(f0, d, fo, rng)
                else:
                    x = S.corda(LIGADA.get(inst, inst), f0, d, fo, rng, k.get("brilho", 1))
                    if k.get("palheta"):      # tremolo de palheta: a mesma corda ferida muitas vezes
                        x = np.zeros(int((d + .3) * SR))
                        p = np.arange(0, d - .03, k["palheta"])
                        for j, q in enumerate(p):
                            z = S.corda(LIGADA.get(inst, inst), f0, k["palheta"] * 1.1 if j < len(p) - 1 else .2, fo * (.72 + .28 * j / len(p)) * (1 if j % 2 else .9), rng)
                            a = int(q * SR)
                            x[a:a + len(z)] += z[:len(x) - a]
                    if k.get("mergulha"):
                        x = S.mergulha(x, k["mergulha"], d)
                soma(x, k["t0"] + at)


def _timbre(inst, y, pico, ini, a):
    """O que vem depois das notas: a janela que começa na amostra `a` do grupo, com o pico do grupo inteiro."""
    if inst in LIGADA:
        y = S.amplificador(y, 2.4 if inst == "surf" else 1.6, 6.2, .35 if inst == "surf" else .75, ini, pico, a)
    if inst in ("baixo", "surdo", "bumbo", "triangulo"):      # o celular não toca 60 Hz: os harmônicos fazem o ouvido completar a nota
        p = pico + 1e-9
        g = B.filtra(y, lambda n: 1 / (1 + (np.fft.rfftfreq(n, 1 / SR) / 260) ** 4) ** .5)
        h = np.tanh(4.2 * g / p + .5) - np.tanh(.5)
        y = y + p * (.22 if inst == "triangulo" else .50) * B.filtra(h, _harmonicos_do_grave)
    return y


def _harmonicos_do_grave(n):
    f = np.fft.rfftfreq(n, 1 / SR)
    return (f / 190) ** 3 / (1 + (f / 190) ** 3) / (1 + (f / 1500) ** 2)


def _celular(x):
    """Alto-falante de telefone: nada abaixo de 450 Hz nem acima de 3,6 kHz, um pouco esmagado."""
    def g(n):
        f = np.fft.rfftfreq(n, 1 / SR)
        return 1 / np.sqrt(1 + (450 / np.maximum(f, 1)) ** 8) / np.sqrt(1 + (f / 3600) ** 10) * (1 + .9 * np.exp(-(np.log2(np.maximum(f, 1) / 1700) / .5) ** 2))
    y = B.filtra(x.mean(0), g) * 1.5
    return np.stack([y, y])


CAUDA = .9


def _faixa(arg):
    """Um instrumento inteiro: cada grupo de trechos tem a sua sala, para o corte seco cortar a sala também. Devolve o arquivo dele."""
    inst, ks, n, mesa, sala, mapa, semente, pasta = arg
    seca, eco = inst in CHIP, mesa.get("eco") if inst in CHIP else None
    ir = None if seca else B.sala(tuple(mesa["pos"]), sala, (8.4, 6.6, 3.5), difuso=mesa.get("difuso", .26))
    mola = S.mola() if mesa.get("mola") and not seca else None
    # o que a janela precisa ouvir antes dela: o eco, a sala e a mola inteiros, e um resto para os filtros
    folga = 3 * SR + max(3 * int(eco[0] * SR) if eco else 0, *(0 if h is None else h.shape[1] for h in (ir, mola)))
    obra = os.path.join(pasta, inst + "-obra")
    with Fita(obra, 2, n, np.float64) as out:
        for a, b in grupos(mapa):
            meus = [k for k in ks if a <= k["trecho"] <= b]
            if not meus:
                continue
            ini, fim, sai = mapa[a]["ini"], mapa[b]["fim"], mapa[b]["sai"]
            pre = min(ini, .03)
            m = int((fim - ini + pre + CAUDA) * SR)
            onde = int(round((ini - pre) * SR))
            with Fita(obra + "-seco", 1, m, np.float64) as seco:
                toca(inst, meus, ini - pre, seco, semente)
                pico = maior(seco.le, m, passo(n))
                for u, v, i, j in janelas_de_filtro(m, passo(n), folga):
                    s = so_dentro(np.array(_timbre(inst, seco.le(i, j)[0], pico, ini - pre, i)), i, m)
                    if seca:
                        x = mesa["pos"][0]
                        y = np.stack([s * (1 - x) ** .5, s * (1 + x) ** .5])
                        if eco:
                            e = int(eco[0] * SR)
                            for w in (1, 2):
                                y[:, e * w:] += (y[::-1] if w == 1 else y)[:, :-e * w] * eco[1] ** w * .9 if e * w < j - i else 0
                    else:
                        y = B.convolve(s, ir)
                        if mola is not None:
                            y = y + B.convolve(s, mola) * mesa["mola"]
                    y = eq(so_dentro(y, i, m), 1.5, mesa.get("ar", 0))      # antes do corte: um filtro depois dele vazaria para o silêncio
                    t = np.arange(i, j) / SR + ini - pre
                    y *= np.clip((t - ini) / .0015 + 1, 0, 1)      # nada antes da hora, nem o pré-eco do filtro
                    if sai == "seco":
                        y *= np.clip((fim - t) / .007, 0, 1)
                    else:
                        zero = min(fim + CAUDA - .05, mapa[b]["morre"] or 1e9)      # a cauda pode ter hora para acabar
                        de = min(fim + .05, zero - .15)
                        y *= np.cos(np.pi / 2 * np.clip((t - de) / (zero - de), 0, 1)) ** 2
                    for z in range(a, b + 1):
                        if mapa[z]["efeito"] == "celular":
                            w = np.clip((t - mapa[z]["ini"] + .03) / .01, 0, 1) * np.clip((mapa[z]["fim"] - t) / .01, 0, 1)
                            y = y * (1 - w) + _celular(y) * w
                    out.soma(y[:, u - i:v - i], onde + u)
            os.remove(obra + "-seco")
        return inst, pronta(out, inst, n, pasta)


def pronta(fita, inst, n, pasta):
    """A faixa acabada, em precisão simples; o arquivo de trabalho sai do disco."""
    a = os.path.join(pasta, inst)
    with Fita(a, 2, n) as f:
        for i, j, _, _ in janelas(n, passo(n)):
            f.poe(fita.le(i, j), i)
    fita.f.close()
    os.remove(fita.arquivo)
    return a


FIM = (9, .96, .99)      # voltas do limitador, folga dele e margem do pico real


def toca_tudo(part, ev, mapa, n, pasta, proc, semente):
    """{instrumento: arquivo da faixa}."""
    return em_processos(_faixa, sorted(((i, k, n, part["mesa"][i], part["sala"], mapa, semente, pasta) for i, k in ev.items()), key=lambda a: -len(a[1])), proc)


def mesa_de_som(part, fitas, mapa, n, pasta):
    """As faixas no nível da partitura, com quem canta na frente."""
    # o último acorde morre sozinho; a rampa só garante o zero exato
    fim = curva(lambda i, j: .5 + .5 * np.cos(np.pi * np.clip((np.arange(i, j) - n + .45 * SR) / (.43 * SR), 0, 1)))
    faixas = {i: Faixa(f, 10 ** ((part["mesa"][i]["nivel_db"] - 20 - volume(f.le, n, passo(n))) / 20), fim) for i, f in fitas.items()}
    realca(faixas, mapa, {a["id"]: L for a in mapa if (L := [i for i in a["canta"] if i in faixas])}, n, pasta, part["tema_db"], part["tema_db"] + 4)
    return faixas


def quebras(part, T, mapa):
    """O que o outro som precisa saber: entradas, paradas, silêncios, acentos e o pulso de cada trecho."""
    ent = []
    for a, b in grupos(mapa):
        z = mapa[b]["fim"] if mapa[b]["sai"] == "seco" else round(min(mapa[b]["fim"] + CAUDA - .05, mapa[b]["morre"] or T.dur, T.dur), 3)
        ent.append(dict(entra=mapa[a]["ini"], para=mapa[b]["fim"], como="corte seco" if mapa[b]["sai"] == "seco" else "a cauda morre", silencio_total_em=z))
    sil, t = [], 0.0
    for e in ent:
        if e["entra"] - t > .02:
            sil.append([round(t, 3), e["entra"]])
        t = e["para"]
    pul = [dict(trecho=m["id"], o_que=m["o_que"], ini=m["ini"], fim=m["fim"], tom=m["tom"], pulso_s=round(m["e_s"] * m["pulso_e"], 4) if m["modo"] != "livre" else None) for m in mapa]
    return dict(nome=part["nome"], entradas=ent, sem_musica=sil, acentos=[dict(t=round(seg(T, m), 3), o_que=q) for m, q in part["acentos"]], trechos=pul)

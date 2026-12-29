"""O outro motor de música: uma sala só do começo ao fim, com os silêncios marcados na partitura. É o da orquestra pequena.

Cada trecho do `esqueleto` tem um andamento alvo e uma faixa; ao compor, blocos com min < max entram ou saem até o
andamento cair nela. Naipe de cordas são 3 ou 4 músicos simulados, cada um um pouco fora do outro.
As peças comuns e os marcos estão em audio/compor/comum.py; a entrada `compor()`, em audio/compor/partitura.py."""
import os

import numpy as np

from audio.base import sinal as B
from audio.compor import instrumentos as S
from audio.compor.comum import Faixa, balanca, curva, em_processos, entre, eq, escolhe, frases, realca, seg
from audio.base.fita import Fita, janelas_de_filtro, passo, so_dentro, volume

SR = B.SR
GRUPOS = {"violinos1": ("violino", 4), "violinos2": ("violino", 3), "violas": ("viola", 3), "cellos": ("cello", 3)}
SOLOS = {"violino": "violino", "violino2": "violino"}
MELODICOS = {*GRUPOS, *SOLOS, "flauta", "clarinete"}


def abafa(ev):
    """Corda solta que ficaria a um semitom de uma nota nova e longa é abafada, como faria a mão."""
    novas = [(k["t0"], S.midi(n)) for ks in ev.values() for k in ks if isinstance(k["nota"], list) or k["nota"][0] in S.NOMES
             if k["t1"] - k["t0"] > .2 for n in (k["nota"] if isinstance(k["nota"], list) else [k["nota"]])]
    for inst, ks in ev.items():
        if inst not in S.CORDAS:
            continue
        for k in ks:
            ns = k["nota"] if isinstance(k["nota"], list) else [k["nota"]]
            fim = []
            for n in ns:
                m = S.midi(n)
                cortes = [t + .02 for t, q in novas if k["t0"] + .08 < t < k["t1"] - .06 and abs(m - q) in (1, 11, 13)]
                fim.append(min([k["t1"], *cortes]))
            if len(set(fim)) == 1:
                k["t1"] = fim[0]
            else:
                k["fins"] = fim  # num acorde, só a corda que atrita para antes


def agenda(part, T, semente=1):
    """({instrumento: notas com começo e fim em segundos}, trechos, avisos)."""
    rng = np.random.default_rng([semente, ord(part["letra"])])
    ev, mapa, avisos = {}, [], []
    for t in part["esqueleto"]:
        de, ate = entre(T, t)
        fila, r = escolhe(part["trechos"][t["id"]], ate - de, t["e_alvo_s"], t["e_faixa_s"])
        lo, hi = t["e_faixa_s"]
        if not lo <= r <= hi:
            avisos.append(f"{t['id']}: {r:.3f} s por e, fora de {lo}-{hi}")
            r = min(r, hi)  # sobra vira respiro; falta aperta o andamento, para não perder o encontro
        raz = part["balanco"].get(t["id"], part["balanco"]["*"])
        mapa.append(dict(id=t["id"], ini=round(de, 3), fim=round(ate, 3), e_s=round(r, 4), blocos=len(fila), cala=t["cala"]))
        pos = 0
        for b in fila:
            for inst, e, d, nota, f, op in b["notas"]:
                t0 = de + balanca(pos + e, t["fase"], raz) * r
                if isinstance(d, str):
                    t1 = ate + float(d[3:] or 0)
                else:
                    t1 = de + balanca(pos + e + d, t["fase"], raz) * r
                if t["cala"]:
                    t1 = min(t1, ate)
                if t0 >= ate - .02 or t1 <= t0 or t0 < -.01:
                    continue
                k = dict(op, t0=t0, t1=t1, forca=f, nota=nota)
                if "desafina" in op:
                    k["desafina"] = {"t": seg(T, op["desafina"]["marco"]), "cents": op["desafina"]["cents"]}
                k["marco"] = pos + e == 0
                ev.setdefault(inst, []).append(k)
            pos += b["tam"]
    abafa(ev)
    # gente tocando: cada um erra pouco; o primeiro tempo do trecho não erra, é ele que bate no quadro
    for inst, ks in ev.items():
        ks.sort(key=lambda k: k["t0"])
        sig = {"contrabaixo": .004, "pandeiro": .004}.get(inst, .0065)
        for k in ks:
            if not k["marco"]:
                a = float(np.clip(rng.normal(.003 if inst in MELODICOS else 0, sig), -.014, .016))
                k["t0"] = max(0, k["t0"] + a)
            k["forca"] = float(np.clip(k["forca"] * (1 + rng.normal(0, .055)), .08, 1))
    return ev, mapa, avisos


def toca(inst, ks, y, semente):
    """Sinal seco de um instrumento, somado nota por nota na fita de cada posição de palco: 1 ou 2."""
    rng = np.random.default_rng([semente, sum(map(ord, inst))])

    def soma(x, t, c=0):
        i = int(round(t * SR))
        y[c].soma(x, i)
    if inst in GRUPOS:
        base, q = GRUPOS[inst]
        for p in range(q):
            desvio = rng.uniform(-.055, .055)
            for fr in frases(ks):
                fr = [dict(k, m=k["m"] + desvio, t0=k["t0"] + rng.normal(.004, .007), t1=k["t1"] + rng.normal(0, .008)) for k in fr]
                fr[0]["t0"] = max(0, fr[0]["t0"])
                for a, b in zip(fr, fr[1:]):
                    b["t0"] = max(b["t0"], a["t0"] + .03)
                    a["t1"] = b["t0"]
                fr[-1]["t1"] = max(fr[-1]["t1"], fr[-1]["t0"] + .05)
                soma(S.arco(base, fr, rng) / q ** .5, fr[0]["t0"], p % 2)
    elif inst in MELODICOS:
        f = {"flauta": S.flauta, "clarinete": S.clarinete}.get(inst) or (lambda fr, r: S.arco(SOLOS[inst], fr, r))
        for fr in frases(ks):
            soma(f(fr, rng), fr[0]["t0"])
    else:
        ant = None
        for k in ks:
            if inst == "pandeiro":
                soma(S.pandeiro(k["nota"], k["forca"], rng), k["t0"])
                continue
            notas = k["nota"] if isinstance(k["nota"], list) else [k["nota"]]
            ms = k.get("rasga", 0)
            pares = list(zip(notas, k.get("fins", [k["t1"]] * len(notas))))
            ordem = pares if ms >= 0 else pares[::-1]
            for i, (nn, t1) in enumerate(ordem):
                at = i * abs(ms) / 1000 * rng.uniform(.85, 1.15)
                f0 = float(S.hz(S.midi(nn) + rng.normal(0, .012)))
                d = max(.03, t1 - k["t0"] - at * .5)
                fo = k["forca"] * (.92 if 0 < i < len(ordem) - 1 else 1) * len(notas) ** -.35
                x = S.celesta(f0, d, fo, rng) if inst == "celesta" else S.corda(inst, f0, d, fo, rng, k.get("brilho", 1))
                soma(x, k["t0"] + at)
            m = S.midi(notas[0])
            if inst in ("violao7", "guitarra2", "contrabaixo") and ant and abs(m - ant) >= 5 and m < 57 and rng.random() < .3:
                soma(S.guincho(rng) * k["forca"], max(0, k["t0"] - .1))
            ant = m


def portao(mapa):
    """Silêncio de verdade: a cauda da sala cai em 0,35 s e só volta no próximo trecho."""
    cala = [(a["fim"], b["ini"]) for a, b in zip(mapa, mapa[1:]) if a["cala"]]

    def janela(i, j):
        g = np.ones(j - i)
        t = np.arange(i, j) / SR
        for fim, volta in cala:
            if fim < j / SR and volta > i / SR:
                queda = np.cos(np.pi / 2 * np.clip((t - fim - .03) / .35, 0, 1)) ** 2
                g = np.where((t > fim) & (t < volta - .002), queda, g)
        return g
    return curva(janela)


def _faixa(arg):
    inst, ks, n, mesa, rt60, ar, semente, pasta = arg
    x0, d0 = mesa["pos"]
    tam = (8.4, 6.6, 3.5) if rt60 < .8 else (11.5, 9.0, 5.0)
    salas = [B.sala((x0 + lado, d0), rt60, tam, difuso=.30 if inst != "contrabaixo" else .16) for lado in ((-.35, .35) if inst in GRUPOS else (0,))]
    seco = [Fita(os.path.join(pasta, f"{inst}-seco{c}"), 1, n, np.float64) for c in range(len(salas))]
    try:
        toca(inst, ks, seco, semente)
        with Fita(os.path.join(pasta, inst), 2, n) as f:
            for a, b, i, j in janelas_de_filtro(n, passo(n), 3 * SR + salas[0].shape[1]):      # a sala inteira antes da janela, e um resto para o filtro
                out = 0
                for s, ir in zip(seco, salas):
                    out = out + B.convolve(s.le(i, j)[0], ir)
                f.poe(eq(so_dentro(out, i, n), 3.0, ar)[:, a - i:b - i], a)
        return inst, f.arquivo
    finally:
        for s in seco:
            s.f.close()
            os.remove(s.arquivo)


FIM = (4, .97, 1)      # voltas do limitador, folga dele e margem do pico real


def toca_tudo(part, ev, mapa, n, pasta, proc, semente):
    """{instrumento: arquivo da faixa}."""
    # as filas mais pesadas primeiro, para os processos terminarem juntos
    return em_processos(_faixa, sorted(((i, k, n, part["mesa"][i], part["sala"], part["ar_db"], semente, pasta) for i, k in ev.items()), key=lambda a: -len(a[1]) * (8 if a[0] in GRUPOS else 1)), proc)


def mesa_de_som(part, fitas, mapa, n, pasta):
    """As faixas no nível da partitura, com quem canta na frente."""
    fim = curva(lambda i, j: np.clip((n - np.arange(i, j)) / (.03 * SR), 0, 1))
    port = portao(mapa)
    faixas = {i: Faixa(f, 10 ** ((part["mesa"][i]["nivel_db"] - 20 - volume(f.le, n, passo(n))) / 20), port, fim) for i, f in fitas.items()}
    tocam = {m["id"] for m in mapa}
    canta = {t: [i for i in L if i in faixas] for t, L in part["canta"].items() if t in tocam}
    realca(faixas, mapa, {t: L for t, L in canta.items() if L}, n, pasta, sobe=7)
    return faixas


def quebras(part, T, mapa):
    """Os trechos com o pulso de cada um (duas unidades `e`), e onde não há música."""
    sil, t = [], 0.0
    for m in mapa:
        if m["ini"] - t > .02:
            sil.append([round(t, 3), m["ini"]])
        t = m["fim"]
    return dict(nome=part["nome"], sem_musica=sil, trechos=[dict(trecho=m["id"], ini=m["ini"], fim=m["fim"], pulso_s=round(m["e_s"] * 2, 4)) for m in mapa])

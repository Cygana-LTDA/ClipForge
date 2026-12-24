"""O outro motor de música: uma sala só do começo ao fim, com os silêncios marcados na partitura. É o da orquestra pequena.

Cada trecho do `esqueleto` tem um andamento alvo e uma faixa; ao compor, blocos com min < max entram ou saem até o
andamento cair nela. Naipe de cordas são 3 ou 4 músicos simulados, cada um um pouco fora do outro.
As peças comuns, os marcos e a entrada `compor()` estão em som/compor.py."""
import numpy as np

from som import base as B
from som import instrumentos as S
from som.compor import acaba, balanca, em_processos, entre, eq, escolhe, frases, realca, seg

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


def toca(inst, ks, n, semente):
    """Sinal seco de um instrumento, em 1 ou 2 posições de palco."""
    rng = np.random.default_rng([semente, sum(map(ord, inst))])
    canais = 2 if inst in GRUPOS else 1
    y = np.zeros((canais, n + SR * 6))

    def soma(x, t, c=0):
        i = int(round(t * SR))
        y[c, i:i + len(x)] += x[:y.shape[1] - i]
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
    return y[:, :n]


def portao(n, mapa):
    """Silêncio de verdade: a cauda da sala cai em 0,35 s e só volta no próximo trecho."""
    g = np.ones(n)
    t = np.arange(n) / SR
    for a, b in zip(mapa, mapa[1:]):
        if a["cala"]:
            queda = np.cos(np.pi / 2 * np.clip((t - a["fim"] - .03) / .35, 0, 1)) ** 2
            g = np.where((t > a["fim"]) & (t < b["ini"] - .002), queda, g)
    return g


def _faixa(arg):
    inst, ks, n, mesa, rt60, ar, semente = arg
    seco = toca(inst, ks, n, semente)
    x0, d0 = mesa["pos"]
    out = 0
    for c, s in enumerate(seco):
        lado = x0 + (0 if len(seco) == 1 else (-.35, .35)[c])
        tam = (8.4, 6.6, 3.5) if rt60 < .8 else (11.5, 9.0, 5.0)
        out = out + B.convolve(s, B.sala((lado, d0), rt60, tam, difuso=.30 if inst != "contrabaixo" else .16))
    return inst, eq(out, 3.0, ar).astype(np.float32)


def toca_tudo(part, T, alvo, teto_db, proc, semente):
    ev, mapa, avisos = agenda(part, T, semente)
    mesa, n = part["mesa"], int(round(T.dur * SR))
    # as filas mais pesadas primeiro, para os processos terminarem juntos
    tarefas = sorted(((i, k, n, mesa[i], part["sala"], part["ar_db"], semente) for i, k in ev.items()), key=lambda a: -len(a[1]) * (8 if a[0] in GRUPOS else 1))
    faixas = em_processos(_faixa, tarefas, proc)
    port = portao(n, mapa)
    fim = np.clip((n - np.arange(n)) / (.03 * SR), 0, 1)
    for i in faixas:
        x = faixas[i] * 10 ** ((mesa[i]["nivel_db"] - 20 - B.lufs(faixas[i])) / 20)
        faixas[i] = x * port * fim
    tocam = {m["id"] for m in mapa}
    canta = {t: [i for i in L if i in faixas] for t, L in part["canta"].items() if t in tocam}
    realca(faixas, mapa, {t: L for t, L in canta.items() if L}, n, sobe=7)
    mix, faixas, info = acaba(faixas, mapa, alvo, teto_db, 4, .97, 1)
    return mix, faixas, dict(info, nome=part["nome"], avisos=avisos)


def quebras(part, T, mapa):
    """Os trechos com o pulso de cada um (duas unidades `e`), e onde não há música."""
    sil, t = [], 0.0
    for m in mapa:
        if m["ini"] - t > .02:
            sil.append([round(t, 3), m["ini"]])
        t = m["fim"]
    return dict(nome=part["nome"], sem_musica=sil, trechos=[dict(trecho=m["id"], ini=m["ini"], fim=m["fim"], pulso_s=round(m["e_s"] * 2, 4)) for m in mapa])

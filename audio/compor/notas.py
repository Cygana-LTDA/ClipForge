"""Como se escreve uma partitura: notas, batidas e blocos, sem nenhum som. Quem toca é audio/compor/partitura.py.

A unidade de tempo é o `e` (em geral uma colcheia). Uma nota é [instrumento, e, duração, nota ou acorde, força, opções]; a
duração "fim-0.1" vai até o fim do trecho, menos 0,1 s. Opções: liga, porta (s), vib, rasga (ms entre cordas; negativo = para
cima), desafina, mergulha, palheta, wah, solta, brilho, e `de`/`ate` = marcos em que a nota passa a valer ou deixa de valer."""

CORDINHA = {"surf", "nylon", "cavaco", "pulso1", "pulso2", "triangulo", "vibrafone"}      # soltam um pouco antes da nota seguinte


def pl(n, em=0.0, **k):
    """Marco: `em` segundos depois do começo do plano n."""
    return {"plano": n, "em": em, **k}


def fl(n, parte=0.0, em=0.0):
    """Marco: essa parte da fala n, mais `em` segundos."""
    return {"fala": f"f{n:02d}", "parte": parte, "em": em}


def mel(inst, e0, seq, f, _acento=1.15, _porta=.10, _curta_liga=False, _solta=.96, **op):
    """'F#5:3 E5:2>' -> linhas. Sufixos: > separada e acentuada, / com portamento, . curta. r: pausa."""
    out, e = [], e0
    for tok in seq.split():
        suf = tok[len(tok.rstrip(">/.")):]
        nota, d = tok.rstrip(">/.").split(":")
        if nota == "r":
            e += float(d)
            continue
        o = dict(op)
        if ">" not in suf and (_curta_liga or "." not in suf):
            o["liga"] = 1
        if "/" in suf:
            o["porta"] = _porta
        dur = d if d.startswith("fim") else float(d) * (.5 if "." in suf else _solta if inst in CORDINHA else 1)
        out.append([inst, e, dur, nota, round(f * (_acento if ">" in suf else 1), 3), o])
        e += 0 if d.startswith("fim") else float(d)
    return out


def ac(inst, e, dur, notas, f, **op):
    """Um acorde."""
    return [[inst, e, dur, notas.split(), f, op]]


def arp(inst, e0, passo, notas, f, dur, **op):
    """Um acorde aberto, nota por nota."""
    return [[inst, round(e0 + i * passo, 4), dur, n, round(f * (1.1 if i == 0 else .82 + .04 * (i % 3)), 3), op]
            for i, n in enumerate(notas.split())]


def linha(inst, e0, passo, notas, f, dur=None, **op):
    """Notas em passo regular; '.' é pausa, e a primeira de cada quatro pesa mais."""
    return [[inst, round(e0 + i * passo, 4), dur or passo * .92, n, round(f * (1.08 if i % 4 == 0 else .92), 3), op] for i, n in enumerate(notas.split()) if n != "."]


def bat(inst, desenho, golpes, f, e0=0.0, passo=1.0):
    """'x..o' com golpes {'x': ('solto', 1)}: cada letra é um golpe e um peso."""
    return [[inst, round(e0 + i * passo, 4), .5, golpes[c][0], round(f * golpes[c][1], 3), {}] for i, c in enumerate(desenho.replace(" ", "")) if c != "."]


def bl(tam, *partes, min=1, max=1):
    """Um bloco de `tam` unidades; com min e max, entra tantas vezes quantas couberem."""
    return {"tam": tam, "min": min, "max": max, "notas": [n for p in partes for n in p]}


def tr(id_, o_que, de, ate, modo, blocos, sai="segue", **k):
    """Um trecho do motor por trechos: de um marco a outro, com modo e saída (audio/compor/partitura.py)."""
    return dict(id=id_, o_que=o_que, de=de, ate=ate, modo=modo, blocos=blocos, sai=sai, **k)

"""A lista de efeitos de um vídeo, presa aos planos e às falas: quando uma voz muda de duração, só os tempos mudam.

Uma linha por som. O som vem do acervo ou de um WAV ao lado da lista:
  {"som": "patinho:triste", "plano": 7, "em": 0.3}         do acervo, gerado na hora; sem volume_db, o volume com que foi aprovado
  {"arquivo": "porta.wav", "plano": 7, "em": 0.3, "volume_db": -6}
«em» = segundos do começo do plano (sem «plano», do vídeo) até o som começar; o ataque dele vem um pouco depois (veja a ficha).
Opcionais, em qualquer linha com plano:
  "ancora": {"fim": -0.9}                                  começa tanto antes do fim do plano, no lugar de «em»
  "ancora": {"fala": "x-f12", "parte": 0.34, "mais": -0.01}      nessa parte da fala
  "corta": true                                            para no fim do plano, sem estalo
  "cede_db": 3                                             a música desce 3 dB enquanto o som está presente
  "repete": {"passo": 0.5}                                 de novo até o fim do plano; "muda_db": 5 cresce até lá; "som" pode ser uma lista, que se alterna
  "repete": {"passo": 0.5, "conta": "video", "inicio": 0.0}      relógio: conta pelo vídeo, e o corte não quebra o passo; "ate_passo" acelera;
                                                           "dobra": true, dois sons juntos quando a batida cai bem no corte (foi assim que «Não pisca» foi aprovado)
  "passo": {"trecho": "ronda", "vezes": 0.5}               no lugar do número: o pulso desse trecho da música (e a metade dele)
  "fundo": true, "ate": {"plano": 7, "fim": 0}             laço sem emenda até ali ({"plano", "fim"|"em"} ou {"fala", "parte"}), com "sobe", "desce", "entra" e "lado": [de, até]
Linhas que não são som:
  {"silencio": {"plano": 14, "ate_plano": 15}, "menos": ["chiclete"]}      cala tudo, a música também, menos estes sons
  {"trilha_some": [20.1, 21.4]}                            cala só a música
  {"fala": "x-f03", "volume_db": 4}                        ajuste de uma voz (comandos/voz.py)
  {"fala": "x-f03", "voz": {"lugar": "rua", "distancia": "longe"}}      de onde ela vem (som/espaco.py); com "personagem": "grilo" no lugar de "fala", todas as dele
"""
import importlib
import json
import math
import os

import numpy as np

from som import base as B

SR = B.SR
CAMPOS = {"som", "arquivo", "em", "volume_db", "plano", "cede_db", "ancora", "corta", "repete", "fundo", "ate", "sobe", "desce", "entra", "lado"}
SO_COM_PLANO = {"ancora", "corta", "repete", "fundo"}
_FICHAS, _SONS = {}, {}


class Erro(Exception):
    pass


def _num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _s(x):
    return f"{x:.2f}".replace(".", ",")


# ------------------------------------------------------------------ o som pelo nome
def ficha(ref):
    """(ficha do som, dados da variante) de «id» ou «id:variante». Só «id», num som com variantes, é a primeira delas."""
    if not _FICHAS:
        import acervo
        _FICHAS.update({d["id"]: d for d in acervo.fichas() if d["tipo"] == "som"})
    i, _, v = ref.partition(":")
    if i not in _FICHAS:
        import difflib
        perto = difflib.get_close_matches(i, _FICHAS, 3, .5)
        raise Erro(f"não há som {i!r} no acervo" + (f"; parecidos: {', '.join(perto)}" if perto else "") + " (comandos/acervo.py listar --tipo som)")
    d = _FICHAS[i]
    V = d.get("variantes")
    if v and v not in (V or {}):
        raise Erro(f"{i} não tem a variante {v!r}" + (f"; há {', '.join(V)}" if V else ""))
    return d, V[v or next(iter(V))] if V else d


def gera(ref):
    """(som, segundo do ataque), sempre igual: a semente está na ficha."""
    d, q = ficha(ref)
    f = getattr(importlib.import_module(d["arquivo"][:-3].replace("/", ".")), d["id"])
    return f(np.random.default_rng(q["semente"]), *([q["arg"]] if "arg" in q else []))


def som(ref):
    """O som como sairia do WAV dele, guardado para as repetições."""
    if ref not in _SONS:
        _SONS[ref] = B.pronto(gera(ref)[0])
    return _SONS[ref]


# ------------------------------------------------------------------ os tempos
class Tempos:
    """Um <vídeo>-tempos.json, como o `final` do estúdio grava. A fala é achada pelo id inteiro ou pela última parte dele."""
    def __init__(self, doc):
        ok = isinstance(doc, dict) and _num(doc.get("dur")) and all(isinstance(doc.get(k), list) for k in ("planos", "falas"))
        if not ok or not all(isinstance(p, dict) and "plano" in p and _num(p.get("ini")) and _num(p.get("dur")) for p in doc["planos"]) \
                or not all(isinstance(f, dict) and isinstance(f.get("id"), str) and _num(f.get("ini")) and _num(f.get("dur")) for f in doc["falas"]):
            raise Erro("isto não é um arquivo de tempos do estúdio: precisa de dur, planos e falas, com ini e dur")
        self.dur = doc["dur"]
        self.planos = {p["plano"]: p for p in doc["planos"]}
        self.falas = {**{f["id"].split("-")[-1]: f for f in doc["falas"]}, **{f["id"]: f for f in doc["falas"]}}

    def plano(self, n):
        if n not in self.planos:
            raise Erro(f"o vídeo não tem o plano {n!r}")
        return self.planos[n]

    def fala(self, i):
        if i not in self.falas:
            raise Erro(f"o vídeo não tem a fala {i!r}")
        return self.falas[i]

    def fim(self, n):
        return self.plano(n)["ini"] + self.plano(n)["dur"]


def abre_json(a):
    try:
        with open(a, encoding="utf-8-sig") as f:
            return json.load(f)
    except (OSError, ValueError) as e:
        raise Erro(f"não consegui ler {a}: {e}") from None


def tempos(a):
    return Tempos(abre_json(a))


def quando(e, T):
    """O segundo do vídeo em que o som começa."""
    a = e.get("ancora")
    if not a:
        return (T.plano(e["plano"])["ini"] if "plano" in e else 0) + e["em"]
    if "fim" in a:
        return T.fim(e["plano"]) + a["fim"]
    f = T.fala(a["fala"])
    return f["ini"] + a["parte"] * f["dur"] + a.get("mais", 0)


def ate(e, T):
    a = e["ate"]
    if "fala" in a:
        f = T.fala(a["fala"])
        return f["ini"] + a["parte"] * f["dur"]
    return T.plano(a["plano"])["ini"] + a["em"] if "em" in a else T.fim(a["plano"]) + a["fim"]


def batidas(e, T):
    """[(segundo, qual som, dB a mais)] de uma linha que repete, até o fim do plano."""
    r, p = e["repete"], T.plano(e["plano"])
    z = p["ini"] + p["dur"]
    if r.get("conta") != "video":
        q = np.arange(quando(e, T), z - .04, r["passo"])
        return [(float(t), i, r.get("muda_db", 0) * i / max(1, len(q) - 1)) for i, t in enumerate(q)]
    # o relógio: a batida k cai em inicio + k passos; no plano que acelera, o passo encurta por igual
    dt = .001
    t = np.arange(p["ini"], z - .05, dt)
    w = (t - p["ini"]) / p["dur"]
    ritmo = 1 / (r["passo"] + (r.get("ate_passo", r["passo"]) - r["passo"]) * w)
    conta = (p["ini"] - r.get("inicio", 0)) / r["passo"] + np.concatenate([[0], np.cumsum(ritmo[:-1]) * dt])
    k = np.ceil(conta - 1e-6)
    muda = np.where(np.diff(k, prepend=k[0] - bool(r.get("dobra") and abs(conta[0] - round(conta[0])) < 1e-6)) > 0)[0]      # a batida que cai no corte já muda no passo seguinte
    ks = (np.ceil(conta[muda] - 1e-6) - 1).astype(int)
    return [(float(t[i]), int(c), r.get("muda_db", 0) * float(w[i])) for i, c in zip(muda, ks) if t[i] >= 0]


def silencios(lista, T):
    """[(começo, fim, sons que continuam)]"""
    return [(T.plano(s["silencio"]["plano"])["ini"], T.fim(s["silencio"].get("ate_plano", s["silencio"]["plano"])), s.get("menos", [])) for s in lista if "silencio" in s]


# ------------------------------------------------------------------ a lista
def _nomes(e):
    v = e.get("som", e.get("arquivo"))
    return v if isinstance(v, list) else [v]


def _torto(e, T):
    """O que há de errado numa linha de som, ou ''."""
    if ("som" in e) == ("arquivo" in e) or not all(isinstance(n, str) and n for n in _nomes(e)) or not _nomes(e):
        return "diga «som» (do acervo) ou «arquivo» (um WAV)"
    if set(e) - CAMPOS:
        return f"não conheço {', '.join(sorted(set(e) - CAMPOS))}"
    if not all(_num(e.get(k, 0)) for k in ("em", "volume_db", "cede_db", "sobe", "desce", "entra")):
        return "em, volume_db, cede_db, sobe, desce e entra são números"
    if "plano" not in e and SO_COM_PLANO & set(e):
        return f"{', '.join(sorted(SO_COM_PLANO & set(e)))} só com «plano»"
    if "em" not in e and "ancora" not in e and "repete" not in e:
        return "falta «em»"
    if "plano" in e and (not isinstance(e["plano"], (int, str)) or e["plano"] not in T.planos):
        return f"o vídeo não tem o plano {e['plano']!r}"
    a = e.get("ancora")
    if a is not None and not (isinstance(a, dict) and (set(a) == {"fim"} and _num(a["fim"]) or {"fala", "parte"} <= set(a) <= {"fala", "parte", "mais"} and _num(a["parte"]) and _num(a.get("mais", 0)))):
        return "ancora é {fim} ou {fala, parte, mais}"
    r = e.get("repete")
    if r is not None and not (isinstance(r, dict) and not set(r) - {"passo", "ate_passo", "conta", "inicio", "muda_db", "dobra"} and isinstance(r.get("dobra", False), bool) and _num(r.get("passo")) and r["passo"] >= .02
                              and _num(r.get("ate_passo", 1)) and r.get("ate_passo", 1) >= .02 and _num(r.get("inicio", 0)) and _num(r.get("muda_db", 0)) and r.get("conta") in (None, "video")):
        return "repete é {passo, ate_passo, conta: «video», inicio, muda_db, dobra}, com passo de 0,02 s ou mais"
    if len(_nomes(e)) > 1 and r is None:
        return "uma lista de sons é só para «repete»"
    if e.get("fundo"):
        z = e.get("ate")
        if r is not None or not (isinstance(z, dict) and (set(z) == {"fala", "parte"} and _num(z["parte"]) or set(z) in ({"plano", "fim"}, {"plano", "em"}) and _num(z.get("fim", z.get("em"))))):
            return "fundo pede «ate»: {plano, fim}, {plano, em} ou {fala, parte}"
        p = e.get("lado", [0, 0])
        if not (isinstance(p, list) and len(p) == 2 and all(_num(q) and abs(q) <= 1 for q in p)):
            return "lado é [de, até], de -1 a 1"
    elif {"ate", "sobe", "desce", "entra", "lado"} & set(e):
        return "ate, sobe, desce, entra e lado são de «fundo»"
    return ""


def acerta(lista, T, musica=None):
    """A lista conferida e pronta para montar: o passo que segue a música vira número, e o volume que falta vem da ficha.
    `musica` = {trecho: pulso em segundos}, do -quebras.json da música. Linha torta é recusada, nunca consertada."""
    if not isinstance(lista, list):
        raise Erro("a lista de efeitos precisa ser uma lista")
    out = []
    for e in lista:
        ruim = lambda q: Erro(f"efeito que não entendi: {json.dumps(e, ensure_ascii=False)}: {q}")
        if not isinstance(e, dict):
            raise ruim("cada linha é um objeto")
        if "silencio" in e:
            s = e["silencio"]
            if set(e) - {"silencio", "menos"} or not isinstance(s, dict) or not {"plano"} <= set(s) <= {"plano", "ate_plano"} or not isinstance(e.get("menos", []), list):
                raise ruim("silencio é {plano, ate_plano}, com «menos» se algum som continua")
            T.plano(s["plano"]), T.plano(s.get("ate_plano", s["plano"]))
            out.append(e)
            continue
        if "trilha_some" in e:
            s = e["trilha_some"]
            if set(e) != {"trilha_some"} or not isinstance(s, list) or len(s) != 2 or not all(map(_num, s)) or not 0 <= s[0] < s[1]:
                raise ruim("trilha_some é [de, até], em segundos")
            out.append(e)
            continue
        if "fala" in e or "personagem" in e:      # de voz.py, que confere
            out.append(e)
            continue
        e = json.loads(json.dumps(e))
        r = e.get("repete")
        for k in ("passo", "ate_passo"):
            if isinstance(r, dict) and isinstance(r.get(k), dict):
                q = r[k]
                if set(q) - {"trecho", "vezes"} or not _num(q.get("vezes", 1)):
                    raise ruim(f"{k} é um número ou {{trecho, vezes}}")
                if not musica:
                    raise Erro(f"o som {_nomes(e)[0]} segue o pulso da música no trecho {q.get('trecho')!r}: dê a música (ou o -quebras.json dela)")
                if not _num(musica.get(q.get("trecho"))):
                    raise Erro(f"a música não tem pulso no trecho {q.get('trecho')!r}; há {', '.join(t for t, p in musica.items() if p)}")
                r[k] = musica[q["trecho"]] * q.get("vezes", 1)
        q = _torto(e, T)
        if q:
            raise ruim(q)
        if "som" in e:
            for n in _nomes(e):
                ficha(n)
            if "volume_db" not in e:
                e["volume_db"] = ficha(_nomes(e)[0])[1]["volume_db"]
        e.setdefault("em", 0)
        t = quando(e, T)
        if not -.5 <= t < T.dur:      # um pouco antes do vídeo pode: o ataque ainda cai dentro dele
            raise Erro(f"o efeito {_nomes(e)[0]} cai em {_s(t)} s, fora do vídeo")
        out.append(e)
    return out


class Camada:
    """Um som no lugar dele, calculado só quando se lê um trecho: um fundo de dez minutos não ocupa a memória de dez minutos.
    base(i, j) devolve as amostras i a j, (2, j - i); cada ganho(i, j), o que as multiplica, na ordem."""
    def __init__(self, base, m):
        self.base, self.shape, self.ganhos = base, (2, m), []

    def le(self, i, j):
        y = self.base(i, j)
        for g in self.ganhos:
            y = (y * g(i, j)).astype(y.dtype)      # um WAV aberto por voz.py é de 32 bits e continua sendo
        return y


def _lado(de, ate, m, i, j):
    """O trecho i a j de np.linspace(de, ate, m), sem fazer o resto."""
    p = np.arange(i, j) * ((ate - de) / max(1, m - 1)) + de
    if j == m > 1:
        p[-1] = ate
    return p


def camadas(lista, T, n, pasta=".", abre=B.le):
    """[(linha, nome do som, segundo do vídeo, amostra inicial, Camada já no volume)], já com cortes e silêncios.
    `lista` já passou por `acerta`. `abre` lê um WAV da pasta da lista."""
    arquivos = {}

    def pega(e, a):
        if "som" in e:
            return som(a)
        if a not in arquivos:
            p = os.path.join(pasta, a)
            if not os.path.isfile(p):
                raise Erro(f"não achei o efeito {p}")
            arquivos[a] = abre(p)
        return arquivos[a]

    cala = silencios(lista, T)
    out = []

    def junta(e, nome, t, m, base):
        a = int(round(t * SR))
        antes = max(0, -a)      # o que cai antes do vídeo
        m, a = max(0, min(m - antes, n - max(0, a))), max(0, a)
        ganhos = []
        if e.get("corta"):
            z = int(round(T.fim(e["plano"]) * SR)) - a
            if m > z:
                m = max(0, z)
                ganhos.append(_sai(m, min(m, int(.015 * SR))))
        for p, q, menos in cala:
            if nome not in menos and nome.split(":")[0] not in menos:
                p, q = int(round(p * SR)) - a, int(round(q * SR)) - a
                if p < m and q > 0:
                    ganhos.append(_cala(p, q))
        if m:
            x = Camada(lambda i, j: base(i + antes, j + antes), m)
            x.ganhos = ganhos
            out.append((e, nome, t, a, x))

    def inteiro(e, nome, t, x, *g):
        def base(i, j):
            y = x[:, i:j]
            for q in g:
                y = y * q
            return y
        junta(e, nome, t, x.shape[1], base)

    for e in lista:
        if not {"som", "arquivo"} & set(e):
            continue
        g = 10 ** (e.get("volume_db", 0) / 20)
        nomes = _nomes(e)
        if e.get("fundo"):
            x = pega(e, nomes[0])
            t0, t1 = quando(e, T), ate(e, T)
            m = int(round((t1 - t0) * SR))
            if m <= 0:
                raise Erro(f"o fundo {nomes[0]} do plano {e['plano']} acaba antes de começar")

            def base(i, j, e=e, g=g, x=x, m=m, dura=t1 - t0):      # os valores desta linha: a leitura vem depois do laço
                k = np.arange(i, j)
                t = k / SR
                y = g * x[:, (k + int(e.get("entra", 0) * SR)) % x.shape[1]]
                y *= np.sin(np.pi / 2 * np.clip(t / max(e.get("sobe", .05), 1e-3), 0, 1)) ** 2 * np.sin(np.pi / 2 * np.clip((dura - t) / max(e.get("desce", .05), 1e-3), 0, 1)) ** 2
                if "lado" in e:
                    p = _lado(*e["lado"], m, i, j)
                    y = y * np.sqrt(np.stack([1 - p, 1 + p]))
                return y
            junta(e, nomes[0], t0, m, base)
        elif "repete" in e:
            for t, k, db in batidas(e, T):
                inteiro(e, nomes[k % len(nomes)], t, pega(e, nomes[k % len(nomes)]), g, 10 ** (db / 20))
        else:
            inteiro(e, nomes[0], quando(e, T), pega(e, nomes[0]), g)
    return out


def _sai(m, b):
    """Ganho de um som de m amostras que some nas últimas b."""
    f = np.linspace(1, 0, b)

    def g(i, j):
        y = np.ones(j - i)
        k = max(i, m - b)
        if k < j:
            y[k - i:] = f[k - (m - b):j - (m - b)]
        return y
    return g


def _cala(p, q):
    """Ganho que some antes da amostra p e volta depois da q."""
    def g(i, j):
        k = np.arange(i, j)
        return np.maximum(np.clip((p - k) / int(.030 * SR), 0, 1), np.clip((k - q) / 48, 0, 1))
    return g


def _trechos(n, passo=10 * SR):
    return ((i, min(n, i + passo)) for i in range(0, n, passo))


def presencas(C):
    """[(dB que a música desce, segundo em que o som começa, quanto ele está presente)] de quem pede cede_db."""
    out = []
    for e, _, _, a, x in C:
        c = e.get("cede_db", 0)
        if c:
            r = np.convolve(np.concatenate([np.sqrt((x.le(i, j) ** 2).mean(0)) for i, j in _trechos(x.shape[1])]), np.ones(480) / 480, "same")
            if r.max():
                out.append((c, a / SR, np.where(r > r.max() * .1)[0][-1] / SR))      # da amplitude, não da potência: papel picado são estalos, e a potência os esticaria
    return out


def cede(P, n, de=0):
    """Quantos dB a música desce em cada amostra, de `de` em diante: só enquanto o efeito está presente. P = presencas(C)."""
    d = np.zeros(n)
    for c, a, z in P:
        i, j = max(0, int((a - .07) * SR) - de), min(n, int((a + z + .31) * SR) - de)      # fora daqui ele não abaixa nada
        if i < j:
            q = np.arange(de + i, de + j) / SR - a
            d[i:j] = np.maximum(d[i:j], c * np.clip(1 + q / .06, 0, 1) * np.clip(1 - (q - z) / .30, 0, 1))
    return d


def abaixa(musica, lista, C, T, de=0, P=None):
    """A música com o que a lista manda: cede embaixo dos efeitos e some nos silêncios. Num pedaço dela, `de` é a amostra do
    vídeo em que ele começa, e P = presencas(C), para não refazer a conta a cada pedaço."""
    n = musica.shape[1]
    m = musica * 10 ** (-cede(presencas(C) if P is None else P, n, de) / 20)
    t = np.arange(de, de + n) / SR
    for p, q, _ in silencios(lista, T):
        m = m * np.maximum(np.clip((p - t) / .06, 0, 1), np.clip((t - q) / .01, 0, 1))
    return m


def soma(C, n, de=0, ate=None):
    """A pista de n amostras, ou só o trecho de `de` a `ate`: os efeitos somados, com 10 ms de saída no fim do vídeo."""
    ate = n if ate is None else ate
    y = np.zeros((2, ate - de))
    for _, _, _, a, x in C:
        i, j = max(a, de), min(a + x.shape[1], ate)
        if i < j:
            y[:, i - de:j - de] += x.le(i - a, j - a)
    return y * _sai(n, int(.01 * SR))(de, ate)


def amostras(T):
    """A duração do vídeo em amostras: quadros inteiros, a 30 por segundo."""
    return math.ceil(T.dur * 30 - 1e-6) * SR // 30


def monta(lista, T, pasta=".", musica=None):
    """A pista inteira de efeitos. A soma que estoura é recusada, com os sons que estão ali."""
    n = amostras(T)
    C = camadas(acerta(lista, T, musica), T, n, pasta)
    y = soma(C, n)
    k = int(np.abs(y).max(0).argmax())
    pico = float(np.abs(y).max())
    if pico > .98:
        aqui = sorted({nome for _, nome, _, a, x in C if a <= k < a + x.shape[1]})
        raise Erro(f"a soma estoura em {_s(k / SR)} s ({_s(20 * math.log10(pico))} dB acima do limite): baixe o volume de {', '.join(aqui)}")
    return y


def pulsos_de(a):
    """{trecho: pulso} da música `a` (o .wav ou o próprio -quebras.json); None se ela não tem esse arquivo ao lado."""
    a = str(a)
    q = a if a.lower().endswith(".json") else os.path.splitext(a)[0] + "-quebras.json"
    if not os.path.isfile(q):
        return None
    d = abre_json(q)
    if not isinstance(d, dict) or not isinstance(d.get("trechos"), list) or not all(isinstance(t, dict) and isinstance(t.get("trecho"), str) for t in d["trechos"]):
        raise Erro(f"{q} não é o -quebras.json de uma música do estúdio")
    return {t["trecho"]: t.get("pulso_s") for t in d["trechos"]}

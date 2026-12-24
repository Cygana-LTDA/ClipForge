"""Writes curves.json, the numbers every language must reproduce (TypeScript, C#, Python).

    python animation/fixtures/curves/generate.py           compares with the file on disk; exit 1 if it differs
    python animation/fixtures/curves/generate.py --write   writes it

Independent of the engine on purpose: it never runs animation/src. Each expected number is computed twice here:
1. in floating point, in the order of operations of the contract (animation/src/time/curve.ts): this one is stored;
2. in exact fractions, by another road (the definition of the curve, not its Horner form), only to check the first.
The fixture is compared by equality. The tolerances below belong to the check between 1 and 2 and to nothing else.

Never write it to make a test pass: a curve already used in a video keeps its numbers for ever.
"""
import json
import math
import sys
from fractions import Fraction as F
from pathlib import Path

TARGET = Path(__file__).with_name("curves.json")

# 30 halvings leave s within 2^-31 and |y'| is at most 9 with y in [-1, 2]: 9 * 2^-31 = 4.2e-9.
BEZIER_TOLERANCE = 5e-9
# The time almost stops halfway (x' = 0): rounding in x decides where s lands.
STALLED = {"bezier(1,0,0,1)": 4e-6}
CLOSED_FORM_TOLERANCE = 1e-15
# A short stretch multiplies the rounding of u by its share of the segment.
HOP_TOLERANCE = 1e-14
EXACT_HALVINGS = 70

HOPPING = ("elastic", "bounce")
SIMPLE = ("linear", "hold", "ease-in", "ease-out", "ease-in-out")


def numbers(text):
    return text[text.index("(") + 1:-1].split(",")


# ---- 1. floating point, in the order of the contract ----

def coefficients(p1, p2):
    c = 3 * p1
    b = 3 * (p2 - p1) - c
    a = 1 - c - b
    return a, b, c


def horner(k, s):
    return ((k[0] * s + k[1]) * s + k[2]) * s


def hops(text, frames=None):
    """Of elastic and bounce: where each stretch ends, and the extreme it reaches (elastic) or the height of its hop (bounce)."""
    count, size = (float(n) for n in numbers(text))
    if text.startswith("elastic"):
        levels, sums, swing = [0.0], [1.5], size
        for k in range(1, int(count) + 1):
            levels.append(1 + swing if k % 2 else 1 - swing)
            sums.append(sums[-1] + 1)
            swing = swing * 0.4
        levels.append(1.0)
    else:
        rebound = math.sqrt(size)
        levels, sums, half = [1.0], [1.0], rebound
        for _ in range(int(count)):
            levels.append(levels[-1] * size)
            sums.append(sums[-1] + 2 * half)
            half = half * rebound
    total = sums[-1]
    ends = [s / total if frames is None else math.floor(frames * s / total + 0.5) / frames for s in sums]
    return ends, levels


def progress(text, u, frames=None):
    """frames: length of the segment, for the curves whose hits fall on whole frames (`fit` in the contract)."""
    if u <= 0:
        return 0.0
    if u >= 1:
        return 1.0
    if text == "linear":
        return u
    if text == "hold":
        return 0.0
    if text == "ease-in":
        return u * u * u
    if text == "ease-out":
        w = 1 - u
        return 1 - w * w * w
    if text == "ease-in-out":
        d = u * 2 if u < 0.5 else (1 - u) * 2
        half = d * d * d / 2
        return half if u < 0.5 else 1 - half
    values = [float(n) for n in numbers(text)]
    if text.startswith("speed"):
        a, b = values
        top = 2 / (1 + b - a)
        if u < a:
            z = u / a
            return top * a * (z * z * z * (1 - z / 2))
        if u > b:
            w = (1 - u) / (1 - b)
            return 1 - top * (1 - b) * (w * w * w * (1 - w / 2))
        return top * (u - a / 2)
    if text.startswith(HOPPING):
        ends, levels = hops(text, frames)
        i = next(n for n, end in enumerate(ends) if u < end)
        start = ends[i - 1] if i else 0
        v = (u - start) / (ends[i] - start)
        w = 1 - v
        if text.startswith("elastic"):
            share = v * v * (3 - 2 * v) if i else 1 - w * w * w
            return levels[i] + (levels[i + 1] - levels[i]) * share
        return 1 - levels[i] * 4 * v * (1 - v) if i else v * v
    x1, y1, x2, y2 = values
    x, y = coefficients(x1, x2), coefficients(y1, y2)
    lo, hi = 0.0, 1.0
    for _ in range(30):
        m = (lo + hi) / 2
        if horner(x, m) < u:
            lo = m
        else:
            hi = m
    return horner(y, (lo + hi) / 2)


def turns(text, frames=None):
    if text.startswith("elastic"):
        ends, levels = hops(text, frames)
        return [] if levels[1] == 1 else [{"u": u, "value": value} for u, value in zip(ends[:-1], levels[1:])]
    if text.startswith("bounce"):
        ends, levels = hops(text, frames)
        return [turn for u0, u1, top in zip(ends, ends[1:], levels[1:]) if u1 > u0
                for turn in ({"u": u0, "value": 1.0}, {"u": (u0 + u1) / 2, "value": 1 - top})]
    if not text.startswith("bezier"):
        return []
    x1, y1, x2, y2 = (float(n) for n in numbers(text))
    if 0 <= y1 <= 1 and 0 <= y2 <= 1:
        return []
    x, y = coefficients(x1, x2), coefficients(y1, y2)
    qa, qb, qc = 3 * y[0], 2 * y[1], y[2]
    square = qb * qb - 4 * qa * qc
    if not square > 0:
        return []
    root = math.sqrt(square)
    roots = [(-qb - root) / (2 * qa), (-qb + root) / (2 * qa)]
    return [{"u": horner(x, s), "value": horner(y, s)} for s in sorted(roots) if 1e-9 < s < 1 - 1e-9]


# ---- 2. exact, by the definition ----

def bernstein(p1, p2, s):
    r = 1 - s
    return 3 * r * r * s * p1 + 3 * r * s * s * p2 + s * s * s


def ramp(z):
    """Area under the S ramp 3z^2 - 2z^3, from 0 to z."""
    return z ** 3 - z ** 4 / 2


def exact_hops(text, u, frames):
    """The same movement told by its physics: a fall and parabolas between hits, or ease-out and S ways between extremes."""
    count, size = (F(n) for n in numbers(text))
    count = int(count)
    if text.startswith("elastic"):
        lengths = [F(3, 2)] + [F(1)] * count
        reached = [F(0)] + [1 - (-1) ** k * size * F(2, 5) ** (k - 1) for k in range(1, count + 1)] + [F(1)]
    else:
        root = F(math.isqrt(size.numerator * size.denominator * 10 ** 60), size.denominator * 10 ** 30)
        lengths = [F(1)] + [2 * root ** k for k in range(1, count + 1)]
    marks = [sum(lengths[:n + 1]) / sum(lengths) for n in range(len(lengths))]
    if frames is not None:
        marks = [F(math.floor(frames * mark + F(1, 2)), frames) for mark in marks]
    i = next(n for n, mark in enumerate(marks) if u < mark)
    start = marks[i - 1] if i else F(0)
    v = (u - start) / (marks[i] - start)
    if text.startswith("elastic"):
        share = 3 * v ** 2 - 2 * v ** 3 if i else 3 * v - 3 * v ** 2 + v ** 3
        return (1 - share) * reached[i] + share * reached[i + 1]
    return 1 - size ** i * (1 - (2 * v - 1) ** 2) if i else v ** 2


def exact(text, u, frames=None):
    if u <= 0 or text == "hold" and u < 1:
        return F(0)
    if u >= 1:
        return F(1)
    if text in SIMPLE:
        return {"linear": u, "ease-in": u ** 3, "ease-out": 1 - (1 - u) ** 3,
                "ease-in-out": 4 * u ** 3 if u < F(1, 2) else 1 - 4 * (1 - u) ** 3}[text]
    values = [F(n) for n in numbers(text)]
    if text.startswith("speed"):
        # Distance = area under the speed: ramp up, plateau, ramp down, over the total area.
        a, b = values
        area = a / 2 + (b - a) + (1 - b) / 2
        if u < a:
            return a * ramp(u / a) / area
        if u <= b:
            return (a / 2 + (u - a)) / area
        return 1 - (1 - b) * ramp((1 - u) / (1 - b)) / area
    if text.startswith(HOPPING):
        return exact_hops(text, u, frames)
    x1, y1, x2, y2 = values
    lo, hi = F(0), F(1)
    for _ in range(EXACT_HALVINGS):
        m = (lo + hi) / 2
        lo, hi = (m, hi) if bernstein(x1, x2, m) < u else (lo, m)
    return bernstein(y1, y2, (lo + hi) / 2)


def tolerance(text):
    if text.startswith(HOPPING):
        return HOP_TOLERANCE
    return STALLED.get(text, BEZIER_TOLERANCE) if text.startswith("bezier") else CLOSED_FORM_TOLERANCE


worst = {}


def check(kind, got, wanted, allowed, what):
    gap = abs(F(got) - F(wanted))
    worst[kind] = max(worst.get(kind, 0), float(gap))
    if gap > allowed:
        raise SystemExit(f"{what}: {got!r} differs from the exact {float(wanted)!r} by {float(gap):.2e}")


def curve_case(text, frames, at=None):
    at = list(range(frames + 1)) if at is None else at
    values = []
    for k in at:
        value = progress(text, k / frames)
        check(text if text in STALLED else text.split("(")[0], value, exact(text, F(k, frames)), tolerance(text), f"{text} {k}/{frames}")
        values.append(value)
    return {"curve": text, "frames": frames, "at": at, "values": values}


def fit_case(text, frames):
    ends = hops(text, frames)[0]
    values = [progress(text, k / frames, frames) for k in range(frames + 1)]
    for k, value in enumerate(values):
        check("fitted", value, exact(text, F(k, frames), frames), HOP_TOLERANCE, f"{text} {k}/{frames} fitted")
    return {"curve": text, "frames": frames, "stretches": ends, "values": values}


def extent_case(text):
    found = turns(text)
    if text.startswith("bezier"):
        x1, y1, x2, y2 = (F(n) for n in numbers(text))
        # Scan of the definition: the extreme of the continuous curve is never below the best of the samples.
        scan = [bernstein(y1, y2, F(i, 2000)) for i in range(2001)]
        low = min([0.0] + [t["value"] for t in found])
        high = max([1.0] + [t["value"] for t in found])
        for name, got, wanted in (("low", low, min(scan)), ("high", high, max(scan))):
            check("extent (2000 samples)", got, wanted, 2e-6, f"{text} {name}")
        for turn in found:
            # Exact value at the instant of the turn: tells a right number at a wrong time.
            if text not in STALLED:
                check("turn value", turn["value"], exact(text, F(turn["u"])), BEZIER_TOLERANCE, f"{text} turn")
    if text.startswith(HOPPING):
        for turn in found:
            check("hop turn", turn["value"], exact(text, F(turn["u"])), HOP_TOLERANCE, f"{text} turn")
    values = [0.0, 1.0] + [t["value"] for t in found]
    return {"curve": text, "min": min(values), "max": max(values), "turns": found}


# ---- tracks ----

def frame_of(point, duration, words):
    if "word" in point:
        return words[str(point["word"])]
    return duration - 1 - point["frame"] if "from" in point else point["frame"]


def track_case(name, track, duration, at, words=None):
    words = words or {}
    if "value" in track:
        fixed = float(track["value"])
        return {"name": name, "track": track, "durationFrames": duration, "words": words, "at": at,
                "values": [fixed for _ in at], "min": fixed, "max": fixed, "turns": []}
    points = [(frame_of(p, duration, words), p["value"], p.get("curve", "linear")) for p in track["points"]]
    values = []
    for q in at:
        if q <= points[0][0]:
            value = float(points[0][1])
        elif q >= points[-1][0]:
            value = float(points[-1][1])
        else:
            (f0, v0, text), (f1, v1, _) = next(pair for pair in zip(points, points[1:]) if pair[0][0] <= q < pair[1][0])
            value = v0 + (v1 - v0) * progress(text, (q - f0) / (f1 - f0), f1 - f0)
            wanted = F(v0) + (F(v1) - F(v0)) * exact(text, (F(q) - f0) / (f1 - f0), f1 - f0)
            check("track", value, wanted, tolerance(text) * abs(v1 - v0) + 1e-12, f"{name} {q}")
        values.append(value)
    found = [{"frame": f0 + (f1 - f0) * t["u"], "value": v0 + (v1 - v0) * t["value"]}
             for (f0, v0, text), (f1, v1, _) in zip(points, points[1:]) if v0 != v1 for t in turns(text, f1 - f0)]
    reached = [float(p[1]) for p in points] + [t["value"] for t in found]
    return {"name": name, "track": track, "durationFrames": duration, "words": words, "at": at, "values": values,
            "min": min(reached), "max": max(reached), "turns": found}


BEZIERS = (
    "bezier(0.25,0.1,0.25,1)", "bezier(0.42,0,1,1)", "bezier(0,0,0.58,1)", "bezier(0.42,0,0.58,1)",
    "bezier(.16,1,.3,1)", "bezier(0.3333,0,0.6667,1)", "bezier(0,0,1,1)", "bezier(1,0,0,1)", "bezier(0,1,0,1)",
    "bezier(1,0,1,0)", "bezier(0,0,0,1)", "bezier(.34,1.56,.64,1)", "bezier(0.36,0,0.66,-0.56)",
    "bezier(0.68,-0.6,0.32,1.6)", "bezier(0,2,1,-1)", "bezier(0.5,2,0.5,2)", "bezier(0.2,-1,0.8,0.6667)",
    "bezier(0.1234,0.5678,0.8765,1.4321)",
    "bezier(0.3,1.2,0.6,1.5333)", "bezier(0.4,-0.2,0.6,0.1333)",
)
SPEEDS = ("speed(0,0)", "speed(0,1)", "speed(1,1)", "speed(0.5,0.5)", "speed(0.1,0.3)", "speed(0.2,0.4)", "speed(0.15,0.85)",
          "speed(0.8,1)", "speed(0,.3)", "speed(0.3333,0.6667)")
HOPS = ("elastic(1,0.08)", "elastic(2,0.1)", "elastic(3,.25)", "elastic(4,0.5)", "elastic(1,0)", "bounce(1,0.25)", "bounce(2,0.25)",
        "bounce(3,0.25)", "bounce(4,0.5)", "bounce(3,.1)", "bounce(2,0)", "bounce(1,0.0001)")
FAR = [1, 250, 498, 499, 748, 996]


def curves():
    for text in SIMPLE + SPEEDS + BEZIERS + HOPS:
        yield curve_case(text, 12)
        yield curve_case(text, 7, [1, 2, 3, 4, 5, 6])
        yield curve_case(text, 997, FAR)
    for text in ("ease-in-out", "speed(0.2,0.4)", "bezier(.16,1,.3,1)"):
        yield curve_case(text, 36000, [1, 17999, 35999])


def fits():
    # Shorter than its stretches too: a stretch without a frame is skipped, never a division by zero.
    for text in HOPS:
        for frames in (1, 2, 3, 6, 9, 12, 18, 29):
            yield fit_case(text, frames)


ENTRANCE = {"points": [{"frame": 0, "value": -300, "curve": "speed(0.2,0.4)"}, {"frame": 18, "value": 0}]}
HOP = {"points": [{"frame": 5, "value": 0, "curve": "ease-out"}, {"frame": 11, "value": -24.5, "curve": "bezier(.34,1.56,.64,1)"},
                  {"frame": 20, "value": 0.1, "curve": "hold"}, {"frame": 24, "value": 0.7}, {"frame": 29, "value": 0.3, "curve": "ease-in"}]}


STAMP = {"points": [{"frame": 3, "value": -260, "curve": "bounce(2,0.25)"}, {"frame": 15, "value": 0, "curve": "elastic(2,0.1)"},
                    {"frame": 27, "value": 40.5, "curve": "bounce(4,0.5)"}, {"frame": 29, "value": 0}]}


def many_points(count):
    return {"points": [{"frame": 3 * i, "value": (i * 37) % 101 - 50, "curve": SIMPLE[i % len(SIMPLE)]} for i in range(count)]}


def tracks():
    yield track_case("fixo", {"value": 0.25}, 1, [-5, 0, 3.5, 900])
    yield track_case("entrada; segura antes e depois", ENTRANCE, 60, [-1, 0, 1, 5, 9, 13, 17, 18, 19, 59, 900])
    yield track_case("quadro fracionado", ENTRANCE, 60, [0.25, 3.5, 7.2, 17.999])
    yield track_case("um ponto só", {"points": [{"frame": 10, "value": 7}]}, 30, [0, 10, 29])
    yield track_case("vários trechos, passa do ponto, salto e curva ausente (linear)", HOP, 30, list(range(31)))
    yield track_case("fora de ordem de propósito: mesma resposta", HOP, 30, [19, 6, 28, 11, 5, 20, 12, 23, 24, 7])
    yield track_case("valores iguais: nenhuma curva mexe", {"points": [{"frame": 0, "value": 0.1, "curve": "bezier(0,2,1,-1)"}, {"frame": 9, "value": 0.1}]},
                     10, [0, 3, 6, 9])
    yield track_case("quique e elástico: as batidas caem em quadros inteiros", STAMP, 30, list(range(30)) + [7.5, 21.25])
    yield track_case("palavras e a partir do fim",
                     {"points": [{"word": 3, "value": 0, "curve": "ease-in-out"}, {"word": 4, "value": 1, "curve": "speed(0.1,0.3)"},
                                 {"frame": 6, "from": "end", "value": 1, "curve": "ease-in"}, {"frame": 0, "from": "end", "value": 0}]},
                     90, [0, 12, 16, 20, 50, 83, 84, 86, 89], {"3": 12, "4": 21})
    yield track_case("64 pontos", many_points(64), 200, [0, 1, 2, 3, 4, 94, 95, 96, 97, 188, 189, 199])
    yield track_case("20 minutos, um trecho só", {"points": [{"frame": 0, "value": 0, "curve": "bezier(0.42,0,0.58,1)"}, {"frame": 35999, "value": 360}]},
                     36000, [1, 17999, 18000, 35998, 35999])


INVALID_CURVES = [
    ("", "curve.unknown"), ("Linear", "curve.unknown"), ("ease", "curve.unknown"), ("cubic", "curve.unknown"), ("BEZIER(0,0,1,1)", "curve.unknown"),
    ("cubic-bezier(0.16, 1, 0.3, 1)", "curve.unknown"), ("steps(4)", "curve.unknown"), ("(0,1)", "curve.unknown"), ("\u00a0linear", "curve.unknown"),
    ("Elastic(2,0.1)", "curve.unknown"), ("elastic", "curve.arguments"), ("bounce(", "curve.syntax"), ("elastic(2)", "curve.arguments"),
    ("bounce(2,0.25,1)", "curve.arguments"), ("elastic(2, 0.1)", "curve.space"), ("bounce(two,0.1)", "curve.number"),
    ("elastic(0,0.1)", "curve.range"), ("elastic(5,0.1)", "curve.range"), ("bounce(1.5,0.1)", "curve.range"), ("bounce(-1,0.1)", "curve.range"),
    ("elastic(2,0.5001)", "curve.range"), ("bounce(2,-0.1)", "curve.range"),
    (" linear", "curve.space"), ("linear\n", "curve.space"), ("ease out", "curve.space"), ("bezier (0,0,1,1)", "curve.space"),
    ("bezier(0.16, 1, 0.3, 1)", "curve.space"), ("speed(0.1,0.3 )", "curve.space"),
    ("bezier(0,0,1,1", "curve.syntax"), ("speed(0,1)\n", "curve.syntax"), ("speed(0,1))", "curve.syntax"), ("speed(0,1)x", "curve.syntax"),
    ("speed((0,1)", "curve.number"),
    ("linear()", "curve.arguments"), ("ease-in(0.5)", "curve.arguments"), ("bezier", "curve.arguments"), ("speed()", "curve.arguments"),
    ("bezier(0,16,1,0,3,1)", "curve.arguments"), ("bezier(0.16,1,0.3)", "curve.arguments"), ("speed(0.1)", "curve.arguments"),
    ("speed(0.1;0.3)", "curve.arguments"), ("speed(0.1,0.3,0.5)", "curve.arguments"),
    ("bezier(NaN,0,1,1)", "curve.number"), ("bezier(1e-3,0,1,1)", "curve.number"), ("bezier(Infinity,0,1,1)", "curve.number"),
    ("speed(0.12345,0.5)", "curve.number"), ("speed(+0.1,0.3)", "curve.number"), ("speed(0.,0.3)", "curve.number"), ("speed(.,0.3)", "curve.number"),
    ("speed(00.1,0.3)", "curve.number"), ("speed(,0.3)", "curve.number"), ("speed(0x1,1)", "curve.number"), ("speed(1_0,1)", "curve.number"),
    ("speed(\u0660,1)", "curve.number"), ("speed(--0.1,0.3)", "curve.number"), ("speed(\u22120.1,0.3)", "curve.number"),
    ("bezier(1.0001,0,1,1)", "curve.range"), ("bezier(-0.1,0,1,1)", "curve.range"), ("bezier(0,0,2,1)", "curve.range"),
    ("bezier(0.5,2.0001,0.5,1)", "curve.range"), ("bezier(0.5,0,0.5,-1.0001)", "curve.range"), ("speed(0.4,0.2)", "curve.range"),
    ("speed(-0.1,0.3)", "curve.range"), ("speed(0.1,1.1)", "curve.range"), ("speed(" + "9" * 400 + ",1)", "curve.range"),
]


def pts(*points):
    return {"points": list(points)}


A, B = {"frame": 0, "value": 0}, {"frame": 9, "value": 1}
WORDS = {"3": 12, "4": 12, "5": 11, "6": -2}

# (name, track, [(code, path)]); 30 frames and the words above.
INVALID_TRACKS = [
    ("número solto", 5, [("track.type", "")]),
    ("nulo", None, [("track.type", "")]),
    ("lista solta", [A, B], [("track.type", "")]),
    ("sem fonte", {}, [("track.source", "")]),
    ("duas fontes", {"value": 1, "points": [A, B]}, [("track.source", "")]),
    ("fonte com nome errado", {"keys": [A]}, [("track.unknown_key", "/keys"), ("track.source", "")]),
    ("nome com barra e til", {"value": 1, "a/b~c": 0}, [("track.unknown_key", "/a~1b~0c")]),
    ("fórmula reservada", {"formula": ["+", 1, 2]}, [("track.reserved", "/formula")]),
    ("vínculo reservado", {"link": "scene.progress"}, [("track.reserved", "/link")]),
    ("repetição reservada", {**pts(A, B), "repeat": {"mode": "restart"}}, [("track.reserved", "/repeat")]),
    ("tremor reservado", {"value": 1, "wobble": {"amount": 6}}, [("track.reserved", "/wobble")]),
    ("valor em texto", {"value": "1"}, [("track.value", "/value")]),
    ("valor grande demais", {"value": 1000000.5}, [("track.value", "/value")]),
    ("pontos não são lista", {"points": {"0": A}}, [("track.type", "/points")]),
    ("nenhum ponto", pts(), [("track.count", "/points")]),
    ("65 pontos", many_points(65), [("track.count", "/points")]),
    ("ponto nulo não acusa o vizinho", pts(B, None, B), [("track.type", "/points/1")]),
    ("ponto sem valor e com campo a mais", pts({"frame": 0, "node": "ponte"}, B), [("track.unknown_key", "/points/0/node"), ("track.value", "/points/0/value")]),
    ("sem quadro", pts({"value": 0}, B), [("track.time", "/points/0")]),
    ("quadro e palavra juntos", pts({"frame": 0, "word": 3, "value": 0}, B), [("track.time", "/points/0")]),
    ("quadro quebrado", pts({"frame": 0.5, "value": 0}, B), [("track.time", "/points/0/frame")]),
    ("quadro negativo", pts({"frame": -1, "value": 0}, B), [("track.time", "/points/0/frame")]),
    ("quadro em texto", pts({"frame": "0", "value": 0}, B), [("track.time", "/points/0/frame")]),
    ("from desconhecido", pts({"frame": 0, "from": "start", "value": 0}, B), [("track.time", "/points/0/from")]),
    ("from com palavra", pts({"word": 3, "from": "end", "value": 0}), [("track.time", "/points/0/from")]),
    ("depois do fim", pts(A, {"frame": 30, "value": 1}), [("track.duration", "/points/1/frame")]),
    ("antes do começo, contando do fim", pts({"frame": 30, "from": "end", "value": 1}, A), [("track.duration", "/points/0/frame")]),
    ("palavra antes da camada", pts({"word": 6, "value": 1}, A), [("track.duration", "/points/0/word")]),
    ("palavra que não existe", pts({"word": 99, "value": 1}, A), [("track.word", "/points/0/word")]),
    ("palavra negativa", pts({"word": -1, "value": 1}, A), [("track.word", "/points/0/word")]),
    ("mesmo quadro", pts(A, A), [("track.order", "/points/1/frame")]),
    ("fora de ordem", pts(B, A), [("track.order", "/points/1/frame")]),
    ("duas palavras no mesmo quadro", pts({"word": 3, "value": 0}, {"word": 4, "value": 1}), [("track.order", "/points/1/word")]),
    ("palavras invertidas", pts({"word": 4, "value": 0}, {"word": 5, "value": 1}), [("track.order", "/points/1/word")]),
    ("o fim cai antes do ponto anterior", pts({"frame": 25, "value": 0}, {"frame": 10, "from": "end", "value": 1}), [("track.order", "/points/1/frame")]),
    ("curva que não é texto", pts({**A, "curve": None}, B), [("track.type", "/points/0/curve")]),
    ("elástico fora da faixa", pts({**A, "curve": "elastic(9,0.08)"}, B), [("curve.range", "/points/0/curve")]),
    ("curva errada no último ponto também é recusada", pts(A, {**B, "curve": "ease"}), [("curve.unknown", "/points/1/curve")]),
    ("vários erros de uma vez", {**pts({**B, "curve": "speed(0.4,0.2)"}, {"frame": 9, "value": True}), "wobble": 1},
     [("track.reserved", "/wobble"), ("curve.range", "/points/0/curve"), ("track.value", "/points/1/value"), ("track.order", "/points/1/frame")]),
]

# What a validator cannot know because of another error is not reported: (name, track, duration or None, words, issues).
# words: a map; None when the narration has an error; "none" when there is no narration.
LATE = pts({"frame": 0, "value": 0}, {"frame": 500, "value": 1})
BY_WORD = pts({"word": 3, "value": 0}, {"frame": 20, "value": 1})
FROM_END = pts({"frame": 5, "from": "end", "value": 0}, {"frame": 0, "from": "end", "value": 1})
PARTIAL_TIMING = [
    ("duração desconhecida: o fim não é conferido", LATE, None, {}, []),
    ("duração desconhecida: a ordem continua conferida", pts(B, A), None, {}, [("track.order", "/points/1/frame")]),
    ("duração desconhecida: ponto a partir do fim fica sem quadro", FROM_END, None, {}, []),
    ("sem narração, ponto por palavra é erro", BY_WORD, 30, "none", [("track.word", "/points/0/word")]),
    ("narração com erro: a palavra não é conferida", BY_WORD, 30, None, []),
    ("narração com erro: o resto continua conferido", pts({"word": 3, "value": 0}, {**B, "curve": "ease"}), 30, None, [("curve.unknown", "/points/1/curve")]),
]


def segment(text, frames, start=0, end=1):
    return pts({"frame": 0, "value": start, "curve": text}, {"frame": frames, "value": end})


# (name, track, [(code, path)]): good tracks, 60 frames.
WARNINGS = [
    ("fixo", {"value": 1}, []),
    ("trecho de 3 quadros", segment("ease-out", 3), [("track.segment_short", "/points/0/curve")]),
    ("trecho de 4 quadros", segment("ease-out", 4), []),
    ("curto, mas reto", segment("linear", 1), []),
    ("curto, mas é um salto pedido", segment("hold", 1), []),
    ("curto, mas nada se move", segment("ease-in", 2, 5, 5), []),
    ("rampa de subida com 1,2 quadro", segment("speed(0.1,0.3)", 12), [("track.ramp_short", "/points/0/curve")]),
    ("rampa de freio com 1,2 quadro", segment("speed(0.7,0.9)", 12), [("track.ramp_short", "/points/0/curve")]),
    ("rampas de 2 quadros exatos", segment("speed(0.2,0.8)", 10), []),
    ("rampa zero foi pedida", segment("speed(0,0.5)", 10), []),
    ("trecho curto com rampa: um aviso só", segment("speed(0.2,0.4)", 3), [("track.segment_short", "/points/0/curve")]),
    ("quique com folga", segment("bounce(2,0.25)", 12), []),
    ("quique curto: um pulo com 1 quadro", segment("bounce(2,0.25)", 6), [("track.stretch_short", "/points/0/curve")]),
    ("elástico curto", segment("elastic(4,0.1)", 9), [("track.stretch_short", "/points/0/curve")]),
    ("elástico em 3 quadros: um aviso só", segment("elastic(1,0.1)", 3), [("track.segment_short", "/points/0/curve")]),
    ("quique que não se move", segment("bounce(4,0.5)", 6, 5, 5), []),
    ("um aviso por trecho", pts({"frame": 0, "value": 0, "curve": "ease-in"}, {"frame": 2, "value": 1, "curve": "speed(0.05,1)"}, {"frame": 12, "value": 0}),
     [("track.segment_short", "/points/0/curve"), ("track.ramp_short", "/points/1/curve")]),
]

# (name, track, min, max, [paths of track.range])
RANGES = [
    ("fixo dentro", {"value": 1}, 0, 1, []),
    ("fixo fora", {"value": 1.01}, 0, 1, ["/value"]),
    ("chega exatamente a 100%", pts({**A, "curve": "bezier(.16,1,.3,1)"}, B), 0, 1, []),
    ("a curva passa de 100%", pts({**A, "curve": "bezier(.34,1.56,.64,1)"}, B), 0, 1, ["/points/0/curve"]),
    ("descendo, passa de 0%", pts({"frame": 0, "value": 1, "curve": "bezier(.34,1.56,.64,1)"}, {"frame": 9, "value": 0}), 0, 1, ["/points/0/curve"]),
    ("passa do ponto, mas cabe", pts({**A, "curve": "bezier(.34,1.56,.64,1)"}, {"frame": 9, "value": 0.9}), 0, 1, []),
    ("ponto fora: só o ponto é acusado", pts({**A, "curve": "bezier(.34,1.56,.64,1)"}, {"frame": 9, "value": 1.2}), 0, 1, ["/points/1/value"]),
    ("o elástico passa de 100%", pts({**A, "curve": "elastic(1,0.08)"}, B), 0, 1, ["/points/0/curve"]),
    ("o quique nunca passa", pts({**A, "curve": "bounce(3,0.5)"}, B), 0, 1, []),
    ("sai dos dois lados: um aviso só", pts({**A, "curve": "bezier(0.68,-0.6,0.32,1.6)"}, B), 0, 1, ["/points/0/curve"]),
]

ROUNDING = [(0, 0), (0.49, 0), (0.5, 1), (1.5, 2), (2.5, 3), (262.5, 263), (-0.49, 0), (-0.5, 0), (-1.5, -1), (-2.5, -2), (-2.51, -3)]


def build():
    return {
        "curves": list(curves()),
        "extents": [extent_case(text) for text in SIMPLE + SPEEDS + BEZIERS + HOPS],
        "fits": list(fits()),
        "invalidCurves": [{"curve": text, "code": code} for text, code in INVALID_CURVES],
        "tracks": list(tracks()),
        "invalidTracks": {"durationFrames": 30, "words": WORDS,
                          "cases": [{"name": n, "track": t, "issues": [{"code": c, "path": p} for c, p in found]} for n, t, found in INVALID_TRACKS]},
        "partialTiming": [{"name": n, "track": t, "durationFrames": d, "words": w, "issues": [{"code": c, "path": p} for c, p in found]}
                          for n, t, d, w, found in PARTIAL_TIMING],
        "warnings": [{"name": n, "track": t, "durationFrames": 60, "issues": [{"code": c, "path": p} for c, p in found]} for n, t, found in WARNINGS],
        "ranges": [{"name": n, "track": t, "durationFrames": 30, "min": lo, "max": hi, "paths": p} for n, t, lo, hi, p in RANGES],
        "rounding": [{"value": v, "pixel": p} for v, p in ROUNDING],
    }


def serialize(fixture):
    """One case per line: a changed number shows as one line of the diff. ASCII only: the invisible characters stay visible."""
    def line(value):
        return json.dumps(value, allow_nan=False)

    def rows(items, indent):
        return "[\n" + ",\n".join(indent + "  " + line(item) for item in items) + "\n" + indent + "]"

    parts = []
    for key, value in fixture.items():
        if key == "invalidTracks":
            text = ('{\n    "durationFrames": ' + line(value["durationFrames"]) + ',\n    "words": ' + line(value["words"])
                    + ',\n    "cases": ' + rows(value["cases"], "    ") + "\n  }")
        else:
            text = rows(value, "  ")
        parts.append(f'  "{key}": {text}')
    return "{\n" + ",\n".join(parts) + "\n}\n"


if __name__ == "__main__":
    text = serialize(build())
    for kind, gap in worst.items():
        print(f"{kind}: largest gap to the exact value {gap:.1e}")
    if "--write" in sys.argv[1:]:
        TARGET.write_text(text, encoding="utf-8", newline="\n")
    elif not TARGET.exists() or TARGET.read_bytes() != text.encode("utf-8"):
        raise SystemExit("curves.json is not what this script writes")

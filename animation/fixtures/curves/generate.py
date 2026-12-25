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


# ---- repetition ----

def natural(repeat, length, frames):
    """Passes and stop of a repetition without `passes` or cut: (whole laps, frame of the clock where it stops)."""
    pause = repeat.get("pauseFrames", 0)
    lap = (length + pause) * (2 if repeat["mode"] == "ping-pong" else 1)
    room = frames + pause
    if repeat["finish"] == "fit":
        laps = max(1, (2 * room + lap) // (2 * lap))
    elif repeat["finish"] == "brake":
        laps = (2 * room - 15) // (2 * lap)
    else:
        laps = room // lap
    return laps, laps * lap - pause


def place(repeat, length, frames, k):
    """1. In the order of the contract: whole numbers until the last division. (frame between the points, pass)."""
    mode, pause = repeat["mode"], repeat.get("pauseFrames", 0)
    unit, width = 1, length
    if "periodFrames" in repeat:
        unit, width = 10000, math.floor(repeat["periodFrames"] * 10000 + 0.5)
        pause = pause * unit
    ways = 2 if mode == "ping-pong" else 1
    time, scale, stop = k * unit, 1, None
    if "passes" in repeat:
        passes = repeat["passes"]
        stop = passes * (width + pause) - pause
    elif repeat["finish"] != "cut":
        laps, stop = natural({**repeat, "pauseFrames": pause}, width, frames * unit)
        passes = laps * ways
        if repeat["finish"] == "fit":
            time, scale = k * stop, frames
        if repeat["finish"] == "brake":
            brake = 2 * (frames - stop)
            start = frames - brake
            slow = min(k, frames) - start
            scale = 2 * brake
            time = scale * k if slow <= 0 else scale * start + scale * slow - slow * slow
    if stop is not None and time >= stop * scale:
        return (0 if mode == "ping-pong" and passes % 2 == 0 else length), passes - 1
    half = (width + pause) * scale
    lap = math.floor(time / half)
    gone = min(time - lap * half, width * scale)
    if mode == "ping-pong" and lap % 2:
        gone = width * scale - gone
    return gone * length / (width * scale), lap


def exact_place(repeat, length, frames, k):
    """2. By walking: the time of the clock is the area under its speed, and the passes are taken from it one after another."""
    mode, pause = repeat["mode"], F(repeat.get("pauseFrames", 0))
    width = F(str(repeat.get("periodFrames", length)))
    time, left = F(k), math.inf
    if "passes" in repeat:
        left = repeat["passes"]
    elif repeat["finish"] != "cut":
        laps, stop = natural(repeat, length, frames)
        left = laps * (2 if mode == "ping-pong" else 1)
        if repeat["finish"] == "fit":
            time = F(k) * F(stop, frames)
        if repeat["finish"] == "brake":
            brake = 2 * (frames - stop)
            slow = max(F(0), min(F(k), F(frames)) - (frames - brake))
            # The speed falls in a straight line from 1 to 0.
            time = min(F(k), F(frames)) - slow + slow * (1 + (1 - slow / brake)) / 2 if brake else F(k)
    lap, back = 0, False
    while time >= width and left > 1:
        if time < width + pause:
            time = width
            break
        time -= width + pause
        lap, back, left = lap + 1, mode == "ping-pong" and not back, left - 1
    share = min(time, width) / width
    return length * (1 - share if back else share), lap


# ---- wobble ----

PRIME = 67108859


def fnv_mix(text):
    value = 0x811C9DC5
    for unit in text.encode("ascii"):
        value = (value ^ unit) * 0x01000193 % 2 ** 32
    value = (value + 0x9E3779B9) % 2 ** 32
    value = (value ^ value >> 16) * 0x21F0AAAD % 2 ** 32
    value = (value ^ value >> 15) * 0x735A2D97 % 2 ** 32
    return value ^ value >> 15


def draw(wobble, axis, n):
    """Whole number of the n-th point: two cubes, which have no short cycle to be seen."""
    x = (fnv_mix(f"s:wobble:v1:{wobble['seed']}:{axis}") % PRIME + n * 15485863) % PRIME
    for add in (12345701, 33554393):
        x = (x ** 3 + add) % PRIME
    return x


def shake(wobble, axis, duration, q):
    """What the wobble adds at frame q: (in the order of the contract, exact)."""
    rate = math.floor(4 * wobble["hz"] * 1000 + 0.5)
    whole, points, time = 30000, None, q * rate
    if "loopFrames" in wobble:
        whole = wobble["loopFrames"]
        points = math.floor(rate * whole / 30000 + 0.5)
        time = q % whole * points
    i = math.floor(time / whole)
    drawn = [draw(wobble, axis, n % points if points else n) for n in range(i, i + 4)]

    p0, p1, p2, p3 = (x / PRIME * 2 - 1 for x in drawn)
    u = (time - i * whole) / whole
    v = 1 - u
    soft = (v * v * v * p0 + (3 * u * u * u - 6 * u * u + 4) * p1 + (-3 * u * u * u + 3 * u * u + 3 * u + 1) * p2 + u * u * u * p3) / 6
    s = u * u * (3 - 2 * u)
    dry = p1 * (1 - s) + p2 * s
    noise = (1 - wobble["smooth"]) * dry + wobble["smooth"] * soft

    # The spline again, by repeated averages of its neighbours (de Boor) instead of its polynomial.
    e = [F(2 * x, PRIME) - 1 for x in drawn]
    t = (F(q) * rate if points is None else F(q) % whole * points) / whole - i
    a = [(e[n] * (n + 1 - t) + e[n + 1] * (2 - n + t)) / 3 for n in range(3)]
    b = [(a[n] * (n + 1 - t) + a[n + 1] * (1 - n + t)) / 2 for n in range(2)]
    curve = b[0] * (1 - t) + b[1] * t
    step = e[1] + (e[2] - e[1]) * (3 * t ** 2 - 2 * t ** 3)
    smooth = F(str(wobble["smooth"]))
    wanted = step + (curve - step) * smooth
    if points is not None:
        return wobble["amount"] * noise, F(str(wobble["amount"])) * wanted

    last = duration - 1
    if q <= 0 or q >= last:
        return 0.0, F(0)
    fade = max(1, min(8, last // 3))
    near, far = min(q / fade, 1), min((last - q) / fade, 1)
    window = (near * near * (3 - 2 * near)) * (far * far * (3 - 2 * far))
    ends = [min(F(side) / fade, F(1)) for side in (F(q), last - F(q))]
    return wobble["amount"] * window * noise, F(str(wobble["amount"])) * wanted * math.prod(3 * x ** 2 - 2 * x ** 3 for x in ends)


# ---- tracks ----

def frame_of(point, duration, words):
    if "word" in point:
        return words[str(point["word"])]
    return duration - 1 - point["frame"] if "from" in point else point["frame"]


def track_case(name, track, duration, at, words=None, prop=None):
    """The plain value, then what the two modifiers do to it."""
    words = words or {}
    case = plain_case(name, track, duration, at, words)
    if prop:
        case["prop"] = prop
    if repeat := track.get("repeat"):
        points = [(frame_of(p, duration, words), p["value"]) for p in track["points"]]
        (first, a), (last, b) = points[0], points[-1]
        gain = b - a if repeat["mode"] == "add" else 0
        length, frames = last - first, duration - 1 - first
        case["values"] = []
        for q in at:
            here, lap = (0, 0) if q <= first else place(repeat, length, frames, q - first)
            wanted, exact_lap = (F(0), 0) if q <= first else exact_place(repeat, length, frames, F(q - first))
            check("place", here, wanted, 1e-12, f"{name} {q}")
            if lap != exact_lap:
                raise SystemExit(f"{name} {q}: pass {lap}, and walking {exact_lap}")
            case["values"].append(plain_case(name, {"points": track["points"]}, duration, [first + here], words)["values"][0] + lap * gain)
        begun = place(repeat, length, frames, frames)[1] if gain else 0
        case["min"], case["max"] = case["min"] + min(0, begun * gain), case["max"] + max(0, begun * gain)
    if wobble := track.get("wobble"):
        for i, q in enumerate(at):
            got, wanted = shake(wobble, {"rotation": "r"}.get(prop, prop or "x"), duration, q)
            check("wobble", got, wanted, 1e-13 * wobble["amount"], f"{name} {q}")
            case["values"][i] = case["values"][i] + got
        case["min"], case["max"] = case["min"] - wobble["amount"], case["max"] + wobble["amount"]
    return case


def plain_case(name, track, duration, at, words):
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


def there(start, end, *rest, curve="linear"):
    """From start to end, both (frame, value); then repeat and wobble."""
    track = {"points": [{"frame": start[0], "value": start[1], "curve": curve}, {"frame": end[0], "value": end[1]}]}
    for modifiers in rest:
        track.update(modifiers)
    return track


def rep(mode, **fields):
    return {"repeat": {"mode": mode, **fields}}


def wob(amount, hz, smooth, seed, **fields):
    return {"wobble": {"amount": amount, "hz": hz, "smooth": smooth, "seed": seed, **fields}}


def live():
    """Repetition and wobble. Every case is asked out of order somewhere: nothing may depend on the frame before."""
    short, shuffled = ((0, 0), (3, 3)), [11, 0, 7, 3, 9, 1, 15, 8, 5]
    every = list(range(16))
    yield track_case("vai e volta, três idas com pausa de 1", there(*short, rep("ping-pong", passes=3, pauseFrames=1)), 16, every)
    yield track_case("vai e volta par termina onde começou", there(*short, rep("ping-pong", passes=2)), 16, every)
    yield track_case("os mesmos quadros fora de ordem", there(*short, rep("ping-pong", passes=3, pauseFrames=1)), 16, shuffled)
    yield track_case("de novo do começo, com espera", there((4, 0), (7, 3), rep("restart", passes=2, pauseFrames=2)), 16, every)
    yield track_case("soma: cada volta parte de onde a outra chegou", there(*short, rep("add", passes=4, pauseFrames=1)), 16, every)
    yield track_case("soma para trás", there((0, 0.1), (3, -0.2), rep("add", finish="cut")), 16, every)
    yield track_case("cortada no fim", there(*short, rep("ping-pong", finish="cut", pauseFrames=1)), 16, every)
    yield track_case("última volta inteira e parada", there((1, 0), (4, 3), rep("restart", finish="lap")), 16, every)
    yield track_case("esticada para fechar no fim", there(*short, rep("restart", finish="fit")), 15, every)
    yield track_case("vai e volta apertado para fechar no fim", there(*short, rep("ping-pong", finish="fit", pauseFrames=1), curve="ease-in-out"), 15, every)
    yield track_case("freia e para no fim de uma volta", there(*short, rep("add", finish="brake")), 40, list(range(40)))
    yield track_case("freia de volta ao começo", there((2, -5), (12, 5), rep("ping-pong", finish="brake", pauseFrames=2), curve="ease-in-out"), 100, list(range(0, 100, 3)) + [99, 98, 97])
    yield track_case("no compasso de 128 batidas por minuto", there((0, 1), (6, 1.06), rep("restart", finish="cut", periodFrames=14.0625), curve="ease-out"), 120, list(range(0, 120, 7)))
    yield track_case("no compasso, vai e volta com número contado", there((3, 0), (9, 1), rep("ping-pong", passes=5, periodFrames=7.0313, pauseFrames=1)), 60, list(range(0, 60)))
    yield track_case("quique que se repete", there((0, 0), (12, -40), rep("restart", finish="lap", pauseFrames=6), curve="bounce(2,0.25)"), 60, list(range(60)))
    yield track_case("20 minutos: qualquer quadro direto", there((0, -8), (45, 8), rep("ping-pong", finish="lap"), curve="ease-in-out"), 36000, [35999, 1, 35998, 17999, 18000, 20000])

    yield track_case("tremor de um valor fixo", {"value": 0, **wob(6, 0.5, 0.8, 7)}, 90, list(range(0, 90, 4)) + [88, 89, 87, 3])
    yield track_case("tremor seco e rápido", {"value": 100.5, **wob(3, 3.5, 0, 11)}, 60, list(range(60)), prop="y")
    yield track_case("tremor do giro tem o próprio sorteio", {"value": 0, **wob(0.8, 1.25, 1, 7)}, 40, [20, 3, 39, 38, 1, 0, 25], prop="rotation")
    yield track_case("tremor numa camada curta", {"value": 0, **wob(1, 3, 0.5, 2147483647)}, 5, [0, 1, 2, 3, 4], prop="scale")
    yield track_case("tremor numa camada de 1 quadro", {"value": 7, **wob(1, 3, 0.5, 0)}, 1, [0])
    yield track_case("tremor que fecha a volta", {"value": 0, **wob(1, 1, 1, 7, loopFrames=60)}, 180, [0, 60, 120, 17, 77, 137, 59, 119, 179])
    yield track_case("tremor de 20 minutos", {"value": 0, **wob(1, 3, 1, 7)}, 40000, [300, 35999, 17, 1, 39998, 39999])
    yield track_case("quadro quebrado", {"value": 0, **wob(2, 1.2345, 0.3, 5)}, 90, [0.5, 12.25, 44.75, 88.5])
    yield track_case("entra, balança e treme", there((0, -300), (15, 0), wob(4, 0.8, 1, 3), curve="speed(0.2,0.4)"), 60, list(range(0, 60, 3)))
    yield track_case("repete e treme", there((0, -5), (20, 5), rep("ping-pong", finish="brake"), wob(1.5, 2, 0.5, 9), curve="ease-in-out"), 90, list(range(0, 90, 5)) + [89])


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
    ("repetição sem nada dentro", {**pts(A, B), "repeat": {}}, [("track.repeat", "/repeat/mode"), ("track.repeat", "/repeat")]),
    ("repetição que não é objeto", {**pts(A, B), "repeat": "loop"}, [("track.type", "/repeat")]),
    ("repetição de um valor fixo", {"value": 1, **rep("restart", passes=2)}, [("track.repeat", "/repeat")]),
    ("repetição de um ponto só", {**pts(A), **rep("restart", passes=2)}, [("track.repeat", "/repeat")]),
    ("dois jeitos de terminar", {**pts(A, B), **rep("add", passes=2, finish="cut")}, [("track.repeat", "/repeat")]),
    ("jeito de repetir que não existe", {**pts(A, B), **rep("reverse", passes=2)}, [("track.repeat", "/repeat/mode")]),
    ("fim que não existe", {**pts(A, B), **rep("add", finish="stop")}, [("track.repeat", "/repeat/finish")]),
    ("passadas quebradas, pausa negativa e nome errado", {**pts(A, B), **rep("add", passes=2.5, pauseFrames=-1, times=3)},
     [("track.repeat", "/repeat/passes"), ("track.repeat", "/repeat/pauseFrames"), ("track.unknown_key", "/repeat/times")]),
    ("nenhuma passada", {**pts(A, B), **rep("add", passes=0)}, [("track.repeat", "/repeat/passes")]),
    ("não cabe uma volta", {**pts(A, {"frame": 20, "value": 1}), **rep("ping-pong", finish="lap")}, [("track.repeat", "/repeat/finish")]),
    ("cabe a volta, mas não o freio", {**pts(A, {"frame": 25, "value": 1}), **rep("restart", finish="brake")}, [("track.repeat", "/repeat/finish")]),
    ("período com casas demais", {**pts(A, B), **rep("restart", finish="cut", periodFrames=14.06251)}, [("track.repeat", "/repeat/periodFrames")]),
    ("período em texto", {**pts(A, B), **rep("restart", finish="cut", periodFrames="14")}, [("track.repeat", "/repeat/periodFrames")]),
    ("período com freio", {**pts(A, B), **rep("restart", finish="brake", periodFrames=14)}, [("track.repeat", "/repeat/periodFrames")]),
    ("período tira a batida do quadro", there((0, 0), (9, 1), rep("restart", finish="cut", periodFrames=14.5), curve="bounce(1,0.25)"), [("track.repeat", "/points/0/curve")]),
    ("salto em vai e volta", there((0, 0), (9, 1), rep("ping-pong", passes=2), curve="hold"), [("track.repeat", "/points/0/curve")]),
    ("com erro nos pontos, a repetição não é lida", {**pts(B, A), "repeat": 1}, [("track.order", "/points/1/frame")]),
    ("tremor sem os números", {"value": 1, "wobble": {"amount": 6}},
     [("track.wobble", "/wobble/hz"), ("track.wobble", "/wobble/smooth"), ("track.wobble", "/wobble/seed")]),
    ("tremor que não é objeto", {"value": 1, "wobble": 6}, [("track.type", "/wobble")]),
    ("tremor rápido demais", {"value": 1, **wob(6, 3.51, 1, 7)}, [("track.wobble", "/wobble/hz")]),
    ("tremor fora das faixas", {"value": 1, **wob(0, 0, 1.1, 0.5)},
     [("track.wobble", "/wobble/amount"), ("track.wobble", "/wobble/hz"), ("track.wobble", "/wobble/smooth"), ("track.wobble", "/wobble/seed")]),
    ("semente em texto e nome errado", {"value": 1, "wobble": {"amount": 1, "hz": 1, "smooth": 1, "seed": "a", "speed": 2}},
     [("track.wobble", "/wobble/seed"), ("track.unknown_key", "/wobble/speed")]),
    ("volta curta demais para o tremor", {"value": 1, **wob(6, 0.5, 1, 7, loopFrames=30)}, [("track.wobble", "/wobble/loopFrames")]),
    ("valor em texto", {"value": "1"}, [("track.value", "/value")]),
    ("valor grande demais", {"value": 1000000.5}, [("track.value", "/value")]),
    ("pontos não são lista", {"points": {"0": A}}, [("track.type", "/points")]),
    ("nenhum ponto", pts(), [("track.count", "/points")]),
    ("65 pontos", many_points(65), [("track.count", "/points")]),
    ("ponto nulo não acusa o vizinho", pts(B, None, B), [("track.type", "/points/1")]),
    ("ponto sem valor e com campo a mais", pts({"frame": 0, "lugar": "ponte"}, B), [("track.unknown_key", "/points/0/lugar"), ("track.value", "/points/0/value")]),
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
     [("track.type", "/wobble"), ("curve.range", "/points/0/curve"), ("track.value", "/points/1/value"), ("track.order", "/points/1/frame")]),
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


PARTIAL_TIMING += [
    ("duração desconhecida: o fim da repetição não é conferido", there((0, 0), (900, 1), rep("restart", finish="lap")), None, {}, []),
    ("duração desconhecida: o jeito de repetir continua conferido", there((0, 0), (9, 1), rep("x", finish="lap")), None, {}, [("track.repeat", "/repeat/mode")]),
    ("duração desconhecida: o tremor continua conferido", {"value": 0, **wob(1, 9, 1, 7)}, None, {}, [("track.wobble", "/wobble/hz")]),
    ("narração com erro: a repetição por palavra não é conferida", {**BY_WORD, **rep("restart", finish="lap")}, 30, None, []),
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

WARNINGS += [
    ("volta ao começo com salto", segment("linear", 9) | rep("restart", passes=3), [("track.repeat_seam", "/repeat/mode")]),
    ("salto depois de uma pausa foi pedido", segment("linear", 9) | rep("restart", passes=3, pauseFrames=6), []),
    ("termina onde começou: não há salto", {**pts(A, B, {"frame": 18, "value": 0}), **rep("restart", passes=2)}, []),
    ("uma passada só não salta", segment("linear", 9) | rep("restart", passes=1), []),
    ("vai e volta", segment("ease-in-out", 9) | rep("ping-pong", passes=4), []),
    ("passadas demais para o tempo", segment("linear", 20) | rep("ping-pong", passes=4), [("track.repeat_cut", "/repeat/passes")]),
    ("quique de trás para a frente", segment("bounce(1,0.25)", 12) | rep("ping-pong", passes=2), [("track.repeat_curve", "/points/0/curve")]),
    ("elástico esticado", segment("elastic(1,0.1)", 12) | rep("add", finish="fit"), [("track.repeat_curve", "/points/0/curve")]),
    ("elástico que recomeça", segment("elastic(1,0.1)", 12) | rep("add", finish="lap"), []),
    ("tremor não avisa", {"value": 1, **wob(6, 0.5, 1, 7)}, []),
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

RANGES += [
    ("a soma das voltas sai", there((0, 0), (9, 1), rep("add", passes=3)), 0, 2.5, ["/repeat/mode"]),
    ("a soma das voltas cabe", there((0, 0), (9, 1), rep("add", passes=3)), 0, 3, []),
    ("só conta o que começa no tempo da camada", there((0, 0), (9, 1), rep("add", passes=30)), 0, 4, []),
    ("o tremor sai", {"value": 1, **wob(0.1, 1, 1, 7)}, 0, 1, ["/wobble/amount"]),
    ("o tremor cabe", {"value": 0.9, **wob(0.1, 1, 1, 7)}, 0, 1, []),
    ("o ponto fora é acusado antes do tremor", {"value": 1.1, **wob(0.1, 1, 1, 7)}, 0, 1, ["/value"]),
]

# ---- links ----

# On the frames of a layer of 60 that starts on frame 20 of a scene of 100, which starts on frame 230 of a video of 900.
CLOCKS = {"layer.progress": (0, 60), "scene.progress": (-20, 100), "video.progress": (-250, 900)}


def link_case(name, track, clocks=None):
    clocks = {**CLOCKS, **(clocks or {})}
    start, frames = clocks[track["link"]]
    low, high = track.get("from", [0, 1])
    a, b = track.get("to", [0, 1])
    text, late, duration = track.get("curve", "linear"), track.get("offsetFrames", 0), 60
    f0, f1 = (start + (frames - 1) - (1 - share) * max(1, frames - 1) + late for share in (low, high))
    at, values = [0, 7, 20, 31.5, 59], []
    for q in at:
        value = float(a if q <= f0 else b if q >= f1 else a + (b - a) * progress(text, (q - f0) / (f1 - f0)))
        # By the definition: the share of the source at this frame, held at the ends of `from`.
        share = F(1) if frames == 1 else (F(q) - late - start) / (frames - 1)
        gone = min(F(1), max(F(0), (share - F(str(low))) / (F(str(high)) - F(str(low)))))
        if frames > 1:
            check("link", value, F(a) + (F(b) - F(a)) * exact(text, gone), tolerance(text) * abs(b - a) + 1e-11, f"{name} {q}")
        values.append(value)
    found = [a + (b - a) * t["value"] for t in turns(text)] if a != b else []
    sampled = [f(f0) for f in (math.floor, math.ceil)] + [f(f1) for f in (math.floor, math.ceil)]
    sampled += [f(f0 + (f1 - f0) * t["u"]) for t in (turns(text) if a != b else []) for f in (math.floor, math.ceil)]
    return {"name": name, "track": track, "durationFrames": duration, "clocks": {key: {"start": s, "frames": n} for key, (s, n) in clocks.items()},
            "at": at, "values": values, "min": min(a, b, *found), "max": max(a, b, *found), "frames": sampled}


LINKS = [
    ("0 no primeiro quadro da camada e 1 no último", {"link": "layer.progress"}, None),
    ("tempo da cena, em pixels", {"link": "scene.progress", "to": [0, 880]}, None),
    ("tempo do vídeo, descendo", {"link": "video.progress", "to": [1, 0]}, None),
    ("um trecho da fonte, com curva", {"link": "scene.progress", "from": [0.25, 0.6], "to": [-300, 40], "curve": "speed(0.2,0.4)"}, None),
    ("atrasado, com curva que passa do ponto", {"link": "layer.progress", "offsetFrames": 12, "to": [0, 100], "curve": "bezier(.34,1.56,.64,1)"}, None),
    ("adiantado", {"link": "layer.progress", "offsetFrames": -30}, None),
    ("fonte de um quadro só: já acabou", {"link": "layer.progress", "to": [5, 9]}, {"layer.progress": (0, 1)}),
]
OTHER = {"link": "other.value", "of": "a", "prop": "x", "from": [0, 9], "to": [0, 1]}
PLACE = {"link": "other.x", "of": "a", "at": [540, 960], "from": [0, 1080], "to": [0, 1080]}
SCENE = {"link": "scene.progress"}


def without(track, *keys):
    return {key: value for key, value in track.items() if key not in keys}


INVALID_LINKS = [
    ("outra camada, sem erro", OTHER, []),
    ("lugar de outra camada, sem erro", PLACE, []),
    ("com tremor, sem erro", {**SCENE, **wob(0.1, 1, 0.5, 7)}, []),
    ("fonte que não existe", {"link": "scene.frame"}, [("track.link", "/link")]),
    ("fonte que não é texto", {"link": {"of": "a"}}, [("track.link", "/link")]),
    ("duas fontes", {**SCENE, "value": 1}, [("track.source", "")]),
    ("não se repete", {**SCENE, **rep("restart", finish="lap")}, [("track.repeat", "/repeat")]),
    ("propriedade desconhecida", {**SCENE, "if": 1}, [("track.unknown_key", "/if")]),
    ("of, prop e at só com outra camada", {**SCENE, "of": "a", "prop": "x", "at": [0, 0]}, [("track.link", "/of"), ("track.link", "/prop"), ("track.link", "/at")]),
    ("at não é de um valor", {**OTHER, "at": [0, 0]}, [("track.link", "/at")]),
    ("prop não é de um lugar", {**PLACE, "prop": "x"}, [("track.link", "/prop")]),
    ("faltam of e prop", without(OTHER, "of", "prop"), [("track.link", "/of"), ("track.link", "/prop")]),
    ("falta at", without(PLACE, "at"), [("track.link", "/at")]),
    ("de outra camada, from e to são obrigatórios", without(PLACE, "from", "to"), [("track.link", "/from"), ("track.link", "/to")]),
    ("faixa de largura zero", {**SCENE, "from": [0.5, 0.5]}, [("track.link", "/from")]),
    ("faixa ao contrário", {**OTHER, "from": [9, 0]}, [("track.link", "/from")]),
    ("andamento fora de 0 a 1", {**SCENE, "from": [0, 1.5]}, [("track.link", "/from")]),
    ("três números", {**SCENE, "to": [0, 1, 2]}, [("track.link", "/to")]),
    ("texto no lugar de número", {**SCENE, "to": [0, "1"]}, [("track.link", "/to")]),
    ("número grande demais", {**SCENE, "to": [0, 1000001]}, [("track.link", "/to")]),
    ("atraso partido", {**SCENE, "offsetFrames": 1.5}, [("track.link", "/offsetFrames")]),
    ("atraso maior que o vídeo", {**SCENE, "offsetFrames": -36001}, [("track.link", "/offsetFrames")]),
    ("curva contada em quadros", {**SCENE, "curve": "bounce(2,0.25)"}, [("track.link", "/curve")]),
    ("curva hold", {**SCENE, "curve": "hold"}, [("track.link", "/curve")]),
    ("curva desconhecida", {**SCENE, "curve": "ease"}, [("curve.unknown", "/curve")]),
    ("curva que não é texto", {**SCENE, "curve": 3}, [("track.type", "/curve")]),
    ("vários erros de uma vez", {**SCENE, "from": [1, 0], "to": 5, "offsetFrames": "1", "curve": "ease"},
     [("track.link", "/from"), ("track.link", "/to"), ("track.link", "/offsetFrames"), ("curve.unknown", "/curve")]),
]
LINK_RANGES = [
    ("cabe", {**OTHER, "to": [0, 1]}, []),
    ("os dois lados fora", {**SCENE, "to": [-1, 2]}, ["/to/0", "/to/1"]),
    ("a curva passa do limite", {**PLACE, "to": [0, 1], "curve": "bezier(.34,1.56,.64,1)"}, ["/curve"]),
    ("o tremor passa do limite", {**SCENE, **wob(0.1, 1, 0.5, 7)}, ["/wobble/amount"]),
]

ROUNDING = [(0, 0), (0.49, 0), (0.5, 1), (1.5, 2), (2.5, 3), (262.5, 263), (-0.49, 0), (-0.5, 0), (-1.5, -1), (-2.5, -2), (-2.51, -3)]


def build():
    return {
        "curves": list(curves()),
        "extents": [extent_case(text) for text in SIMPLE + SPEEDS + BEZIERS + HOPS],
        "fits": list(fits()),
        "invalidCurves": [{"curve": text, "code": code} for text, code in INVALID_CURVES],
        "tracks": list(tracks()) + list(live()),
        "invalidTracks": {"durationFrames": 30, "words": WORDS,
                          "cases": [{"name": n, "track": t, "issues": [{"code": c, "path": p} for c, p in found]} for n, t, found in INVALID_TRACKS]},
        "partialTiming": [{"name": n, "track": t, "durationFrames": d, "words": w, "issues": [{"code": c, "path": p} for c, p in found]}
                          for n, t, d, w, found in PARTIAL_TIMING],
        "warnings": [{"name": n, "track": t, "durationFrames": 60, "issues": [{"code": c, "path": p} for c, p in found]} for n, t, found in WARNINGS],
        "ranges": [{"name": n, "track": t, "durationFrames": 30, "min": lo, "max": hi, "paths": p} for n, t, lo, hi, p in RANGES],
        "links": [link_case(*case) for case in LINKS],
        "invalidLinks": [{"name": n, "track": t, "issues": [{"code": c, "path": p} for c, p in found]} for n, t, found in INVALID_LINKS],
        "linkRanges": [{"name": n, "track": t, "min": 0, "max": 1, "paths": p} for n, t, p in LINK_RANGES],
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

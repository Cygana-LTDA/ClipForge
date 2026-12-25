"""Writes patterns.json, the copies of a pattern every language must reproduce (TypeScript, C#).

    python animation/fixtures/patterns/generate.py           compares with the file on disk; exit 1 if it differs
    python animation/fixtures/patterns/generate.py --write   writes it

Independent of the engine on purpose: it never runs animation/src. Frames (`delay`, `clock`) are compared by equality; places,
sizes and angles to a millionth, because the sine and the cosine change in the last bit from one engine to another. They are
written with nine decimals for the same reason.

Never write it to make a test pass: a rule already used in a video keeps its copies for ever.
"""
import importlib.util
import json
import math
import sys
from pathlib import Path

TARGET = Path(__file__).with_name("patterns.json")
spec = importlib.util.spec_from_file_location("path_numbers", Path(__file__).parents[1] / "paths" / "generate.py")
line = importlib.util.module_from_spec(spec)
spec.loader.exec_module(line)

STEP_X, STEP_Y = 0.7548776662466927, 0.5698402909980532
REACH = 30


def draw(*key):
    """`random` of the animation package: FNV-1a over the letters, then a finalizer."""
    mask, x = 0xFFFFFFFF, 0x811C9DC5
    for letter in "s:pattern:v1:" + ":".join(map(str, key)):
        x = ((x ^ ord(letter)) * 0x01000193) & mask
    x = (x + 0x9E3779B9) & mask
    x = ((x ^ (x >> 16)) * 0x21F0AAAD) & mask
    x = ((x ^ (x >> 15)) * 0x735A2D97) & mask
    return (x ^ (x >> 15)) / 2 ** 32


def places(rule):
    n, seed, place = rule["count"], rule["seed"], rule["place"]
    kind = place["kind"]
    if kind == "path":
        points, lengths, _ = line.table(place["path"])
    for i in range(n):
        u = 0.5 if n == 1 else i / (n - 1)
        turn = 0
        if kind == "line":
            x, y = [place["from"][k] + (place["to"][k] - place["from"][k]) * u for k in "xy"]
        elif kind == "grid":
            columns = place["columns"]
            row, rows = i // columns, (n - 1) // columns + 1
            x = place["center"]["x"] + (i % columns - (columns - 1) / 2) * place["gapX"]
            y = place["center"]["y"] + (row - (rows - 1) / 2) * place["gapY"]
        elif kind == "circle":
            arc = place.get("arc", 360)
            turned = arc * (i / n if abs(arc) == 360 else 0 if n == 1 else u)
            angle = math.radians(place["start"] + turned)
            x, y = place["center"]["x"] + place["radius"] * math.cos(angle), place["center"]["y"] + place["radius"] * math.sin(angle)
            turn = turned if place.get("turn") else 0
        elif kind == "scatter":
            area, jitter = place["area"], place["jitter"]
            fx, fy = [(draw(seed, k) + i * step + jitter * (draw(seed, i, "scatter-" + k) - 0.5)) % 1 for k, step in (("x", STEP_X), ("y", STEP_Y))]
            x, y = area["x"] + area["width"] * fx, area["y"] + area["height"] * fy
        else:
            s = lengths[-1] * (i / n if place["path"].get("closed") else u)
            x, y = line.at(place["path"], points, lengths, s)
            if place.get("turn"):
                a, b = line.at(place["path"], points, lengths, s - REACH), line.at(place["path"], points, lengths, s + REACH)
                turn = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
        yield x, y, turn


def ranks(rule, spots):
    n, order, place = rule["count"], rule["time"]["order"], rule["place"]
    if n == 1:
        return [0]
    if order in ("forward", "reverse"):
        return [(i if order == "forward" else n - 1 - i) / (n - 1) for i in range(n)]
    if order == "random":
        line_up = sorted(range(n), key=lambda i: (draw(rule["seed"], i, "order"), i))
        return [line_up.index(i) / (n - 1) for i in range(n)]
    middle = place.get("center") if place["kind"] == "grid" else None
    if place["kind"] == "scatter":
        area = place["area"]
        middle = {"x": area["x"] + area["width"] / 2, "y": area["y"] + area["height"] / 2}
    away = [line.distance((x, y), (middle["x"], middle["y"])) if middle else abs(i - (n - 1) / 2) for i, (x, y, _) in enumerate(spots)]
    near, far = min(away), max(away)
    if far - near < 0.000001:
        return [0] * n
    return [(value - near) / (far - near) if order == "center" else 1 - (value - near) / (far - near) for value in away]


def copies(rule):
    n, seed, vary, time = rule["count"], rule["seed"], rule.get("vary", {}), rule["time"]
    half_up = lambda value: math.floor(value + 0.5)
    off = lambda i, what: vary.get(what, 0) * (2 * draw(seed, i, what) - 1)
    spots = list(places(rule))
    rank = [0] * n if time["kind"] == "together" else ranks(rule, spots)
    reach = {"together": 0, "delay": time.get("frames", 0), "phase": time.get("frames", 0) * (n - 1) / n}[time["kind"]]
    table = []
    for i, (x, y, turn) in enumerate(spots):
        copy = {"x": x + off(i, "x"), "y": y + off(i, "y"), "scale": 1 + off(i, "scale"), "rotation": turn + off(i, "rotation"),
                "delay": max(0, half_up(reach * rank[i]) + half_up(off(i, "delay"))), "hidden": False}
        for change in rule.get("except", []):
            if change["index"] == i:
                copy.update({key: value for key, value in change.items() if key != "index"})
        # `+ 0` keeps a zero without its sign.
        table.append([*(round(copy[key], 9) + 0 for key in ("x", "y", "scale", "rotation")), copy["delay"], copy["hidden"]])
    return table


def clock(rule, table, frames):
    """The frame of the drawing each copy shows; null before it comes."""
    cycle, start = rule["time"].get("cycle"), rule["time"].get("from", 0)
    return [[start + (frame - copy[4]) % cycle if cycle else frame - copy[4] if frame >= copy[4] else None for copy in table] for frame in frames]


def point(x, y):
    return {"x": x, "y": y}


ROW = {"kind": "line", "from": point(140, 960), "to": point(940, 960)}
GRID = {"kind": "grid", "columns": 4, "gapX": 220, "gapY": 200, "center": point(540, 960)}
CIRCLE = {"kind": "circle", "center": point(540, 960), "radius": 320, "start": -90}
SCATTER = {"kind": "scatter", "area": {"x": 90, "y": 300, "width": 900, "height": 1200}, "jitter": 0.05}
CURVE = {"kind": "path", "path": line.PATHS["três nós soltos"]}
TOGETHER = {"kind": "together"}


def rule(count, seed, place, time=TOGETHER, **more):
    return {"count": count, "seed": seed, "place": place, "time": time, **more}


def delay(frames, order):
    return {"kind": "delay", "frames": frames, "order": order}


def phase(cycle, frames, order):
    return {"kind": "phase", "cycle": cycle, "frames": frames, "order": order}


VALID = {
    "uma cópia na linha fica no meio": rule(1, 0, ROW, delay(20, "center")),
    "linha, da primeira à última": rule(5, 1, ROW, delay(24, "forward")),
    "linha, da última à primeira": rule(5, 1, ROW, delay(24, "reverse")),
    "linha par, do meio para fora: as duas do meio juntas": rule(6, 1, ROW, delay(20, "center")),
    "linha par, das pontas para o meio": rule(6, 1, ROW, delay(20, "edges")),
    "metade de um quadro sobe": rule(3, 1, ROW, delay(5, "forward")),
    "grade cheia, do meio para fora": rule(12, 7, GRID, delay(24, "center")),
    "grade com a última linha incompleta": rule(10, 7, GRID, delay(24, "edges")),
    "grade de uma coluna, de baixo para cima": rule(3, 7, {**GRID, "columns": 1, "gapY": -200}),
    "círculo inteiro: a última não cai na primeira": rule(8, 3, CIRCLE, delay(21, "forward")),
    "círculo inteiro ao contrário, virando": rule(8, 3, {**CIRCLE, "arc": -360, "turn": True}),
    "arco aberto, do meio para fora": rule(5, 3, {**CIRCLE, "start": 180, "arc": 180, "turn": True}, delay(12, "center")),
    "uma cópia no arco fica no começo": rule(1, 3, {**CIRCLE, "start": 180, "arc": 180}),
    "espalhadas": rule(14, 7, SCATTER, delay(30, "random")),
    "espalhadas, outra semente": rule(14, 8, SCATTER, delay(30, "random")),
    "espalhadas: uma a mais não muda as outras": rule(15, 7, SCATTER),
    "espalhadas, do meio para fora": rule(14, 7, {**SCATTER, "jitter": 0}, delay(30, "center")),
    "caminho aberto": rule(6, 2, CURVE, delay(15, "forward")),
    "caminho aberto, apontando": rule(6, 2, {**CURVE, "turn": True}),
    "caminho fechado": rule(6, 2, {"kind": "path", "path": line.PATHS["círculo"], "turn": True}),
    "fase: a volta inteira fecha": rule(4, 5, ROW, phase(40, 40, "forward")),
    "fase que pula a entrada do desenho": rule(4, 5, ROW, {**phase(40, 40, "reverse"), "from": 15}),
    "fase ao acaso com variação": rule(9, 5, {**GRID, "columns": 3}, phase(30, 30, "random"), vary={"delay": 4}),
    "variação de tudo": rule(12, 2147483647, GRID, delay(24, "forward"), vary={"x": 20, "y": 12.5, "scale": 0.2, "rotation": 15, "delay": 3}),
    "a exceção vence a regra e a variação": rule(6, 11, ROW, delay(20, "forward"), vary={"x": 30, "scale": 0.3, "delay": 5}, **{"except": [
        {"index": 5, "x": 540, "y": 700, "scale": 2, "rotation": 90, "delay": 0}, {"index": 2, "hidden": True}, {"index": 0, "scale": 0.05}]}),
    "120 cópias": rule(120, 4, SCATTER, delay(90, "random")),
}

OK = rule(4, 1, ROW)
INVALID = {
    "não é objeto": ([], ["pattern.type "]),
    "vazio": ({}, ["pattern.count /count", "pattern.type /place", "pattern.type /time", "pattern.value /seed"]),
    "campo a mais": ({**OK, "speed": 1}, ["pattern.unknown_key /speed"]),
    "nenhuma cópia": ({**OK, "count": 0}, ["pattern.count /count"]),
    "121 cópias": ({**OK, "count": 121}, ["pattern.count /count"]),
    "meia cópia": ({**OK, "count": 2.5}, ["pattern.count /count"]),
    "semente negativa": ({**OK, "seed": -1}, ["pattern.value /seed"]),
    "semente em texto": ({**OK, "seed": "7"}, ["pattern.value /seed"]),
    "lugar desconhecido": ({**OK, "place": {"kind": "spiral", "x": 1}}, ["pattern.place /place/kind"]),
    "linha sem fim": ({**OK, "place": {"kind": "line", "from": point(0, 0)}}, ["pattern.type /place/to"]),
    "campo de outra forma": ({**OK, "place": {**ROW, "radius": 10}}, ["pattern.unknown_key /place/radius"]),
    "ponto com campo a mais e sem y": ({**OK, "place": {**ROW, "to": {"x": 1, "z": 2}}}, ["pattern.unknown_key /place/to/z", "pattern.value /place/to/y"]),
    "mais colunas que cópias": ({**OK, "place": {**GRID, "columns": 5}}, ["pattern.place /place/columns"]),
    "grade sem distâncias": ({**OK, "place": {"kind": "grid", "columns": 2, "center": point(1, 1)}}, ["pattern.value /place/gapX", "pattern.value /place/gapY"]),
    "círculo sem raio nem começo": ({**OK, "place": {"kind": "circle", "center": point(1, 1), "radius": 0}}, ["pattern.value /place/radius", "pattern.value /place/start"]),
    "arco de 0 e turn em texto": ({**OK, "place": {**CIRCLE, "arc": 0, "turn": "sim"}}, ["pattern.place /place/arc", "pattern.type /place/turn"]),
    "arco de mais de uma volta": ({**OK, "place": {**CIRCLE, "arc": 361}}, ["pattern.value /place/arc"]),
    "espalhadas sem área": ({**OK, "place": {"kind": "scatter", "jitter": 0.3}}, ["pattern.type /place/area", "pattern.value /place/jitter"]),
    "área sem largura": ({**OK, "place": {"kind": "scatter", "jitter": 0, "area": {"x": 0, "y": 0, "width": 0, "height": 10, "z": 1}}}, ["pattern.unknown_key /place/area/z", "pattern.value /place/area/width"]),
    "caminho com um nó": ({**OK, "place": {"kind": "path", "path": {"nodes": [point(0, 0)]}}}, ["path.count /place/path/nodes"]),
    "tempo desconhecido": ({**OK, "time": {"kind": "wave"}}, ["pattern.time /time/kind"]),
    "atraso sem ordem nem quadros": ({**OK, "time": {"kind": "delay"}}, ["pattern.time /time/frames", "pattern.time /time/order"]),
    "juntas não têm ordem": ({**OK, "time": {"kind": "together", "order": "forward"}}, ["pattern.unknown_key /time/order"]),
    "atraso não tem volta": ({**OK, "time": {**delay(10, "forward"), "cycle": 30}}, ["pattern.unknown_key /time/cycle"]),
    "fase sem volta": ({**OK, "time": {"kind": "phase", "frames": 10, "order": "forward"}}, ["pattern.time /time/cycle"]),
    "volta que começa antes do desenho": ({**OK, "time": {**phase(20, 10, "forward"), "from": -1}}, ["pattern.time /time/from"]),
    "do centro no círculo inteiro": ({**OK, "place": CIRCLE, "time": delay(10, "center")}, ["pattern.time /time/order"]),
    "das pontas no círculo ao contrário": ({**OK, "place": {**CIRCLE, "arc": -360}, "time": phase(20, 10, "edges")}, ["pattern.time /time/order"]),
    "variação fora da faixa": ({**OK, "vary": {"scale": 1, "rotation": -1, "delay": 1.5, "opacity": 1}},
                               ["pattern.unknown_key /vary/opacity", "pattern.value /vary/delay", "pattern.value /vary/rotation", "pattern.value /vary/scale"]),
    "variação que não é objeto": ({**OK, "vary": 3}, ["pattern.type /vary"]),
    "exceções que não são lista": ({**OK, "except": {"index": 1}}, ["pattern.type /except"]),
    "exceções erradas": ({**OK, "except": [{"index": 4, "hidden": True}, {"index": 1}, {"index": 2, "scale": 9}, {"index": 2, "hidden": "sim"}, 5, {"index": 3, "color": "red"}]},
                         ["pattern.except /except/0/index", "pattern.except /except/1", "pattern.value /except/2/scale", "pattern.except /except/3/index",
                          "pattern.type /except/3/hidden", "pattern.type /except/4", "pattern.unknown_key /except/5/color"]),
}
#: Before the first frame of the drawing there is no copy, so no frame here is negative.
FRAMES = [0, 1, 7, 20, 39, 40, 100]


def cases():
    valid = []
    for name, item in VALID.items():
        table = copies(item)
        valid.append({"name": name, "rule": item, "copies": table, "frames": FRAMES, "clock": clock(item, table, FRAMES)})
    return {"columns": ["x", "y", "scale", "rotation", "delay", "hidden"], "valid": valid,
            "invalid": [{"name": name, "rule": item, "issues": sorted(issues)} for name, (item, issues) in INVALID.items()]}


def write():
    lines = ["{"]
    groups = list(cases().items())
    for g, (key, items) in enumerate(groups):
        lines.append(f"  {json.dumps(key)}: [")
        lines += ["    " + json.dumps(item, ensure_ascii=False) + ("," if i + 1 < len(items) else "") for i, item in enumerate(items)]
        lines.append("  ]" + ("," if g + 1 < len(groups) else ""))
    return "\n".join([*lines, "}", ""])


if __name__ == "__main__":
    text = write()
    if "--write" in sys.argv:
        TARGET.write_text(text, encoding="utf-8", newline="\n")
        print(f"escrito: {TARGET}")
    elif not TARGET.exists() or TARGET.read_text(encoding="utf-8") != text:
        sys.exit("patterns.json difere do que este programa calcula")

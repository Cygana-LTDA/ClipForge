"""Writes paths.json, the numbers of a path every language must reproduce (TypeScript, C#, Python).

    python animation/fixtures/paths/generate.py           compares with the file on disk; exit 1 if it differs
    python animation/fixtures/paths/generate.py --write   writes it

Independent of the engine on purpose: it never runs animation/src. The numbers are computed in floating point, in the
order of operations of the contract (animation/src/time/path.ts), and compared by equality. `check` then compares them
with the length of the same curve cut a hundred times finer, only to catch a wrong formula here.

Never write it to make a test pass: a path already used in a video keeps its places for ever.
"""
import json
import math
import sys
from pathlib import Path

TARGET = Path(__file__).with_name("paths.json")
SAMPLES = 128
#: Places asked of every path, as a share of its length. The last ones are beyond the ends.
SHARES = [0, 0.25, 0.5, 0.75, 1, 1.1, -0.1]
CIRCLE = 0.5522847498


def distance(a, b):
    dx = b[0] - a[0]
    dy = b[1] - a[1]
    return math.sqrt(dx * dx + dy * dy)


def mix(near, d2, a, b, c):
    return (near * near * a - d2 * d2 * b + (2 * near * near + 3 * near * d2 + d2 * d2) * c) / (3 * near * (near + d2))


def controls(nodes, i, closed):
    n = len(nodes)
    source, target = nodes[i], nodes[(i + 1) % n]
    p1, p2 = [(node["x"], node["y"]) for node in (source, target)]
    place = lambda k: (nodes[k % n]["x"], nodes[k % n]["y"])
    p0 = place(i - 1) if i > 0 or closed else tuple(2 * a - b for a, b in zip(p1, p2))
    p3 = place(i + 2) if i + 2 < n or closed else tuple(2 * b - a for a, b in zip(p1, p2))
    d1, d2, d3 = math.sqrt(distance(p0, p1)), math.sqrt(distance(p1, p2)), math.sqrt(distance(p2, p3))

    def pull(node, key, automatic):
        handle = (0, 0) if node.get("corner") else node.get(key)
        return tuple(automatic) if handle is None else (node["x"] + handle[0], node["y"] + handle[1])

    return (pull(source, "out", [mix(d1, d2, p2[k], p0[k], p1[k]) for k in (0, 1)]),
            pull(target, "in", [mix(d3, d2, p1[k], p3[k], p2[k]) for k in (0, 1)]))


def along(p0, p1, p2, p3, t):
    u = 1 - t
    return u * u * u * p0 + 3 * u * u * t * p1 + 3 * u * t * t * p2 + t * t * t * p3


def table(path, samples=SAMPLES):
    nodes, closed = path["nodes"], path.get("closed", False)
    points, lengths, starts = [(nodes[0]["x"], nodes[0]["y"])], [0], [0]
    for i in range(len(nodes) if closed else len(nodes) - 1):
        c1, c2 = controls(nodes, i, closed)
        a, b = [(nodes[k % len(nodes)]["x"], nodes[k % len(nodes)]["y"]) for k in (i, i + 1)]
        for k in range(1, samples + 1):
            point = tuple(along(a[z], c1[z], c2[z], b[z], k / samples) for z in (0, 1))
            step = distance(points[-1], point)
            if step > 0:
                points.append(point)
                lengths.append(lengths[-1] + step)
        if i + 1 < len(nodes):
            starts.append(lengths[-1])
    return points, lengths, starts


def at(path, points, lengths, s):
    if path.get("closed"):
        s = s - lengths[-1] * math.floor(s / lengths[-1])
    i, above = 0, len(points) - 1
    while above - i > 1:
        middle = (i + above) // 2
        if lengths[middle] <= s:
            i = middle
        else:
            above = middle
    f = (s - lengths[i]) / (lengths[i + 1] - lengths[i])
    return [points[i][k] + f * (points[i + 1][k] - points[i][k]) for k in (0, 1)]


def node(x, y, **more):
    return {"x": x, "y": y, **more}


PATHS = {
    "reta": {"nodes": [node(100, 900), node(980, 900)]},
    "reta com puxadores desiguais": {"nodes": [node(100, 900, out=[700, 0]), node(980, 900, **{"in": [-20, 0]})]},
    "dois nós na diagonal, sem puxador": {"nodes": [node(120.5, 1400), node(960, 333.25)]},
    "três nós soltos": {"nodes": [node(120, 900), node(540, 700), node(960, 900)]},
    "pontos muito desiguais": {"nodes": [node(100, 500), node(130, 520), node(900, 540), node(910, 1200)]},
    "ponte": {"nodes": [node(120, 900), node(540, 700, id="ponte", **{"in": [-180, 0], "out": [180, 0]}), node(960, 900, corner=True)]},
    "canto": {"nodes": [node(200, 400, corner=True), node(800, 400, corner=True), node(800, 1200, corner=True)]},
    "quarto de círculo": {"nodes": [node(500, 0, out=[0, 500 * CIRCLE]), node(0, 500, **{"in": [500 * CIRCLE, 0]})]},
    "círculo": {"closed": True, "nodes": [
        node(540, 460, **{"in": [-300 * CIRCLE, 0], "out": [300 * CIRCLE, 0]}), node(840, 760, **{"in": [0, -300 * CIRCLE], "out": [0, 300 * CIRCLE]}),
        node(540, 1060, **{"in": [300 * CIRCLE, 0], "out": [-300 * CIRCLE, 0]}), node(240, 760, **{"in": [0, 300 * CIRCLE], "out": [0, -300 * CIRCLE]})]},
    "triângulo fechado, sem puxador": {"closed": True, "nodes": [node(540, 300), node(900, 1100), node(180, 1100)]},
    "laço": {"nodes": [node(200, 1000, out=[900, -900]), node(700, 1000, **{"in": [-900, -900]})]},
    "ponta": {"nodes": [node(200, 1000, out=[600, -600]), node(800, 1000, **{"in": [-600, -600]})]},
    "vai e volta na mesma linha": {"nodes": [node(200, 600, corner=True), node(800, 600, corner=True), node(400, 600, corner=True)]},
    "fora da tela": {"nodes": [node(-10000, 0), node(10000, 1920)]},
    "32 nós": {"nodes": [node(40 + 30 * i, 900 + (150 if i % 2 else -150)) for i in range(32)]},
}

GOOD = node(100, 100)
FAR = node(900, 900)
INVALID = {
    "não é objeto": ([], ["path.type "]),
    "vazio": ({}, ["path.type /nodes"]),
    "campo a mais": ({"nodes": [GOOD, FAR], "d": "M0 0"}, ["path.unknown_key /d"]),
    "closed não é booleano": ({"closed": 1, "nodes": [GOOD, FAR]}, ["path.type /closed"]),
    "nodes não é lista": ({"nodes": {}}, ["path.type /nodes"]),
    "um nó": ({"nodes": [GOOD]}, ["path.count /nodes"]),
    "fechado com dois": ({"closed": True, "nodes": [GOOD, FAR]}, ["path.count /nodes"]),
    "33 nós": ({"nodes": [node(i, 0) for i in range(33)]}, ["path.count /nodes"]),
    "nó não é objeto": ({"nodes": [[0, 0], FAR]}, ["path.type /nodes/0"]),
    "nó com campo a mais": ({"nodes": [GOOD, node(900, 900, z=1)]}, ["path.unknown_key /nodes/1/z"]),
    "sem x, y em texto": ({"nodes": [{"y": "10"}, FAR]}, ["path.value /nodes/0/x", "path.value /nodes/0/y"]),
    "longe demais": ({"nodes": [node(10000.5, 0), FAR]}, ["path.value /nodes/0/x"]),
    "nós iguais em seguida": ({"nodes": [GOOD, GOOD, FAR]}, ["path.same_point /nodes/1"]),
    "fechado que repete o começo": ({"closed": True, "nodes": [GOOD, FAR, node(100, 900), GOOD]}, ["path.same_point /nodes/0"]),
    "id repetido": ({"nodes": [node(0, 0, id="a"), node(900, 900, id="a")]}, ["path.id /nodes/1/id"]),
    "id malfeito": ({"nodes": [node(0, 0, id="Ponte 1"), node(900, 900, id="")]}, ["path.id /nodes/0/id", "path.id /nodes/1/id"]),
    "id em número": ({"nodes": [node(0, 0, id=7), FAR]}, ["path.id /nodes/0/id"]),
    "canto com puxador": ({"nodes": [GOOD, node(900, 900, corner=True, out=[1, 1])]}, ["path.handle /nodes/1/out"]),
    "corner em texto": ({"nodes": [GOOD, node(900, 900, corner="sim")]}, ["path.type /nodes/1/corner"]),
    "puxador não é par": ({"nodes": [node(0, 0, out=[1]), node(900, 900, **{"in": {"x": 1}})]}, ["path.handle /nodes/0/out", "path.handle /nodes/1/in"]),
    "puxador nulo": ({"nodes": [node(0, 0, out=None), FAR]}, ["path.handle /nodes/0/out"]),
    "puxador longe demais": ({"nodes": [node(0, 0, out=[1, 20000]), FAR]}, ["path.value /nodes/0/out/1"]),
    "tudo de uma vez": ({"closed": "não", "nodes": [node(0, None), node(5, 5, id="b", x1=2)]}, ["path.type /closed", "path.unknown_key /nodes/1/x1", "path.value /nodes/0/y"]),
}

BRIDGE = PATHS["ponte"]
#: The same with the bridge elsewhere: who asks for the node arrives there all the same.
MOVED = {"nodes": [node(120, 900), node(300, 500, id="ponte"), node(960, 900)]}


def progress(*points):
    return {"points": list(points)}


def cases():
    paths = []
    for name, path in PATHS.items():
        points, lengths, starts = table(path)
        fine = table(path, SAMPLES * 100)[1][-1]
        assert abs(fine - lengths[-1]) < 0.1 * len(path["nodes"]), (name, fine, lengths[-1])
        paths.append({"name": name, "path": path, "total": lengths[-1], "nodes": starts, "shares": SHARES,
                      "places": [at(path, points, lengths, share * lengths[-1]) for share in SHARES]})
    by_node = progress({"frame": 0, "value": 0}, {"frame": 20, "node": "ponte"}, {"frame": 50, "value": 1})
    good = []
    for name, path in (("a ponte aos 20 quadros", BRIDGE), ("a ponte noutro lugar", MOVED)):
        _, lengths, starts = table(path)
        share = starts[1] / lengths[-1]
        good.append({"name": name, "path": path, "track": by_node, "frames": [0, 20, 50], "values": [0, share, 1]})
    refused = {
        "nó que não existe": (BRIDGE, progress({"frame": 0, "node": "rio"}), ["track.node /points/0/node"]),
        "nó e valor": (BRIDGE, progress({"frame": 0, "node": "ponte", "value": 1}), ["track.node /points/0/node"]),
        "nó em número": (BRIDGE, progress({"frame": 0, "node": 1}), ["track.node /points/0/node"]),
        "valor que não anda em caminho": (None, progress({"frame": 0, "node": "ponte"}), ["track.node /points/0/node"]),
        "caminho quebrado: o nó não é conferido": ({"nodes": []}, progress({"frame": 0, "node": "ponte"}), []),
    }
    return {
        "paths": paths,
        "invalid": [{"name": name, "path": path, "issues": sorted(issues)} for name, (path, issues) in INVALID.items()],
        "progress": good,
        "invalidProgress": [{"name": name, "path": path, "track": track, "issues": issues} for name, (path, track, issues) in refused.items()],
    }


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
        sys.exit("paths.json difere do que este programa calcula")

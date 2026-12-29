"""The page that shows the modules to people: a balloon for each one, the lines of who uses whom, and what is inside.

usage:
  python scripts/module_map.py --out docs/modulos.html     draws the page
  python scripts/module_map.py --check docs/modulos.html   ends with 1 when the page is not the one the list would draw today

Everything it says comes from scripts/boundaries.json, after scripts/boundaries.py has compared the list with the code: a list
that is wrong draws nothing. The page is one file, opens from the disk and asks nothing of the network. Its look and its
behaviour are in scripts/module-map/. Without JavaScript the same page is a list, with every module open."""
import argparse
import json
import sys
from collections import defaultdict
from html import escape
from itertools import cycle
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import boundaries  # noqa: E402
from boundaries import balloon  # noqa: E402

PARTS = Path(__file__).with_name("module-map")

# The drawing of the closed page, in units of a map 1302 wide; the page turns them into em, so letters and lines grow together.
EM = 14
LABEL, WIDE, HIGH, GUTTER, GAP = 112, 212, 122, 26, 44
COLUMNS, ROWS = 5, 4
MAP_WIDE, MAP_HIGH = LABEL + COLUMNS * (GUTTER + WIDE), ROWS * HIGH + (ROWS - 1) * GAP + 18
# Between two rows there are two lanes: a line that goes down runs on the first, one that goes up on the second. To pass a whole
# row, both use the gutter after the second column, which no balloon touches.
DOWN, UP, UNDER = 16, 28, 12
TRUNK = LABEL + 2 * (GUTTER + WIDE) + GUTTER / 2
SIDE = 40                    # how far from the middle of the balloon a line that goes up leaves and arrives
START, END = (1, 1), (1, 5)  # where the path of the video begins and ends, beside the balloons of the first group
LEGEND = (4, 5)
END_OF_PATH = '<p class="ponto {}" style="{}"><strong>{}</strong> <span>{}</span></p>'
COLOURS = ("#0a63c9", "#7c3f9e", "#5c5c61", "#b8480a", "#277a39")      # one for each group, the ones of docs/index.html


def places(listed: dict) -> dict[str, tuple[int, int]]:
    """{module: (row, column)}: the modules of a group side by side, from where the group begins."""
    out, taken = {}, {START: "a gravação", END: "o vídeo", LEGEND: "a legenda"}
    for group in listed["groups"]:
        row, first = group["at"]
        for i, module in enumerate(group["modules"]):
            spot = row, first + i
            if spot in taken or not (1 <= row <= ROWS and 1 <= spot[1] <= COLUMNS):
                raise SystemExit(f"groups: não há lugar para {module} na linha {row}, coluna {spot[1]}" + (f", onde está {taken[spot]}" if spot in taken else ""))
            taken[spot] = out[module] = spot
    return out


def corner(spot: tuple[int, int]) -> tuple[float, float]:
    return LABEL + GUTTER + (spot[1] - 1) * (WIDE + GUTTER), (spot[0] - 1) * (HIGH + GAP)


def route(a: tuple[int, int], b: tuple[int, int]) -> list[tuple[float, float]]:
    """The corners of the line from who uses to who is used. It leaves from below and arrives from above, or the other way round
    when who is used is higher; it never passes over a balloon (scripts/tests/test_module_map.py)."""
    (ax, ay), (bx, by) = corner(a), corner(b)
    am, bm = ax + WIDE / 2, bx + WIDE / 2
    if a[0] == b[0]:
        if abs(a[1] - b[1]) == 1:
            y = ay + HIGH / 2 + (14 if a[1] < b[1] else 28)
            return [(ax + WIDE, y), (bx, y)] if a[1] < b[1] else [(ax, y), (bx + WIDE, y)]
        lane = ay + HIGH + (UNDER if a[0] == ROWS else DOWN)
        return [(am, ay + HIGH), (am, lane), (bm - SIDE, lane), (bm - SIDE, by + HIGH)]
    if a[0] < b[0]:
        out, into, way = ay + HIGH + DOWN, by - GAP + DOWN, TRUNK - 6
        start, end = (am, ay + HIGH), (bm, by)
    else:
        out, into, way = ay - GAP + UP, by + HIGH + UP, TRUNK + 6
        start, end = (am + SIDE, ay), (bm + SIDE, by + HIGH)
    middle = [(start[0], out), (way, out), (way, into), (end[0], into)] if out != into else [(start[0], out), (end[0], out)]
    return [start, *middle, end]


def goes_up(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] > b[0]


def used(listed: dict) -> dict[tuple[str, str], list[tuple[str, str]]]:
    """{(balloon, balloon it uses): [(link of the list, why)]}. A link between two Skills has the same balloon twice."""
    out = defaultdict(list)
    for pair, rule in {**listed["talks"], **listed["links"]}.items():
        a, b = pair.split(" -> ")
        out[balloon(a), balloon(b)].append((pair, rule.get("why") or rule["debt_note"]))
    return out


def number(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def smooth(points: list[tuple[float, float]], radius: float = 7) -> str:
    """The line with its corners rounded, for the one that is lit."""
    out = [f"M{number(points[0][0])} {number(points[0][1])}"]
    for before, here, after in zip(points, points[1:], points[2:]):
        ends = []
        for other in (before, after):
            size = abs(other[0] - here[0]) + abs(other[1] - here[1])
            step = min(radius, size / 2) / size if size else 0
            ends.append((here[0] + (other[0] - here[0]) * step, here[1] + (other[1] - here[1]) * step))
        out.append(f"L{number(ends[0][0])} {number(ends[0][1])}Q{number(here[0])} {number(here[1])} {number(ends[1][0])} {number(ends[1][1])}")
    return "".join(out) + f"L{number(points[-1][0])} {number(points[-1][1])}"


def joined(routes: list[list[tuple[float, float]]]) -> str:
    """All the lines as one drawing: what two of them share is drawn once, or the dashes of one would fill the gaps of the other."""
    rows = defaultdict(list)
    for points in routes:
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            if (x1, y1) != (x2, y2):
                rows[(True, y1) if y1 == y2 else (False, x1)].append(sorted((x1, x2) if y1 == y2 else (y1, y2)))
    out = []
    for (flat, at), pieces in sorted(rows.items()):
        whole = []
        for start, end in sorted(pieces):
            if whole and start <= whole[-1][1]:
                whole[-1][1] = max(whole[-1][1], end)
            else:
                whole.append([start, end])
        out += [f"M{number(s)} {number(at)}H{number(e)}" if flat else f"M{number(at)} {number(s)}V{number(e)}" for s, e in whole]
    return "".join(out)


def arrow(points: list[tuple[float, float]], size: float = 7) -> str:
    """The point of a line, turned to where it arrives."""
    (x1, y1), (x, y) = points[-2:]
    dx, dy = (x > x1) - (x < x1), (y > y1) - (y < y1)
    return (f"M{number(x)} {number(y)}L{number(x - dx * size - dy * size * .6)} {number(y - dy * size - dx * size * .6)}"
            f"L{number(x - dx * size + dy * size * .6)} {number(y - dy * size + dx * size * .6)}Z")


def lines(listed: dict) -> str:
    spots = places(listed)
    routes = {(a, b): route(spots[a], spots[b]) for a, b in used(listed) if a != b}
    down = [points for (a, b), points in routes.items() if not goes_up(spots[a], spots[b])]
    up = [points for (a, b), points in routes.items() if goes_up(spots[a], spots[b])]
    stops = [START, *(spots[m] for m in listed["groups"][0]["modules"]), END]
    video = []
    for a, b in zip(stops, stops[1:]):
        y = corner(a)[1] + HIGH / 2 - 10
        video.append([(corner(a)[0] + WIDE, y), (corner(b)[0], y)])
    out = [f'<svg class="linhas" viewBox="0 0 {MAP_WIDE} {MAP_HIGH}" aria-hidden="true">',
           f'<g class="todas"><path class="desce" d="{joined(down)}"/><path class="sobe" d="{joined(up)}"/>',
           f'<path class="ponta" d="{"".join(sorted({arrow(p) for p in routes.values()}))}"/></g>',
           f'<g class="video"><path d="{joined(video)}"/><path class="ponta" d="{"".join(arrow(p, 10) for p in video)}"/></g>']
    out += [f'<g class="fio" data-de="{a}" data-para="{b}"><path d="{smooth(points)}"/><path class="ponta" d="{arrow(points, 8)}"/></g>'
            for (a, b), points in sorted(routes.items())]
    return "\n".join([*out, "</svg>"])


def text(value: str) -> str:
    return escape(value, quote=False)


def icon(path: str) -> str:
    return f'<svg class="icone" viewBox="0 0 24 24" aria-hidden="true"><path d="{escape(path)}"/></svg>'


def at(x: float, y: float) -> str:
    return f"--x:{number(x / EM * 100)};--y:{number(y / EM * 100)}"


def names(modules: set[str], listed: dict) -> str:
    said = sorted((listed["modules"][m]["name"] for m in modules), key=str.casefold)
    return " e ".join(filter(None, (", ".join(said[:-1]), *said[-1:])))


def inside(module: str, listed: dict) -> str:
    rule = listed["modules"][module]
    out = ['<section class="dentro"><h4>O que há dentro</h4>']
    if "order" in rule:
        out.append("<p>Cada parte só usa as que vêm antes dela nesta lista.</p>")
    for group in rule["inside"]:
        if "name" in group:
            out.append(f'<h5>{text(group["name"])}</h5>' + (f'<p>{text(group["what"])}</p>' if "what" in group else ""))
        out.append("<ul>" + "".join(f'<li><strong>{text(part["name"])}</strong> <span>{text(part["what"])}</span></li>' for part in group["parts"]) + "</ul>")
    if own := used(listed).get((module, module)):
        out.append("<h5>Ligações aqui dentro</h5><ul>" + "".join(f'<li data-liga="{escape(pair)}">{text(why)}</li>' for pair, why in own) + "</ul>")
    return "".join([*out, "</section>"])


def entries(module: str, listed: dict, doors: dict[str, set[str]]) -> str:
    """How the others come in, and who does it by each entry."""
    said = []
    if not doors:
        return ""
    straight = names(doors[""], listed) if doors.get("") else ""
    for entry in listed["modules"][module].get("entries", []):
        who = names({user for name in entry["door"] for user in doors[name]}, listed)
        said.append(f'<li><strong>{text(entry["says"])}</strong> <span>Quem usa: {text(who)}.</span></li>')
    if not said:
        return '<section class="entradas"><h4>Por onde os outros entram</h4><p>Este módulo não tem uma entrada combinada: quem precisa dele usa direto as partes de dentro.</p></section>'
    if straight:
        said.append(f"<li><strong>Direto nas partes de dentro, sem uma entrada combinada.</strong> <span>Quem usa: {text(straight)}.</span></li>")
    return f'<section class="entradas"><h4>Por onde os outros entram</h4><p>Uma entrada é o que um módulo combina de oferecer aos outros.</p><ul>{"".join(said)}</ul></section>'


def connections(module: str, listed: dict, uses: bool) -> str:
    """The other side of each link, as a balloon to follow, with the reasons."""
    found = {(b if uses else a): whys for (a, b), whys in used(listed).items() if a != b and (a if uses else b) == module}
    title, none = ("O que ele usa", "Não usa nenhum outro módulo.") if uses else ("Quem usa este módulo", "Nenhum outro módulo usa este.")
    out = [f'<section class="{"usa" if uses else "usado"}"><h4>{title}</h4>']
    for other in sorted(found, key=lambda m: listed["modules"][m]["name"].casefold()):
        rule = listed["modules"][other]
        out.append(f'<div class="ligacao"><a href="#modulo-{other}">{icon(rule["icon"])}<span>{text(rule["name"])}</span></a>'
                   + "".join(f'<p data-liga="{escape(pair)}">{text(why)}</p>' for pair, why in found[other]) + "</div>")
    return "".join([*out, "" if found else f"<p>{none}</p>", "</section>"])


def module_html(module: str, listed: dict, spot: tuple[int, int], doors: dict[str, set[str]]) -> str:
    rule, pairs = listed["modules"][module], [pair for pair in used(listed) if pair[0] != pair[1]]
    uses, by = names({b for a, b in pairs if a == module}, listed), sum(b == module for _, b in pairs)
    note = f'<p class="nota">{text(rule["note"])}</p>' if "note" in rule else ""
    return f"""<li class="modulo" data-modulo="{module}">
<a class="balao" href="#modulo-{module}" style="{at(*corner(spot))}">{icon(rule["icon"])}<span class="nome"><strong>{text(rule["name"])}</strong> <code>{module}</code></span> <span class="frase">{text(rule["what"])}</span> <span class="conta">{" ".join(filter(None, (uses and f"Usa: {text(uses)}.", by and f"Usado por {by}."))) or "Sem ligações."}</span></a>
<article class="detalhe" id="modulo-{module}" aria-labelledby="nome-{module}">
<header>{icon(rule["icon"])}<div><h3 id="nome-{module}" tabindex="-1">{text(rule["name"])}</h3> <code>pasta {module}/</code></div><p>{text(rule["what"])}</p><a class="fechar" href="#modulos">Fechar</a></header>
{note}
<div class="colunas">
{connections(module, listed, uses=False)}
<div class="meio">{inside(module, listed)}{entries(module, listed, doors)}</div>
{connections(module, listed, uses=True)}
</div>
</article>
</li>"""


def draw(code: boundaries.Code, listed: dict) -> str:
    doors = boundaries.used_doors(code, listed)
    spots, taken, groups = places(listed), set(), []
    for group, colour in zip(listed["groups"], cycle(COLOURS)):
        row, first = group["at"]
        beside = corner((row, first - 1)) if row in taken else (0, corner((row, 1))[1])       # a second group of the row has its name in the free place before it
        taken.add(row)
        modules = "\n".join(module_html(m, listed, spots[m], doors[m]) for m in group["modules"])
        if not groups:                                         # the path of the video has its two ends in the group, one before and one after
            modules = f"""{END_OF_PATH.format("entra", at(*corner(START)), "A gravação entra", "Do computador ou de um link.")}
<ul>
{modules}
</ul>
{END_OF_PATH.format("sai", at(*corner(END)), "O vídeo sai", "Pronto para você publicar.")}"""
        else:
            modules = f"<ul>\n{modules}\n</ul>"
        groups.append(f'<section class="grupo{" segundo" if beside[0] else ""}" style="--cor:{colour}"><h2 style="{at(*beside)}">{text(group["name"])}</h2>\n{modules}</section>')
    size = f"--largo:{number(MAP_WIDE / EM * 100)};--alto:{number(MAP_HIGH / EM * 100)};--balao:{number(WIDE / EM * 100)};--altura:{number(HIGH / EM * 100)}"
    return f"""<!doctype html>
<!-- Feito por scripts/module_map.py a partir de scripts/boundaries.json. Não mude à mão. -->
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="dark">
<meta name="theme-color" content="#161617">
<title>Por dentro do ClipForge</title>
<link rel="icon" href="data:,">
<style>
{(PARTS / "page.css").read_text(encoding="utf-8")}</style>
<script>document.documentElement.classList.add('js')</script>
</head>
<body>
<header class="topo">
<a class="volta" href="index.html#modulos">‹ Documentação</a>
<h1>Por dentro do ClipForge</h1>
<p>Cada balão é um módulo: uma parte do programa com um trabalho só. <span class="so-js">Escolha um balão para ver o que há dentro dele e com quem ele fala.</span></p>
</header>
<main>
<div class="mapa" style="{size}">
{lines(listed)}
{chr(10).join(groups)}
<ul class="legenda" style="{at(*corner(LEGEND))}">
<li><i class="amostra video"></i>o caminho do vídeo</li>
<li><i class="amostra"></i>quem usa <b aria-hidden="true">→</b><span class="so-leitor">aponta para</span> quem é usado</li>
<li><i class="amostra tracejada"></i>o mesmo, de baixo para cima</li>
<li class="com-mouse"><i class="amostra usa"></i>com o mouse: o que ele usa</li>
<li class="com-mouse"><i class="amostra usado"></i>com o mouse: quem o usa</li>
</ul>
</div>
</main>
<script>
{(PARTS / "page.js").read_text(encoding="utf-8")}</script>
</body>
</html>
"""


def main() -> int:
    ap = argparse.ArgumentParser(description="Desenha a página dos módulos a partir de scripts/boundaries.json.")
    todo = ap.add_mutually_exclusive_group(required=True)
    todo.add_argument("--out", type=Path, metavar="ARQUIVO", help="grava a página")
    todo.add_argument("--check", type=Path, metavar="ARQUIVO", help="termina com 1 se a página ficou velha")
    args = ap.parse_args()
    listed = json.loads(boundaries.LIST.read_text(encoding="utf-8"))
    code = boundaries.read_repo()
    if found := boundaries.problems(code, listed) + boundaries.drawing_problems(code, listed):
        print("\n".join([*found, "a lista não confere com o código: nada foi desenhado"]))
        return 1
    page = draw(code, listed)
    if args.out:
        args.out.write_text(page, encoding="utf-8", newline="\n")
        return 0
    if args.check.is_file() and args.check.read_text(encoding="utf-8") == page:       # read_text makes one kind of line end of both
        print("desenho dos módulos: em dia")
        return 0
    print(f"desenho velho: rode python scripts/module_map.py --out {args.check}")
    return 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

"""What ClipForge can do, read from its code, so that scripts/check_skills.py can say which function no Skill teaches.

Four kinds of function, at the height an agent uses them:

- ``programa``: a Python, Node or PowerShell file that runs by itself, and each npm command of the animation;
- ``comando``: a subcommand of one of those programs (``python -m library search``);
- ``tela``: a page of the app (frontend/src/shared/navigation.ts);
- ``api``: a verb and an address of the API, from the record a test of the API keeps true (RouteRecordTests.cs), never guessed
  from the C# code. The route itself says there what it is for, and that is enough: a Skill does not repeat it.

A function is taught when a file that its Skill reaches by links names it on a line that says something about it. What no agent
runs goes in skills/internas.json, with the reason. `unknown_routes` is the other way round: what a text names and the API does
not have. Only reads files. What it cannot see is written in skills/README.md, rule 15.
"""
from __future__ import annotations

import ast
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterable

INTERNAL = "skills/internas.json"
NAVIGATION = "frontend/src/shared/navigation.ts"
ROUTES = "backend/tests/ClipForge.Api.Tests/Fixtures/api-routes.txt"
NPM = {"animation/package.json": "animation"}
PROGRAM_SUFFIXES = (".py", ".mjs", ".cjs", ".js", ".ts", ".ps1")
# Folders whose files are the parts of one door, `python -m <door>`: the part is no program of its own, its subcommands are.
DOORS = {"audio/comandos/": "audio"}
# Tests, examples, frozen copies and what runs in the browser are not functions of the system.
NOT_A_PROGRAM = re.compile(r"^(animation|frontend)/src/|(^|/)(tests?|fixtures|examples|node_modules|dist|_arquivadas)/|(^|/)(conftest|test_[^/]*)\.py$|\.test\.mjs$|\.config\.[mc]?js$")
MAIN_RE = re.compile(r"""^if\s+__name__\s*==\s*["']__main__["']""", re.M)
ROUTE_RE = re.compile(r"^(/\S+) ([A-Z]+)$((?:\n[ ].*)*)", re.M)
PURPOSE_RE = re.compile(r"^ +para que serve: *\S", re.M)
# Addresses that answer and are not in the record, which holds only the routes that the modules of the API open.
OUTSIDE_RECORD = {
    "GET /api/health": "Program.cs opens it by itself: it only says that the API is on.",
    "GET /openapi/v1.json": "ASP.NET opens it: the description of the routes, which cannot be one of them.",
}
VERB = r"(?:GET|POST|PUT|DELETE|PATCH)"
VERB_RE = re.compile(rf"\b{VERB}\b")
# An address in a text: `/projects/{id}/sequence`, `…/takes`, `color/mask` between backticks, or a whole http://… one.
ADDRESS_RE = re.compile(r"(?:https?://[\w.:]+)?((?:/[\w{}<>:.…$()-]+)+)|`([\w{}-]+(?:/[\w{}<>-]+)+)`")
PARAMETER_RE = re.compile(r"[{<…$]|\.\.\.")
# For `unknown_routes`, which has to be sure: the verbs right before an address, and the address with what stands for its base
# (a host, `$api`, one capital letter that the file explains, or `…`).
SEGMENT = r"(?:\$\([^)\s]*\)|\{[^}`]*\}|<[^<>`/]*>|[\w.:…$%-])+"
NAMED_RE = re.compile(rf"""(?:\b(?P<verbs>{VERB}(?:(?:`?(?:/|, | e | ou )`?){VERB})*)\b[\s`|*"']*)?"""
                      rf"""(?<![\w.}}>)…$/~-])(?P<base>https?://[\w.:-]+|\$\w+|[A-Z]|…|\.\.\.)?(?P<path>(?:/{SEGMENT})+|(?<=`){SEGMENT}(?:/{SEGMENT})+)""")
LOCAL_RE = re.compile(r"https?://(?:127\.0\.0\.1|localhost)\b")
METHOD_RE = re.compile(r"-Method\s+['\"]?(\w+)", re.I)             # PowerShell says the verb after the address
PLACEHOLDER_RE = re.compile(r"[{<…$%]|\.\.\.|^:\w|^[A-Z][A-Z0-9_]+$")  # {id}, <id>, $id, %id%, …, :id and ID are one thing
GUID_RE = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", re.I)
SCREEN_RE = re.compile(r"""^\s+\w+:\s*'(/[^']*)',?\s*$""", re.M)
LINK_RE = re.compile(r"\]\(([^)\s#]+\.md)(?:#[^)\s]*)?\)|`(references/[\w./-]+\.md)`")
MIN_WORDS = 4
WRAPPED_RE = re.compile(r"[^\s.:;!?|]\s*\Z")             # a line of prose that goes on to the next one
NEW_BLOCK_RE = re.compile(r"\s*($|[-*|#>]|\d+\.\s|```)")
MIN_REASON_WORDS = 5


@dataclass(frozen=True)
class Function:
    kind: str
    key: str              # how skills/internas.json and the message name it
    pattern: str          # what a Skill writes to name it
    literals: tuple[str, ...] = ()   # plain text one of which the pattern needs: looked for first, it is much faster
    also: str = ""        # a second pattern the same file must hold (the program of a subcommand)
    address: tuple[str, ...] = ()    # api: the parts of the address, "{}" for a parameter; compared by `routes_taught`
    verb: str = ""        # api: only when the line has to say it, which is when the address has another one
    explained: bool = False          # api: the route says what it is for in the record, so no Skill has to


@dataclass
class Lesson:
    """What one reachable file says (see `lessons`), and the addresses in it."""
    text: str
    said: list[tuple[int, bool, tuple[str, ...], frozenset[str]]] = field(default_factory=list)   # line, written whole, address, verbs of the line
    places: dict[str, list[int]] = field(default_factory=lambda: defaultdict(list))               # the lines where each part of an address is written
    entry: set[str] = field(default_factory=set)      # the parts written in the SKILL.md of the file, where a base may be said once


def words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]{2,}", text)


def program_name(rel: str) -> str:
    """The words that name a program: `scene3d.author` for a package, the file for a script."""
    folder, _, name = rel.rpartition("/")
    return folder.replace("/", ".") if name == "__main__.py" else name


def is_program(rel: str, text: str) -> bool:
    if rel.endswith(".py"):
        return rel.endswith("/__main__.py") or MAIN_RE.search(text) is not None
    return rel.endswith(".ps1") or "process.argv" in text


def subcommands(text: str) -> list[str | None]:
    """The names given to `add_parser`, also when they come from a loop over a written list or through a function of the file
    that receives the name. None for one that only running the program would tell: check_skills.py complains of it."""
    if "add_parser(" not in text:
        return []
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return [None]
    up = {child: node for node in ast.walk(tree) for child in ast.iter_child_nodes(node)}
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]

    def names(node: ast.AST, seen: tuple[ast.AST, ...] = ()) -> list[str | None]:
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            return [node.value]
        above = up.get(node)
        while isinstance(node, ast.Name) and above is not None and above not in seen:
            if isinstance(above, ast.For):
                targets = above.target.elts if isinstance(above.target, ast.Tuple) else [above.target]
                place = next((i for i, target in enumerate(targets) if isinstance(target, ast.Name) and target.id == node.id), None)
                if place is not None:
                    rows = above.iter.elts if isinstance(above.iter, (ast.Tuple, ast.List)) else [above.iter]
                    cells = [row.elts[place] if len(targets) > 1 and isinstance(row, (ast.Tuple, ast.List)) and place < len(row.elts) else row for row in rows]
                    return [cell.value if isinstance(cell, ast.Constant) and isinstance(cell.value, str) else None for cell in cells]
            if isinstance(above, ast.FunctionDef) and node.id in (given := [arg.arg for arg in above.args.args]):
                place = given.index(node.id)
                asked = [next((k.value for k in call.keywords if k.arg == node.id), call.args[place] if place < len(call.args) else node)
                         for call in calls if isinstance(call.func, ast.Name) and call.func.id == above.name]
                return [name for value in asked for name in names(value, (*seen, above))] or [None]
            above = up.get(above)
        return [None]

    asked = [call for call in calls if isinstance(call.func, ast.Attribute) and call.func.attr == "add_parser" and call.args]
    return list(dict.fromkeys(name for call in asked for name in names(call.args[0])))


def programs(tracked: Iterable[str], read: Callable[[str], str]) -> Iterable[Function]:
    files = []
    # the file an npm command runs is that command, not another program
    by_npm = {f"{rel.rpartition('/')[0]}/{path}" for rel in NPM for path in re.findall(r"node ([\w./-]+)", read(rel))}
    for rel in tracked:
        if NOT_A_PROGRAM.search(rel) or not rel.endswith(PROGRAM_SUFFIXES) or rel in by_npm:
            continue
        text = read(rel)
        if is_program(rel, text):
            files.append((rel, text))
    names = [rel.rpartition("/")[2] for rel, _ in files]
    for rel, text in files:
        door = next((door for folder, door in DOORS.items() if rel.startswith(folder)), None)
        name = program_name(rel)
        dotted = rel.removesuffix("/__main__.py").removesuffix(".py").replace("/", ".")
        literals = (door,) if door else (name, dotted)
        if rel.endswith("/__main__.py"):
            pattern = rf"(?<![\w.]){re.escape(name)}(?![\w.]*\w)"
        elif names.count(name) > 1:                     # two programs with one name: the folder says which
            pattern = rf"{re.escape(rel.rsplit('/', 2)[-2])}/{re.escape(name)}\b"
        else:
            pattern = rf"(?<![\w.-]){re.escape(name)}\b"
        if rel.endswith(".py") and "/" in rel:          # the same file run as a module
            pattern += rf"|(?<![\w.]){re.escape(dotted)}(?![\w.]*\w)"
        if door:
            pattern = rf"(?<![\w.])(?:-m )?{door}(?![\w.]*\w)"
        else:
            yield Function("programa", rel, pattern, literals)
        for sub in subcommands(text) if rel.endswith(".py") else ():
            if sub is None:                              # nothing teaches it: it has to be written in a way that can be read
                yield Function("comando", f"{rel} (nome que só o programa sabe)", r"(?!)")
            else:
                yield Function("comando", f"{door or rel} {sub}", rf"(?<![\w-]){re.escape(sub)}(?![\w-])", (sub,), pattern)


def npm_commands(root: Path) -> Iterable[Function]:
    for rel, folder in NPM.items():
        if (root / rel).is_file():
            for name in json.loads((root / rel).read_text(encoding="utf-8")).get("scripts", {}):
                yield Function("programa", f"{folder}: npm run {name}", rf"npm (?:run )?{re.escape(name)}(?![\w:-])", (name,))


def screens(read: Callable[[str], str]) -> Iterable[Function]:
    block = re.search(r"workspacePaths = \{(.*?)\n\}", read(NAVIGATION), re.S)
    for path in SCREEN_RE.findall(block.group(1)) if block else []:
        yield Function("tela", path, rf"(?<![\w/}}]){re.escape(path)}(?![\w/-]*\w)" if path != "/" else r"`/`", (path,))


def parts(address: str) -> tuple[str, ...]:
    """`/api/projects/{id:guid}/edit?x=1` -> ("projects", "{}", "edit")."""
    return tuple("{}" if PARAMETER_RE.search(part) else part.lower()
                 for part in address.partition("?")[0].strip("/").split("/") if part and part != "api")


def api(read: Callable[[str], str]) -> Iterable[Function]:
    routes = [(address, verb, parts(address), PURPOSE_RE.search(block) is not None) for address, verb, block in ROUTE_RE.findall(read(ROUTES))]
    verbs = defaultdict(set)
    for _, verb, address, _ in routes:
        verbs[address].add(verb)
    for shown, verb, address, explained in routes:
        # To read is what an address does by itself: only a change has to say its verb, and only next to another one.
        said = verb if verb != "GET" and len(verbs[address]) > 1 else ""
        yield Function("api", f"{verb} {re.sub(r':[^}/]+', '', shown).rstrip('/')}", "", address=address, verb=said, explained=explained)


def split(path: str) -> list[str]:
    return [part for part in path.strip("/").split("/") if part]


def meets(said: str, part: str) -> bool:
    """One part of a written address against one of a route. A value stands for a parameter only when it can be one: a word is
    no ID, so `/projects/inventada` is not `/projects/{id:guid}`."""
    if not part.startswith("{"):
        return said.lower() == part.lower()
    kind = part.strip("{}").partition(":")[2]
    return PLACEHOLDER_RE.search(said) is not None or {"guid": GUID_RE.fullmatch(said) is not None, "int": said.isdigit()}.get(kind, True)


class RouteBook:
    """The routes that exist, to answer whether an address in a text is one of them."""

    def __init__(self, record: str, screens: Iterable[str] = ()):
        self.routes = [(verb, split(address)) for address, verb, _ in ROUTE_RE.findall(record)]
        outside = [line.split(" ") for line in OUTSIDE_RECORD]
        taken = {split(screen)[0] for screen in screens if split(screen)}
        # `/production/{id}` is a page and `/projects/{id}/…` is not: the first word tells, unless a page has the same one
        self.roots = {route[1] for _, route in self.routes if len(route) > 1} - taken
        self.routes += [(verb, split(address)) for verb, address in outside] if self.routes else []

    def verbs(self, said: list[str], whole: bool, base: bool) -> set[str]:
        """The verbs the address answers to. `whole`: written from /api on. `base`: it may be only the beginning of one."""
        found = set()
        for verb, route in self.routes:
            rest = route if whole or route[0] != "api" else route[1:]
            if len(said) > len(rest):
                continue
            tail = rest[len(rest) - len(said):]
            # A short one needs a word of the route: `…/cancelar` is no value of the `{family}` that ends another address.
            ends = len(said) == len(rest) if whole else any(part.lower() == there.lower() for part, there in zip(said, tail))
            if ends and all(map(meets, said, tail)) or base and all(map(meets, said, rest)):
                found.add(verb)
        return found

    def unknown(self, line: str) -> list[str]:
        """The routes a line names that do not exist. Only what is surely a route: written from /api on or from `$api`, with a
        verb in front, from a first word that only the API has, or `…/x` beside one of those."""
        sure, beside = [], []
        named = list(NAMED_RE.finditer(line))
        method = METHOD_RE.search(line)
        after = method.group(1).upper() if method and len(named) == 1 else ""
        for m in named:
            base, said = m["base"] or "", split(m["path"].rstrip(".:"))
            verbs = VERB_RE.findall(m["verbs"] or "") or ([after] if re.fullmatch(VERB, after) else [])
            if base.startswith("http") and not LOCAL_RE.match(base):
                continue
            whole = m["path"].startswith(("/api/", "/openapi/")) and base not in ("…", "...")
            while said and said[0] in ("…", "..."):
                said = said[1:]
            if not said or whole and len(said) == 1 or not whole and all(PLACEHOLDER_RE.search(part) for part in said):
                continue
            shown = (base if base in ("…", "...") else "") + m["path"].rstrip(".:")
            entry = (shown, said, whole, verbs, line[m.end():m.end() + 1] in ("/", "*", "["))
            rooted = m["path"].startswith("/") and not base and said[0] in self.roots and any(PLACEHOLDER_RE.search(part) for part in said)
            if whole or m["verbs"] or base.lower() == "$api" or rooted:
                sure.append(entry)
            elif base in ("…", "...") and "." not in said[-1]:
                beside.append(entry)
        wrong = []
        for shown, said, whole, verbs, goes_on in sure + (beside if sure else []):
            known = self.verbs(said, whole, goes_on or not verbs)
            if said[-1] in ("…", "..."):                # a parameter, or «and what comes after»
                known |= self.verbs(said[:-1], whole, True)
            for verb in verbs or [""]:
                if not known or verb and verb not in known:
                    wrong.append(f"{verb} {shown}".strip() + (f" (esse endereço só aceita {', '.join(sorted(known))})" if known else ""))
        return wrong


def route_book(read: Callable[[str], str]) -> RouteBook:
    return RouteBook(read(ROUTES), [item.key for item in screens(read)])


def last_fixed(address: tuple[str, ...]) -> int:
    return max((i for i, part in enumerate(address) if part != "{}"), default=-1)


def fits(address: tuple[str, ...], said: tuple[str, ...]) -> bool:
    """`said` is the end of the address, with its last fixed part. A value may stand for a parameter (`/audio-level/before`)."""
    start = len(address) - len(said)
    return 0 <= start <= last_fixed(address) and all(theirs in ("{}", ours) for theirs, ours in zip(address[start:], said))


def distance(lesson: Lesson, line: int, base: str) -> int | None:
    """How far the text says the part that comes before a short address: people read the one in the same line, else the last
    one above, else one below, else the one of SKILL.md."""
    places = lesson.places.get(base, ())
    above = max((n for n in places if n <= line), default=None)
    if above is not None:
        return line - above
    if places:
        return 100_000 + min(places) - line
    return 1_000_000 if base in lesson.entry else None


def routes_taught(routes: list[Function], texts: list[Lesson]) -> set[str]:
    """The keys of the routes the texts name. A short address (`…/cancel`) is of the nearest base only: the same word in
    another address teaches nothing about this one."""
    ends = defaultdict(list)
    for route in routes:
        ends[route.address[last_fixed(route.address)]].append(route)
    known: set[str] = set()
    read: set[tuple[str, ...]] = set()                 # addresses named with any verb: an address alone is enough to read it
    for lesson in texts:
        for line, whole, said, verbs in lesson.said:
            near: list[tuple[int, Function]] = []
            for route in (route for part in {part for part in said if part != "{}"} for route in ends.get(part, ())):
                if not fits(route.address, said):
                    continue
                before = [part for part in route.address[:len(route.address) - len(said)] if part != "{}"]
                if not before:
                    near.append((-1, route))
                elif not whole and (far := distance(lesson, line, before[-1])) is not None:
                    near.append((far, route))
            closest = min((far for far, _ in near if far >= 0), default=-1)
            for far, route in near:
                if far in (-1, closest):
                    read.add(route.address)
                    if not route.verb or route.verb in verbs:
                        known.add(route.key)
    # who was taught a list reads one of it by its ID
    return known | {route.key for route in routes if route.key.startswith("GET ") and route.address[-1] == "{}" and route.address[:-1] in read}


def functions(root: Path, tracked: list[str], read: Callable[[str], str]) -> list[Function]:
    return [*programs(tracked, read), *npm_commands(root), *screens(read), *api(read)]


def reachable(skill: Path) -> list[Path]:
    """SKILL.md and the files of the Skill it leads to, link by link: a file nobody points at teaches nobody."""
    found, queue = [], [skill / "SKILL.md"]
    while queue:
        path = queue.pop()
        if path in found or not path.is_file():
            continue
        found.append(path)
        for link, code in LINK_RE.findall(path.read_text(encoding="utf-8")):
            target = (path.parent / link if link else skill / code).resolve()
            if skill.resolve() in target.parents and target.name != "CHANGELOG.md":
                queue.append(target)
    return found


def addresses(line: str) -> list[tuple[bool, tuple[str, ...]]]:
    """(written from /api on, its parts). A capital letter in front (`P/{id}/state`) stands for the base that the file says once."""
    return [("/api/" in slashed, found) for slashed, short in ADDRESS_RE.findall(line) if (found := parts(slashed or re.sub(r"^[A-Z]/", "", short)))]


def lessons(skills: list[Path]) -> list[Lesson]:
    """What each reachable file says, without the lines that only drop a name: outside a code block it
    needs a few words, which may go on to the next line of the same paragraph."""
    found = []
    for skill in skills:
        entry: set[str] = set()                       # SKILL.md comes first, and its bases serve the other files
        for path in reachable(skill):
            lines, fence = [], False
            body = re.sub(r"\A---\n.*?\n---\n", "", path.read_text(encoding="utf-8"), flags=re.S).splitlines()
            lesson = Lesson("")
            for n, (line, after) in enumerate(zip(body, body[1:] + [""])):
                named = addresses(line)
                for part in {part for _, said in named for part in said}:
                    lesson.places[part].append(n)
                if line.lstrip().startswith("```"):
                    fence = not fence
                    continue
                whole = f"{line} {after}" if WRAPPED_RE.search(line) and not NEW_BLOCK_RE.match(after) else line
                if fence or len(words(re.sub(r"`[^`]*`|\]\([^)]*\)", " ", whole))) >= MIN_WORDS:
                    lines.append(line)
                    lesson.said += [(n, absolute, said, frozenset(VERB_RE.findall(line))) for absolute, said in named]
            lesson.text = "\n".join(lines)
            entry = entry or set(lesson.places)
            lesson.entry = entry
            found.append(lesson)
    return found


def untaught(catalog: list[Function], texts: list[Lesson]) -> list[Function]:
    out = []
    known = routes_taught([item for item in catalog if item.address], texts)
    for item in catalog:
        if item.address:
            if not item.explained and item.key not in known:
                out.append(item)
            continue
        pattern, also = re.compile(item.pattern), re.compile(item.also) if item.also else None
        if not any(any(literal in text for literal in item.literals) and pattern.search(text) and (also is None or also.search(text)) for text in (lesson.text for lesson in texts)):
            out.append(item)
    return out


def internal(root: Path) -> dict[str, str]:
    """{key of a function: why no Skill teaches it}. A `*` stands for one folder or file name, never for a whole tree."""
    path = root / INTERNAL
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def covers(key: str, function: Function) -> bool:
    return key == function.key or "*" in key and re.fullmatch(re.escape(key).replace(r"\*", "[^/]*"), function.key) is not None

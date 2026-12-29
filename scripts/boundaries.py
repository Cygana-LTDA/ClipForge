"""Which module of the repository uses which, and what scripts/boundaries.json allows (docs/index.html#arquitetura-fronteiras).

The code is read, never run. A link is an import, or a text that names a file or folder of another module: a module
that puts a folder of another one in sys.path uses it as much as one that imports it. The list has six parts:

- modules: every folder with code, and what it is. A module may have a door (the only names others use) and an inner order.
- links: "a -> b", with why it is right (and through which names), or the debt: today's wrong links, file by file.
- talks: "a -> b" for who uses another by a request to the local API or by a command that a guide tells an agent to run. No import
  shows them, so each one says in which file to see it.
- groups: where each module goes in the drawing that scripts/module_map.py makes for people, from this same list.
- resources: what only one place does, by the mark it leaves in the code (a filter of FFmpeg, the header of a format). Another file
  with the mark is a new copy, unless the list says why it has one.
- csharp: the folders of the Core and of the API, and which folder names the types of which; only the debt of today too.

A link outside the list fails, and so does one that is in the list and no longer in the code: the debt only shrinks. The same goes for
the drawing: a module without a name, an icon, a sentence and its parts fails, and so does a part that is not in the folder any more.
What this does not see: the same sum written twice, two subjects in one file, a path put together while running, and in
C# a chain of calls that never writes the name of the type."""
import argparse
import ast
import json
import posixpath
import re
import subprocess
import sys
from collections import defaultdict
from functools import cached_property, lru_cache
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
LIST = REPO / "scripts" / "boundaries.json"
CODE = re.compile(r"\.(py|tsx?|mjs|cjs|js|cs|csproj)$")
TEST = re.compile(r"(^|/)(tests?|fixtures|e2e|testing)/|(^|/)(test_|conftest)[^/]*$|\.test\.|^backend/tests/")
# old addresses that only forward to verticalad (pendência 77): the name is the one of the real file
FORWARDS = "skills/clipforge-vertical-ad/"
PY_IMPORT = re.compile(r"^[ \t]*(?:from[ \t]+([\w.]+)[ \t]+import|import[ \t]+([\w., \t]+))", re.M)
PY_LOADED = re.compile(r"""\b(?:import_module|__import__|run_module)\(\s*["']([\w.]+)""")
JS_TEXT = re.compile(r"""["'`]([^"'`\n]{2,200})["'`]""")
JS_COMMENT = re.compile(r"^\s*(//|\*|/\*)")
LINKS = (ast.Import, ast.ImportFrom, ast.Constant, ast.List, ast.Tuple, ast.BinOp, ast.Call, ast.Attribute)
COMMENT_LINE = re.compile(r"^[ \t]*(?:#|//|\*).*$", re.M)
CS_TYPE = re.compile(r"^(?:(?:public|internal|sealed|static|abstract|partial|readonly|file) )*"
                     r"(?:record struct|record|class|struct|interface|enum) (\w+)", re.M)
CS_NAME = re.compile(r"(?<!\.)\b[A-Z]\w+")
CS_IN_SPACE = re.compile(r"\b([A-Z]\w+)\.(?=([A-Z]\w+))")    # Editing.SequenceService: the type after the folder it is in, each pair of a longer name

# how many letters fit in a balloon of the drawing, and words that whoever does not write code does not know
FITS = {"name": 17, "what": 80}
FOR_PROGRAMMERS = re.compile(r"\b(?:API|C#|JSON|CPU|GPU|FFmpeg|Python|import|cache|hash|commit|render|renderer|job|script|pipeline|contrato|dependência)\b|\w\.(?:py|cs|js|ts|json|md)\b|\w[_/]\w", re.I)


def module_of(path: str) -> str:
    """The first folder; each Skill is a module of its own."""
    parts = path.split("/")
    return "/".join(parts[:2]) if parts[0] == "skills" and len(parts) > 2 else parts[0]


def read_repo(root: Path = REPO) -> "Code":
    """The code of the repository, with what is still outside a commit: a new file is judged before it is committed."""
    names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=root, capture_output=True, text=True,
                           encoding="utf-8", check=True).stdout.splitlines()
    code = [n for n in dict.fromkeys(names) if "/" in n and CODE.search(n) and not TEST.search(n)]
    return Code({n: (root / n).read_text(encoding="utf-8-sig", errors="replace") for n in code if (root / n).is_file()}, names)


@lru_cache(maxsize=None)
def syntax(text: str) -> tuple[list[ast.AST], set[int], set[int]]:
    """The nodes that may be a link; the texts that are only prose; and the pieces of a longer a / b / c, of which only the
    whole counts. In one walk, kept: `ast.walk` three times over every file took most of the time of this program."""
    nodes, prose, part, left = [], set(), set(), [ast.parse(text)]
    while left:
        node = left.pop()
        if isinstance(node, LINKS):
            nodes.append(node)
        if isinstance(node, ast.Expr):
            prose.add(id(node.value))
        elif isinstance(node, ast.BinOp):
            part.add(id(node.left))
        for value in vars(node).values():
            if isinstance(value, ast.AST):
                if not isinstance(value, ast.expr_context):
                    left.append(value)
            elif isinstance(value, list):
                left += [v for v in value if isinstance(v, ast.AST)]
    return nodes, prose, part


class Code:
    """The links found in {path: text}. `others` are the names of files that are not code and that a text may point to."""

    def __init__(self, texts: dict[str, str], others: list[str] = ()):
        self.texts = texts
        self.modules = sorted({module_of(p) for p in texts})
        names = {*texts, *others}
        self.paths = names | {"/".join(parts[:i]) for parts in (n.split("/") for n in names) for i in range(1, len(parts))}
        tops = "|".join(sorted({re.escape(m.split("/")[0]) for m in self.modules}, key=len, reverse=True))
        self.in_text = re.compile(rf"(?:^|/)((?:{tops})(?:/[\w.$-]+)+)")
        self.maybe_path = re.compile(rf"""["'/](?:{tops})["'./]""")
        self.command = re.compile(rf'"-m",\s*"((?:{tops})[\w.]*)"')
        self.where = defaultdict(set)                          # the name a file is imported by -> modules that have it
        for path in texts:
            if path.endswith(".py") and not path.startswith(FORWARDS):
                p = Path(path)
                self.where[p.parent.name if p.stem == "__init__" else p.stem].add(module_of(path))

    def text_link(self, text: str, own: str):
        """What a text points to, when it names something that exists. «scripts/x» in a sentence is not a link, nor is
        the address of a document to read."""
        for found in self.in_text.finditer(text):
            path = found.group(1).rstrip("/.")
            if not path.endswith((".md", ".html")) and path in self.paths and (module := module_of(path + "/x")) != own:
                yield module, path

    def python(self, path: str, text: str):
        own = module_of(path)
        names = {n.strip().split(" ")[0] for m in PY_IMPORT.finditer(text) for n in (m[1] or m[2]).split(",") if n.strip()} | set(PY_LOADED.findall(text))
        if not any(self.owner(n, own) for n in names) and not self.maybe_path.search(text):
            return                                             # reading the tree of every file would take five seconds
        try:
            nodes, prose, part = syntax(text)
        except SyntaxError:
            return                                             # a template with gaps, not a program
        yield from self.by_attribute(nodes, own)
        for n in nodes:
            if isinstance(n, ast.Import):
                found = [a.name for a in n.names]
            elif isinstance(n, ast.ImportFrom) and not n.level and n.module:
                found = [n.module]
                if n.module in self.modules:                   # from audio import base: the name is audio.base
                    found = [f"{n.module}.{a.name}" if self.is_inside(n.module, a.name) else n.module for a in n.names]
                found += [f"{n.module}.{a.name}" for a in n.names if a.name.startswith("_")]      # what the other keeps to itself
            elif isinstance(n, ast.Call):
                found = loaded_by_name(n)
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in prose and len(n.value) < 300:
                yield from self.text_link(n.value, own)
                continue
            elif isinstance(n, (ast.List, ast.Tuple)):         # [python, "-m", "library", ...]
                said = [e.value if isinstance(e, ast.Constant) else None for e in n.elts]
                found = [b for a, b in zip(said, said[1:]) if a == "-m" and isinstance(b, str)]
                yield from ((m, f"-m {name}") for name in found if (m := name.split(".")[0]) in self.modules and m != own)
                continue
            elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
                pieces = path_pieces(n) if id(n) not in part else []
                if len(pieces) == 1 and pieces[0] in self.modules and pieces[0] not in (own, "scripts") and may_be_root(n):
                    yield pieces[0], pieces[0]                 # cwd=REPO / "pixelstudio"; every Skill has its own «scripts»
                yield from self.text_link("/".join(pieces), own)
                continue
            else:
                continue
            for name in found:
                if target := self.owner(name, own):
                    yield target, name

    def by_attribute(self, nodes: list[ast.AST], own: str):
        """`import audio; audio.base.sinal` and `audio._PORTA` reach what is inside as much as the import of it."""
        called = {a.asname or a.name: a.name for n in nodes if isinstance(n, ast.Import) for a in n.names
                  if a.name in self.modules and a.name != own}
        for n in nodes if called else ():
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and (module := called.get(n.value.id)):
                if self.is_inside(module, n.attr) or n.attr.startswith("_") and not n.attr.startswith("__"):
                    yield module, f"{module}.{n.attr}"

    def is_inside(self, module: str, name: str) -> bool:
        return f"{module}/{name}" in self.paths or f"{module}/{name}.py" in self.paths

    def owner(self, name: str, own: str) -> str | None:
        top = name.split(".")[0]
        if top in self.modules:
            return top if top != own.split("/")[0] else None
        if top in sys.stdlib_module_names or top not in self.where:
            return None
        if own in self.where[top] and f"{own}/__init__.py" in self.paths:
            return "|".join(sorted(self.where[top] - {own})) or None        # a package calls its own files by the whole name: the bare one is of the other
        if own in self.where[top] or f"{own}/{top}" in self.paths:
            return None                                        # the last one: a folder of its own is imported without an __init__.py too
        return "|".join(sorted(self.where[top]))

    def script(self, path: str, text: str):
        own = module_of(path)
        for line in text.split("\n"):
            if len(line) > 3000 or JS_COMMENT.match(line):
                continue
            for said in JS_TEXT.findall(line):
                if said.startswith("@clipforge/"):
                    if own != "animation":
                        yield "animation", said
                elif said.startswith("."):
                    to = posixpath.normpath(posixpath.join(posixpath.dirname(path), said.split("?")[0]))
                    if self.of_a_written_file(to, own):
                        continue
                    if not to.startswith("..") and "/" in to and to.split("/")[0] in {m.split("/")[0] for m in self.modules}:
                        if (target := module_of(to + "/x")) != own:
                            yield target, to
                else:
                    yield from self.text_link(said, own)

    @cached_property
    def with_script(self) -> set[str]:
        return {p.split("/")[0] for p in self.paths if re.search(r"\.([mc]?[jt]s|[jt]sx)$", p)}

    @cached_property
    def names(self) -> set[str]:
        """Every address that finds a file or a folder: the whole path, and the path up to each dot or slash. Asked at each import."""
        return {p[:cut.start()] for p in self.paths for cut in re.finditer(r"[./]|$", p)}

    def of_a_written_file(self, to: str, own: str) -> bool:
        """A program that writes another has in it the imports of what it writes, which count from another folder. When there is nothing with that
        name, and the module it seems to point to has no script at all or the address is right from another folder of its own module, it is one of
        those. Any other address counts, also of a file made by a build."""
        if "*" in to or to in self.names:
            return False
        return to.split("/")[0] not in self.with_script or any(p.startswith(own + "/") and p.endswith("/" + to) for p in self.paths)

    def csharp(self, path: str, text: str):
        own = module_of(path)
        for line in text.split("\n"):
            if JS_COMMENT.match(line) or not self.maybe_path.search(line.replace("\\", "/")):
                continue
            said = re.findall(r'"([^"\n]{2,300})"', line)
            for one in (*said, "/".join(said)):                # Path.Combine("worker", "matting") is worker/matting
                yield from self.text_link(one.replace("\\", "/"), own)
            yield from ((name.split(".")[0], f"-m {name}") for name in self.command.findall(line))

    @cached_property
    def links(self) -> dict[tuple[str, str], dict[str, set[str]]]:
        """{(module, module it uses): {file: names it uses}}."""
        out = defaultdict(lambda: defaultdict(set))
        for path, text in self.texts.items():
            if module_of(path) == "scripts":
                continue                                       # the tools of the repository know every module, by trade
            reader = self.python if path.endswith(".py") else self.csharp if path.endswith((".cs", ".csproj")) else self.script
            found = list(reader(path, text) or ())
            sure = {target for target, _ in found if "|" not in target}
            for target, name in found:
                if "|" in target and len(one := sure & set(target.split("|"))) == 1:
                    target = one.pop()                         # two modules have a file with this name: the one it already uses
                out[module_of(path), target][path].add(name)
        return out

    def alone(self, module: str, name: str) -> str | None:
        """The folder of a module whose programs import each other by the bare name, as the narration does, when `name` is one of them."""
        top = name.split(".")[0]
        if top in self.modules or top in sys.stdlib_module_names or self.where.get(top) != {module}:
            return None
        homes = {p.split("/")[1] for p in self.texts if p.startswith(f"{module}/") and p.count("/") > 1 and Path(p).stem == top}
        return homes.pop() if len(homes) == 1 else None

    def inner(self, module: str) -> dict[tuple[str, str], set[str]]:
        """{(folder, folder it uses): files} inside a Python module: by import, or by a text that names a path of it, which is
        how a folder that runs in another Python would be reached."""
        out = defaultdict(set)
        for path, text in self.texts.items():
            parts = path.split("/")
            if parts[0] != module or not path.endswith(".py"):
                continue
            nodes, prose, _ = syntax(text)
            for n in nodes:
                if isinstance(n, ast.ImportFrom):
                    base = parts[:-1][:len(parts) - n.level] if n.level else []
                    full = [*base, *(n.module or "").split(".")] if n.module else base
                    said = [[*full, a.name] for a in n.names]
                    if not n.level and (home := self.alone(module, full[0])):
                        said = [[module, home]]
                elif isinstance(n, ast.Import):
                    said = [[module, home] if (home := self.alone(module, a.name)) else a.name.split(".") for a in n.names]
                elif isinstance(n, ast.Call):
                    said = [name.split(".") for name in loaded_by_name(n)]
                elif isinstance(n, ast.BinOp) and isinstance(n.op, ast.Div):
                    said = [path_pieces(n)]
                elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in prose and len(n.value) < 300:
                    said = [f.group(1).split("/") for f in self.in_text.finditer(n.value)]
                else:
                    continue
                for names in said:
                    names = [x for x in names if x]
                    if len(names) > 1 and names[0] == module and self.is_inside(module, names[1]):
                        mine = parts[1] if len(parts) > 2 else "."
                        if names[1] != mine:
                            out[mine, names[1]].add(path)
        return out

    @cached_property
    def folders(self) -> dict[str, set[str]]:
        """{folder of the C#: folders whose types it names}. A type declared in two folders is left out."""
        clean, own = {}, defaultdict(set)
        for path, text in self.texts.items():
            if path.startswith("backend/src/") and path.endswith(".cs") and "/Migrations/" not in path:
                clean[path] = cs_code(text)
                for name in CS_TYPE.findall(clean[path]):
                    own[name].add(cs_folder(path))
        where = {name: next(iter(f)) for name, f in own.items() if len(f) == 1}
        out = defaultdict(set)
        for path, text in clean.items():
            mine = cs_folder(path)
            used = {where[w] for w in set(CS_NAME.findall(text)) if where.get(w, mine) != mine}
            used |= {f for space, w in set(CS_IN_SPACE.findall(text)) if (f := where.get(w, mine)) != mine and cs_space(f) == space}
            # the Core does not see the API: there it is only a word with the name of a type
            out[mine] |= {f for f in used if not (mine.startswith("Core:") and f.startswith("Api:"))}
        return {k: v for k, v in out.items() if v}


def cs_space(folder: str) -> str:
    """The last name of the namespace of a folder: Api:Editing/Color is Color, and the loose files of Services are Services."""
    project, inner = folder.split(":")
    return {"(soltos)": "Services", "(raiz)": project}.get(inner, inner.split("/")[-1])


def loaded_by_name(node: ast.Call) -> list[str]:
    """importlib.import_module("audio.base.sinal") -> audio.base.sinal"""
    name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
    said = node.args[0] if node.args else None
    return [said.value] if name in ("import_module", "__import__", "run_module") and isinstance(said, ast.Constant) and isinstance(said.value, str) else []


def path_pieces(node: ast.AST) -> list[str]:
    """REPO / "worker" / "matting": the texts, in order."""
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Div):
        return [*path_pieces(node.left), *path_pieces(node.right)]
    return [node.value] if isinstance(node, ast.Constant) and isinstance(node.value, str) else []


def may_be_root(node: ast.AST) -> bool:
    """Whether the first piece of a path may be the repository: `folder / "audio"` is a folder of whoever wrote it, and not the module."""
    while isinstance(node, ast.BinOp):
        node = node.left
    return not (isinstance(node, ast.Name) and node.id.islower() and node.id not in ("root", "repo"))


def cs_folder(path: str) -> str:
    """ClipForge.Api/Services/Editing/Color/X.cs -> Api:Editing/Color. The loose files of Services are one folder."""
    parts = path.split("/")[2:]
    inner = parts[1:-1]
    if inner[:1] == ["Services"]:
        inner = inner[1:] or ["(soltos)"]
    return f"{parts[0].split('.')[-1]}:{'/'.join(inner) or '(raiz)'}"


def cs_code(text: str) -> str:
    """Without comments and texts: a type cited there is not a link."""
    text = re.sub(r"/\*[\s\S]*?\*/", "", text)
    text = re.sub(r"(?<![:\"])//.*", "", text)
    text = re.sub(r'"""[\s\S]*?"""', '""', text)
    return re.sub(r'(?<!\$)(?<!\$@)"(?:\\.|[^"\\\n])*"', '""', text)


def circles(uses: dict[str, set[str]]) -> set[str]:
    """The pairs that use each other. Longer circles are not looked for: each of their links needs its line in the list."""
    return {f"{a} <-> {b}" for a in uses for b in uses[a] if a < b and a in uses.get(b, ())}


def through_door(name: str, door: list[str]) -> bool:
    """«scene3d.validate» opens the module with that name, not what is inside it; «scene3d.validate.*» opens both."""
    return any(name == d or d.endswith("*") and name.startswith(d[:-1].rstrip(".")) for d in door)


def copies(code: Code, resources: list[dict]) -> list[str]:
    """Who does by itself what has a place of its own. A copy by another name, with no mark, passes: only a review sees it.

    `words`: every text that the mark finds has one of them. Looking for a word first is what keeps a mark that begins with no fixed text cheap."""
    out = []
    for rule in resources:
        mark, home, others = re.compile(rule["mark"]), tuple(rule["home"]), rule["others"]
        words = rule.get("words", [""])
        having = {path for path, text in code.texts.items() if any(w in text for w in words) and mark.search(text) and mark.search(COMMENT_LINE.sub("", text))}
        out += [f"cópia nova: {path} faz por conta própria «{rule['what']}», que mora em {', '.join(home)}"
                for path in sorted(having) if not path.startswith(home) and path not in others]
        out += [f"{path} não faz mais «{rule['what']}»: tire de resources" for path in others if path not in having]
    return out


def problems(code: Code, listed: dict) -> list[str]:
    out = copies(code, listed["resources"])
    modules, links = listed["modules"], listed["links"]
    out += [f"pasta sem dono: declare «{m}» em modules" for m in code.modules if m not in modules]
    out += [f"«{m}» está em modules e não tem código: tire de lá" for m in modules if m not in code.modules and m not in map(balloon, code.modules)]

    for (a, b), files in sorted(code.links.items()):
        rule = links.get(f"{a} -> {b}", {})
        door = rule.get("door", modules.get(b, {}).get("door", ["*"])) if "why" in rule else []
        debt = rule.get("debt", {})
        for file, names in sorted(files.items()):
            wrong = {n for n in names if not through_door(n, door)} - set(debt.get(file, []))
            out += [f"ligação nova: {file} usa {n} ({a} -> {b})" for n in sorted(wrong)]
    for pair, rule in links.items():
        found = code.links.get(tuple(pair.split(" -> ")), {})
        if not found:
            out.append(f"a ligação {pair} acabou: tire da lista")
            continue
        if "why" not in rule and "debt" not in rule or bool(rule.get("debt")) != bool(rule.get("debt_note")):
            out.append(f"{pair}: diga em «why» por que está certa, ou em «debt_note» por que é dívida")
        for file, names in rule.get("debt", {}).items():
            out += [f"dívida paga: tire {n} de {file} em {pair}" for n in names if n not in found.get(file, ())]

    uses = defaultdict(set)
    for a, b in code.links:
        uses[a].add(b)
    out += circle_problems("módulos", uses, listed["circles"])

    for module, rule in modules.items():
        if "order" in rule:
            out += order_problems(module, rule, code.inner(module))

    allowed, found = listed["csharp"]["uses"], code.folders
    for a in sorted({*allowed, *found}):
        now, may = found.get(a, set()), set(allowed.get(a, []))
        out += [f"ligação nova no C#: {a} passou a usar {b}" for b in sorted(now - may)]
        out += [f"dívida paga no C#: {a} não usa mais {b}, tire da lista" for b in sorted(may - now)]
    return out + circle_problems("pastas do C#", found, listed["csharp"]["circles"])


def balloon(module: str) -> str:
    """The balloon of a module in the drawing: all the Skills are one."""
    return module.split("/")[0]


def used_doors(code: Code, listed: dict) -> dict[str, dict[str, set[str]]]:
    """{balloon: {door its entries explain: who the code shows coming in by it}}; the door is "" for who goes straight to what is inside."""
    out = defaultdict(lambda: defaultdict(set))
    for pair, rule in {**listed["links"], **listed["talks"]}.items():
        a, b = pair.split(" -> ")
        if balloon(a) != balloon(b):
            told = [door for entry in listed["modules"].get(balloon(b), {}).get("entries", []) for door in entry["door"]]
            for name in rule["door"] if pair in listed["talks"] else set().union(*code.links.get((a, b), {}).values()):
                for door in [d for d in told if through_door(name, [d])] or [""]:
                    out[balloon(b)][door].add(balloon(a))
    return out


def parts_of(module: str, rule: dict) -> list[tuple[str, dict]]:
    """[(path, part)] of what the drawing shows inside a module."""
    return [("/".join(filter(None, (module, group.get("at"), at))), part) for group in rule["inside"] for part in group["parts"] for at in part["at"]]


def drawing_problems(code: Code, listed: dict, read=lambda path: (REPO / path).read_text(encoding="utf-8")) -> list[str]:
    """What the drawing for people (scripts/module_map.py) lacks, or says of something that is gone."""
    out, doors = [], used_doors(code, listed)
    drawn = {m: rule for m, rule in listed["modules"].items() if balloon(m) == m}
    placed = [m for group in listed["groups"] for m in group["modules"]]
    out += [f"«{m}» aparece {placed.count(m)} vezes em groups, e tem de aparecer uma" for m in sorted({*drawn, *placed}) if (m in drawn) != (placed.count(m) == 1)]
    for m, rule in drawn.items():
        if missing := [field for field in ("name", "what", "icon", "inside") if not rule.get(field)]:
            out.append(f"«{m}» não aparece no desenho sem {', '.join(missing)}")
            continue
        out += [f"«{m}»: {field} tem {len(rule[field])} letras, e no balão cabem {fits}" for field, fits in FITS.items() if len(rule[field]) > fits]
        parts = parts_of(m, rule)
        out += [f"a parte «{part['name']}» de {m} não existe mais: {path}" for path, part in parts if path not in code.paths]
        if m == "skills":
            shown = {path for path, _ in parts}
            out += [f"guia fora do desenho: ponha {p[:-9]} em inside de skills" for p in sorted(code.paths) if p.endswith("/SKILL.md") and p.count("/") == 2 and p[:-9] not in shown]
        said = {name for entry in rule.get("entries", []) for name in entry["door"]}
        agreed = {name for pair, link in {**listed["links"], **listed["talks"]}.items() if balloon(pair.split(" -> ")[1]) == m for name in link.get("door", [])}
        out += [f"«{m}»: diga em entries o que é {name}" for name in sorted({*agreed, *rule.get("door", [])} - said)]
        out += [f"«{m}»: ninguém mais entra por {name}, tire de entries" for name in sorted(said - doors[m].keys())]
    for pair, rule in listed["talks"].items():
        a, b = pair.split(" -> ")
        out += [f"{pair}: {m} não é um módulo do desenho" for m in (a, b) if m not in drawn]
        out += [f"a conversa {pair} não se vê mais em {path}: tire de talks ou diga onde se vê" for path, mark in rule["seen"].items()
                if balloon(path) != a or path not in code.paths or mark not in (code.texts.get(path) or read(path))]
    said = {**{f"o motivo de {pair}": rule["why"] for pair, rule in {**listed["links"], **listed["talks"]}.items() if "why" in rule},
            **{f"a frase de {m}": rule.get("what", "") for m, rule in drawn.items()}}
    return out + [f"{where} é para quem não programa, e tem «{found[0]}»" for where, text in said.items() if (found := FOR_PROGRAMMERS.search(text))]


def circle_problems(what: str, uses: dict[str, set[str]], known: list[str]) -> list[str]:
    now = circles(uses)
    return [*(f"círculo novo entre {what}: {c}" for c in sorted(now - set(known))),
            *(f"círculo desfeito entre {what}: tire {c} da lista" for c in sorted(set(known) - now))]


def order_problems(module: str, rule: dict, found: dict[tuple[str, str], set[str]]) -> list[str]:
    """Each folder uses only the ones before it; an isolated one uses none and is used by none."""
    order, alone, out = rule["order"], rule.get("isolated", []), []
    for (a, b), files in sorted(found.items()):
        if a == ".":                                           # the door itself sees every folder but the isolated ones
            wrong = b in alone
        elif a in alone or b in alone:
            wrong = True
        elif a not in order or b not in order:
            out.append(f"{module}/{a if a not in order else b} não tem lugar na ordem de {module}")
            continue
        else:
            wrong = order.index(b) > order.index(a)
        if wrong:
            out += [f"fora da ordem em {module}: {f} usa {module}/{b}" for f in sorted(files)]
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description="Confere as ligações entre os módulos com scripts/boundaries.json.")
    ap.add_argument("--show", nargs="+", metavar="MÓDULO", help="mostra as ligações achadas desse módulo, e não confere")
    args = ap.parse_args()
    code = read_repo()
    if args.show:
        for (a, b), files in sorted(code.links.items()):
            if a in args.show or b in args.show:
                print(f"{a} -> {b}")
                for file, names in sorted(files.items()):
                    print(f"   {file}: {', '.join(sorted(names))}")
        return 0
    listed = json.loads(LIST.read_text(encoding="utf-8"))
    found = problems(code, listed) + drawing_problems(code, listed)
    print("\n".join(found) or "ligações: ok")
    return 1 if found else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())

"""What ClipForge can do, read from its code, so that scripts/check_skills.py can say which function no Skill teaches.

Four kinds of function, at the height an agent uses them:

- ``programa``: a Python or Node file that runs by itself, and each npm command of the animation;
- ``comando``: a subcommand of one of those programs (``python -m library search``);
- ``tela``: a page of the app (frontend/src/shared/navigation.ts);
- ``api``: each fixed word of the routes of an endpoints class. Routes are named by class, not by folder, because a class may
  change folder, and by word, not by route, because `GET` and `POST` of one address are one function.

A function is taught when a file that its Skill reaches by links names it on a line that says something about it. What no agent
runs goes in skills/internas.json, with the reason. Only reads files. The .ps1 of the installation stay out: README.md owns them.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

INTERNAL = "skills/internas.json"
NAVIGATION = "frontend/src/shared/navigation.ts"
NPM = {"animation/package.json": "animation"}
# Folders whose files are the parts of one door, `python -m <door>`: the part is no program of its own, its subcommands are.
DOORS = {"audio/comandos/": "audio"}
# Tests, examples and frozen copies are not functions of the system.
NOT_A_PROGRAM = re.compile(r"(^|/)(tests?|fixtures|examples|node_modules|dist|_arquivadas)/|(^|/)(conftest|test_[^/]*)\.py$|\.test\.mjs$|\.config\.[mc]?js$")
MAIN_RE = re.compile(r"""^if\s+__name__\s*==\s*["']__main__["']""", re.M)
SUBCOMMAND_RE = re.compile(r"""add_parser\(\s*["']([a-z][\w-]*)["']""")
ROUTE_RE = re.compile(r"""\bMap(?:Get|Post|Put|Delete|Patch|Methods|Group)\(\s*\$?"([^"]*)\"""")
SCREEN_RE = re.compile(r"""^\s+\w+:\s*'(/[^']*)',?\s*$""", re.M)
LINK_RE = re.compile(r"\]\(([^)\s#]+\.md)(?:#[^)\s]*)?\)|`(references/[\w./-]+\.md)`")
MIN_WORDS = 3
MIN_REASON_WORDS = 5


@dataclass(frozen=True)
class Function:
    kind: str
    key: str              # how skills/internas.json and the message name it
    pattern: str          # what a Skill writes to name it
    literals: tuple[str, ...] = ()   # plain text one of which the pattern needs: looked for first, it is much faster
    also: str = ""        # a second pattern the same file must hold (the program of a subcommand)


def words(text: str) -> list[str]:
    return re.findall(r"[^\W\d_]{2,}", text)


def program_name(rel: str) -> str:
    """The words that name a program: `scene3d.author` for a package, the file for a script."""
    folder, _, name = rel.rpartition("/")
    return folder.replace("/", ".") if name == "__main__.py" else name


def programs(tracked: Iterable[str], read: Callable[[str], str]) -> Iterable[Function]:
    files = []
    for rel in tracked:
        if NOT_A_PROGRAM.search(rel) or not rel.endswith((".py", ".mjs", ".cjs")):
            continue
        text = read(rel)
        if rel.endswith("/__main__.py") or MAIN_RE.search(text) if rel.endswith(".py") else "process.argv" in text:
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
        for sub in dict.fromkeys(SUBCOMMAND_RE.findall(text)):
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


def api(tracked: Iterable[str], read: Callable[[str], str]) -> Iterable[Function]:
    for rel in tracked:
        name = rel.rpartition("/")[2]
        if not rel.startswith("backend/src/") or not name.endswith("Endpoints.cs"):
            continue
        fixed = {part: None for route in ROUTE_RE.findall(read(rel)) for part in route.split("/") if part and "{" not in part and part != "api"}
        for part in fixed:
            yield Function("api", f"{name.removesuffix('.cs')} {part}", rf"""[/`"'|]{re.escape(part)}(?![\w-])""", (part,))


def functions(root: Path, tracked: list[str], read: Callable[[str], str]) -> list[Function]:
    return [*programs(tracked, read), *npm_commands(root), *screens(read), *api(tracked, read)]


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


def lessons(skills: list[Path]) -> list[str]:
    """What each reachable file says, without the lines that only drop a name: outside a code block it
    needs a few words, which may go on to the next line."""
    texts = []
    for skill in skills:
        for path in reachable(skill):
            lines, fence = [], False
            body = re.sub(r"\A---\n.*?\n---\n", "", path.read_text(encoding="utf-8"), flags=re.S).splitlines()
            for line, after in zip(body, body[1:] + [""]):
                if line.lstrip().startswith("```"):
                    fence = not fence
                elif fence or len(words(re.sub(r"`[^`]*`|\]\([^)]*\)", " ", f"{line} {after}"))) >= MIN_WORDS:
                    lines.append(line)
            texts.append("\n".join(lines))
    return texts


def untaught(catalog: list[Function], texts: list[str]) -> list[Function]:
    out = []
    for item in catalog:
        pattern, also = re.compile(item.pattern), re.compile(item.also) if item.also else None
        if not any(any(literal in text for literal in item.literals) and pattern.search(text) and (also is None or also.search(text)) for text in texts):
            out.append(item)
    return out


def internal(root: Path) -> dict[str, str]:
    """{key of a function, or a folder ending in "/": why no Skill teaches it}."""
    path = root / INTERNAL
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}

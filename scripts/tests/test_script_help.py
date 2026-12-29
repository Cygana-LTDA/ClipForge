"""The command-line options of the Skill scripts are documented where they live: in ``--help``.

Rule 8 of skills/README.md: a Skill shows the typical command and points at ``--help``. Two checks
keep that true, both by reading the source with ``ast`` (importing the scripts would load Torch,
onnx or OpenCV, and most of them build the parser inside ``main``):

- every ``add_argument`` of the vertical-ad scripts has a ``help=`` (HELP_DEBT is a ratchet: the
  scripts written before the rule may keep what they lack, never add to it);
- every ``--option`` a Skill or one of its references cites next to a script exists in that script.
"""
from __future__ import annotations

import ast
import re
from functools import lru_cache
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
SKILLS = REPO / "skills"
VERTICAL_AD = REPO / "verticalad"
SCHEDULER = REPO / "scheduler"
PROGRAMS = [*(VERTICAL_AD / "scripts").rglob("*.py"), *SCHEDULER.glob("*.py")]

# Arguments still without help= in the scripts older than the rule. Lower the number (or drop the
# line at 0) when a script gains its help; never raise it and never add a script.
HELP_DEBT: dict[str, int] = {}

# A program that gives the options it does not know to another one: they are of both.
HANDS_OVER = {"generate_track.py": REPO / "audio" / "comandos" / "climas.py",
              "composer.py": SKILLS / "clipforge-animation-composer" / "scripts" / "narration_takes.py"}

# Options of other programs that a reference names on their own.
FOREIGN_OPTIONS = {"--factory-startup"}                  # Blender

SCRIPT_RE = re.compile(r"(?<![\w.-])(?:[\w.$/\\-]*[/\\])?([\w-]+\.(?:py|cjs|js))(?![\w-])")
OPTION_RE = re.compile(r"(?<![\w-])--[a-z][\w-]*")
SPAN_RE = re.compile(r"`([^`]+)`")


def add_argument_calls(source: str) -> list[ast.Call]:
    return [n for n in ast.walk(ast.parse(source))
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "add_argument"]


def argument_names(call: ast.Call) -> list[str]:
    return [a.value for a in call.args if isinstance(a, ast.Constant) and isinstance(a.value, str)]


def without_help(source: str) -> list[str]:
    """Names of the arguments whose help= is missing or an empty literal."""
    out = []
    for call in add_argument_calls(source):
        value = next((k.value for k in call.keywords if k.arg == "help"), None)
        if value is None or (isinstance(value, ast.Constant) and not value.value):
            out.append("/".join(argument_names(call)) or f"line {call.lineno}")
    return out


def script_options(source: str) -> set[str]:
    options = {"--help"}
    for call in add_argument_calls(source):
        names = [n for n in argument_names(call) if n.startswith("--")]
        options.update(names)
        if any(k.arg == "action" and "BooleanOptionalAction" in ast.dump(k.value) for k in call.keywords):
            options.update("--no-" + n[2:] for n in names)
    return options


def split_command(text: str) -> list[tuple[str, list[str]]]:
    """(script, options) for each script named in a command. Options belong to the last script before
    them, so ``whisper_lock.py -- python build.py --stages words`` checks --stages against build.py; what
    follows `` -- `` is another command, checked only when it is one of these scripts."""
    found = list(SCRIPT_RE.finditer(text))
    ends = [m.start() for m in found[1:]] + [len(text)]
    return [(m.group(1), OPTION_RE.findall(text[m.end():end].split(" -- ")[0])) for m, end in zip(found, ends)]


def cited_options(markdown: str) -> list[tuple[int, str | None, str]]:
    """(line, script, option). An option of another program (``ffmpeg --x``, ``npm --prefix``) has no
    script before it and is ignored. The paragraphs here are long lines that name several scripts, so a
    bare `--option` span on a line with a script has no certain owner: script None, any script serves."""
    out: list[tuple[int, str | None, str]] = []
    fence = False
    pending, pending_line = "", 0
    for n, line in enumerate(markdown.splitlines(), 1):
        if re.match(r"^\s*```", line):
            fence, pending = not fence, ""
            continue
        if fence:
            if not pending:
                pending_line = n
            text = line.split(" #", 1)[0].rstrip()
            if text.endswith(("`", "\\")):               # PowerShell and POSIX line continuation
                pending += text[:-1] + " "
                continue
            for script, options in split_command(pending + text):
                out += [(pending_line, script, o) for o in options]
            pending = ""
            continue
        spans = SPAN_RE.findall(line)
        named = any(SCRIPT_RE.search(s) for s in spans)
        for span in spans:
            if span.startswith("--"):
                if named:
                    out += [(n, None, o) for o in OPTION_RE.findall(span)]
            else:
                for script, options in split_command(span):
                    out += [(n, script, o) for o in options]
    return out


@lru_cache(maxsize=None)
def text_of(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


@lru_cache(maxsize=None)
def script_paths() -> dict[str, list[Path]]:
    paths: dict[str, list[Path]] = {}
    for root in (SKILLS, VERTICAL_AD, SCHEDULER, REPO / "scripts", REPO / "worker", REPO / "audio", REPO / "animation", REPO / "pixelstudio"):
        for pattern in ("*.py", "*.cjs", "*.js"):
            for p in root.rglob(pattern):
                if not {"node_modules", "dist", "tests", "_arquivadas"} & set(p.parts) \
                        and "_movido" not in text_of(p):          # the old addresses have no options
                    paths.setdefault(p.name, []).append(p)
    return paths


@lru_cache(maxsize=None)
def options_of(path: Path) -> set[str]:
    source = text_of(path)
    if path.suffix == ".py" and add_argument_calls(source):
        more = script_options(text_of(HANDS_OVER[path.name])) if path.name in HANDS_OVER else set()
        return script_options(source) | more
    return set(OPTION_RE.findall(source))                # Node scripts and hand-written parsing


def citation_problems(doc: Path, scripts: dict[str, list[Path]], skill: Path) -> list[str]:
    problems = []
    for line, name, option in cited_options(doc.read_text(encoding="utf-8")):
        if option in FOREIGN_OPTIONS:
            continue
        if name is None:
            candidates = [p for found in scripts.values() for p in found]
        else:
            found = scripts.get(name, [])
            candidates = [p for p in found if skill in p.parents] or found
        # The scripts that write the option go first: reading the code of the hundreds that do not took 1,6 s, and it is
        # only needed to say that nobody has it.
        candidates = sorted(candidates, key=lambda p: option not in text_of(p))
        if candidates and not any(option in options_of(p) for p in candidates):
            problems.append(f"{doc.name}:{line}: {option} não existe em {name or 'nenhum script'}")
    return problems


def test_every_option_has_help():
    problems = []
    for path in sorted(PROGRAMS):
        missing = without_help(path.read_text(encoding="utf-8-sig"))
        if len(missing) > HELP_DEBT.get(path.name, 0):
            problems.append(f"{path.name}: sem help= em {', '.join(missing)}")
    assert not problems, "\n".join(problems)


def test_the_debt_names_real_scripts():
    assert sorted(set(HELP_DEBT) - {p.name for p in PROGRAMS}) == []


@pytest.mark.parametrize("skill", sorted(p.parent for p in SKILLS.glob("clipforge-*/SKILL.md")), ids=lambda p: p.name)
def test_cited_options_exist(skill):
    docs = [skill / "SKILL.md", *sorted((skill / "references").glob("*.md"))]
    problems = [p for doc in docs for p in citation_problems(doc, script_paths(), skill)]
    assert not problems, "\n".join(problems)


# --- the readers themselves --------------------------------------------------------------

def test_reader_finds_missing_help_and_generated_negatives():
    source = ('ap.add_argument("edit")\nap.add_argument("--a", help="x")\nap.add_argument("--b", help="")\n'
              'ap.add_argument("--c", action=argparse.BooleanOptionalAction, help="y")\n')
    assert without_help(source) == ["edit", "--b"]
    assert script_options(source) == {"--help", "--a", "--b", "--c", "--no-c"}


def test_reader_gives_each_option_to_its_script():
    md = ("```powershell\n& $py scheduler/whisper_lock.py --status -- python.exe $va/montagem/build.py e.json `\n  --stages words\n"
          "npm install --prefix x\n```\nRode `scripts/sheet.py --grid 100 -- node x.mjs --dela` e `ffmpeg --nada`.\n"
          "O `review.py` aceita `--summary`; use `--range 0:5` no `build.py`.\nSem script: `--solta`.\n")
    assert cited_options(md) == [
        (2, "whisper_lock.py", "--status"), (2, "build.py", "--stages"),
        (6, "sheet.py", "--grid"), (7, None, "--summary"), (7, None, "--range"),
    ]


def test_a_removed_option_is_reported(tmp_path):
    (tmp_path / "x.py").write_text('ap.add_argument("--new", help="h")\n', encoding="utf-8")
    doc = tmp_path / "r.md"
    doc.write_text("Rode `x.py --old` ou `x.py --new`, com `--gone`.\n", encoding="utf-8")
    assert citation_problems(doc, {"x.py": [tmp_path / "x.py"]}, tmp_path) == [
        "r.md:1: --old não existe em x.py", "r.md:1: --gone não existe em nenhum script"]

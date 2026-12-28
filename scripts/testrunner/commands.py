"""From what was asked for to the command line of each tool: names of files, filters, options, and what to suggest when a
name finds nothing. It reads the test files and runs none."""
from __future__ import annotations

import difflib
import os
import re
import shutil
from pathlib import Path

import suite_map
import suite_parts
import time_limit
from suite_map import Step
from testrunner import common

NOT_RENDER_DOTNET = "Category!=Render"


def quick_args(step: Step, args: list[str]) -> list[str]:
    """The step's arguments without the render tests."""
    if step.kind == "pytest":
        return [*args, "-m", "not render"]
    if step.kind == "dotnet":
        if "--filter" in args:
            at = args.index("--filter") + 1
            return [*args[:at], f"({args[at]})&{NOT_RENDER_DOTNET}", *args[at + 1:]]
        return [*args, "--filter", NOT_RENDER_DOTNET]
    return args


def splits(suite: str, args: list[str]) -> bool:
    """Only the whole suite runs in parts: a focused run is one process, as it was."""
    return suite in suite_map.SPLITS and not args


# Options whose value is the next argument: that value is never read as the focused test path.
VALUE_OPTIONS = {"-k", "-m", "-c", "-p", "-o", "--ignore", "--deselect", "--rootdir", "--confcutdir",
                 "--filter", "--artifacts-path", "--results-directory", "--logger", "-s", "--settings"}


def focus(step: Step, args: list[str], root: Path = common.ROOT) -> tuple[list[str], bool]:
    """(args with test paths made relative to the step's folder, whether a path replaces the default
    target). A path may be written from the repository root, the step's folder or the suite's folder."""
    base = root / step.cwd
    bases = [root, base]
    if step.kind == "pytest":
        bases += [base / step.target, base / step.target / "tests"]
    elif step.kind == "node":
        bases.append(base / step.target.split("*", 1)[0])
    out, targeted, value_next = [], False, False
    for arg in args:
        head, sep, tail = arg.partition("::")
        if not value_next and head and not head.startswith("-"):
            found = next((b / head for b in bases if (b / head).exists()), None)
            if found is None and step.kind == "pytest" and head.endswith(".py"):       # tests split by subject
                found = next((p / head for p in sorted((base / step.target).glob("*/")) if (p / head).is_file()), None)
            if found is not None:
                arg = os.path.relpath(found, base).replace("\\", "/") + sep + tail
                targeted = True
        value_next = arg in VALUE_OPTIONS and (step.kind == "dotnet" or arg != "-s")   # -s is a flag there
        out.append(arg)
    return out, targeted


def missing_paths(plan: dict[str, list[str]], root: Path = common.ROOT) -> list[str]:
    """Focused arguments that name a test file that is not there: said before waiting for the queue."""
    missing = []
    for suite, args in plan.items():
        steps = [s for s in suite_map.SUITES[suite] if s.tests and s.kind in ("pytest", "node")]
        value_next = False
        for arg in args if steps else []:
            head = arg.partition("::")[0]
            is_path = (not value_next and not head.startswith("-") and not any(c in head for c in "*?[")
                       and (head.endswith((".py", ".ts", ".mjs", ".js")) or "::" in arg))
            value_next = arg in VALUE_OPTIONS and arg != "-s"
            if is_path and not any(focus(step, [arg], root)[1] for step in steps):
                missing.append(arg)
    return missing


# node reads the value of these from the next argument too, where it would look like the name of a file
_NODE_VALUES = {"--test-name-pattern", "--test-skip-pattern", "--test-reporter", "--test-reporter-destination",
                "--test-timeout", "--test-concurrency"}


def one_spelling(args: list[str]) -> list[str]:
    """`--filter=X` as two arguments and the options of node as one: the rest of the runner reads only these."""
    out: list[str] = []
    rest = iter(args)
    for arg in rest:
        if arg.startswith(("--filter=", "--filter:")):
            out += ["--filter", arg[len("--filter="):]]
        elif arg in _NODE_VALUES:
            value = next(rest, None)
            if value is None:
                raise common.UsageError(f"{arg} está sem valor")
            out.append(f"{arg}={value}")
        else:
            out.append(arg)
    return out


def suite_files(suite: str, root: Path = common.ROOT) -> list[str]:
    """The test files of the pytest and node steps of a suite, from the root of the repository."""
    found: set[str] = set()
    for step in suite_map.SUITES[suite]:
        base = root / step.cwd
        if step.kind == "node":
            found |= {os.path.relpath(path, root) for path in base.glob(step.target) if "node_modules" not in path.parts}
        elif step.kind == "pytest" and (base / step.target).is_dir():
            found |= {os.path.relpath(base / name, root) for name in suite_parts.test_files(base / step.target, base)}
        elif step.kind == "pytest":
            found.add(step.target)
    return sorted(name.replace("\\", "/") for name in found)


def file_stem(name: str) -> str:
    """What people call a test file: `captions` for captions.test.ts, `fit` for test_fit.py."""
    stem = re.sub(r"(\.test)?\.(py|ts|mjs|js)$", "", name.rpartition("/")[2].lower()).replace("-", "_")
    return stem.removeprefix("test_").removesuffix("_test")


def alike(word: str, names, limit: int = 5) -> list[str]:
    """The names that contain the word, or are written almost like it."""
    known = {name.lower(): name for name in names}
    inside = sorted((name for name in known if word.lower() in name), key=len)
    close = difflib.get_close_matches(word.lower(), known, limit, 0.6)
    return [known[name] for name in dict.fromkeys(inside + close)][:limit]


def maybe(names: list[str]) -> str:
    return f". Parecidos: {', '.join(names)}" if names else ""


def alike_files(name: str, files: list[str]) -> list[str]:
    stems: dict[str, list[str]] = {}
    for file in files:
        stems.setdefault(file_stem(file), []).append(file)
    return [file for stem in alike(file_stem(name.replace("\\", "/")), stems) for file in stems[stem]][:5]


def short_names(suite: str, args: list[str], root: Path = common.ROOT) -> tuple[list[str], list[str]]:
    """(args with every name of a test file or folder written whole, what to say about it). node ignores a name it does
    not find when another one is there, and without one the whole suite ran in its place: both ended in «ok»
    (24/12/2026). So a name that is not of one file is an error here, and node only gets files."""
    steps = [step for step in suite_map.SUITES[suite] if step.tests and step.kind in ("pytest", "node")]
    if not steps:
        if args and not args[0].startswith("-") and any(step.kind == "script" for step in suite_map.SUITES[suite]):
            raise common.UsageError(f"{suite} não recebe nome solto: {args[0]}. O conjunto vai em --suite")
        return args, []
    out, notes, value_next, files = [], [], False, None
    for arg in args:
        head, sep, tail = arg.partition("::")
        if value_next or head.startswith("-") or not head:
            value_next = not value_next and arg in VALUE_OPTIONS and arg != "-s"
            out.append(arg)
            continue
        files = suite_files(suite, root) if files is None else files
        found = {name for step in steps for name in [focus(step, [head], root)[0][0]] if focus(step, [head], root)[1]
                 for name in [os.path.relpath(root / step.cwd / name, root).replace("\\", "/")]}
        whole = next((name for name in sorted(found) if (root / name).is_file()), None)
        if whole is not None:
            if whole.endswith((".ts", ".mjs", ".js")):
                if sep:
                    raise common.UsageError(f"o node não escolhe teste com «::»: use {head} --test-name-pattern={tail or 'NOME'}")
                if whole not in files and ".test." not in whole:
                    raise common.UsageError(f"{arg} não é um arquivo de teste{maybe(alike_files(head, files))}")
            out.append(arg)
            continue
        if any(char in head for char in "*?["):
            chosen = [file for file in files if any(Path(file).match(pattern) for pattern in (head, f"**/{head}"))]
        else:
            # a folder only counts with tests of this suite inside: every suite sees the folders of the repository
            folders = [folder for folder in dict.fromkeys([*sorted(found), *(f"{Path(step.cwd, step.target.split('*', 1)[0]).as_posix()}/{head}" for step in steps)])
                       if any(file.startswith(folder.rstrip("/") + "/") for file in files)]
            if folders:
                folder = folders[0].rstrip("/")
                inside = [file for file in files if file.startswith(folder + "/")]
                out += inside if inside[0].endswith((".ts", ".mjs", ".js")) else [folder]
                continue
            stem = file_stem(head.replace("\\", "/"))
            chosen = [file for file in files if file_stem(file) == stem] or [file for file in files if stem in file_stem(file)]
            if len(chosen) > 1:
                raise common.UsageError(f"«{arg}» serve para {len(chosen)} arquivos de teste de {suite}: {common.some(chosen)}. Escreva o nome de um, ou de cada um")
        if not chosen:
            raise common.UsageError(f"«{arg}» não é nenhum arquivo de teste de {suite}{maybe(alike_files(head, files))}")
        out += [file + sep + tail for file in chosen] if not chosen[0].endswith((".ts", ".mjs", ".js")) or not sep else chosen
        notes.append(f"«{arg}» é {common.some(chosen)}")
    return out, notes


def meant_for(step: Step, args: list[str], root: Path = common.ROOT) -> bool:
    """Whether the files named are of this step's tool: a suite may have pytest and node."""
    files = [arg.partition("::")[0] for arg in focus(step, args, root)[0] if not arg.startswith("-")]
    kinds = {"py" if name.endswith(".py") else "js" for name in files if name.endswith((".py", ".ts", ".mjs", ".js"))}
    return step.kind not in ("pytest", "node") or not kinds or ("py" if step.kind == "pytest" else "js") in kinds


def dotnet_hangs(quick: bool) -> list[str]:
    """The end of a test that never ends: `dotnet test` stops the run and says its name. No dump: it would be of gigabytes."""
    return ["--blame-hang-timeout", f"{time_limit.HANGS_S if quick else time_limit.RENDER_HANGS_S}s", "--blame-hang-dump-type", "none"]


def command_for(step: Step, args: list[str], python: str | None, report: Path | None = None,
                root: Path = common.ROOT, lane: str | None = None, times: Path | None = None) -> list[str]:
    """The command line of a step. `report` (--measure) is the file for the per-test times; `lane` picks the
    output folder of a .NET build; `times` is where node writes what the time limit of new tests reads."""
    if step.kind == "npm":
        npm = shutil.which("npm") or "npm"
        return [npm, "run", step.target]
    if step.kind == "script":
        return [shutil.which("node") or "node", step.target, *args]
    if step.kind == "dotnet":
        if step.filter:
            at = args.index("--filter") + 1 if "--filter" in args else 0
            args = [*args[:at], f"({step.filter})&({args[at]})", *args[at + 1:]] if at else [*args, "--filter", step.filter]
        cmd = ["dotnet", "test", step.target, "-m:2"]
        if not any(arg.startswith("--blame") for arg in args):
            cmd += dotnet_hangs(any(NOT_RENDER_DOTNET in arg for arg in args))
        if report is not None:
            cmd += ["--logger", f"trx;LogFileName={report.name}", "--results-directory", str(report.parent)]
        if lane is not None and "--artifacts-path" not in args:
            cmd += ["--artifacts-path", str(root / common.DOTNET_OUTPUT / lane)]
        return cmd + args
    args, targeted = focus(step, args, root)
    if step.kind == "pytest":
        cmd = [python, "-m", "pytest", *([] if targeted else [step.target]), *args]
        if report is not None:
            cmd += ["--durations=0", f"--junitxml={report}"]
        return cmd
    # node: every option must come before the files, or the test file receives it
    options = [a for a in args if a.startswith("-")]
    files = [a for a in args if not a.startswith("-")]
    cmd = [shutil.which("node") or "node", "--test", *options]
    if report is not None or times is not None:
        cmd += ["--test-reporter=spec", "--test-reporter-destination=stdout"]
    if report is not None:
        cmd += ["--test-reporter=junit", f"--test-reporter-destination={report}"]
    if times is not None:
        cmd += [f"--test-reporter={time_limit.NODE_REPORTER}", f"--test-reporter-destination={times}"]
    return cmd + (files if targeted else [step.target, *files])


def report_name(suite: str, index: int, step: Step) -> str:
    return f"{suite}-{index}.{'trx' if step.kind == 'dotnet' else 'xml'}"


_FILTER_WORDS = {"and", "or", "not", "FullyQualifiedName", "Name", "DisplayName", "ClassName", "Category", "Render"}


def alike_tests(suite: str, step: Step, args: list[str], root: Path = common.ROOT) -> list[str]:
    """Names of tests written almost like the ones that the filter of a focused run asks for."""
    asked = [arg.partition("=")[2] for arg in args if arg.startswith("--test-name-pattern=")]
    asked += [args[i + 1] for i, arg in enumerate(args[:-1]) if arg in ("-k", "--filter")]
    asked += [arg.rpartition("::")[2] for arg in args if "::" in arg and not arg.startswith("-")]
    if step.kind == "node":
        words = asked
    else:
        words = [part for text in asked for word in re.findall(r"[\w.]+", text) for part in [word.rpartition(".")[2]] if part and part not in _FILTER_WORDS]
    if step.kind == "dotnet":
        files, named = (root / step.target).parent.rglob("*.cs"), r"\bclass (\w+)|\b(?:void|Task) (\w+)\("
    else:
        chosen = [root / step.cwd / arg.partition("::")[0] for arg in focus(step, args, root)[0]]
        files = [path for path in chosen if path.is_file()] or [root / name for name in suite_files(suite, root)]
        named = r"^\s*(?:async )?def (test_\w+)" if step.kind == "pytest" else r"""\b(?:test|it|describe)\(\s*['"`](.+?)['"`],"""
    names: set[str] = set()
    for path in files if words else ():
        if not {"bin", "obj"} & set(path.parts):
            names |= {name for found in re.finditer(named, path.read_text(encoding="utf-8-sig", errors="replace"), re.M)
                      for name in found.groups() if name}
    return list(dict.fromkeys(name for word in words for name in alike(word, names)))[:5]


def option_values(args: list[str], option: str) -> list[str]:
    """What a program of kind `script` gets in an option, its commas apart."""
    return [value for i, arg in enumerate(args[:-1]) if arg == option for value in args[i + 1].split(",") if value]


def golden_jobs(args: list[str]) -> int:
    value = next(iter(option_values(args, "--jobs")), "1")
    return min(max(int(value), 1), 8) if value.isdecimal() else 1


def names_one_test(args: list[str]) -> bool:
    """Whether the arguments point at tests by name, not at a file or a class of them."""
    return any("::" in arg or arg == "-k" or arg.startswith("--test-name-pattern") for arg in args)

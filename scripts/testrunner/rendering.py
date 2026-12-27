"""Which requests draw or encode for real, which take the graphics card or the whole machine, and what this machine
lacks for them."""
from __future__ import annotations

import ast
import json
import os
import re
import shutil
from pathlib import Path

import suite_map
from testrunner import commands, common

RENDER_TRAIT = '[Trait("Category", "Render")]'


def dotnet_render_marks(suite: str, root: Path = common.ROOT) -> int:
    total = 0
    for step in suite_map.SUITES[suite]:
        if step.kind == "dotnet":
            folder = (root / step.target).parent
            total += sum(f.read_text(encoding="utf-8-sig", errors="replace").count(RENDER_TRAIT)
                         for f in folder.rglob("*.cs") if not {"bin", "obj"} & set(f.relative_to(folder).parts))
    return total


def takes_heavy_lock(plan: dict[str, list[str]]) -> bool:
    """Whether a test of the plan takes heavy-measure.lock by itself (see machine_turns.heavy_place)."""
    return any(suite in suite_map.GPU_SUITES for suite in plan) or os.environ.get("CLIPFORGE_ANIMATION_E2E") == "1"


def missing_for_render() -> str | None:
    """What this machine lacks to run RENDER_SUITES, None when nothing: a test that skips itself is not a pass."""
    shell = Path.home() / ".cache" / "clipforge" / "chrome-headless-shell" / "browser.json"
    try:
        browser = json.loads(shell.read_text(encoding="utf-8"))["executable"]["path"]
    except (OSError, ValueError, KeyError, TypeError):
        return "o chrome-headless-shell (scripts/setup-animation.ps1)"
    render = common.ROOT / "animation" / "render"
    if not Path(browser).is_file():
        return "o chrome-headless-shell (scripts/setup-animation.ps1)"
    if not (render / "node_modules" / "puppeteer-core").is_dir():
        return "animation/render/node_modules (scripts/setup-animation.ps1)"
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        return "o FFmpeg no PATH"
    # the renderer's integration test asks for this adapter by name
    if "RX 9060" not in common.tool_answer(shutil.which("node") or "node", str(render / "tools" / "gpu-adapter.mjs"), "RX 9060").partition('"adapters"')[0]:
        return "a RX 9060 XT (o desktop)"
    return None


E2E_SWITCH = re.compile(r"CLIPFORGE_[A-Z0-9_]*E2E")        # the variables that turn end-to-end tests on


def e2e_switch_on() -> bool:
    return any(value == "1" and E2E_SWITCH.fullmatch(name) for name, value in os.environ.items())


def focused_files(plan: dict[str, list[str]], root: Path = common.ROOT) -> list[Path]:
    """The pytest files named by the arguments of the plan."""
    paths = [root / step.cwd / arg.partition("::")[0] for suite, args in plan.items() for step in suite_map.SUITES[suite]
             if step.kind == "pytest" for arg in commands.focus(step, args, root)[0]]
    return [p for p in paths if p.suffix == ".py" and p.is_file()]


def marked_render(path: Path) -> bool:
    """Whether a test of the file has the `render` mark. Read as code: a test about the runner writes the mark
    inside a string. A file that does not parse counts as marked, the careful reading."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8-sig", errors="replace"))
    except (OSError, SyntaxError, ValueError):
        return True
    return any(isinstance(node, ast.Attribute) and node.attr == "render" and getattr(node.value, "attr", "") == "mark"
               for node in ast.walk(tree))


def dotnet_args(plan: dict[str, list[str]]) -> list[str]:
    return [arg for suite, args in plan.items() if any(s.kind == "dotnet" for s in suite_map.SUITES[suite]) for arg in args]


def end_to_end(plan: dict[str, list[str]], root: Path = common.ROOT) -> bool:
    """Whether the run starts Blender, the GPU or a browser chain for real: an end-to-end switch on, an e2e
    file or an end-to-end filter. Such a run takes the whole machine and the wider RAM ceiling."""
    return any(suite in suite_map.GPU_SUITES for suite in plan) \
        or e2e_switch_on() \
        or any("e2e" in p.name for p in focused_files(plan, root)) \
        or any(word in arg for arg in dotnet_args(plan) for word in ("E2E", "EndToEnd"))


def leaves_render_out(args: list[str]) -> bool:
    return any(args[i:i + 2] == ["-m", "not render"] for i in range(len(args)))


def asks_for_render(args: list[str]) -> bool:
    """`-m render`: the render tests of the suite, with no file named. The `-m:2` of dotnet is one argument, not two."""
    return any(arg == "-m" and re.search(r"(?<!not )\brender\b", args[i + 1]) for i, arg in enumerate(args[:-1]))


def renders_for_real(plan: dict[str, list[str]], root: Path = common.ROOT) -> bool:
    """Whether a run draws or encodes for real by name (a render suite, end to end, a file, mark or filter of
    render tests). It never enters the quick lane, whatever it takes."""
    return end_to_end(plan, root) or any(suite in suite_map.RENDER_SUITES for suite in plan) \
        or any("Category=Render" in arg for arg in dotnet_args(plan)) or any(map(asks_for_render, plan.values())) \
        or any(marked_render(p) for suite, args in plan.items() if not leaves_render_out(args)
               for p in focused_files({suite: args}, root))


def names_a_render(suite: str, args: list[str], root: Path = common.ROOT) -> bool:
    """Whether a .NET filter reaches by name a class, or a test of a class, with tests of Category=Render. For the memory:
    may_render also counts a word that is only mentioned in such a file, and «~MachineScheduler» would reserve a render."""
    asked = [word for i, arg in enumerate(args[:-1]) if arg == "--filter" and commands.NOT_RENDER_DOTNET not in args[i + 1]
             for word in re.findall(r"(?<!!)[=~]([\w.]+)", args[i + 1])]
    for step in suite_map.SUITES[suite] if asked else ():
        for path in (root / step.target).parent.rglob("*.cs") if step.kind == "dotnet" else ():
            text = path.read_text(encoding="utf-8", errors="replace")
            if RENDER_TRAIT not in text:
                continue
            owner = "".join(re.findall(r"^namespace ([\w.]+)", text, re.M)[:1]) + "."
            space = owner
            for found in re.finditer(r"\bclass (\w+)|\bpublic (?:async )?(?:Task|void) (\w+)\(", text):
                if found[1]:
                    owner = f"{space}{found[1]}"
                if any(word in (owner if found[1] else f"{owner}.{found[2]}") for word in asked):
                    return True
    return False


def may_render(plan: dict[str, list[str]], root: Path = common.ROOT) -> bool:
    """renders_for_real, and a .NET filter that names a class with tests of Category=Render without leaving them
    out. The careful reading, for the light lane only: any word of the filter found in such a file counts."""
    if renders_for_real(plan, root):
        return True
    for suite, args in plan.items():
        words = {word.rpartition(".")[2] for i, arg in enumerate(args[:-1]) if arg == "--filter" and commands.NOT_RENDER_DOTNET not in args[i + 1]
                 for word in re.findall(r"[\w.]+", args[i + 1])} - {"FullyQualifiedName", "Name", "DisplayName", "ClassName"}
        for step in suite_map.SUITES[suite] if words else ():
            for path in (root / step.target).parent.rglob("*.cs") if step.kind == "dotnet" else ():
                text = path.read_text(encoding="utf-8", errors="replace")
                if RENDER_TRAIT in text and any(word in text for word in words):
                    return True
    return False


# Files of GPU_SUITES that open one browser at a time and compare its frames with each other (moved-layer: 835 MiB
# committed, run_tests.py, 24/12/2026; VRAM and CPU above the lint's, which is the same browser). They hold the only GPU
# slot, so nobody else draws on the card, but not the CPU slots: 11 s of test waited 475 for the whole machine.
ONE_BROWSER = {"moved-layer.test.mjs"}


def one_browser(plan: dict[str, list[str]]) -> bool:
    files = plan.get("animation-integration") or []
    return len(plan) == 1 and bool(files) and {Path(name).name for name in files} <= ONE_BROWSER

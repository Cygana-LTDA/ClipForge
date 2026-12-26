"""Whether a test is new or was changed in this branch, against main: who answers for its time (time_limit.py), and in the run
log (run_log.py) the difference between a test somebody is still writing and one that worked and broke."""
from __future__ import annotations

import re
import subprocess
from functools import lru_cache
from pathlib import Path

from time_limit import Timed, is_file


def _git(root: Path, *args: str) -> str | None:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, stdin=subprocess.DEVNULL)
    return None if done.returncode else done.stdout.decode("utf-8", "replace")


@lru_cache(maxsize=4)
def branch_base(root: Path) -> str | None:
    """Where this branch left main; None without a main or outside Git."""
    return (_git(root, "merge-base", "main", "HEAD") or "").strip() or None


def file_of(test: Timed, root: Path) -> str | None:
    """The file with the code of the test, from the root of the repository. A .NET class may be in several."""
    if is_file(test.group):
        return test.group
    owner, found = test.group.rpartition(".")[2], []
    for path in sorted((root / "backend" / "tests").glob("*/**/*.cs")):
        if not {"bin", "obj"} & set(path.parts):
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            if re.search(rf"\bclass {re.escape(owner)}\b", text) and re.search(rf"\b{re.escape(test.name)}[ \t]*\(", text):
                found.append(path.relative_to(root).as_posix())
    return found[0] if found else None


def body(source: str, test: Timed) -> str | None:
    """The code of the test: from its definition to the next thing written at the same depth. None when it is not there."""
    lines = source.replace("\r\n", "\n").split("\n")
    if test.group.endswith(".py"):
        starts = re.compile(rf"\s*(async )?def {re.escape(test.name.rpartition('::')[2])}\b")
    elif is_file(test.group):
        starts = re.compile(rf"""\s*(test|it)\b.*['"`]{re.escape(test.name.rpartition(' > ')[2])}['"`]""")
    else:
        starts = re.compile(rf"\s*public .*\b{re.escape(test.name)}\s*\(")
    first = next((n for n, line in enumerate(lines) if starts.match(line)), None)
    if first is None:
        return None
    depth = lambda line: len(line) - len(line.lstrip())
    after = (n for n in range(first + 1, len(lines)) if lines[n].strip() and depth(lines[n]) <= depth(lines[first]) and lines[n].strip()[0] not in "{})]")
    last = next(after, len(lines))
    while first and lines[first - 1].strip().startswith(("@", "[")):        # its cases and marks are part of it
        first -= 1
    return "\n".join(line.rstrip() for line in lines[first:last]).rstrip()


def changed_here(test: Timed, root: Path) -> bool | None:
    """True: the branch, or what is not committed, created or changed the test. None: no way to know."""
    base, name = branch_base(root), file_of(test, root)
    if base is None or name is None:
        return None
    before = _git(root, "show", f"{base}:{name}")
    if before is None:
        return True                                     # main has no such file
    try:
        now = (root / name).read_text(encoding="utf-8-sig", errors="replace")
    except OSError:
        return None
    if before.lstrip("\ufeff").replace("\r\n", "\n") == now.replace("\r\n", "\n"):
        return False
    here = body(now, test)
    return True if here is None else body(before, test) != here      # a name the code puts together: whoever changed the file

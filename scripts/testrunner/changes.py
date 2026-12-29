"""What changed, as Git tells it: the files behind `--changed`, with paths or without them. Which suites they call is in
suite_map.py."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path

from testrunner import common


def named_files(paths: list[str], root: Path = common.ROOT) -> list[str]:
    """The files of the paths given to --changed. A folder means what changed inside it: not committed or, with
    nothing uncommitted there, in the commits of the branch. One that is not there any more counts as deleted if git ever
    had it: its suites still have to say that nobody misses it. A path nobody knows is an error, not a pass."""
    git_view: list[list[str]] = []

    def changed_in(test) -> list[str]:
        if not git_view:
            git_view.extend([uncommitted(root), []])
            try:
                base = git_lines(root, "merge-base", "main", "HEAD")[0].strip()
                git_view[1] = git_lines(root, "diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD")
            except (OSError, subprocess.CalledProcessError, IndexError):
                pass                                    # no main here: only what is not committed
        return next((hit for view in git_view if (hit := [f for f in view if test(f)])), [])

    out = []
    for name in paths:
        full = Path(os.path.normpath(root / name))
        try:
            path = full.relative_to(root).as_posix()
        except ValueError:
            raise common.UsageError(f"{name} está fora do repositório") from None
        if full.is_dir():
            inside = changed_in(lambda f: path == "." or f.startswith(path + "/"))
            if not inside:
                raise common.UsageError(f"nada mudou em {name}: nem sem commit, nem nos commits do ramo")
            out += inside
        elif full.is_file() or changed_in(lambda f: f == path):
            out.append(path)
        elif inside := changed_in(lambda f: f.startswith(path + "/")):      # a folder that was deleted or moved
            out += inside
        elif path != "." and once_known(path, root):
            common.say(f"{path} não existe mais: conta como apagado ou movido")
            out.append(path)
        else:
            raise common.UsageError(f"não existe: {name}, e o Git nunca teve esse arquivo")
    return list(dict.fromkeys(out))


def once_known(path: str, root: Path) -> bool:
    try:
        return bool(git_lines(root, "log", "-1", "--format=%H", "--", f":(literal){path}"))
    except (OSError, subprocess.CalledProcessError):
        return False


def uncommitted(root: Path = common.ROOT) -> list[str]:
    files, entries = [], iter(git_lines(root, "status", "--porcelain=v1", "-z", "--untracked-files=all"))
    for entry in entries:
        files.append(entry[3:])
        if entry[0] in "RC":
            files.append(next(entries))                 # the old name of a rename
    return files


def git_lines(root: Path, *args: str) -> list[str]:
    out = subprocess.run(["git", "-C", str(root), *args], capture_output=True, check=True).stdout
    return [part for part in out.decode("utf-8", "replace").split("\0") if part]


def changed_files(base: str | None, root: Path = common.ROOT) -> tuple[list[str], str]:
    """(files, where they came from): what is not committed; with `base`, also what the commits since
    it changed; with nothing uncommitted and no base, what the branch changed against main."""
    try:
        files = uncommitted(root)
        origin = "arquivos não commitados"
        if base is None and not files:
            base = git_lines(root, "merge-base", "main", "HEAD")[0].strip()
            origin = "commits do ramo desde o main"
        elif base is not None:
            origin += f" e commits desde {base}"
        if base is not None:
            # --no-renames: a moved file also counts at its old address, whose suites say that nobody misses it.
            files += git_lines(root, "diff", "--name-only", "--no-renames", "-z", f"{base}...HEAD")
    except (OSError, subprocess.CalledProcessError, IndexError) as error:
        raise common.UsageError(f"não consegui ler o que mudou pelo git ({error}): diga os caminhos depois de --changed") from error
    return sorted(set(files)), origin

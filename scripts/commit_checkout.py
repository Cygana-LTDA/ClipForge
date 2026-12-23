"""Temporary copies of the repository: of one commit, for `run_tests.py --commit REF`, and of the worktree as it is,
for `dev_server.py api` (docs/index.html#fila-recursos, «Suítes de teste»).

The worktree other agents are editing never says whether a commit works by itself. Its copy is a clone that shares
the objects of the repository: it is not a worktree nor a branch, so nothing is registered in the repository and
deleting the folder is the whole cleanup. `node_modules` is not in the commit: its files come in as hard links, never
as a junction, which a recursive delete would follow into the real folder. Removing a hard link leaves the other name
alone.
"""
from __future__ import annotations

import os
import shutil
import stat
import subprocess
import sys
import time
from contextlib import contextmanager
from pathlib import Path

NODE_FOLDERS = ("animation", "animation/render", "frontend", "verticalad/renderer")
OWNER = "dono.lock"                 # held open while the copy is in use


class CheckoutError(Exception):
    pass


def git(root: Path, *args: str) -> str:
    done = subprocess.run(["git", "-C", str(root), *args], capture_output=True, stdin=subprocess.DEVNULL)
    if done.returncode:
        raise CheckoutError(f"git {args[0]} falhou: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout.decode("utf-8", "replace").strip()


def remove(folder: Path) -> None:
    """Delete a copy. A link to a folder is unlinked, never entered; a read-only file (git objects) is made writable
    only when it has no other name, because the attribute belongs to the file and not to the name."""
    def retry(function, path, error):
        info = os.lstat(path)
        if stat.S_ISREG(info.st_mode) and info.st_nlink == 1 or stat.S_ISDIR(info.st_mode):
            os.chmod(path, stat.S_IWRITE)
            function(path)
        else:
            raise error
    for _ in range(20):                                 # a process that has just died may still hold a file
        try:
            shutil.rmtree(folder, onexc=retry)
            return
        except FileNotFoundError:
            return
        except OSError as problem:
            last = problem
            time.sleep(0.25)
    raise CheckoutError(f"não consegui apagar {folder}: {last}")


def link_tree(source: Path, target: Path) -> None:
    for base, folders, files in os.walk(source):
        # a cache is written in place by the tools: the copy starts without it
        folders[:] = [d for d in folders if d not in (".vite", ".vite-temp", ".cache")
                      and not os.path.islink(os.path.join(base, d)) and not os.path.isjunction(os.path.join(base, d))]
        out = target / os.path.relpath(base, source)
        out.mkdir(parents=True, exist_ok=True)
        for name in files:
            here = os.path.join(base, name)
            try:
                if not os.access(here, os.W_OK):        # deleting the link would ask to change the real file
                    raise OSError
                os.link(here, out / name)
            except OSError:                             # or another disk, or a file system without links
                shutil.copy2(here, out / name)


def node_modules(copy: Path, places: list[Path]) -> list[str]:
    """Bring each `node_modules` in from the first checkout whose lock file is the commit's; the folders left out."""
    missing = []
    for folder in NODE_FOLDERS:
        lock = copy / folder / "package-lock.json"
        if not lock.is_file():
            continue
        wanted = lock.read_bytes().replace(b"\r\n", b"\n")
        for place in places:
            theirs = place / folder / "package-lock.json"
            if (place / folder / "node_modules").is_dir() and theirs.is_file() \
                    and theirs.read_bytes().replace(b"\r\n", b"\n") == wanted:
                link_tree(place / folder / "node_modules", copy / folder / "node_modules")
                break
        else:
            missing.append(folder)
    return missing


def sweep(home: Path, lock, unlock) -> None:
    """Delete what a killed run left: a copy whose owner file nobody holds."""
    for left in home.iterdir() if home.is_dir() else ():
        owner = left / OWNER
        try:
            if owner.is_file():
                with open(owner, "a+b") as handle:
                    if not lock(handle):
                        continue
                    unlock(handle)
            elif time.time() - left.stat().st_mtime < 600:      # its owner may be about to create the file
                continue
            remove(left)
        except (OSError, CheckoutError) as problem:
            print(f"[run_tests] sobra de outra rodada em {left}: {problem}", file=sys.stderr)


@contextmanager
def temporary(home: Path, name: str, lock, unlock):
    """A folder of its own inside `home`, deleted at the end; what killed runs left there goes first."""
    home.mkdir(parents=True, exist_ok=True)
    sweep(home, lock, unlock)
    outer = home / f"{name}-{os.getpid()}-{time.time_ns() % 10**6:06d}"
    outer.mkdir()
    with open(outer / OWNER, "a+b") as owner:
        lock(owner)
        try:
            yield outer
        finally:
            unlock(owner)
            owner.close()
            remove(outer)


@contextmanager
def checkout_of(root: Path, ref: str, home: Path, lock, unlock, places: list[Path]):
    """(folder, commit, folders without node_modules) of a temporary copy of `ref`, deleted at the end."""
    try:
        commit = "" if ref.startswith("-") else git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    except CheckoutError:
        commit = ""
    if not commit:
        raise CheckoutError(f"não conheço o commit {ref}")
    with temporary(home, commit[:8], lock, unlock) as outer:
        copy = outer / f"commit-{commit[:8]}"           # the name the queue shows
        git(root, "-c", "core.longpaths=true", "clone", "--quiet", "--shared", "--no-checkout", str(root), str(copy))
        git(copy, "config", "core.longpaths", "true")
        git(copy, "checkout", "--quiet", "--detach", commit)
        if main := subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", "main"],
                                  capture_output=True, text=True).stdout.strip():
            git(copy, "update-ref", "refs/heads/main", main)            # --changed compares with it
        git(copy, "remote", "remove", "origin")
        yield copy, commit, node_modules(copy, places)


def copy_worktree(root: Path, target: Path) -> None:
    """The files Git knows or would accept, as they are now: never data/, Clips/, voices/ or anything ignored."""
    for name in git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0"):
        source = root / name
        if name and source.is_file():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target / name)

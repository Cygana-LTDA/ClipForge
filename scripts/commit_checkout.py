"""Copies of the repository: of one commit, for `run_tests.py --commit REF` and `--alone`, and of the worktree as it is,
for `dev_server.py api` (docs/index.html#fila-recursos, «Suítes de teste»).

The worktree other agents are editing never says whether a commit works by itself. Its copy is a clone that shares
the objects of the repository: it is not a worktree nor a branch, so nothing is registered in the repository and
deleting the folder is the whole cleanup. A few copies are kept between runs and brought to the next commit
(kept_checkout): a new one costs its files, a .NET build from nothing and every result that had passed. `node_modules` is not in the commit: its files come in as hard links, never
as a junction, which a recursive delete would follow into the real folder. Removing a hard link leaves the other name
alone.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commit_paths  # noqa: E402  (beside this file)
from check_skills import INDEX_ANCHOR_RE, TEXT_SUFFIXES, html_ids  # noqa: E402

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


KEPT = 3                            # copies that stay between runs; with all of them busy the next one is temporary
KEPT_DAYS = 14
STAYS = ("artifacts/dotnet", "animation/dist")      # what the builds of a kept copy may start from, besides node_modules
DATED = "datas.txt"                 # beside a kept copy: every file in it got the date of when it was written (put)


def put(source: Path, target: Path) -> None:
    """Bring a file over a copy, with the date of now and only when the bytes differ; one that is gone is deleted.
    `copy2` brought the date of the edit: older than what the build had copied before (`PreserveNewest`), so .NET kept
    the old fixture and good tests failed (24/12/2026)."""
    put_bytes(source.read_bytes() if source.is_file() else None, target)


def put_bytes(content: bytes | None, target: Path) -> None:
    if content is None:
        target.unlink(missing_ok=True)
    elif not target.is_file() or target.read_bytes() != content:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(content)


def put_parts(root: Path, copy: Path, commit: str, files: list[str], takes: list[list[str]], lines: list[list[str]],
              patches: list[Path]) -> tuple[list[str], list[str]]:
    """Over a copy of `commit`, what `commit_paths.py` with these options would commit: (the paths, what to say of them)."""
    with tempfile.TemporaryDirectory(prefix="run-tests-trechos-") as scratch:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index")}
        # a patch goes over the whole files too; without one they are not read again
        names, notes = commit_paths.fill_index(root, env, commit, files if patches else [], takes, lines, patches)
        tree = commit_paths.text(root, "write-tree", env=env)
        there = commit_paths.git(root, "ls-files", "-z", env=env).stdout.decode("utf-8", "replace").split("\0")
    for name in names:
        # the copy shares the objects; its own filters give the line endings that a checkout of the commit would have
        put_bytes(commit_paths.git(copy, "cat-file", "--filters", f"{tree}:{name}").stdout if name in there else None,
                  copy / name)
    return names, notes


def anchors_left_out(root: Path, copy: Path, names: list[str]) -> str | None:
    """One line about the sections of docs/index.html that these files cite and only the worktree has: the check of the
    citations fails in the copy, as it would in the commit, and its message does not say why."""
    page = "docs/index.html"
    if not ((root / page).is_file() and (copy / page).is_file()):
        return None
    only_there = html_ids(root / page) - html_ids(copy / page)
    cited = {anchor: name for name in names if only_there and name.endswith(TEXT_SUFFIXES) and (copy / name).is_file()
             for anchor in INDEX_ANCHOR_RE.findall((copy / name).read_text(encoding="utf-8", errors="replace"))
             if anchor in only_there}
    if not cited:
        return None
    where = ", ".join(f"#{anchor} (em {name})" for anchor, name in sorted(cited.items()))
    return (f"ATENÇÃO: âncora de {page} que só existe na cópia de trabalho e não entrou aqui: {where}. Inclua o trecho dela: "
            f"--take {page} \"id=.({'|'.join(sorted(cited))}).\"")


def clean(copy: Path) -> None:
    """Delete what is not of the commit, except node_modules and STAYS. Not `git clean -x`: a junction a test left
    is unlinked here, never entered."""
    tracked = set(git(copy, "ls-files", "-z").split("\0"))
    folders = {parent.as_posix() for name in (*tracked, *STAYS) for parent in Path(name).parents}
    for base, inside, files in os.walk(copy):
        here = Path(base).relative_to(copy)
        for name in list(inside):
            rel, full = (here / name).as_posix(), Path(base) / name
            if full.is_symlink() or full.is_junction():
                inside.remove(name)
                os.unlink(full) if full.is_symlink() else os.rmdir(full)
            elif rel == ".git" or name == "node_modules" and here.as_posix() in NODE_FOLDERS or rel in STAYS:
                inside.remove(name)
            elif rel not in folders:
                inside.remove(name)
                remove(full)
        for name in files:
            if (here / name).as_posix() not in tracked:
                os.chmod(Path(base) / name, stat.S_IWRITE)
                os.unlink(Path(base) / name)


def modules_of(copy: Path, places: list[Path], stamp: Path) -> list[str]:
    """node_modules of a kept copy: linked again only where the lock file or what is installed changed."""
    def identity(folder: str) -> str | None:
        lock = copy / folder / "package-lock.json"
        if not lock.is_file():
            return None
        digest = hashlib.sha256(lock.read_bytes())
        for place in places:
            installed = place / folder / "node_modules" / ".package-lock.json"
            digest.update(installed.read_bytes() if installed.is_file() else b"-")
        return digest.hexdigest()
    now = {folder: identity(folder) for folder in NODE_FOLDERS}
    try:
        known = json.loads(stamp.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        known = {}
    if known.get("folders") == now:
        return known["missing"]
    stamp.unlink(missing_ok=True)                       # half linked is not linked
    for folder in NODE_FOLDERS:
        remove(copy / folder / "node_modules")
    missing = node_modules(copy, places)
    stamp.write_text(json.dumps({"folders": now, "missing": missing}), encoding="utf-8")
    return missing


def bring_to(root: Path, copy: Path, commit: str) -> None:
    if not (copy / ".git").is_dir():
        remove(copy)
        git(root, "-c", "core.longpaths=true", "clone", "--quiet", "--shared", "--no-checkout", str(root), str(copy))
        git(copy, "config", "core.longpaths", "true")
        git(copy, "remote", "remove", "origin")
    (copy / ".git" / "index.lock").unlink(missing_ok=True)          # of a run that was killed: the copy is ours now
    git(copy, "checkout", "--quiet", "--force", "--detach", commit)
    clean(copy)
    main = subprocess.run(["git", "-C", str(root), "rev-parse", "--verify", "--quiet", "main"], capture_output=True, text=True)
    if main.stdout.strip():
        git(copy, "update-ref", "refs/heads/main", main.stdout.strip())     # --changed compares with it
    if wrong := git(copy, "status", "--porcelain", "--untracked-files=no"):
        raise CheckoutError(f"a cópia não ficou igual ao commit: {wrong[:200]}")


@contextmanager
def kept_checkout(root: Path, ref: str, home: Path, lock, unlock, places: list[Path]):
    """checkout_of, in one of the copies kept in `home`: only what differs from its last commit is written, so the
    .NET build is incremental and a result that passed there is found again. One run at a time in each."""
    try:
        commit = "" if ref.startswith("-") else git(root, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    except CheckoutError:
        commit = ""
    if not commit:
        raise CheckoutError(f"não conheço o commit {ref}")
    worktree = hashlib.sha256(str(root).lower().encode("utf-8")).hexdigest()[:8]
    home.mkdir(parents=True, exist_ok=True)
    for number in range(1, KEPT + 1):
        place = home / f"{worktree}-{number}"
        place.mkdir(exist_ok=True)
        with open(place / OWNER, "a+b") as owner:
            if not lock(owner):
                continue
            try:
                os.utime(place / OWNER)
                forget_old(home, lock, unlock)
                copy = place / f"copia-{number}"        # the name the queue shows
                if not (place / DATED).exists():        # a build of before `put` may hold an old file with a newer date
                    remove(copy / "artifacts" / "dotnet")
                    (place / DATED).touch()
                try:
                    bring_to(root, copy, commit)
                except (CheckoutError, OSError):        # half made, or its objects are gone from the repository
                    remove(copy)
                    bring_to(root, copy, commit)
                yield copy, commit, modules_of(copy, places, place / "modulos.json")
                return
            finally:
                unlock(owner)
    with checkout_of(root, commit, home / "temporarias", lock, unlock, places) as made:
        yield made


def forget_old(home: Path, lock, unlock) -> None:
    """Delete the kept copies nobody used for KEPT_DAYS (a worktree that is gone)."""
    for place in home.iterdir():
        owner = place / OWNER
        if not owner.is_file() or time.time() - owner.stat().st_mtime < KEPT_DAYS * 24 * 3600:
            continue
        with open(owner, "a+b") as handle:
            if not lock(handle):
                continue
            unlock(handle)
        remove(place)


def copy_worktree(root: Path, target: Path) -> None:
    """The files Git knows or would accept, as they are now: never data/, Clips/, voices/ or anything ignored."""
    for name in git(root, "ls-files", "-z", "--cached", "--others", "--exclude-standard").split("\0"):
        source = root / name
        if name and source.is_file():
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target / name)

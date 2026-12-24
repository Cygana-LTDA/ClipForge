"""Commit only your part of a worktree that several agents edit (clipforge-vertical-ad,
references/fila-da-maquina.md, «Worktrees e ambiente»).

usage:
  python scripts/commit_paths.py --list docs/index.html                the hunks of a shared file
  python scripts/commit_paths.py -m MSG a.py b.py                      whole files, only these
  python scripts/commit_paths.py -F msg.txt a.py --take docs/index.html "run_tests|--changed"
                                                                       plus the hunks of a shared file
                                                                       whose changed lines match
  python scripts/commit_paths.py -m MSG --take-lines AGENTS.md "mine"  only the matching lines, when another
                                                                       agent changed the line next to them
  python scripts/commit_paths.py -m MSG --patch mine.patch             plus a patch made against HEAD

The commit is built in a private index from HEAD, so nothing another agent staged or left unstaged
goes in, and the worktree files are never written. HEAD only moves if it is still the commit the
index was built from (compare-and-swap): a commit that lands meanwhile makes this one start again.
Afterwards the real index points at the committed content for those paths only.

Git does not know which agent wrote a line. So a file that every task edits (SHARED) is refused whole, a hunk that
goes in says which of its lines the pattern did not match, and a whole file says how many hunks it takes.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HUNK_RE = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@")
RETRIES = 5
# Files every agent edits: whole, one of them takes somebody else's unfinished text along.
SHARED = ("AGENTS.md", "docs/index.html", "skills/README.md", "scheduler/job-resources.json")
SHOWN_LINES = 12


class Refused(Exception):
    pass


def git(root: Path, *args: str, env: dict | None = None, data: bytes | None = None, check: bool = True):
    done = subprocess.run(["git", "-C", str(root), *args], input=data, env=env, capture_output=True)
    if check and done.returncode:
        raise Refused(f"git {' '.join(args[:3])} falhou: {done.stderr.decode('utf-8', 'replace').strip()}")
    return done


def text(root: Path, *args: str, **kw) -> str:
    return git(root, *args, **kw).stdout.decode("utf-8", "replace").strip()


def relative(root: Path, name: str) -> str:
    path = Path(name).resolve()
    if path.is_dir():
        raise Refused(f"{name} é uma pasta: diga os arquivos, para não levar os de outra pessoa")
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        raise Refused(f"{name} está fora do repositório {root}") from None


def hunks(root: Path, head: str, path: str) -> list[tuple[int, int, list[bytes], list[bytes]]]:
    """[(old start, old count, removed lines, added lines)] of `git diff -U0 HEAD -- path`; each line
    keeps its end, so a file without a final newline stays without it."""
    out = git(root, "diff", "--no-ext-diff", "--no-textconv", "--no-color", "--no-renames", "-U0", head,
              "--", path).stdout
    found: list = []
    last = None
    for line in out.splitlines(keepends=True):
        header = HUNK_RE.match(line)
        if header:
            found.append((int(header[1]), int(header[2] or 1), [], []))
        elif found and line[:1] in (b"-", b"+"):
            last = found[-1][2 if line[:1] == b"-" else 3]
            last.append(line[1:])
        elif found and line[:1] == b"\\" and last:       # «\ No newline at end of file»
            last[-1] = last[-1].rstrip(b"\n")
    return found


def apply_hunks(old: bytes, chosen: list) -> bytes:
    lines = old.splitlines(keepends=True)
    for start, count, _, added in sorted(chosen, key=lambda h: h[0], reverse=True):
        at = start - 1 if count else start               # «-N,0» inserts after line N
        lines[at:at + count] = added
    return b"".join(lines)


def matching_lines(path: str, hunk: tuple, patterns: list[str]) -> tuple | None:
    """The part of a hunk whose lines match: of an insertion, the matching lines; of lines changed one for one, the
    pairs where either side matches. Any other shape has no safe answer."""
    start, count, removed, added = hunk
    hit = lambda line: any(re.search(p, shown(line)) for p in patterns)
    if not removed:
        chosen = [line for line in added if hit(line)]
    elif len(removed) == len(added):
        chosen = [new if hit(old) or hit(new) else old for old, new in zip(removed, added)]
        if chosen == removed:
            return None
    elif not any(hit(line) for line in removed + added):
        return None
    else:
        raise Refused(f"{path}, linha {start}: {len(removed)} linha(s) viraram {len(added)}, e não dá para separar por "
                      "linha com segurança. Use --take (o trecho todo) ou --patch")
    return (start, count, removed, chosen) if chosen else None


def shown(line: bytes) -> str:
    return line.decode("utf-8", "replace").strip()


def list_hunks(root: Path, path: str) -> int:
    found = hunks(root, "HEAD", path)
    if not found:
        print(f"{path}: sem mudança em relação ao HEAD")
    for number, (start, count, removed, added) in enumerate(found, 1):
        print(f"{number}. linha {start}: -{len(removed)} +{len(added)}  {shown((added or removed)[0])[:120]}")
    return 0


def stage_hunks(root: Path, env: dict, head: str, path: str, patterns: list[str], by_line: bool = False) -> str:
    """The hunks of `path` that match any of `patterns`, or only their matching lines; each pattern must find one
    (a typo would leave a hunk out in silence)."""
    found = hunks(root, head, path)
    matching = {p: [h for h in found if any(re.search(p, shown(line)) for line in h[2] + h[3])] for p in patterns}
    for pattern, hit in matching.items():
        if not hit:
            raise Refused(f"nenhum trecho de {path} casa com {pattern!r} (veja commit_paths.py --list {path})")
    chosen = [h for h in found if any(h in hit for hit in matching.values())]
    if by_line:
        parts = [matching_lines(path, h, patterns) for h in chosen]
        chosen = [part for part in parts if part]
    uncited = [shown(line) for h in chosen for line in h[3] if line not in h[2] and shown(line)
               and not any(re.search(p, shown(line)) for p in patterns)]
    entry = text(root, "ls-tree", head, "--", path)
    if not entry:
        raise Refused(f"{path} é novo: passe o caminho inteiro, sem --take")
    old = git(root, "cat-file", "blob", f"{head}:{path}").stdout
    blob = text(root, "hash-object", "-w", "--stdin", "--no-filters", data=apply_hunks(old, chosen))
    git(root, "update-index", "--cacheinfo", f"{entry.split()[0]},{blob},{path}", env=env)
    note = f"{path}: {len(chosen)} trecho(s) entram, {len(found) - len(chosen)} ficam de fora"
    if uncited:
        note += (f"\n  ATENÇÃO: entram também {len(uncited)} linha(s) que o padrão não cita. Se alguma for de outro agente, "
                 "refaça com --take-lines ou --patch:")
        note += "".join(f"\n    + {line[:150]}" for line in uncited[:SHOWN_LINES])
        if len(uncited) > SHOWN_LINES:
            note += f"\n    e mais {len(uncited) - SHOWN_LINES}"
    return note


def whole_file_note(root: Path, head: str, path: str) -> str | None:
    found = hunks(root, head, path) if text(root, "ls-tree", head, "--", path) else []
    if len(found) < 2 or not (root / path).is_file():
        return None
    lines = ", ".join(str(h[0]) for h in found[:SHOWN_LINES]) + (", …" if len(found) > SHOWN_LINES else "")
    return f"{path}: inteiro, com {len(found)} trechos (linhas {lines}). Se algum não for seu, use --take"


def sync_real_index(root: Path, commit: str, paths: list[str]) -> None:
    """The real index follows the new HEAD for the committed paths; without it they would show up as
    staged reverts. Another git command may hold index.lock for a moment."""
    for path in paths:
        entry = text(root, "ls-tree", commit, "--", path)
        args = (["--add", "--cacheinfo", f"{entry.split()[0]},{entry.split()[2]},{path}"] if entry
                else ["--force-remove", "--", path])
        for attempt in range(40):
            done = git(root, "update-index", *args, check=False)
            if not done.returncode:
                break
            time.sleep(0.25)
        else:
            raise Refused(f"o commit {commit[:8]} foi feito, mas o índice não pôde ser atualizado em {path}: "
                          f"{done.stderr.decode('utf-8', 'replace').strip()}")


def fill_index(root: Path, env: dict, head: str, files: list[str], takes: list[list[str]], take_lines: list[list[str]],
               patches: list[Path]) -> tuple[list[str], list[str]]:
    """Put what was asked for over `head` in the private index of `env`: (the paths that change, what to say about them).
    `run_tests.py --alone` tests what this leaves, so the commit and the copy tested before it cannot differ."""
    git(root, "read-tree", head, env=env)
    if files:
        git(root, "add", "-A", "--", *files, env=env)
    notes = [note for path in files if (note := whole_file_note(root, head, path))]
    for by_line, asked in ((False, takes), (True, take_lines)):
        wanted: dict[str, list[str]] = {}                # one blob per file: its patterns together
        for path, pattern in asked:
            wanted.setdefault(path, []).append(pattern)
        notes += [stage_hunks(root, env, head, path, patterns, by_line) for path, patterns in wanted.items()]
    for patch in patches:
        git(root, "apply", "--cached", "--whitespace=nowarn", str(patch), env=env)
    changed = git(root, "diff", "--cached", "--name-only", "--no-renames", "-z", head, env=env).stdout
    return [path for path in changed.decode("utf-8", "replace").split("\0") if path], notes


def commit(root: Path, message: Path, files: list[str], takes: list[list[str]], patches: list[Path],
           dry_run: bool, take_lines: list[list[str]] = ()) -> int:
    if git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0:
        raise Refused("há um merge em andamento: termine-o com o git")
    for _ in range(RETRIES):
        head = text(root, "rev-parse", "HEAD")
        with tempfile.TemporaryDirectory(prefix="commit-paths-") as scratch:
            env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index")}
            paths, notes = fill_index(root, env, head, files, takes, take_lines, patches)
            if not paths:
                raise Refused("nada para commitar nesses caminhos")
            for note in notes:
                print(note)
            if dry_run:
                print(text(root, "diff", "--cached", "--stat", head, env=env))
                return 0
            for hook in (["pre-commit"], ["commit-msg", "--", str(message)]):
                git(root, "hook", "run", "--ignore-missing", *hook, env=env)
            tree = text(root, "write-tree", env=env)
            new = text(root, "commit-tree", tree, "-p", head, "-F", str(message))
        subject = message.read_text(encoding="utf-8").strip().splitlines()[0]
        if git(root, "update-ref", "-m", f"commit: {subject}", "HEAD", new, head, check=False).returncode == 0:
            sync_real_index(root, new, paths)
            print(text(root, "show", "--stat", "--oneline", new))
            return 0
        print("outro commit entrou no meio: refazendo sobre o novo HEAD")
        time.sleep(0.5)
    raise Refused("o HEAD não parou de mudar; rode de novo")


def add_part_options(ap: argparse.ArgumentParser) -> None:
    """The options that take only part of a file, the same here and in `run_tests.py --alone`."""
    ap.add_argument("--take", nargs=2, action="append", default=[], metavar=("ARQUIVO", "REGEX"),
                    help="de um arquivo compartilhado, só os trechos com uma linha mudada que casa com REGEX "
                         "(repetido no mesmo arquivo, somam)")
    ap.add_argument("--take-lines", nargs=2, action="append", default=[], metavar=("ARQUIVO", "REGEX"),
                    help="como --take, mas só as linhas que casam: para quando outro agente mexeu na linha vizinha")
    ap.add_argument("--patch", type=Path, action="append", default=[], help="patch feito contra o HEAD que entra junto")


def asked_parts(files: list[str], options: argparse.Namespace, relative_to_root) -> tuple[list, list, list[Path]]:
    """(--take, --take-lines, --patch) with paths from the root; `files` are the whole ones."""
    takes = [[relative_to_root(path), pattern] for path, pattern in options.take]
    lines = [[relative_to_root(path), pattern] for path, pattern in options.take_lines]
    for one, other in ((set(files), takes), (set(files), lines), ({path for path, _ in takes}, lines)):
        if both := sorted(one & {path for path, _ in other}):
            raise Refused(f"{both[0]} está pedido de dois jeitos (inteiro, --take, --take-lines): escolha um")
    return takes, lines, [patch.resolve() for patch in options.patch]


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", metavar="ARQUIVO", help="arquivos inteiros que entram (novos e apagados também)")
    message = ap.add_mutually_exclusive_group()
    message.add_argument("-m", "--message", help="mensagem do commit")
    message.add_argument("-F", "--message-file", type=Path, help="arquivo UTF-8 com a mensagem do commit")
    add_part_options(ap)
    ap.add_argument("--list", metavar="ARQUIVO", help="numera os trechos mudados de um arquivo e sai")
    ap.add_argument("--dry-run", action="store_true", help="mostra o que entraria, sem commitar")
    return ap


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    options = parser().parse_args(argv)
    try:
        root = Path(text(Path.cwd(), "rev-parse", "--show-toplevel")).resolve()
        if options.list:
            return list_hunks(root, relative(root, options.list))
        files = [relative(root, p) for p in options.paths]
        takes, lines, patches = asked_parts(files, options, lambda name: relative(root, name))
        if shared := [path for path in files if path in SHARED]:
            raise Refused(f"{shared[0]} é de todos os agentes: use --take {shared[0]} \"<regex dos seus trechos>\" "
                          f"(veja --list {shared[0]})")
        if not (files or takes or lines or patches):
            raise Refused("diga o que entra: arquivos, --take, --take-lines ou --patch")
        body = (options.message_file.read_text(encoding="utf-8-sig") if options.message_file
                else options.message or "").strip()
        if not body:
            raise Refused("falta a mensagem (-m ou -F)")
        with tempfile.TemporaryDirectory(prefix="commit-msg-") as scratch:
            message = Path(scratch) / "message.txt"           # LF and no BOM: commit-tree keeps the bytes
            message.write_text(body + "\n", encoding="utf-8", newline="\n")
            return commit(root, message, files, takes, patches, options.dry_run, lines)
    except (Refused, OSError, re.error) as error:
        print(f"[commit_paths] {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

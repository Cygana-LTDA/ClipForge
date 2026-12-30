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
  python scripts/commit_paths.py -m MSG --pick AGENTS.md 3fa9,b210.2   by the codes of --list: a hunk, a line of one
  python scripts/commit_paths.py -m MSG --pick docs/index.html 3fa9,b210.2-4
                                                                       the hunks, or lines of one, by the codes of
                                                                       --list: no pattern, and no line by surprise
  python scripts/commit_paths.py -m MSG --patch mine.patch             plus a patch made against HEAD

The commit is built in a private index from HEAD, so nothing another agent staged or left unstaged
goes in, and the worktree files are never written. HEAD only moves if it is still the commit the
index was built from (compare-and-swap): a commit that lands meanwhile makes this one start again.
Afterwards the real index points at the committed content for those paths only.

Git does not know which agent wrote a line. So a file that every task edits (SHARED) is refused whole, a hunk that
goes in says which of its lines the pattern did not match, removed ones too, a hunk that is cut says what stayed out,
and a whole file says how many hunks it takes. A code of --list comes from the content of its hunk: when somebody changes
that hunk, the code is refused instead of meaning another thing.

commit-tree runs no hook by itself, so a commit that touches skills/ or AGENTS.md has scripts/check_skills.py run here, on a
checkout of what is being committed: what others left unfinished in the worktree neither blocks it nor passes for it. For
plain `git commit`, scripts/git-hooks/pre-commit asks the same (--pre-commit); it is off until core.hooksPath points there.
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from functools import partial
from pathlib import Path

HUNK_RE = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+\d+(?:,\d+)? @@")
RETRIES = 5
HERE = Path(__file__).resolve().parents[1]
# Files every agent edits: whole, one of them takes somebody else's unfinished text along.
SHARED = ("AGENTS.md", "docs/index.html", "skills/README.md", "scheduler/job-resources.json")
SHOWN_LINES = 12
SAME_LINE = 0.6                 # how alike two lines are, from 0 to 1, to be one that changed and not one out and one in
CHECKER = "scripts/check_skills.py"
CHECKED = "CLIPFORGE_SKILLS_CHECKED"   # tells the pre-commit hook, run by commit() below, that the check was done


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
    try:
        inside = path.relative_to(root).as_posix()
    except ValueError:
        raise Refused(f"{name} está fora do repositório {root}") from None
    if path.is_dir():
        there = changed_in(root, inside)
        raise Refused(f"{name} é uma pasta: diga os arquivos, para não levar os de outra pessoa. "
                      + (f"Os que mudaram nela: {subprocess.list2cmdline(there)}" if there else "Nela nada mudou"))
    return inside


def changed_in(root: Path, folder: str) -> list[str]:
    """What a commit of this folder could take, new files and the ones that went away too."""
    asked = (("diff", "--name-only", "--no-renames", "-z", "HEAD"), ("ls-files", "-z", "--others", "--exclude-standard"))
    return sorted({name for args in asked for name in text(root, *args, "--", folder).split("\0") if name})


def check_place(root: Path) -> None:
    """The commit goes to the checkout this was called from. Called by its path from another one of the same repository, it would
    commit there, on the branch of somebody else: refused, because the paths given may be of either."""
    if root == HERE:
        return
    shared = lambda folder: git(folder, "rev-parse", "--path-format=absolute", "--git-common-dir", check=False).stdout.strip()
    if (mine := shared(HERE)) and mine == shared(root):
        raise Refused(f"este commit_paths.py é da pasta {HERE}, e foi chamado de {root}, que é outra do mesmo repositório. "
                      "Entre na pasta em que o commit vai ser feito e chame o commit_paths.py dela")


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


def likeness(old: bytes, new: bytes) -> float:
    return difflib.SequenceMatcher(None, shown(old)[:400], shown(new)[:400], autojunk=False).ratio()


def edits_of(hunk: tuple) -> list[tuple[bytes | None, bytes | None]]:
    """A hunk as edits of one line, in order: (old, new) for a changed line, (old, None) for one that went out, (None, new)
    for one that came in. Any of them can go in without the others. Each line pairs with the one most like it, without
    crossing."""
    _, _, removed, added = hunk
    if not removed or not added or len(removed) * len(added) > 10_000:          # that many: only by whole lines
        return [(old, None) for old in removed] + [(None, new) for new in added]
    alike = [[likeness(old, new) for new in added] for old in removed]
    best = [[0.0] * (len(added) + 1) for _ in range(len(removed) + 1)]
    for i in range(len(removed) - 1, -1, -1):
        for j in range(len(added) - 1, -1, -1):
            pair = alike[i][j] + best[i + 1][j + 1] if alike[i][j] >= SAME_LINE else 0.0
            best[i][j] = max(pair, best[i + 1][j], best[i][j + 1])
    found, i, j = [], 0, 0
    while i < len(removed) or j < len(added):
        if i < len(removed) and j < len(added) and alike[i][j] >= SAME_LINE and best[i][j] == alike[i][j] + best[i + 1][j + 1]:
            found.append((removed[i], added[j]))
            i, j = i + 1, j + 1
        elif i < len(removed) and (j == len(added) or best[i][j] == best[i + 1][j]):
            found.append((removed[i], None))
            i += 1
        else:
            found.append((None, added[j]))
            j += 1
    return found


def with_edits(hunk: tuple, edits: list[tuple], chosen: list[bool]) -> tuple | None:
    """The hunk with only the chosen edits; None when nothing of it is left to do."""
    start, count, removed, _ = hunk
    lines = [line for (old, new), take in zip(edits, chosen) if (line := new if take else old) is not None]
    return None if lines == removed else (start, count, removed, lines)


def matching_lines(path: str, hunk: tuple, patterns: list[str]) -> tuple[tuple | None, list[str]]:
    """(the part of a hunk whose lines match, what stays out of it). A changed line goes in when either side matches; as
    many out as in are changed one for one, in their order. A line that went out, does not match and has no new one in its
    place is refused: nothing says who took it out."""
    start, _, removed, added = hunk
    hit = lambda line: line is not None and any(re.search(p, shown(line)) for p in patterns)
    edits = list(zip(removed, added)) if len(removed) == len(added) else edits_of(hunk)
    chosen = [hit(old) or hit(new) for old, new in edits]
    if any(chosen) and any(new is None and not take for (_, new), take in zip(edits, chosen)):
        raise Refused(f"{path}, linha {start}: {len(removed)} linha(s) viraram {len(added)}, e não dá para separar por "
                      f"linha com segurança: há linha apagada que o padrão não cita. Escolha pelas linhas de --list {path}, "
                      "com --pick, ou use --take (o trecho todo) ou --patch")
    return with_edits(hunk, edits, chosen), told(edits, [not take for take in chosen])


def told(edits: list[tuple], which: list[bool]) -> list[str]:
    """These edits as a diff writes them. A blank line has nothing to tell."""
    return [f"{sign} {shown(line)}" for edit, take in zip(edits, which) if take
            for sign, line in zip("-+", edit) if line is not None and shown(line)]


def shown(line: bytes) -> str:
    return line.decode("utf-8", "replace").strip()


def codes_of(found: list[tuple]) -> dict[str, tuple]:
    """{code: hunk}. The code is of what the hunk changes, not of its place: hunks that others make or commit meanwhile
    do not move it. Two equal hunks are told apart by their order."""
    codes: dict[str, tuple] = {}
    for hunk in found:
        digest, size = hashlib.sha256(repr(hunk[2:]).encode()).hexdigest(), 4
        while (code := digest[:size]) in codes and size < len(digest) and codes[code][2:] != hunk[2:]:
            size += 1
        again = 2
        while code in codes:
            code, again = f"{digest[:size]}x{again}", again + 1
        codes[code] = hunk
    return codes


def list_hunks(root: Path, path: str) -> int:
    found = hunks(root, "HEAD", path)
    if not found:
        print(f"{path}: sem mudança em relação ao HEAD")
    for number, (code, hunk) in enumerate(codes_of(found).items(), 1):
        start, _, removed, added = hunk
        print(f"{number}. linha {start}: -{len(removed)} +{len(added)}  [{code}]  {shown((added or removed)[0])[:120]}")
        edits = edits_of(hunk)
        for line, (old, new) in enumerate(edits, 1) if len(edits) > 1 else ():
            sign, told_line = ("~", new) if old is not None and new is not None else ("+", new) if old is None else ("-", old)
            print(f"     .{line} {sign} {shown(told_line)[:120]}")
    if found:
        print(f"para levar só alguns: --pick {path} CÓDIGO[,CÓDIGO.2-4]   (~ linha trocada, + nova, - apagada)", file=sys.stderr)
    return 0


def picked(path: str, found: list[tuple], wanted: list[str]) -> tuple[list[tuple], list[str]]:
    """(the hunks, or their lines, of these codes of --list; what stays out of the ones that were cut)."""
    codes, lines = codes_of(found), {}
    for item in (item for text_ in wanted for item in text_.split(",") if item.strip()):
        code, dot, span = item.strip().partition(".")
        if code not in codes:
            raise Refused(f"{path} não tem o trecho {code}: ele mudou desde a lista, ou já foi commitado (veja --list {path})")
        size = len(edits_of(codes[code]))
        first, _, last = span.partition("-")
        if dot and not (first.isdecimal() and (last or first).isdecimal() and 1 <= int(first) <= int(last or first) <= size):
            raise Refused(f"{item} não existe: o trecho {code} de {path} tem {size} linha(s)")
        lines.setdefault(code, set()).update(range(int(first), int(last or first) + 1) if dot else range(1, size + 1))
    chosen, left = [], []
    for code, numbers in lines.items():
        edits = edits_of(codes[code])
        take = [number in numbers for number in range(1, len(edits) + 1)]
        if part := with_edits(codes[code], edits, take):
            chosen.append(part)
        left += told(edits, [not one for one in take])
    return chosen, left


def some_lines(title: str, lines: list[str]) -> str:
    more = f"\n    e mais {len(lines) - SHOWN_LINES}" if len(lines) > SHOWN_LINES else ""
    return f"\n  {title}" + "".join(f"\n    {line[:150]}" for line in lines[:SHOWN_LINES]) + more


def stage_picked(root: Path, env: dict, head: str, path: str, wanted: list[str]) -> str:
    found = hunks(root, head, path)
    chosen, left = picked(path, found, wanted)
    put_in_index(root, env, head, path, chosen)
    return (f"{path}: {len(chosen)} trecho(s) entram, {len(found) - len(chosen)} ficam de fora"
            + (some_lines(f"do(s) mesmo(s) trecho(s), {len(left)} linha(s) ficam de fora:", left) if left else ""))


def put_in_index(root: Path, env: dict, head: str, path: str, chosen: list[tuple]) -> None:
    entry = text(root, "ls-tree", head, "--", path)
    if not entry:
        raise Refused(f"{path} é novo: passe o caminho inteiro, sem escolher trechos")
    old = git(root, "cat-file", "blob", f"{head}:{path}").stdout
    blob = text(root, "hash-object", "-w", "--stdin", "--no-filters", data=apply_hunks(old, chosen))
    git(root, "update-index", "--cacheinfo", f"{entry.split()[0]},{blob},{path}", env=env)


def stage_hunks(root: Path, env: dict, head: str, path: str, patterns: list[str], by_line: bool = False) -> str:
    """The hunks of `path` that match any of `patterns`, or only their matching lines; each pattern must find one
    (a typo would leave a hunk out in silence)."""
    found = hunks(root, head, path)
    matching = {p: [h for h in found if any(re.search(p, shown(line)) for line in h[2] + h[3])] for p in patterns}
    for pattern, hit in matching.items():
        if not hit:
            raise Refused(f"nenhum trecho de {path} casa com {pattern!r} (veja commit_paths.py --list {path})")
    chosen = [h for h in found if any(h in hit for hit in matching.values())]
    left: list[str] = []
    if by_line:
        parts = [matching_lines(path, h, patterns) for h in chosen]
        chosen, left = [part for part, _ in parts if part], [line for _, out in parts for line in out]
    # a line taken out goes in silence in no diff of the new text: two items of another agent left that way (24/12/2026)
    cited = lambda line: any(re.search(p, shown(line)) for p in patterns)
    uncited = [f"{sign} {shown(line)}" for h in chosen for old, new in edits_of(h) for sign, line, other in (("-", old, new), ("+", new, old))
               if line is not None and line != other and shown(line) and not cited(line) and not (sign == "-" and other is not None)]
    put_in_index(root, env, head, path, chosen)
    note = f"{path}: {len(chosen)} trecho(s) entram, {len(found) - len(chosen)} ficam de fora"
    if uncited:
        note += some_lines(f"ATENÇÃO: entram também {len(uncited)} linha(s) que o padrão não cita. Se alguma for de outro agente, "
                           f"refaça com --take-lines, --patch ou --pick (os códigos estão em --list {path}):", uncited)
    if left:
        note += some_lines(f"do(s) mesmo(s) trecho(s), {len(left)} linha(s) que o padrão não cita ficam de fora. Se alguma "
                           f"for sua, cite-a também ou use --pick:", left)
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


@dataclass
class Parts:
    """What goes in of files that others edit too: [path, pattern or codes] of --take, --take-lines and --pick."""
    takes: list[list[str]] = field(default_factory=list)
    lines: list[list[str]] = field(default_factory=list)
    picks: list[list[str]] = field(default_factory=list)
    patches: list[Path] = field(default_factory=list)

    def __bool__(self) -> bool:
        return bool(self.takes or self.lines or self.picks or self.patches)


def fill_index(root: Path, env: dict, head: str, files: list[str], parts: Parts) -> tuple[list[str], list[str]]:
    """Put what was asked for over `head` in the private index of `env`: (the paths that change, what to say about them).
    `run_tests.py --alone` tests what this leaves, so the commit and the copy tested before it cannot differ."""
    git(root, "read-tree", head, env=env)
    if files:
        git(root, "add", "-A", "--", *files, env=env)
    notes = [note for path in files if (note := whole_file_note(root, head, path))]
    for stage, asked in ((stage_hunks, parts.takes), (partial(stage_hunks, by_line=True), parts.lines), (stage_picked, parts.picks)):
        wanted: dict[str, list[str]] = {}                # one blob per file: its patterns together
        for path, pattern in asked:
            wanted.setdefault(path, []).append(pattern)
        notes += [stage(root, env, head, path, patterns) for path, patterns in wanted.items()]
    for patch in parts.patches:
        git(root, "apply", "--cached", "--whitespace=nowarn", str(patch), env=env)
    changed = git(root, "diff", "--cached", "--name-only", "--no-renames", "-z", head, env=env).stdout
    return [path for path in changed.decode("utf-8", "replace").split("\0") if path], notes


def check_skills(root: Path, env: dict, paths: list[str]) -> str | None:
    """Run the Skill checker on the index of `env` when `paths` hold a Skill, its card or AGENTS.md: None when they do not,
    what it found when it passes, Refused with its report when it does not."""
    if not any(path == "AGENTS.md" or path.startswith(("skills/", ".claude/skills/", ".agents/skills/")) for path in paths):
        return None
    with tempfile.TemporaryDirectory(prefix="commit-skills-", ignore_cleanup_errors=True) as scratch:
        tree = Path(scratch)
        git(root, "checkout-index", "--all", f"--prefix={tree.as_posix()}/", env=env)
        if not (tree / CHECKER).is_file():
            return f"check_skills: não conferido, o commit não tem {CHECKER}"
        # the checker lists the tracked files with git: of this index, not of the worktree's
        own = {**env, "GIT_DIR": text(root, "rev-parse", "--absolute-git-dir"), "GIT_WORK_TREE": str(tree),
               "PYTHONIOENCODING": "utf-8"}
        done = subprocess.run([sys.executable, "-B", str(tree / CHECKER)], env=own, capture_output=True)
    report = "\n".join((done.stdout + done.stderr).decode("utf-8", "replace").strip().splitlines())
    if done.returncode:
        raise Refused(f"o check_skills recusou o que ia ser commitado:\n{report}")
    return report


def pre_commit(root: Path) -> int:
    """The same rule for plain `git commit`: GIT_INDEX_FILE, set by Git, is what goes in."""
    if os.environ.get(CHECKED):
        return 0
    env = dict(os.environ)
    if index := env.get("GIT_INDEX_FILE"):
        env["GIT_INDEX_FILE"] = str(Path(index).resolve())
    changed = git(root, "diff", "--cached", "--name-only", "--no-renames", "-z", env=env).stdout
    if found := check_skills(root, env, changed.decode("utf-8", "replace").split("\0")):
        print(found)
    return 0


def commit(root: Path, message: Path, files: list[str], parts: Parts, dry_run: bool) -> int:
    if git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD", check=False).returncode == 0:
        raise Refused("há um merge em andamento: termine-o com o git")
    for _ in range(RETRIES):
        head = text(root, "rev-parse", "HEAD")
        with tempfile.TemporaryDirectory(prefix="commit-paths-") as scratch:
            env = {**os.environ, "GIT_INDEX_FILE": str(Path(scratch) / "index")}
            paths, notes = fill_index(root, env, head, files, parts)
            if not paths:
                raise Refused("nada para commitar nesses caminhos")
            for note in notes:
                print(note)
            if dry_run:
                print(text(root, "diff", "--cached", "--stat", head, env=env))
            if found := check_skills(root, env, paths):
                print(found)
            if dry_run:
                return 0
            env[CHECKED] = "1"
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
    ap.add_argument("--pick", nargs=2, action="append", default=[], metavar=("ARQUIVO", "CÓDIGOS"),
                    help="só os trechos com estes códigos de «commit_paths.py --list ARQUIVO», ou linhas deles: 3fa9,b210.2-4")
    ap.add_argument("--patch", type=Path, action="append", default=[], help="patch feito contra o HEAD que entra junto")


def asked_parts(files: list[str], options: argparse.Namespace, relative_to_root) -> Parts:
    """The parts that were asked for, with paths from the root; `files` are the whole ones."""
    takes, lines, picks = ([[relative_to_root(path), wanted] for path, wanted in asked]
                           for asked in (options.take, options.take_lines, options.pick))
    ways = [set(files), *({path for path, _ in asked} for asked in (takes, lines, picks))]
    if both := sorted(path for path in set().union(*ways) if sum(path in way for way in ways) > 1):
        raise Refused(f"{both[0]} está pedido de dois jeitos (inteiro, --take, --take-lines, --pick): escolha um")
    return Parts(takes, lines, picks, [patch.resolve() for patch in options.patch])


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
    ap.add_argument("--pre-commit", action="store_true",
                    help="confere o que o «git commit» vai levar (é o que scripts/git-hooks/pre-commit chama)")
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
        if options.pre_commit:
            return pre_commit(root)
        check_place(root)
        files = [relative(root, p) for p in options.paths]
        parts = asked_parts(files, options, lambda name: relative(root, name))
        if shared := [path for path in files if path in SHARED]:
            raise Refused(f"{shared[0]} é de todos os agentes: use --take {shared[0]} \"<regex dos seus trechos>\" "
                          f"(veja --list {shared[0]}). Se os {len(hunks(root, 'HEAD', shared[0]))} trechos dele forem todos seus: "
                          f"--take {shared[0]} \"^\"")
        if not (files or parts):
            raise Refused("diga o que entra: arquivos, --take, --take-lines, --pick ou --patch")
        body = (options.message_file.read_text(encoding="utf-8-sig") if options.message_file
                else options.message or "").strip()
        if not body:
            raise Refused("falta a mensagem (-m ou -F)")
        with tempfile.TemporaryDirectory(prefix="commit-msg-") as scratch:
            message = Path(scratch) / "message.txt"           # LF and no BOM: commit-tree keeps the bytes
            message.write_text(body + "\n", encoding="utf-8", newline="\n")
            return commit(root, message, files, parts, options.dry_run)
    except (Refused, OSError, re.error) as error:
        print(f"[commit_paths] {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())

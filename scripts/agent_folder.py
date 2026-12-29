"""Whether the machine takes one more agent and, if so, the folder of that agent, ready to test.

    python scripts/agent_folder.py --base cor                                   only the answer: nothing is created
    python scripts/agent_folder.py cor-tela --base cor --files frontend/src     the answer, then .claude/worktrees/cor-tela
    ... --anyway "motivo"                                                       opens it even so, and the reason is kept

`--base` is the branch of integration: a folder whose work is all there no longer counts. Exit code: 0 yes (or opened), RED
«do not open», 1 the folder did not end ready, 2 wrong request. Rules of use: Skill clipforge-plan-orchestrator.

The limits come from the 625 runs of 26/12/2026, in windows of one hour every half hour, by the folders at work in each:
- WAITED, runs that waited over a minute for the machine: none with one or two folders, 2 to 29% with three, 9 to 34% with more;
- TROUBLED, runs over the time limit: at most 7% with one or two folders, 10 to 23% with five or more;
- WRITERS: with two no run waited; with three, two windows of three were bad;
- ROOM_MIB: nine in ten test runs of that day took up to 1,392 MiB.
With nobody writing in another folder, WAITED and TROUBLED only warn: they tell of work that ended, and the first agent competes with no one.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
for _folder in ("scheduler", "scripts"):
    sys.path.insert(0, str(ROOT / _folder))
import commit_checkout as cc  # noqa: E402
import jobqueue as jq  # noqa: E402
import run_log  # noqa: E402
import scheduler  # noqa: E402

RED = 4
WINDOW_S, LONG_WAIT_S = 3600, 60
WAITED, TROUBLED = 0.05, 0.10       # of the runs of the window, and never for a single one
WRITERS, ROOM_MIB = 2, 1400
OPENED = "agentes.jsonl"            # beside the log of the runs: each folder opened here, with the signal of that moment
MACHINE_CAUSES = {run_log.SLOW, run_log.MEMORY, run_log.TIMEOUT}


@dataclass
class Folder:
    path: Path
    branch: str
    unsaved: set[str] = field(default_factory=set)      # changed or new, not committed
    ahead: set[str] = field(default_factory=set)        # committed, and different in the branch of integration

    @property
    def files(self) -> set[str]:
        return self.unsaved | self.ahead


def folders(root: Path, base: str) -> list[Folder]:
    """The open folders of the repository, the main checkout first, without the one of the integration."""
    found = []
    for block in cc.git(root, "worktree", "list", "--porcelain").split("\n\n"):
        said = dict(line.partition(" ")[::2] for line in block.splitlines())
        path, branch = Path(said["worktree"]), said.get("branch", "").removeprefix("refs/heads/")
        if branch == base or not path.is_dir():
            continue
        status = cc.git(path, "-c", "core.quotepath=false", "status", "--porcelain", "-uall", "--no-renames", "-z")
        names = lambda *args: set(filter(None, cc.git(path, "diff", "--name-only", "--no-renames", "-z", *args, "--").split("\0")))
        # what was merged there is behind the merge base; what came by another way is equal
        ahead = names(f"{base}...HEAD")
        found.append(Folder(path, branch, {re.sub(r"^..? ", "", one) for one in status.split("\0") if one},
                            ahead & names(base, "HEAD") if ahead else ahead))
    return found


def shared(open_folders: list[Folder]) -> dict[str, list[str]]:
    """{file: folders} of what more than one folder is changing."""
    by_file: dict[str, list[str]] = {}
    for one in open_folders:
        for name in one.files:
            by_file.setdefault(name, []).append(one.path.name)
    return {name: where for name, where in sorted(by_file.items()) if len(where) > 1}


def writers(open_folders: list[Folder], runs: list[dict], opened: list[dict], now: float) -> list[str]:
    """Who writes: something not in the integration yet, or a folder opened in the last hour where nothing was committed.
    The main checkout holds files of the user for days: it counts when somebody tested there."""
    ran = {(run.get("where") or {}).get("folder") or (re.findall(r"\(([^(),]+)[^()]*\)$", run.get("what", "")) or [""])[0] for run in runs}
    new = {line["folder"]: line["commit"] for line in opened if now - line["at"] < WINDOW_S}
    return [one.path.name for n, one in enumerate(open_folders) if (one.files and (n or one.path.name in ran))
            or one.path.name in new and cc.git(one.path, "rev-parse", "HEAD") == new[one.path.name]]


def signal(runs: list[dict], waiting: list[str], at_work: list[str], room_mib: float | None) -> tuple[list[str], list[str]]:
    """(why not to open one more: empty = yes, the account). `runs`: those of the window."""
    # who waited for a complete validation waited on purpose
    waits = [(run.get("ran") or run["ended"]) - run["asked"] - run.get("fullS", 0) for run in runs if run.get("ended")]
    late = sum(wait > LONG_WAIT_S for wait in waits)
    bad = sum(run.get("cause") in MACHINE_CAUSES for run in runs)
    part = lambda count: f"{count} de {len(runs)} ({100 * count / max(1, len(runs)):.0f}%)"
    over = lambda count, limit: count > 1 and count > limit * len(runs)
    account = [
        f"escrevendo agora: {len(at_work)}, no máximo {WRITERS} com o novo dentro" + (f" ({', '.join(at_work)})" if at_work else ""),
        f"na fila há mais de {LONG_WAIT_S} s: {len(waiting)}" + (f" ({'; '.join(waiting)})" if waiting else ""),
        f"rodadas da última hora que esperaram mais de {LONG_WAIT_S} s: {part(late)}, limite {WAITED:.0%}",
        f"rodadas que passaram do tempo, do prazo ou da memória: {part(bad)}, limite {TROUBLED:.0%}",
        "memória livre até o limite da fila: " + ("não deu para medir" if room_mib is None else f"{room_mib:.0f} MiB, mínimo {ROOM_MIB}")]
    slow, troubled = over(late, WAITED), over(bad, TROUBLED)
    if not at_work:
        for line, wrong in ((2, slow), (3, troubled)):
            account[line] += "; só aviso: ninguém está escrevendo em outra pasta, então o agente novo não disputa com ninguém" if wrong else ""
        slow = troubled = False
    checks = [len(at_work) >= WRITERS, bool(waiting), slow, troubled, room_mib is not None and room_mib < ROOM_MIB]
    return [line for line, wrong in zip(account, checks) if wrong], account


def room() -> float | None:
    profile = scheduler.load_profile()
    usage = scheduler.usage_reader(profile)()
    if usage.ram_used_mib is None or not usage.ram_total_mib:
        return None
    return usage.ram_total_mib * profile.ram_limit / 100 - usage.ram_used_mib


def in_line(log: Path, now: float) -> list[str]:
    tests = [run["what"] for run in run_log.alive(log) if "running" not in run and now - run["asked"] > LONG_WAIT_S]
    # the tests that wait for the machine are in both
    return tests + [job.describe(60) for job in scheduler.live_jobs(scheduler.scheduler_dir() / "queue")
                    if job.state == "waiting" and now - job.ticket.seniority_ns / 1e9 > LONG_WAIT_S
                    and not any(job.describe(60)[:50] in what for what in tests)]


def opened_here(log: Path) -> list[dict]:
    with suppress(OSError):
        return [json.loads(line) for line in (log / OPENED).read_text(encoding="utf-8").splitlines()]
    return []


def prepare(main: Path, places: list[Path], name: str, base: str) -> tuple[Path, list[str]]:
    """(the new worktree, what is missing in it). `node_modules` comes as hard links from a checkout with the same lock file, and
    animation/dist is built from the sources of the branch, in 2 s: the one of another folder may be of other sources. Nothing
    else that Git ignores comes, and nothing is installed or downloaded."""
    target = main / ".claude" / "worktrees" / name
    cc.git(main, "-c", "core.longpaths=true", "worktree", "add", "--quiet", "-b", name, str(target), base)
    missing = [f"{folder}/node_modules" for folder in cc.node_modules(target, places)]
    missing += [f"{folder}/node_modules" for folder in cc.NODE_FOLDERS if (target / folder / "package-lock.json").is_file()
                and f"{folder}/node_modules" not in missing and not any((target / folder / "node_modules").iterdir())]
    if (target / "animation" / "node_modules").is_dir():
        built = subprocess.run([shutil.which("npm") or "npm", "run", "build"], cwd=target / "animation", capture_output=True, stdin=subprocess.DEVNULL)
        if built.returncode or not (target / cc.STAYS[1]).is_dir():
            missing.append(f"animation/dist ({run_log.last_line(run_log.decoded(built.stdout + built.stderr)) or 'o build não a criou'})")
    return target, missing


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Diz se cabe mais um agente e abre a pasta dele, pronta para testar.")
    ap.add_argument("name", nargs="?", metavar="NOME", help="a pasta e a branch novas; sem ele, só responde")
    ap.add_argument("--base", required=True, metavar="BRANCH", help="a branch de integração")
    ap.add_argument("--files", nargs="+", default=[], metavar="CAMINHO", help="arquivos ou pastas que o agente novo vai mudar: não abre se outra pasta já muda um deles")
    ap.add_argument("--anyway", metavar="MOTIVO", help="abre mesmo com o sinal vermelho; o motivo fica registrado")
    options = ap.parse_args(argv)
    jq.utf8_stdio()
    log, now, name = Path(os.environ.get("CLIPFORGE_TEST_LOCK_DIR") or Path.home() / ".cache" / "clipforge" / "run-tests"), time.time(), options.name
    try:
        root = Path(cc.git(ROOT, "worktree", "list", "--porcelain").splitlines()[0].removeprefix("worktree "))
        cc.git(root, "rev-parse", "--verify", "--quiet", f"refs/heads/{options.base}")
        if name and (not re.fullmatch(r"[A-Za-z0-9][\w.-]*", name) or (root / ".claude" / "worktrees" / name).exists()):
            raise cc.CheckoutError(f"{name}: o nome não serve ou a pasta já existe")
        open_folders = folders(root, options.base)
    except cc.CheckoutError as error:
        print(error, file=sys.stderr)
        return 2
    runs = run_log.read(log, now - WINDOW_S)
    why, account = signal(runs, in_line(log, now), writers(open_folders, runs, opened_here(log), now), room())
    asked = [path.replace("\\", "/").rstrip("/") for path in options.files]
    why += [f"{file} já está mudando em {one.path.name}" for one in open_folders for file in sorted(one.files)
            if any(file == path or file.startswith(path + "/") for path in asked)]
    print(f"NÃO ABRA: {why[0]}" if why else "Pode abrir mais um.")
    print("\n".join(f"  {line}" for line in [*why[1:], *(["a conta:"] if why else []), *(line for line in account if line not in why)]))
    for file, where in shared(open_folders).items():
        print(f"  atenção: {file} está mudando em {' e '.join(where)}")
    if not name or why and not options.anyway:
        return RED if why else 0
    try:
        target, missing = prepare(root, [root, *(one.path for one in open_folders)], name, options.base)
        commit = cc.git(target, "rev-parse", "HEAD")
    except (cc.CheckoutError, OSError) as error:
        print(f"a pasta não ficou pronta: {error}", file=sys.stderr)
        return 1
    log.mkdir(parents=True, exist_ok=True)
    with open(log / OPENED, "a", encoding="utf-8") as stream:
        stream.write(json.dumps({"at": round(now, 1), "folder": name, "base": options.base, "commit": commit, "against": why,
                                 **({"anyway": options.anyway} if why else {})}, ensure_ascii=False) + "\n")
    print(f"{'FALTA ' + ', '.join(missing) if missing else 'pronta'} em {time.time() - now:.0f} s: {target} (branch {name}, de {options.base} {commit[:8]})")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())

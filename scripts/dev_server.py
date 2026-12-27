"""Servers for one task, closed together when it ends (clipforge-vertical-ad, references/fila-da-maquina.md,
«Worktrees e ambiente»).

usage:
  python scripts/dev_server.py api [--web] [-- COMMAND ...]     the API of this worktree with an empty database, and
                                                                the frontend pointed at it
  python scripts/dev_server.py run --port N -- COMMAND ...      any server, for instance
                                                                run --port 5199 -- npm --prefix frontend run dev -- --port 5199

`api` runs on a temporary copy of the worktree, because the API finds `data/`, `Clips/` and the scripts from its own
folder: the real database is not even reachable, and the build of the other agents is not held. With a COMMAND after
`--`, it runs when the servers answer, with CLIPFORGE_API_URL and CLIPFORGE_WEB_URL set (or written as {api} and {web}
in its arguments), and its exit code is the result. Without one, the servers stay until Ctrl+C.

Everything ends at Ctrl+C, when a server dies, after --minutes, and when the shell that started this program is gone:
a task that is stopped closes its shell, not its children. They run inside a Job Object, so nothing outlives this
program either. A busy port is refused before anything starts.
"""
from __future__ import annotations

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import commit_checkout as cc
import run_tests as rt
from testrunner import common, process_tree
import jobqueue as jq

READY_S = 120.0


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def port_busy(port: int) -> bool:
    """Something listens there, on either loopback address (Vite may take only ::1)."""
    for family, address in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family) as probe:
                probe.settimeout(0.5)
                if probe.connect_ex((address, port)) == 0:
                    return True
        except OSError:
            pass                                        # no IPv6 here
    return False


class Watch:
    """The processes above this one. The first that dies means that whoever asked is gone."""

    def __init__(self):
        parents = jq._parent_pids()
        self.above = [pid for pid in jq.ancestors(os.getpid(), parents) if pid in parents]

    def gone(self) -> bool:
        alive = jq._parent_pids()
        return bool(alive) and any(pid not in alive for pid in self.above)


class Servers:
    def __init__(self, minutes: float):
        self.trees: list[tuple[str, process_tree.ProcessTree]] = []
        self.deadline = time.monotonic() + minutes * 60
        self.watch = Watch()

    def start(self, name: str, cmd: list[str], cwd: Path, env: dict[str, str]) -> None:
        tree = process_tree.ProcessTree(0)
        self.trees.append((name, tree))
        tree.start(cmd, cwd, env)

    def why_stop(self) -> str | None:
        for name, tree in self.trees:
            if tree.proc is not None and tree.proc.poll() is not None:
                return f"{name} terminou (código {tree.proc.returncode})"
        if time.monotonic() > self.deadline:
            return "acabou o tempo (--minutes)"
        return "quem pediu não existe mais" if self.watch.gone() else None

    def wait_ready(self, name: str, url: str) -> None:
        until = time.monotonic() + READY_S
        while time.monotonic() < until:
            if reason := self.why_stop():
                raise common.UsageError(f"{name} não subiu: {reason}")
            try:
                urllib.request.urlopen(url, timeout=2).close()
                return
            except urllib.error.HTTPError:
                return                                  # it answers
            except OSError:
                time.sleep(0.3)
        raise common.UsageError(f"{name} não respondeu em {READY_S:.0f} s: {url}")

    def hold(self, command: list[str], env: dict[str, str]) -> int:
        """Wait for the command, or for the reason to stop."""
        if command:
            self.start("o comando", [shutil.which(command[0]) or command[0], *command[1:]], Path.cwd(), env)
            mine = self.trees[-1][1]
        while (reason := self.why_stop()) is None:
            time.sleep(0.5)
        if command and mine.proc.poll() is not None:
            return mine.proc.returncode
        common.say(f"encerrando: {reason}")
        return 1 if "terminou" in reason or command else 0

    def close(self) -> None:
        for _, tree in reversed(self.trees):
            tree.kill()
            tree.close()


def animation_dist(root: Path, copy: Path) -> None:
    """The built animation engine, which Git ignores: without it the animation screens have no catalogue. Nothing is built
    here; a worktree that never ran `npm run build` in animation/ goes on without it."""
    built = root / "animation" / "dist"
    if built.is_dir():
        shutil.copytree(built, copy / "animation" / "dist")


def api(options: argparse.Namespace, command: list[str], servers: Servers) -> int:
    python = common.find_python()
    main_root = common.main_checkout()
    started = time.monotonic()
    with cc.temporary(common.lock_dir().parent / "dev-server", "api", jq._try_lock, jq._unlock) as outer:
        try:
            copy = outer / "repo"
            copy.mkdir()
            cc.copy_worktree(common.ROOT, copy)
            animation_dist(common.ROOT, copy)
            missing = cc.node_modules(copy, [common.ROOT] + ([main_root] if main_root else []))
            if options.web and "frontend" in missing:
                raise common.UsageError("falta frontend/node_modules para este package-lock.json")
            port, web = options.port or free_port(), free_port() if options.web else None
            env = {**common.child_env(python), "Urls": f"http://127.0.0.1:{port}", "Worker__PythonExecutable": python,
                   # the variables win, to try a yt-dlp before it reaches the shared .venv (youtube_trial.py)
                   "Youtube__Executable": os.environ.get("Youtube__Executable") or python,
                   "Youtube__DownloadTempRoot": os.environ.get("Youtube__DownloadTempRoot") or str(outer / "downloads"),
                   # an empty database has no last check: each task would ask YouTube again
                   "Youtube__HealthCheck__Enabled": "false",
                   "CLIPFORGE_API_URL": f"http://127.0.0.1:{port}/api",
                   "VITE_CLIPFORGE_API_URL": f"http://127.0.0.1:{port}/api"}
            folder = copy / "backend" / "src" / "ClipForge.Api"
            servers.start("a API", ["dotnet", "run", "--no-launch-profile"], folder, env)
            servers.wait_ready("a API", f"http://127.0.0.1:{port}/api/health")
            if web:
                env["CLIPFORGE_WEB_URL"] = f"http://127.0.0.1:{web}"
                servers.start("a tela", [shutil.which("npm") or "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port",
                                         str(web), "--strictPort"], copy / "frontend", env)
                servers.wait_ready("a tela", env["CLIPFORGE_WEB_URL"])
            common.say(f"pronto em {time.monotonic() - started:.0f} s, com banco vazio: API {env['CLIPFORGE_API_URL']}"
                   + (f" · tela {env['CLIPFORGE_WEB_URL']}" if web else ""))
            spoken = {"{api}": env["CLIPFORGE_API_URL"], "{web}": env.get("CLIPFORGE_WEB_URL", "{web}")}
            return servers.hold([spoken.get(word, word) for word in command], env)
        finally:
            servers.close()                             # before the copy goes: they hold files in it


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    argv = list(sys.argv[1:] if argv is None else argv)
    command: list[str] = []
    if "--" in argv:
        cut = argv.index("--")
        argv, command = argv[:cut], argv[cut + 1:]
    ap = argparse.ArgumentParser(description="Sobe servidores para uma tarefa e fecha todos quando ela acaba.")
    kinds = ap.add_subparsers(dest="kind", required=True)
    one = kinds.add_parser("api", help="a API desta worktree com banco vazio, longe do banco real")
    one.add_argument("--web", action="store_true", help="sobe também a tela, apontada para essa API")
    one.add_argument("--port", type=int, help="porta da API (padrão: uma livre)")
    other = kinds.add_parser("run", help="um servidor qualquer, dito depois de «--»")
    other.add_argument("--port", type=int, required=True, help="a porta em que ele escuta")
    for each in (one, other):
        each.add_argument("--minutes", type=float, default=60, help="fecha tudo depois desse tempo (padrão 60)")
    options = ap.parse_args(argv)
    if hasattr(signal, "SIGBREAK"):
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    servers = Servers(options.minutes)
    try:
        if options.port and port_busy(options.port):
            raise common.UsageError(f"a porta {options.port} já está em uso: feche quem a usa ou escolha outra")
        if options.kind == "api":
            return api(options, command, servers)
        if not command:
            raise common.UsageError("diga o comando do servidor depois de «--»")
        servers.start("o servidor", [shutil.which(command[0]) or command[0], *command[1:]], Path.cwd(), dict(os.environ))
        while not port_busy(options.port):
            if reason := servers.why_stop():
                raise common.UsageError(f"o servidor não abriu a porta {options.port}: {reason}")
            time.sleep(0.3)
        common.say(f"pronto: http://127.0.0.1:{options.port}")
        return servers.hold([], {})
    except (common.UsageError, cc.CheckoutError, OSError, subprocess.SubprocessError) as error:
        common.say(str(error))
        return 2
    except KeyboardInterrupt:
        common.say("encerrado")
        return 130
    finally:
        servers.close()


if __name__ == "__main__":
    sys.exit(main())

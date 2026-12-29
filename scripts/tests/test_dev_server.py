"""scripts/dev_server.py: servers that never outlive the task. The API itself is not started here (it is a build)."""
import subprocess
import sys
import time
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import commit_checkout as cc  # noqa: E402
import dev_server  # noqa: E402

SCRIPT = Path(dev_server.__file__)
SERVER = "import http.server,sys; http.server.test(port=int(sys.argv[1]), bind='127.0.0.1')"


def wait(condition, seconds=20.0):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if condition():
            return True
        time.sleep(0.1)
    return False


def test_the_server_goes_when_the_shell_that_asked_for_it_goes(tmp_path):
    port, said = dev_server.free_port(), tmp_path / "said.txt"
    with said.open("wb") as out:
        shell = subprocess.Popen([sys.executable, "-c", "import subprocess,sys; subprocess.run(sys.argv[1:])", sys.executable, str(SCRIPT),
                                  "run", "--port", str(port), "--", sys.executable, "-c", SERVER, str(port)],
                                 stdout=out, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
    try:
        assert wait(lambda: dev_server.port_busy(port)), f"o servidor não subiu; shell: {shell.poll()}; {said.read_text('utf-8', 'replace')}"
    finally:
        shell.kill()                                    # only the shell, as when a task is stopped
    assert wait(lambda: not dev_server.port_busy(port))


def test_it_refuses_a_busy_port_and_ends_with_a_server_that_dies(capfd):
    port = dev_server.free_port()
    server = subprocess.Popen([sys.executable, "-c", SERVER, str(port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert wait(lambda: dev_server.port_busy(port))
        assert dev_server.main(["run", "--port", str(port), "--", "nada"]) == 2
        assert "já está em uso" in capfd.readouterr().out
    finally:
        server.kill()
        server.wait()
    assert wait(lambda: not dev_server.port_busy(port))  # the python of a venv is a launcher: the server itself ends a moment after it
    assert dev_server.main(["run", "--port", str(port), "--", sys.executable, "-c", "raise SystemExit(3)"]) == 2
    assert "código 3" in capfd.readouterr().out
    assert dev_server.main(["run", "--port", str(port), "--minutes", "0.05", "--", sys.executable, "-c", SERVER, str(port)]) == 0
    assert "--minutes" in capfd.readouterr().out and wait(lambda: not dev_server.port_busy(port))


def test_the_copy_of_the_worktree_has_what_git_knows_and_nothing_ignored(tmp_path):
    repo, copy = tmp_path / "repo", tmp_path / "copy"
    (repo / "data").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for name, text in ((".gitignore", "data/\n"), ("a.py", "1"), ("é novo.py", "2"), ("data/real.db", "x")):
        (repo / name).write_text(text, encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "a.py"], check=True)
    cc.copy_worktree(repo, copy)
    assert sorted(p.name for p in copy.rglob("*")) == [".gitignore", "a.py", "é novo.py"]


def test_the_built_animation_engine_goes_along_when_there_is_one(tmp_path):
    root, copy = tmp_path / "root", tmp_path / "copy"
    copy.mkdir()
    dev_server.animation_dist(root, copy)
    assert not any(copy.iterdir())
    (root / "animation" / "dist" / "runtime").mkdir(parents=True)
    (root / "animation" / "dist" / "animation.manifest.json").write_text("{}", encoding="utf-8")
    dev_server.animation_dist(root, copy)
    assert (copy / "animation" / "dist" / "animation.manifest.json").read_text(encoding="utf-8") == "{}"


def test_the_command_runs_with_the_addresses_and_gives_the_code(tmp_path):
    servers = dev_server.Servers(1)
    try:
        code = servers.hold([sys.executable, "-c", "import os; raise SystemExit(7 if os.environ['X'] == 'y' else 1)"],
                            {**__import__("os").environ, "X": "y"})
    finally:
        servers.close()
    assert code == 7


@pytest.mark.parametrize("argv", [["run", "--port", "0"], ["run"], []])
def test_a_request_without_a_server_is_refused(argv):
    try:
        assert dev_server.main(argv) == 2
    except SystemExit as error:                         # argparse
        assert error.code == 2

"""Where the queue progress goes. Windows PowerShell 5.1 shows every stderr line of a native
command as a red NativeCommandError, so `[whisper_lock] vez obtida ...` looked like a failure
(Shiva Switch parte 2, 09/12). stdout is data for some callers (test_render_queue matches build.py's
whole stdout against the `fila ... s · base ...` line), so the default stays stderr and
whisper_lock.py --log / $CLIPFORGE_QUEUE_LOG send it to stdout or to a file."""
import os
import subprocess
import sys
import time
from pathlib import Path

import whisper_lock

SCRIPT = Path(whisper_lock.__file__).resolve()
CHILD_TURN = ("import sys; sys.path.insert(0, sys.argv[1]); from pathlib import Path; import whisper_lock as w\n"
              "with w.fifo_turn(Path(sys.argv[2]), 'inner', poll=0.01, label='render_lock'):\n    print('child out')")


def _run(tmp_path, *extra, env=None, child=None):
    child = child or [sys.executable, "-c", "print('child out')"]
    return subprocess.run([sys.executable, str(SCRIPT), "--lock-dir", str(tmp_path), "--poll", "0.05", *extra, "--", *child],
                          capture_output=True, env={**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})})


def _stale(tmp_path):
    queue = tmp_path / "queue"
    queue.mkdir(exist_ok=True)
    (queue / f"{time.time_ns() - 60 * 10**9:020d}-999999.ticket").write_text("crashed caller")


def test_default_keeps_stdout_for_the_command(tmp_path):
    _stale(tmp_path)
    r = _run(tmp_path)
    out, err = r.stdout.decode("utf-8"), r.stderr.decode("utf-8")
    assert r.returncode == 0 and out.strip() == "child out"
    assert "ticket abandonado removido" in err and "vez obtida após" in err and "vez liberada após" in err


def test_log_stdout_sends_the_progress_to_stdout(tmp_path):
    _stale(tmp_path)
    r = _run(tmp_path, "--log", "stdout")
    out = r.stdout.decode("utf-8")
    assert r.returncode == 0 and r.stderr == b""
    assert "ticket abandonado removido" in out and "vez obtida após" in out and "vez liberada após" in out
    assert "child out" in out


def test_log_file_keeps_both_streams_clean_and_reaches_the_wrapped_command(tmp_path):
    """--log also sets $CLIPFORGE_QUEUE_LOG for the command: a build.py run through the wrapper
    writes its render-queue turns to the same file."""
    log = tmp_path / "fila.log"
    child = [sys.executable, "-c", CHILD_TURN, str(SCRIPT.parent), str(tmp_path / "render" / "queue")]
    r = _run(tmp_path, "--log", str(log), child=child)
    assert r.returncode == 0 and r.stderr == b"" and r.stdout.decode("utf-8").strip() == "child out"
    text = log.read_text(encoding="utf-8")
    assert "[whisper_lock] vez obtida após" in text and "[render_lock] vez obtida após" in text
    assert text.count("vez liberada após") == 2


def test_environment_variable_in_process(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv(whisper_lock.LOG_ENV, "stdout")
    with whisper_lock.fifo_turn(tmp_path / "queue", "x", poll=0.01, label="t"):
        pass
    got = capsys.readouterr()
    assert "[t] vez obtida após" in got.out and got.err == ""
    monkeypatch.delenv(whisper_lock.LOG_ENV)
    with whisper_lock.fifo_turn(tmp_path / "queue", "x", poll=0.01, label="t"):
        pass
    got = capsys.readouterr()
    assert "[t] vez obtida após" in got.err and got.out == ""


def test_usage_errors_stay_on_stderr(tmp_path):
    r = subprocess.run([sys.executable, str(SCRIPT), "--lock-dir", str(tmp_path), "--log", "stdout"], capture_output=True)
    assert r.returncode == 2 and b"informe o comando" in r.stderr and r.stdout == b""

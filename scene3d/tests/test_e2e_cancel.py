"""Real cancel of the Cenário 3D render (docs/index.html#cenario-3d-memoria) with
Blender 5.2.6 on the desktop's RX 9060 XT: CLIPFORGE_SCENE3D_E2E=1.

`python -m scene3d.render` (the command, not the function: the signal path is the point) renders the N6
draft of fixtures/e2e/deslize-tres-salas.json, one Blender session per take (SESSION_MIN_WORK_FACTOR 1,
set in the child as in test_e2e_handover, so there are three pieces). It runs in its own process group,
through the machine's REAL queue (the GPU is serialized with everything else on the desktop) and a private
cache. Under scripts/run_tests.py the suite already holds the whole machine and a render inside that turn
asks for none, so the test uses its private queue there: the turn it checks is the render's own. Once the first take's chunk is in the cache and Blender is rendering the second take, the test sends
CTRL_BREAK_EVENT to the group: what Ctrl+Break does in its console (a parent cannot send Ctrl+C to another
group; render/__main__.py turns SIGBREAK into the same KeyboardInterrupt). Then:

1. the command exits 130 and says the partial files were removed;
2. the Blender process it started is gone;
3. no `.partial` folder is left in the output folder;
4. the finished chunk stays in the cache, its MP4 matching the SHA-256 of its manifest;
5. the queue turn is given back: no ticket, sidecar, seat or bridge ticket of the render's pid is left in
   the machine queue, and history.jsonl has the `end` of each turn it started;
6. a second run renders only the missing takes and takes the first one from the cache.

CLIPFORGE_SCENE3D_CANCEL_OUT=<folder> keeps the outputs; otherwise pytest's temporary folder. Times are
printed (pytest -s)."""
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from scene3d.render import images

from .conftest import FIXTURES, INHERITED_QUEUE, ROOT, load_json, use_real_queue

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1" or os.name != "nt",
                                reason="render real com o Blender: CLIPFORGE_SCENE3D_E2E=1, no desktop")

SCENE = FIXTURES / "e2e" / "deslize-tres-salas.json"
EDIT = FIXTURES / "edit" / "edit.json"
WORDS = FIXTURES / "edit" / "words.json"
# The command with one Blender session per take; runpy runs the module's __main__ block, which installs the
# signal handlers exactly as `python -m scene3d.render` does.
CHILD = ("import runpy, sys; from scene3d.validate import registry as R; R.SESSION_MIN_WORK_FACTOR = 1.0; "
         "sys.argv = ['scene3d.render', *sys.argv[1:]]; runpy.run_module('scene3d.render', run_name='__main__')")


@pytest.fixture()
def real_queue(monkeypatch):
    """The machine's real queue and measurement lock (conftest gives private ones), unless the command that
    runs the suite holds the machine for it; the cache stays private, so the chunks the test counts are
    its own."""
    if INHERITED_QUEUE["CLIPFORGE_SCHEDULER_HELD"] is None:
        use_real_queue(monkeypatch)


def _out(tmp_path) -> Path:
    base = os.environ.get("CLIPFORGE_SCENE3D_CANCEL_OUT")
    out = (Path(base) if base else tmp_path) / "cancel"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True, exist_ok=True)
    return out


def _write_doc(folder: Path) -> Path:
    doc = load_json(SCENE)
    doc["timing"]["edit"] = os.path.relpath(EDIT, folder).replace(os.sep, "/")
    p = folder / "deslize-tres-salas.json"
    p.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    return p


def _scheduler():
    from scene3d.render import queue
    queue.render_lock()                   # puts the Skill's scripts on sys.path
    import scheduler
    return scheduler


def _processes() -> dict[int, tuple[int, str]]:
    """{pid: (parent pid, exe name)} of the machine (Toolhelp snapshot)."""
    import ctypes
    from ctypes import wintypes

    class Entry(ctypes.Structure):          # PROCESSENTRY32W
        _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                    ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD),
                    ("cntThreads", wintypes.DWORD), ("th32ParentProcessID", wintypes.DWORD),
                    ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD), ("szExeFile", ctypes.c_wchar * 260)]

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    k32.Process32FirstW.argtypes = k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(Entry)]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    snap = k32.CreateToolhelp32Snapshot(0x2, 0)
    out = {}
    try:
        e = Entry()
        e.dwSize = ctypes.sizeof(Entry)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out[int(e.th32ProcessID)] = (int(e.th32ParentProcessID), e.szExeFile.lower())
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    return out


def _descendants(pid: int) -> dict[int, str]:
    """{pid: exe} of every process under `pid`. The venv's python.exe is a launcher that starts the real
    interpreter as its child, so the render's own pid (in the queue tickets) and Blender sit one level
    deeper than the Popen pid."""
    procs = _processes()
    out: dict[int, str] = {}
    frontier = {pid}
    while frontier:
        frontier = {p for p, (parent, _) in procs.items() if parent in frontier and p not in out and p != pid}
        out.update({p: procs[p][1] for p in frontier})
    return out


def _blenders(pid: int) -> list[int]:
    return [p for p, exe in _descendants(pid).items() if exe.startswith("blender")]


def _render_pids(pid: int) -> set[int]:
    """The Popen pid and the interpreters under it: the pid the queue records is one of them."""
    return {pid, *(p for p, exe in _descendants(pid).items() if exe.startswith("python"))}


def _kill_tree(pid: int) -> None:
    subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)


def _alive(pid: int) -> bool:
    return pid in _processes()


class Render:
    """The command in its own process group, its output lines collected with their times."""

    def __init__(self, doc: Path, out: Path):
        self.lines: list[tuple[float, str]] = []
        self.proc = subprocess.Popen(
            [sys.executable, "-c", CHILD, "--document", str(doc), "--profile", "N6", "--out", str(out), "--edit",
             str(EDIT), "--words", str(WORDS)],
            cwd=str(ROOT), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env={**os.environ, "PYTHONIOENCODING": "utf-8"}, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        self.reader = threading.Thread(target=self._read, daemon=True)
        self.reader.start()

    def _read(self):
        for raw in iter(self.proc.stdout.readline, b""):
            line = raw.decode("utf-8", "replace").rstrip()
            self.lines.append((time.monotonic(), line))
            print("    ", line, flush=True)

    def text(self) -> str:
        return "\n".join(line for _, line in self.lines)


def _wait(pred, timeout, what, render: Render):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = pred()
        if value:
            return value
        if render.proc.poll() is not None:
            raise AssertionError(f"{what}: o render terminou antes (saída {render.proc.returncode}):\n{render.text()[-2000:]}")
        time.sleep(0.1)
    raise AssertionError(f"{what}: não aconteceu em {timeout:.0f} s")


def _chunks(cache: Path) -> list[dict]:
    out = []
    for meta in sorted((cache / "chunks").glob("*.json")) if (cache / "chunks").is_dir() else []:
        try:
            out.append(json.loads(meta.read_text(encoding="utf-8")) | {"path": meta.with_suffix(".mp4")})
        except (OSError, ValueError):
            pass                          # being written: os.replace makes it whole on the next look
    return out


def _queue_files(pid: int) -> list[str]:
    """Every file of the render's pid left in the machine queue, its seats and the render-lock bridge."""
    sched = _scheduler()
    folders = [sched.scheduler_dir() / "queue", sched.render_lock_dir() / "queue"]
    return [str(p) for f in folders if f.is_dir() for p in f.iterdir() if f"-{pid}-" in p.name]


def test_ctrl_break_kills_blender_removes_the_partial_files_keeps_the_chunks_and_frees_the_queue(tmp_path,
                                                                                                  real_queue):
    out = _out(tmp_path)
    doc = _write_doc(out)
    cache = Path(os.environ["CLIPFORGE_SCENE3D_CACHE"])
    since = time.time_ns()
    t0 = time.monotonic()
    render = Render(doc, out / "render")
    try:
        first = _wait(lambda: [c for c in _chunks(cache) if c.get("take") == "R1"], 900, "o pedaço de R1 no cache",
                      render)[0]
        t_chunk = time.monotonic()
        print(f"   pedaço de R1 pronto em {t_chunk - t0:.1f} s")
        # the second piece is rendering: a frame line after the first chunk, and its Blender alive. Between
        # pieces the render gives its turn to whoever is ahead in the real queue (F3.5), so this can wait for
        # another job's whole stage
        _wait(lambda: any(t > t_chunk and line.strip().startswith("quadro ") for t, line in render.lines), 3600,
              "um quadro do segundo pedaço", render)
        blenders = _wait(lambda: _blenders(render.proc.pid), 60, "o Blender do segundo pedaço", render)
        assert len(blenders) == 1, blenders
        pids = _render_pids(render.proc.pid)
        assert any((out / "render" / ".partial").iterdir()), "sem pasta parcial durante o render"
        t_cancel = time.monotonic()
        os.kill(render.proc.pid, signal.CTRL_BREAK_EVENT)
        code = render.proc.wait(120)
        render.reader.join(10)
        print(f"   cancelado: saída {code} em {time.monotonic() - t_cancel:.1f} s")
    finally:
        if render.proc.poll() is None:
            _kill_tree(render.proc.pid)       # a failed assertion must not leave Blender on the GPU
    # 1. the cancel path, not a crash
    assert code == 130, render.text()[-2000:]
    assert "cancelado: os arquivos parciais foram apagados" in render.text()
    # 2. Blender died with the cancel (killed by blender.py, or by the same Ctrl+Break reaching its group)
    deadline = time.monotonic() + 30
    while _alive(blenders[0]) and time.monotonic() < deadline:
        time.sleep(0.2)
    assert not _alive(blenders[0]), f"o Blender {blenders[0]} continua rodando depois do cancelamento"
    # 3. no partial folder left
    assert not (out / "render" / ".partial").exists() or not any((out / "render" / ".partial").iterdir())
    # 4. the finished chunk stays, whole: its MP4 matches its manifest
    kept = [c for c in _chunks(cache) if c.get("take") == "R1"]
    assert [c["key"] for c in kept] == [first["key"]]
    assert images.file_hash(kept[0]["path"]) == kept[0]["sha256"]
    assert not [c for c in _chunks(cache) if c.get("take") != "R1"], "um pedaço do take cancelado chegou ao cache"
    # 5. the queue turn is given back
    assert [f for pid in pids for f in _queue_files(pid)] == []
    hist = [r for r in _scheduler().read_history() if (r.get("t") or 0) >= since and r.get("pid") in pids]
    started = {r["ticket"] for r in hist if r["event"] == "start"}
    ended = {r["ticket"] for r in hist if r["event"] == "end"}
    assert started and started <= ended, hist
    print(f"   fila: {len(started)} vez(es) do render, todas com fim no histórico")

    # 6. the next run resumes from the cache: only the takes that were missing render
    t1 = time.monotonic()
    again = Render(doc, out / "render")
    assert again.proc.wait(1800) == 0, again.text()[-2000:]
    again.reader.join(10)
    print(f"   segunda execução: {time.monotonic() - t1:.1f} s")
    manifest = json.loads((out / "render" / "deslize-tres-salas-N6.json").read_text(encoding="utf-8"))
    cached = {c["take"] or c["room"]: c["cached"] for c in manifest["chunks"]}
    assert cached.pop("R1") is True and not any(cached.values()), manifest["chunks"]
    assert next(c for c in manifest["chunks"] if c["take"] == "R1")["sha256"] == first["sha256"]

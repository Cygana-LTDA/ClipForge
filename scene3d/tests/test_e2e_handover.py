"""Real hand-over between pieces (F3.5, docs/index.html#fila-recursos) with Blender
5.2.6 on the desktop's RX 9060 XT: CLIPFORGE_SCENE3D_E2E=1.

A long render (N6 of fixtures/e2e/deslize-tres-salas.json: EEVEE, the long queue, one Blender session
per take) runs in this process while N3 previews are asked from other processes, each while a piece
is rendering, on the private machine queue of the test (conftest):

1. the preview starts at the end of the piece in progress, not at the end of the whole render, and
   never while a piece renders (a piece is never interrupted, no process is paused);
2. the render resumes and gives the same frames as a render without previews, within the tolerance of
   registry.FRAME_TOLERANCE (8% of pixels, 2 levels, PSNR >= 60 dB: EEVEE does not repeat bit for
   bit, F0 section 5);
3. the render gives way at most the cap in a row and ends. The deslize has three takes, so two
   boundaries: the default cap (3) gives way at both; with CLIPFORGE_QUEUE_MAX_SHORT_BYPASS=1 it gives
   way once and keeps its slots at the second boundary (a `hold` line), and the second preview runs
   after the render.

Everything is proven from the scheduler's history.jsonl (start, end and hold lines with their
times). The N7 delivery (Cycles) is not used: it only runs after the user approves the piece
(scene3d/approval), and an approval is never simulated; N6 takes the same long-queue path
(LongTurns -> BuildTurns), only with another engine. SESSION_MIN_WORK_FACTOR is set to 1 here, so
every take is its own session (the default factor joins the 45 frames of the corridor with R2 in
EEVEE, leaving a single boundary); the reference render uses the same factor.

CLIPFORGE_SCENE3D_F35_OUT=<folder> keeps the outputs; otherwise pytest's temporary folder. Times are
printed (pytest -s)."""
import json
import os
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from scene3d.render import images, pipeline
from scene3d.render.blender import Blender
from scene3d.validate import registry as R

from .conftest import FIXTURES, ROOT, load_json

pytestmark = pytest.mark.skipif(os.environ.get("CLIPFORGE_SCENE3D_E2E") != "1",
                                reason="render real com o Blender: CLIPFORGE_SCENE3D_E2E=1, no desktop")

SCENE = FIXTURES / "e2e" / "deslize-tres-salas.json"
EDIT = FIXTURES / "edit" / "edit.json"
WORDS = FIXTURES / "edit" / "words.json"
LONG_DESC = "scene3d N6 "
PREVIEW_DESC = "scene3d N3 "


class KeepFrames(Blender):
    """The real Blender, plus a copy of every PNG a session wrote (the render command deletes its
    work folder; the comparison of aceite 2 needs the frames, not the lossy MP4)."""

    def __init__(self, keep: Path):
        super().__init__()
        self.keep = keep
        keep.mkdir(parents=True, exist_ok=True)

    def run(self, input_path, threads, timeout, log_path, on_event=None):
        code = super().run(input_path, threads, timeout, log_path, on_event)
        for png in (Path(input_path).parent / "frames").glob("f*.png"):
            shutil.copyfile(png, self.keep / png.name)
        return code


def _out(tmp_path, name) -> Path:
    base = os.environ.get("CLIPFORGE_SCENE3D_F35_OUT")
    out = (Path(base) if base else tmp_path) / name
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


def _history(since_ns: int) -> list[dict]:
    return [r for r in _scheduler().read_history() if (r.get("t") or 0) >= since_ns]


def _turns(hist: list[dict], prefix: str) -> list[dict]:
    """Start/end pairs of the turns whose description starts with `prefix`, in start order."""
    starts = {r["ticket"]: r for r in hist if r["event"] == "start" and r.get("description", "").startswith(prefix)}
    out = []
    for r in hist:
        if r["event"] == "end" and r["ticket"] in starts:
            out.append({**starts[r["ticket"]], "endNs": r["t"]})
    return sorted(out, key=lambda r: r["t"])


def _waiting_preview() -> bool:
    for side in (_scheduler().scheduler_dir() / "queue").glob("*.job.json"):
        try:
            info = json.loads(side.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if info.get("description", "").startswith(PREVIEW_DESC) and info.get("state") == "waiting" \
                and info.get("waitReason"):
            return True
    return False


def _wait(pred, timeout, what):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if pred():
            return
        time.sleep(0.1)
    raise AssertionError(f"{what}: não aconteceu em {timeout:.0f} s")


# A command started by this process would run inside the turn of the long render, which this process holds
# (scheduler._held_from_ancestor), and never queue. The user's preview comes from another terminal: here a
# launcher starts the runner and exits, which cuts the chain of parents, and the runner leaves the exit code
# in a file.
RUNNER = ("import os, subprocess, sys; code = subprocess.call(sys.argv[2:]); "
          "open(sys.argv[1] + '.tmp', 'w').write(str(code)); os.replace(sys.argv[1] + '.tmp', sys.argv[1])")
LAUNCHER = "import subprocess, sys; print(subprocess.Popen(sys.argv[2:], stdout=open(sys.argv[1], 'w'), stderr=subprocess.STDOUT).pid)"


class Preview:
    """An N3 preview asked by the user from another terminal (python -m scene3d.render), without the
    cache, so it really renders and really queues."""

    def __init__(self, doc: Path, out: Path, frame: int):
        self.code = out / f"n3-{frame}.exit"
        self.code.unlink(missing_ok=True)
        command = [sys.executable, "-m", "scene3d.render", "--document", str(doc), "--profile", "N3", "--frames",
                   str(frame), "--out", str(out / f"n3-{frame}"), "--edit", str(EDIT), "--words", str(WORDS), "--no-cache"]
        done = subprocess.run([sys.executable, "-c", LAUNCHER, str(out / f"n3-{frame}.log"),
                               sys.executable, "-c", RUNNER, str(self.code), *command],
                              cwd=str(ROOT), stdout=subprocess.PIPE, text=True, check=True, timeout=60,
                              env={**os.environ, "PYTHONIOENCODING": "utf-8"})
        self.pid = int(done.stdout)

    def poll(self) -> int | None:
        return int(self.code.read_text()) if self.code.is_file() else None

    def wait(self, timeout: float) -> int:
        _wait(lambda: self.poll() is not None, timeout, "a prévia terminar")
        return self.poll()

    def kill(self) -> None:
        subprocess.run(["taskkill", "/PID", str(self.pid), "/T", "/F"], capture_output=True)


def _long_render(doc: Path, out: Path, keep: Path) -> tuple[threading.Thread, dict]:
    box: dict = {}

    def run():
        t0 = time.monotonic()
        try:
            req = pipeline.Request(document=doc, profile="N6", out_dir=out, words=WORDS, edit=EDIT, cache=False,
                                   log=lambda m: print("    ", m))
            box["manifest"] = pipeline.render(req, KeepFrames(keep))
        except BaseException as e:            # reported by the main thread
            box["error"] = e
        box["seconds"] = time.monotonic() - t0
    th = threading.Thread(target=run, daemon=True)
    th.start()
    return th, box


def _run_with_previews(doc: Path, out: Path, keep: Path, frames: list[int]) -> dict:
    """The long render with one preview asked while each of its first pieces renders. Returns the
    history of the run, the manifest and the preview processes' results."""
    since = time.time_ns()
    th, box = _long_render(doc, out, keep)
    procs = []
    try:
        for k, frame in enumerate(frames):
            # piece k+1 of the long render is rendering (k boundaries passed): ask the preview now
            _wait(lambda: len(_long_starts(since)) >= k + 1 or "error" in box, 300, f"pedaço {k + 1} começar")
            assert "error" not in box, box.get("error")
            assert _boundaries(since) == k, f"o pedaço {k + 1} acabou antes de a prévia ser pedida"
            t_ask = time.monotonic()
            procs.append(Preview(doc, out, frame))
            _wait(_waiting_preview, 120, f"prévia N3 do quadro {frame} entrar na fila")
            ask_s = time.monotonic() - t_ask
            # the preview must be queued while the same piece still renders, else the test proves nothing
            assert _boundaries(since) == k, \
                f"a prévia levou {ask_s:.1f} s para entrar na fila e o pedaço {k + 1} já tinha acabado"
            print(f"   prévia do quadro {frame} na fila {ask_s:.1f} s depois de pedida, durante o pedaço {k + 1}")
        th.join(1800)
        assert not th.is_alive(), "o render longo não terminou"
        if "error" in box:
            raise box["error"]
        for p, frame in zip(procs, frames):
            assert p.wait(600) == 0, (out / f"n3-{frame}.log").read_text(encoding="utf-8", errors="replace")
    finally:
        for p in procs:
            if p.poll() is None:
                p.kill()
    return {"history": _history(since), "manifest": box["manifest"], "seconds": box["seconds"]}


def _long_starts(since: int) -> list[dict]:
    return [r for r in _history(since) if r["event"] == "start" and r.get("description", "").startswith(LONG_DESC)]


def _boundaries(since: int) -> int:
    """Piece boundaries the long render has passed: the end of one of its turns, or a `hold` line."""
    hist = _history(since)
    mine = {r["ticket"] for r in hist if r["event"] == "start" and r.get("description", "").startswith(LONG_DESC)}
    return sum(1 for r in hist if r["event"] in ("end", "hold") and r.get("ticket") in mine)


def _compare_frames(ref: Path, got: Path, label: str) -> None:
    names = sorted(p.name for p in ref.glob("f*.png"))
    assert names and names == sorted(p.name for p in got.glob("f*.png")), label
    worst = {"maxLevel": 0, "pixelShare": 0.0, "psnrDb": float("inf")}
    bad = []
    for name in names:
        c = images.compare(ref / name, got / name, R.PROFILES["N6"]["determinism"])
        if not c["ok"]:
            bad.append((name, c))
        worst = {"maxLevel": max(worst["maxLevel"], c["maxLevel"]),
                 "pixelShare": max(worst["pixelShare"], c["pixelShare"]),
                 "psnrDb": min(worst["psnrDb"], c["psnrDb"])}
    print(f"   {label}: {len(names)} quadros; pior diferença {worst['maxLevel']} nível(is), "
          f"{worst['pixelShare'] * 100:.2f}% dos pixels, PSNR {worst['psnrDb']:.1f} dB")
    assert not bad, bad[:3]


def test_preview_runs_between_pieces_and_the_delivery_resumes_with_the_same_frames(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "SESSION_MIN_WORK_FACTOR", 1.0)      # one Blender session per take: 3 pieces
    root = _out(tmp_path, "f35")
    doc = _write_doc(root)

    # reference: the same long render alone
    t0 = time.monotonic()
    th, box = _long_render(doc, root / "sozinho", root / "quadros-sozinho")
    th.join(1800)
    assert "manifest" in box, box.get("error")
    ref = box["manifest"]
    assert ref["blenderSessions"] == [["R1"], ["corredor"], ["R2"]]
    print(f"N6 sem prévias: {time.monotonic() - t0:.1f} s; sessões {ref['blenderSessions']}")

    # 1 and 3 (default cap): a preview asked during pieces 1 and 2 starts at the end of each piece
    run = _run_with_previews(doc, root / "com-previas", root / "quadros-com-previas", [20, 110])
    hist = run["history"]
    long_turns, previews = _turns(hist, LONG_DESC), _turns(hist, PREVIEW_DESC)
    assert len(long_turns) == 3 and len(previews) == 2
    for k, p in enumerate(previews):
        # after piece k+1 ended, before piece k+2 started: not at the end of the whole render
        assert long_turns[k]["endNs"] < p["t"] < p["endNs"] < long_turns[k + 1]["t"], k
        print(f"   prévia {k + 1}: esperou {p['waitS']:.1f} s; começou "
              f"{(p['t'] - long_turns[k]['endNs']) / 1e9:.2f} s depois do fim do pedaço {k + 1}; o render "
              f"ainda tinha {(long_turns[-1]['endNs'] - p['t']) / 1e9:.1f} s pela frente")
    assert [t["passed"] for t in long_turns] == [False, True, True]
    assert [t["pieces"]["cessions"] for t in long_turns] == [0, 0, 1]
    # the remaining time beside the ticket: the F0 forecast first, then frames left x measured s/frame
    assert long_turns[0]["estimateS"] == pytest.approx(261 * R.REGIME_SECONDS_PER_FRAME["eevee"]
                                                       + 3 * R.SESSION_OPEN_SECONDS["eevee"])
    for t in long_turns[1:]:
        assert t["estimateS"] > 0
    assert not [r for r in hist if r["event"] == "hold"]
    scheduler = _scheduler()
    assert scheduler.overlaps(hist, gpu_only=True) == []            # never two GPU jobs at once
    print(f"N6 com 2 prévias: {run['seconds']:.1f} s; esperas na fila {run['manifest']['queueWaits']}")

    # 2: same frames as the render without previews (tolerance: EEVEE)
    _compare_frames(root / "quadros-sozinho", root / "quadros-com-previas", "com prévias × sozinho")

    # 3 with cap 1: gives way at the first boundary, keeps its slots at the second, and ends
    monkeypatch.setenv("CLIPFORGE_QUEUE_MAX_SHORT_BYPASS", "1")
    run = _run_with_previews(doc, root / "teto", root / "quadros-teto", [30, 120])
    hist = run["history"]
    long_turns, previews = _turns(hist, LONG_DESC), _turns(hist, PREVIEW_DESC)
    (hold,) = [r for r in hist if r["event"] == "hold"]
    assert hold["cessions"] == 1 and hold["stage"] == "take corredor"
    assert len(long_turns) == 2                                      # pieces 2 and 3 in one kept turn
    assert long_turns[0]["endNs"] < previews[0]["t"] < previews[0]["endNs"] < long_turns[1]["t"]
    assert long_turns[1]["t"] < hold["t"] < long_turns[1]["endNs"] < previews[1]["t"]
    assert scheduler.overlaps(hist, gpu_only=True) == []
    print(f"N6 com teto 1: {run['seconds']:.1f} s; a segunda prévia esperou {previews[1]['waitS']:.1f} s "
          f"(o render manteve a vaga no pedaço 3)")
    _compare_frames(root / "quadros-sozinho", root / "quadros-teto", "teto × sozinho")

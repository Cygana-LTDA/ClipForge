"""Measured render times (render/timings.py): bands, median, fallback to F0's table, and what a bad
file costs (precision, never a render). Also the UTF-8 output of the render and boards commands."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from scene3d.render import pipeline, sessions, timings
from scene3d.render.timings import KEEP, Timings
from scene3d.validate import registry as R

from .test_render import EDIT, PILOT, _fake, _req, assets, needs_ffmpeg  # noqa: F401 (fixture)

SMALL = {"texture2k": 5.0, "triangles": 100_000}
HEAVY = {"texture2k": 60.0, "triangles": 3_400_000}
N6 = {"id": "N6", **{k: R.PROFILES["N6"][k] for k in ("engine", "samples", "threads", "width", "height")}}


def _frames(room, *seconds, **kw):
    return [{"room": room, "seconds": s, **kw} for s in seconds]


def test_first_run_uses_f0_and_the_next_the_median(tmp_path):
    t = Timings(tmp_path, N6, {"a": SMALL})
    f0 = R.SESSION_OPEN_SECONDS["eevee"] + 100 * R.REGIME_SECONDS_PER_FRAME["eevee"]
    assert t.session_seconds({"a": 100}) == pytest.approx(f0) and t.source({"a"}) == "tabela de medição"
    # the first frame compiles the shaders: it goes to the fixed cost, not to the time per frame
    t.record(_frames("a", 9.0, 0.5, 0.5, 0.5, 0.5), 15.0)
    again = Timings(tmp_path, N6, {"a": SMALL})
    assert again.frame_seconds("a") == 0.5 and again.source({"a"}) == "medida nesta máquina"
    assert again.session_seconds({"a": 100}) == pytest.approx((15.0 - 5 * 0.5) + 100 * 0.5)


def test_bands_and_profiles_do_not_mix(tmp_path):
    Timings(tmp_path, N6, {"a": SMALL}).record(_frames("a", 0.5, 0.5, 0.5), 4.0)
    assert Timings(tmp_path, N6, {"b": HEAVY}).source({"b"}) == "tabela de medição"
    assert Timings(tmp_path, {**N6, "samples": N6["samples"] * 2}, {"a": SMALL}).source({"a"}) == "tabela de medição"
    t = Timings(tmp_path, N6, {"a": SMALL, "b": HEAVY})
    assert t.source({"a", "b"}) == "medida e tabela de medição"
    # the bands end where the validator starts to warn, so the slow rooms have their own
    assert timings.key(N6, HEAVY).endswith("/tri3/tex3") and timings.key(N6, SMALL).endswith("/tri0/tex0")


def test_blackout_frames_and_old_rows_leave_the_median(tmp_path):
    t = Timings(tmp_path, N6, {"a": SMALL})
    t.record(_frames("a", 0.4, 0.4) + _frames("a", 0.0, 0.0, 0.0, blackout=True), 3.0)
    assert t.frame_seconds("a") == 0.4
    for _ in range(KEEP):
        t.record(_frames("a", 0.8, 0.8, 0.8), 3.0)
    assert t.frame_seconds("a") == 0.8
    assert len(t.rows[timings.key(N6, SMALL)]) == KEEP


@pytest.mark.parametrize("text", ["", "{", "[]", '{"schema":"outro","rows":{}}',
                                  '{"schema":"clipforge.scene3d-timings/1","rows":{"k":[{"frame":"x"}]}}'])
def test_a_broken_file_reads_as_empty_and_is_replaced(tmp_path, text):
    (tmp_path / timings.FILE).write_text(text, encoding="utf-8")
    t = Timings(tmp_path, N6, {"a": SMALL})
    assert t.source({"a"}) == "tabela de medição"
    t.record(_frames("a", 0.5, 0.5), 3.0)
    assert Timings(tmp_path, N6, {"a": SMALL}).frame_seconds("a") == 0.5


def test_no_cache_neither_reads_nor_writes(tmp_path):
    t = Timings(None, N6, {"a": SMALL})
    t.record(_frames("a", 0.5), 3.0)
    assert t.source({"a"}) == "tabela de medição" and not list(tmp_path.iterdir())


def test_a_slow_room_gets_a_session_of_its_own():
    chunks = [{"room": n, "take": n, "range": r} for n, r in (("A", [0, 45]), ("B", [45, 90]))]
    assert len(sessions.group_sessions(chunks, "eevee")) == 1
    assert len(sessions.group_sessions(chunks, "eevee", lambda room: 1.0)) == 2


@needs_ffmpeg
def test_the_render_command_learns_from_its_own_sessions(tmp_path, assets, monkeypatch):  # noqa: F811
    monkeypatch.setenv("CLIPFORGE_SCENE3D_CACHE", str(tmp_path / "cache"))
    log = []
    blender = _fake(monkeypatch)
    for i, frames in enumerate(([0, 5], [10, 20])):
        req = _req(assets, tmp_path, "N3", frames=frames)
        req.log = log.append
        pipeline.render(req, blender)
        assert (tmp_path / "cache" / timings.FILE).is_file(), i
    forecast = [m for m in log if "previsão" in m]
    assert "tabela de medição" in forecast[0] and "medida nesta máquina" in forecast[1]
    rows = json.loads((tmp_path / "cache" / timings.FILE).read_text(encoding="utf-8"))["rows"]
    assert [len(r) for r in rows.values()] == [2]


@pytest.mark.parametrize("module", ["scene3d.render", "scene3d.boards"])
def test_output_is_utf8_whatever_the_pipe_says(module, tmp_path):
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    doc = tmp_path / "não existe.json"
    r = subprocess.run([sys.executable, "-m", module, "--document", str(doc), "--profile", "N1", "--out", str(tmp_path)],
                       cwd=Path(__file__).resolve().parents[2], env=env, capture_output=True, timeout=60)
    assert r.returncode == 2
    assert "não" in (r.stdout + r.stderr).decode("utf-8")

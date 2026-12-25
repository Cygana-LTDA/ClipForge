"""scripts/measure_suites.py with a fake measurement: nothing is run."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import measure_suites  # noqa: E402

ROW = {"ramMiB": 900, "vramMiB": 0, "cpuPercent": 40, "seconds": 12.5, "exitCode": 0, "baselineCpuPercent": 3}


def _fake(ran, codes=None):
    def execute(cmd, log):
        suite, folder = cmd[-1], Path(cmd[cmd.index("--report") + 1])
        ran.append(suite)
        code = (codes or {}).get(suite, 0)
        (folder / f"{suite}.json").write_text(json.dumps({
            "seconds": 12.0, "tests": 2, "testSeconds": 3.0, "peakCommitMiB": 700, "peakWorkingSetMiB": 500,
            "peakProcesses": 3, "totalProcesses": 5, "processesByImage": {"python.exe": 2},
            "slowest": [{"test": "a::devagar|x", "seconds": 2.5}]}), encoding="utf-8")
        log.write_text("saida", encoding="utf-8")
        return code, {**ROW, "exitCode": code}
    return execute


def test_each_suite_runs_alone_under_measure_and_the_table_is_written(tmp_path, monkeypatch):
    monkeypatch.setattr(measure_suites.run_tests, "find_python", lambda: "py")
    ran: list[str] = []
    monkeypatch.setattr(measure_suites, "execute", _fake(ran, {"core": 1}))
    assert measure_suites.main(["scripts", "core", "--saida", str(tmp_path)]) == 1
    assert ran == ["scripts", "core"]                       # a failed suite does not stop the next ones
    text = (tmp_path / "medicoes.md").read_text(encoding="utf-8")
    assert "| `scripts` | 0 | 12.0 | 2 | 700 | 500 | 3 / 5 | 900 | 40 | 0 | 3 |" in text
    assert "| `core` | 1 |" in text and "| `api` | não medida |" in text
    assert "| 2.50 | `a::devagar/x` |" in text
    cmd = measure_suites.command("py", "core", tmp_path / "core", None)
    assert cmd[1:6] == [str(measure_suites.SCHEDULER), "--measure", "--hold-s", "900", "--"] and cmd[-1] == "core"


def test_a_measured_suite_is_not_measured_again_unless_asked(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(measure_suites.run_tests, "find_python", lambda: "py")
    ran: list[str] = []
    monkeypatch.setattr(measure_suites, "execute", _fake(ran))
    assert measure_suites.main(["scripts", "--saida", str(tmp_path)]) == 0
    assert measure_suites.main(["scripts", "--saida", str(tmp_path)]) == 0
    assert ran == ["scripts"]
    assert measure_suites.main(["scripts", "--saida", str(tmp_path), "--refazer"]) == 0
    assert ran == ["scripts", "scripts"]
    capsys.readouterr()
    assert measure_suites.main(["--plano", "--saida", str(tmp_path)]) == 0
    plan = capsys.readouterr().out
    assert "scripts: já medida" in plan and "--measure --hold-s 900 -- py" in plan and ran == ["scripts", "scripts"]
    assert measure_suites.main(["nada"]) == 2

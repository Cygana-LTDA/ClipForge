"""testrunner/reporting.py: the reports of --measure, what counts as a test that ran, and the last lines."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import common, reporting  # noqa: E402
import suite_map  # noqa: E402


def test_slowest_table_and_both_report_formats(tmp_path):
    junit = tmp_path / "r.xml"
    junit.write_text('<testsuites><testsuite><testcase classname="m" name="slow" time="3.0"/>'
                     '<testcase classname="m" name="fast" time="1.0"/></testsuite></testsuites>', encoding="utf-8")
    trx = tmp_path / "r.trx"
    trx.write_text('<TestRun xmlns="http://microsoft.com/schemas/VisualStudio/TeamTest/2010"><Results>'
                   '<UnitTestResult testName="C.T" duration="00:01:02.5000000"/></Results></TestRun>', encoding="utf-8")
    assert reporting.test_times(trx) == [("C.T", 62.5)]
    table = reporting.slowest_table(reporting.test_times(junit), limit=1)
    assert "2 teste(s), 4.0 s somados" in table and "75%" in table and "m::slow" in table and "fast" not in table


def test_what_ran_is_counted_without_the_skipped_and_the_empty_files(tmp_path):
    lines = tmp_path / "times.jsonl"
    node, py = suite_map.Step("node", "x"), suite_map.Step("pytest", "x")
    assert reporting.focused_count(node, lines) is None
    write = lambda *events: lines.write_text("".join(json.dumps(event) + "\n" for event in events), encoding="utf-8")
    empty = {"file": "C:\\a\\tests\\b.test.ts", "path": ["tests\\b.test.ts"], "seconds": 0.1}
    write(empty)
    assert reporting.focused_count(node, lines) == (0, 0)
    write(empty, {**empty, "path": ["grupo", "um"]}, {**empty, "path": ["dois"], "skipped": True})
    assert reporting.focused_count(node, lines) == (1, 1)
    write({"collected": ["a"]}, {"ended": "a", "seconds": 0}, {"ended": "b", "seconds": 0, "skipped": True})
    assert reporting.focused_count(py, lines) == (1, 1)


def test_the_last_line_tells_slow_from_broken(capsys):
    assert reporting.how_it_ended(common.TOO_SLOW) == "passou, mas acima do limite de tempo (código 7)"
    assert reporting.how_it_ended(1) == "FALHOU (código 1)"
    reporting.summarize({"core": 0, "api": 7, "scripts": 1}, {"core": [], "api": [], "scripts": []}, 0, False)
    assert "FALHARAM: scripts; passaram, mas acima do limite de tempo: api (core, api, scripts)" in capsys.readouterr().out
    reporting.summarize({"core": 0, "carousel": 0}, {"core": [], "carousel": []}, 0, False, nothing_ran=["carousel"])
    out = capsys.readouterr().out
    assert "NADA RODOU em carousel" in out and "INCOMPLETA" in out and "validação completa" not in out


def test_the_render_suites_never_enter_the_quick_level_and_it_says_so(monkeypatch, capsys):
    changed = ["animation/src/a.ts", "animation/render/lib/a.mjs", "backend/src/ClipForge.Api/Services/Animation/X.cs"]
    plan, _ = suite_map.plan_changed(changed)
    assert plan and not suite_map.RENDER_SUITES & set(plan)
    assert suite_map.render_suites_of(changed) == ["animation-golden", "animation-transitions", "animation-integration", "animation-e2e"]
    assert suite_map.render_suites_of(["animation/README.md", "scene3d/a.py"]) == []
    reporting.summarize({"animation": 0}, {"animation": []}, 0, True, touched=["animation-golden"])
    out = capsys.readouterr().out
    assert "só o --full roda: animation-golden, animation-transitions, animation-integration, animation-e2e" in out
    assert "O que mudou passa por animation-golden" in out

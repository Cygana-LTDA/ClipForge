"""A take whose colour differs from the others comes with the numbers that would bring it closer (qc.match_takes), as a suggestion."""
import runpy
from types import SimpleNamespace

import numpy as np
import pytest

import qc
import review

TAKES = [{"id": name, "out": i * 0.5, "end": (i + 1) * 0.5} for i, name in enumerate("ABC")]


def flagged(**flags) -> list[dict]:
    return [{"id": t["id"], "luma": 60.0 if t["id"] in flags else 110.0, "saturation": 0.3, "flags": flags.get(t["id"], [])} for t in TAKES]


@pytest.fixture
def video(monkeypatch):
    """Three takes of the same place; B was recorded darker."""
    yy, xx = np.mgrid[0:96, 0:54]
    scene = np.stack([60 + yy, 50 + xx * 2, 150 - yy // 2], -1).astype(float)
    scene[20:40, 10:30] = [215, 210, 200]
    takes = {i: (scene * (0.6 if 15 <= i < 30 else 1)).astype(np.uint8) for i in range(45)}
    monkeypatch.setattr(qc, "decode_frames", lambda path, wanted: np.stack([takes[i] for i in wanted]))


def test_the_dark_take_gets_the_numbers_that_bring_it_closer(video, color_program, tmp_path):
    stats = flagged(B=[f"luma -50 {qc.AGAINST_MEDIAN}"])
    qc.match_takes(tmp_path / "v.mp4", TAKES, 30, stats)
    assert [("match" in s) for s in stats] == [False, True, False]
    found = stats[1]["match"]
    assert found["reference"] in "AC" and found["comparable"] and found["controls"]["exposure"] > 0
    assert found["after"] < found["before"] / 2
    said = qc.match_text(found)
    assert "exposure" in said and "é só sugestão, nada foi mudado" in said


def test_a_video_whose_takes_agree_asks_for_nothing(video, monkeypatch, tmp_path):
    import adcolor
    monkeypatch.setattr(adcolor, "match", lambda *a: pytest.fail("nobody asked for a comparison"))
    stats = flagged(B=["pretos estourados 3.0%"])           # wrong by itself, not different from the others
    qc.match_takes(tmp_path / "v.mp4", TAKES, 30, stats)
    assert not any("match" in s for s in stats)


def test_without_the_program_the_review_goes_on_and_says_why(video, tmp_path):
    stats = flagged(B=[f"luma -50 {qc.AGAINST_MEDIAN}"])
    qc.match_takes(tmp_path / "v.mp4", TAKES, 30, stats)
    assert "sem sugestão de ajuste" in qc.match_text(stats[1]["match"]) and "CLIPFORGE_COLOR_PROGRAM" in stats[1]["match"]["error"]


def test_the_review_of_an_old_ad_does_not_make_the_program(video, monkeypatch, tmp_path, capsys):
    import adcolor
    monkeypatch.delenv(adcolor.PROGRAM_ENV)
    monkeypatch.setattr(adcolor, "PROGRAM_DIR", tmp_path / "color")
    monkeypatch.setattr(adcolor, "_make_program", lambda ident: pytest.fail("the review made the program"))
    monkeypatch.setattr(review.qc, "color_report", lambda *a: {"takes": flagged(B=[f"luma -50 {qc.AGAINST_MEDIAN}"], C=[f"luma -50 {qc.AGAINST_MEDIAN}"])})
    ed = SimpleNamespace(takes=[], fps=30)
    (tmp_path / "base.mp4").touch()
    report = {"warnings": []}
    review.check_color(ed, tmp_path, tmp_path / "v.mp4", {"takes": TAKES}, report)
    assert not any("match" in t for t in report["color"]["takes"])
    said, = [w for w in report["warnings"] if "programa de cor" in w]
    assert said.startswith("cor dos trechos B, C: sem sugestão de ajuste, porque o programa de cor ainda não está pronto nesta máquina. ")
    assert f'com python "{adcolor.__file__}" e repita a revisão.' in said and "\n" not in said
    # and the command it gives has the program ready, or says in one message why not
    monkeypatch.setenv(adcolor.PROGRAM_ENV, __file__)
    runpy.run_path(adcolor.__file__, run_name="__main__")
    assert capsys.readouterr().out.splitlines()[-1] == f"programa de cor pronto: {__file__}"
    monkeypatch.setenv(adcolor.PROGRAM_ENV, "nada.dll")
    with pytest.raises(SystemExit, match="nada.dll, que não existe"):
        runpy.run_path(adcolor.__file__, run_name="__main__")


def test_takes_that_cannot_be_compared_say_so():
    said = qc.match_text({"reference": "A", "controls": {}, "comparable": False, "notes": ["Marque a mesma coisa nas duas tomadas."]})
    assert said == "comparado com A: Marque a mesma coisa nas duas tomadas."

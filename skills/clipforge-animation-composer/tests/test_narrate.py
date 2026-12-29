"""`narrate` against a fake API: the requests of an old narrative.json, and what is shown while the voice is made."""
import itertools
import json
from pathlib import Path

import pytest

import composer
import narration_wait
import narrate_fake

FIXTURES = Path(__file__).parent / "fixtures"


def narrate(fake, narrative, out, *more):
    return composer.main(["narrate", str(narrative), "--out", str(out), "--api", fake.base, "--scratch-approve", "--poll", "0", *more])


def test_an_old_narrative_sends_the_same_requests_byte_for_byte(tmp_path, fake, monkeypatch):
    """narrative-before.requests.json was written by the composer.py of before `paragraphs`, with these ids."""
    ids = itertools.count(1)
    monkeypatch.setattr(composer, "uid", lambda: f"00000000-0000-4000-8000-{next(ids):012d}")
    narrate_fake.answer(fake)
    assert narrate(fake, FIXTURES / "narrative-before.json", tmp_path) == 0
    assert narrate_fake.sent(fake) == json.loads((FIXTURES / "narrative-before.requests.json").read_text(encoding="utf-8"))


def test_resuming_asks_for_no_approval_and_sends_none(tmp_path, fake):
    narrate_fake.answer(fake)
    assert composer.main(["narrate", str(FIXTURES / "narrative-before.json"), "--out", str(tmp_path), "--api", fake.base, "--poll", "0",
                          "--resume", narrate_fake.PROJECT]) == 0
    assert [path for path, _ in narrate_fake.sent(fake)] == ["/api/animation/projects", "/api/animation/projects/animation-1/package"]


def test_paragraphs_and_pauses_of_the_file_reach_the_script(tmp_path, fake):
    data = json.loads((FIXTURES / "narrative-before.json").read_text(encoding="utf-8"))
    first = data["scenes"][0]
    del first["narration"]
    first["paragraphs"] = [{"text": "Você nunca viu o Sol de agora. Nunca mesmo!", "pauseAfterMilliseconds": 900}]
    path = tmp_path / "n.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    narrate_fake.answer(fake)
    assert narrate(fake, path, tmp_path / "o") == 0
    sections = narrate_fake.body(fake, "/script/imports/apply")["document"]["sections"]
    assert [(p["text"], p["pauseAfterMilliseconds"]) for p in sections[0]["paragraphs"]] == [("Você nunca viu o Sol de agora. Nunca mesmo!", 900)]
    assert len(sections[1]["paragraphs"]) == 3 and {p["pauseAfterMilliseconds"] for p in sections[1]["paragraphs"]} == {0}


def test_the_wait_says_what_is_running_and_why_it_is_queued(tmp_path, fake, capsys):
    transcribing = {"jobs": [{"id": "job-1", "status": "completed"}],
                    "currentRevision": {"id": "narration-1", "transcript": {"status": "queued", "jobId": "job-2"}}}
    narrate_fake.answer(fake, states=[{"jobs": [{"id": "job-1", "status": "queued"}], "currentRevision": None}, transcribing])
    jobs = {"job-1": {"id": "job-1", "status": "queued", "waitReason": "Esperando outro trabalho terminar no computador."},
            "job-2": {"id": "job-2", "status": "running", "stage": "Transcrevendo", "progress": 40}}
    for name, job in jobs.items():
        fake.routes[("GET", f"/api/jobs/{name}")] = lambda p, b, job=job: (200, job)
    assert narrate(fake, FIXTURES / "narrative-before.json", tmp_path) == 0
    shown = capsys.readouterr()
    assert "voz na fila: Esperando outro trabalho terminar no computador." in shown.err
    assert "transcrição rodando: Transcrevendo 40%" in shown.err
    # Only «Oi.» was heard: the stretches are pointed out now, not at the end by `align`.
    assert "ATENÇÃO: 6 de 6 trechos" in shown.out
    assert len(json.loads((tmp_path / "speech-check.json").read_text(encoding="utf-8"))) == 6


def test_a_voice_that_failed_ends_the_wait_with_its_reason(tmp_path, fake, capsys):
    narrate_fake.answer(fake, states=[{"jobs": [{"id": "job-1", "status": "failed", "errorMessage": "sem memória"}], "currentRevision": None}])
    assert narrate(fake, FIXTURES / "narrative-before.json", tmp_path) == 2
    assert "voz failed: sem memória" in capsys.readouterr().err


def test_the_first_reading_of_the_voices_shows_what_is_missing(fake, capsys):
    answers = [[{"id": "voxcpm2-design", "checking": True, "voices": []}], narrate_fake.CATALOG]
    fake.routes[("GET", "/api/narration-models")] = lambda p, b: (200, answers.pop(0))
    assert narration_wait.voice_catalog(composer.Api(fake.base), sleep=lambda s: None) == narrate_fake.CATALOG
    assert "faltam voxcpm2-design" in capsys.readouterr().err
    assert all(call[1].endswith("?wait=false") for call in fake.calls)


def test_a_queued_render_shows_the_reason_the_api_gives(fake, capsys):
    states = [{"job": {"id": "r", "status": "queued", "waitReason": "Esperando a vez no computador: há 1 trabalho na frente."}},
              {"job": {"id": "r", "status": "completed", "progress": 100}}]
    fake.routes[("GET", "/api/animation/renders/r/wait")] = lambda p, b: (200, states.pop(0))
    composer.wait_job(composer.Api(fake.base), {"job": {"id": "r", "status": "queued"}}, 60)
    assert "na fila: Esperando a vez no computador: há 1 trabalho na frente." in capsys.readouterr().err


@pytest.mark.parametrize("audio, expected", [
    ({"sources": ["narration", "music-ducked"], "normalization": "linear", "inputIntegratedLufs": -21.5, "inputTruePeakDb": -3.21,
      "outputIntegratedLufs": -14.1, "outputTruePeakDb": -1.3},
     "áudio: narration, music-ducked; ajuste linear; volume -21.5 LUFS → -14.1 LUFS; pico -3.2 dBTP → -1.3 dBTP"),
    ({"sources": ["sonify"], "normalization": "none", "inputIntegratedLufs": None, "inputTruePeakDb": None, "outputIntegratedLufs": None,
      "outputTruePeakDb": None}, "áudio: sonify; ajuste none; volume ? → ?; pico ? → ?")])
def test_the_audio_report_is_one_readable_line(audio, expected):
    assert narration_wait.audio_line(audio) == expected

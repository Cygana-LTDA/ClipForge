"""Whoever calls the Whisper queue says how much it will hear: a long batch used to enter the machine queue with the
median of the last transcriptions, that is, as a short job (docs/index.html#agendador-regras)."""
import json

import pytest

import scheduler
import whisper_lock


@pytest.fixture()
def declared(tmp_path, monkeypatch):
    """The estimate in the sidecar of the turn, read from inside the wrapped command."""
    seen = []

    def call(cmd, env):
        queue = scheduler.scheduler_dir() / "queue"
        seen.append(json.loads((queue / env[scheduler.HELD_ENV].replace(".ticket", ".job.json")).read_text("utf-8"))["remainingS"])
        return 0
    monkeypatch.setattr(whisper_lock.subprocess, "call", call)

    def run(*options):
        assert whisper_lock.main(["--lock-dir", str(tmp_path / "w"), "--poll", "0.01", *options, "--", "python"]) == 0
        return seen[-1]
    return run


def test_the_batch_is_declared_and_without_it_the_median_stays(declared):
    history = scheduler.scheduler_dir() / "history.jsonl"
    history.write_text(json.dumps({"event": "end", "kind": "whisper-script", "durationS": 5.0}) + "\n", encoding="utf-8")
    assert declared() == 5.0
    assert declared("--audios", "40") == whisper_lock.batch_seconds(40) > 150
    assert declared("--media-seconds", "1800") == whisper_lock.batch_seconds(None, 1800) > 300


def test_short_audios_cost_a_window_each_and_long_ones_their_length():
    together = whisper_lock.batch_seconds(1, 25.0)
    assert whisper_lock.batch_seconds(10, 25.0) > 2 * together       # ten takes of 2.5 s are ten windows, not one
    assert whisper_lock.batch_seconds(1, 600.0) > 5 * together
    assert whisper_lock.batch_seconds(9, 133.0) == pytest.approx(80.8, rel=0.1)              # the measured run
    assert whisper_lock.batch_seconds(10, model="small") < whisper_lock.batch_seconds(10)
    assert whisper_lock.batch_seconds() is None                      # nothing known: the caller gets the median


@pytest.mark.parametrize("options", [("--audios", "-1"), ("--media-seconds", "nan"), ("--media-seconds", "inf")])
def test_an_invalid_batch_is_refused_before_the_queue(options, tmp_path, capsys):
    with pytest.raises(SystemExit) as error:
        whisper_lock.main(["--lock-dir", str(tmp_path / "w"), *options, "--", "python"])
    assert error.value.code == 2 and "lote inválido" in capsys.readouterr().err
    assert not (tmp_path / "w").exists()


def test_the_turn_for_scripts_takes_the_estimate_too(tmp_path):
    with whisper_lock.fifo_turn(tmp_path / "queue", "ingest.py pasta", poll=0.01, estimate_s=120.0):
        (job,) = scheduler.live_jobs(scheduler.scheduler_dir() / "queue")
        assert job.estimate_s == 120.0

"""The class of a job inside the order of the machine queue (docs/index.html#agendador-regras). No process, no wait."""
import json
from pathlib import Path

import pytest

import jobqueue
import scheduler

STEP, AGING = scheduler.CLASS_STEP_S, scheduler.AGING_S


def _job(n, job_class=None, seconds=30.0, waited=0.0, prio="long", state="waiting"):
    """A ticket of this client, or, without a class, of the API or of an older copy: the plain seconds."""
    info = {"state": state, "estimateS": seconds}
    if job_class:
        info |= {"estimateS": scheduler.order_seconds(job_class, seconds, waited), "remainingS": seconds, "jobClass": job_class}
    return scheduler.Job(jobqueue.parse_ticket(Path(f"{n:020d}-1-{prio}-{n:020d}-0.ticket")), info)


def _order(jobs):
    return [j.ticket.seniority_ns for j in sorted(jobs.values(), key=lambda j: scheduler.machine_key(j, False))]


def test_the_order_is_preview_screen_class_time_and_arrival():
    jobs = {n: job for n, job in enumerate([
        _job(1, 4, 5.0), _job(2, 3, 5.0), _job(3, 2, None), _job(4, 2, 900.0), _job(5, 2, 20.0), _job(6, 2, 20.0),
        _job(7, 1, 50.0), _job(8, seconds=600.0), _job(9, 2, 100.0, prio="short")])}
    assert _order(jobs) == [9, 8, 7, 5, 6, 4, 3, 2, 1]


def test_who_waits_goes_up_a_class_at_each_period_and_then_ahead_of_all():
    fresh = _job(9, 1, 5.0)
    levels = [scheduler.machine_key(_job(1, 4, 700.0, waited), False)[1] // STEP for waited in (0, AGING - 1, AGING, 2 * AGING, 3 * AGING)]
    assert levels == [4, 4, 3, 2, 1]
    last = _job(1, 4, 700.0, 4 * AGING)
    assert scheduler.machine_key(last, False) < scheduler.machine_key(fresh, False)
    assert scheduler.machine_key(_job(8, seconds=600.0), False) < scheduler.machine_key(last, False)      # the screen first
    assert _order({1: _job(1, 1, 60.0, AGING), 2: _job(2, 3, 5.0, 3 * AGING)}) == [1, 2]                   # by arrival


@pytest.mark.parametrize("env, declared, seconds, expected", [
    (None, None, 30.0, 2), (None, 1, 30.0, 1), (None, 4, 30.0, 4), ("entrega", 4, 30.0, 2), ("Pesquisa", 1, 30.0, 4),
    ("vídeo", None, 30.0, 3), ("1", None, 60.0, 1), ("teste", None, 61.0, 2), ("teste", None, None, 2), ("pesqisa", None, 5.0, 2),
])
def test_the_environment_wins_and_a_short_test_has_to_be_short(monkeypatch, capfd, env, declared, seconds, expected):
    if env:
        monkeypatch.setenv(scheduler.CLASS_ENV, env)
    assert scheduler.class_of(declared, seconds) == expected
    assert ("desconhecida" in capfd.readouterr().err) is (env == "pesqisa")


def test_the_seconds_shown_are_the_real_ones():
    assert _job(1, 4, 90.0).estimate_s == 90.0 and _job(1, 4, None).estimate_s is None
    assert _job(1, seconds=90.0).estimate_s == 90.0                                     # the API and older copies
    assert _job(1, seconds=scheduler.API_UNKNOWN_S).estimate_s is None
    assert scheduler.class_text(_job(1, 4, 90.0)) == "classe pesquisa ou medição"
    assert scheduler.class_text(_job(1, 4, 90.0, AGING)).endswith("subiu pela espera") and scheduler.class_text(_job(1)) == ""


def test_the_owner_writes_the_new_place_while_it_waits(monkeypatch):
    """With a clock of its own: every look is 5 minutes after the last. Another job holds the only slot until the fourth."""
    queue, clock, seen = scheduler.scheduler_dir() / "queue", [0.0], []
    holder = scheduler.machine_turn("whisper-script", "ocupa", poll=0, estimate_s=5)
    monkeypatch.setattr(scheduler, "_current_turn", lambda _: None)

    def sleep(_):
        info = next(i for p in queue.glob("*.job.json") if (i := json.loads(p.read_text("utf-8")))["description"] == "espera")
        seen.append((info["estimateS"], info["remainingS"], info["jobClass"]))
        clock[0] += AGING / 2
        if len(seen) == 4:
            holder.__exit__(None, None, None)
    monkeypatch.setattr(scheduler.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(scheduler.time, "sleep", sleep)
    holder.__enter__()
    with scheduler.machine_turn("whisper-script", "espera", poll=0, estimate_s=40, job_class=4, priority=scheduler.SHORT) as turn:
        assert turn.priority == scheduler.LONG                      # research has no preview: that group is above the classes
    assert seen == [(4 * STEP + 40, 40, 4)] * 2 + [(3 * STEP + 40, 40, 4)] * 2
    start = [r for r in scheduler.read_history() if r["event"] == "start"][-1]
    assert (start["jobClass"], start["estimateS"]) == (4, 40)


def test_the_class_of_a_command_line_reaches_the_children(monkeypatch):
    monkeypatch.setenv(scheduler.CLASS_ENV, "")
    with pytest.raises(SystemExit):
        scheduler.main(["--status", "--class", "urgente"])
    scheduler.declare_class(None, "pesquisa")
    assert scheduler.os.environ[scheduler.CLASS_ENV] == "pesquisa"

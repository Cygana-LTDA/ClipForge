"""Machine scheduler (scheduler.py, F1.5, docs/index.html#agendador-regras): machine.json, the table of
declarations, admission, order, the starvation guard, measurement injection and the heavy-measure
lock, without processes. The order and admission cases come from tests/fixtures/scheduler/, shared
with the C# client of the API (ClipForge.Api.Tests.MachineSchedulerFixtureTests)."""
import json
import os
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest

import jobqueue
import machine_usage
import scheduler
from machine_usage import Usage

FIXTURES = Path(__file__).resolve().parent / "fixtures" / "scheduler"


def _load(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


def _profile(doc, logical=12):
    return scheduler.MachineProfile() if doc is None else scheduler.parse_profile(doc, logical)


def _need(d):
    return scheduler.Need(d["cpuSlots"], d["gpu"], d["ramMiB"], d["vramMiB"], d["cpuPercent"], d["wholeMachine"],
                          d["render"])


# --------------------------------------------------------------------------- machine.json

@pytest.mark.parametrize("case", _load("profiles.json")["profiles"], ids=lambda c: c["name"])
def test_machine_profile_fixture(case):
    logical = _load("profiles.json")["logical"]
    if case["valid"]:
        p = scheduler.parse_profile(case["document"], logical)
        e = case["expect"]
        assert (p.cpu_slots, p.cpu_limit, p.ram_limit, p.vram_limit, p.gpu_name_hint, p.long_job_priority) == \
               (e["cpuSlots"], e["cpuPercent"], e["ramPercent"], e["vramPercent"], e["gpuNameHint"], e["longJobPriority"])
    else:
        with pytest.raises(scheduler.ProfileError, match=case["errorContains"]):
            scheduler.parse_profile(case["document"], logical)


def test_without_machine_json_the_safe_default_runs_one_job_at_a_time(tmp_path):
    p = scheduler.load_profile(tmp_path)
    assert (p.cpu_slots, p.cpu_limit, p.ram_limit, p.vram_limit, p.source) == (1, 85, 85, 85, None)
    assert "padrão seguro" in p.describe()


def test_an_invalid_machine_json_is_an_error_never_a_default(tmp_path):
    (tmp_path / "machine.json").write_text("{not json", encoding="utf-8")
    with pytest.raises(scheduler.ProfileError, match="JSON inválido"):
        scheduler.load_profile(tmp_path)
    (tmp_path / "machine.json").write_text('{"schema": "clipforge.machine-profile", "version": 1, "cpuSlots": 99}',
                                           encoding="utf-8")
    with pytest.raises(scheduler.ProfileError, match="cpuSlots"):
        scheduler.load_profile(tmp_path, logical=12)


def test_a_machine_json_written_by_powershell_with_a_bom_is_read(tmp_path):
    (tmp_path / "machine.json").write_bytes(b"\xef\xbb\xbf" + json.dumps(
        {"schema": "clipforge.machine-profile", "version": 1, "cpuSlots": 2}).encode())
    assert scheduler.load_profile(tmp_path, logical=12).cpu_slots == 2


# --------------------------------------------------------------------------- declarations

def test_needs_fixture():
    data = _load("profiles.json")
    table = scheduler.parse_table(data["table"])
    for case in data["needs"]:
        profile = scheduler.MachineProfile(cpu_slots=case["cpuSlots"])
        got = scheduler.resolve_need(case["kind"], profile, table).to_json()
        assert got == case["expect"], case


def test_staged_needs_fixture():
    """v2 `stages` (shared with the C# client): the turn's stage label, first word, picks the entry."""
    data = _load("profiles.json")
    table = scheduler.parse_table(data["stagedTable"])
    for case in data["stagedNeeds"]:
        profile = scheduler.MachineProfile(cpu_slots=case["cpuSlots"])
        got = scheduler.resolve_need(case["kind"], profile, table, stage=case["stage"]).to_json()
        assert got == case["expect"], case


def test_a_v1_table_is_still_read_and_refuses_stages():
    v1 = _load("profiles.json")["table"]
    assert v1["version"] == 1 and scheduler.parse_table(v1)
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 1, "vramMiB": 0, "stages": {"frames": {"cpuPercent": 5}}}
    with pytest.raises(scheduler.TableError, match="stages"):
        scheduler.parse_table({"schema": "clipforge.job-resources", "version": 1, "jobs": {"x": row}})
    assert scheduler.parse_table({"schema": "clipforge.job-resources", "version": 2, "jobs": {"x": row}})
    for version in (3, 0, True, "2"):
        with pytest.raises(scheduler.TableError):
            scheduler.parse_table({"schema": "clipforge.job-resources", "version": version, "jobs": {"x": row}})


@pytest.mark.parametrize("stages", [
    {}, [], {"Frames": {"cpuPercent": 5}}, {"frames": {}}, {"frames": {"source": "só texto"}},
    {"frames": {"cpuPercent": 101}}, {"frames": {"ramMiB": -1}}, {"frames": {"vramMiB": None}},
    {"frames": {"cpuPercent": 5, "gpu": True}}, {"frames": {"cpuPercent": 5, "source": 3}}, {"frames": 5},
])
def test_stage_entries_are_validated(stages):
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 1, "vramMiB": 0, "stages": stages}
    with pytest.raises(scheduler.TableError):
        scheduler.parse_table({"schema": "clipforge.job-resources", "version": 2, "jobs": {"x": row}})


def test_a_job_declares_its_own_peaks_over_the_row():
    """`declare` (the Cenário 3D's room budget) replaces only RAM and VRAM; the slots, the GPU and the CPU stay
    the row's, and rule 6 still applies to a row without its peaks. Invalid values are refused, not repaired."""
    table = scheduler.parse_table(_load("profiles.json")["table"])
    two = scheduler.MachineProfile(cpu_slots=2)
    got = scheduler.resolve_need("measured-gpu", two, table, declare={"ramMiB": 900, "vramMiB": 1500})
    assert got.to_json() == {"cpuSlots": 1, "gpu": True, "ramMiB": 900, "vramMiB": 1500, "cpuPercent": 21,
                             "wholeMachine": False, "render": False}
    assert scheduler.resolve_need("measured-gpu", two, table, declare={"vramMiB": 1500}).ram_mib == 9700
    assert scheduler.resolve_need("not-in-the-table", two, table, declare={"ramMiB": 1, "vramMiB": 1}).whole
    for bad in ({}, {"ramMiB": -1}, {"ramMiB": float("nan")}, {"cpuPercent": 5}, {"ramMiB": True}, [1]):
        with pytest.raises(ValueError):
            scheduler.resolve_need("measured-gpu", two, table, declare=bad)


def test_the_versioned_table_is_valid_and_only_the_listed_rows_are_unmeasured():
    table = scheduler.load_table()
    two = scheduler.MachineProfile(cpu_slots=2)
    # Since 18/12/2026 no row waits for a measurement: a `todo` would put the row back to the whole machine
    # (rule 6, still covered by the `unmeasured` row of the profiles.json fixture).
    assert [kind for kind, row in table.items() if row.get("todo")] == []
    # Without its RAM or VRAM peak a row is the whole machine: every row is measured (the suites since 22/12/2026).
    assert [kind for kind, row in table.items() if row.get("ramMiB") is None or row.get("vramMiB") is None] == []
    # A test run takes one CPU slot and declares its suite's peaks, so a small suite fits beside a render; the row
    # is the worst suite, for a run whose stage names none.
    row = table["test-suite"]
    for key in ("ramMiB", "vramMiB", "cpuPercent"):
        assert row[key] == max(s[key] for s in row["stages"].values()), key
    core = scheduler.resolve_need("test-suite", two, table, stage="core focada")
    assert (core.cpu_slots, core.gpu, core.ram_mib, core.whole) == (1, False, row["stages"]["core"]["ramMiB"], False)
    assert scheduler.resolve_need("test-suite", two, table, stage="--full").ram_mib == row["ramMiB"]
    # Measured with scheduler.py --measure on the desktop, quiet machine, measurement lock held (18/12/2026):
    # one CPU slot each, no GPU slot (the build encodes with libx264; its Chrome's VRAM is declared instead).
    # whisper-script: faster-whisper medium int8 on the CPU (revision 08e178d4 of Systran/faster-whisper-medium).
    for kind, ram, vram, cpu, render in (("vertical-ad-render", 1643, 614, 86, True), ("whisper-api", 1050, 0, 84, False),
                                         ("whisper-script", 1586, 0, 44, False), ("api-ffmpeg-render", 1830, 200, 32, True),
                                         ("pixelstudio-final", 840, 0, 36, True)):
        need = scheduler.resolve_need(kind, two, table)
        assert need.to_json() == {"cpuSlots": 1, "gpu": False, "ramMiB": ram, "vramMiB": vram, "cpuPercent": cpu,
                                  "wholeMachine": False, "render": render}, kind
    # The Blender rows carry the F0 numbers (benchmarks.md) at the approved per-room budget.
    for kind, vram in (("blender-preview", 4915), ("blender-cycles", 4400)):
        assert not table[kind].get("todo"), kind
        need = scheduler.resolve_need(kind, two, table)
        assert (need.cpu_slots, need.gpu, need.vram_mib, need.whole) == (1, True, vram, False), kind
    # The build's turns declare their stage (measured 18 and 19/12/2026): base and compose fill the CPU, frames
    # does not, so a preview fits beside the build's frames.
    stage = {s: scheduler.resolve_need("vertical-ad-render", two, table, stage=s) for s in ("base", "frames", "compose")}
    assert (stage["base"].cpu_percent, stage["base"].ram_mib) == (86, 1439)
    matte = scheduler.resolve_need("matte", two, table)                              # RVM on the CPU, 18/12/2026
    assert (matte.cpu_slots, matte.gpu, matte.ram_mib, matte.vram_mib, matte.cpu_percent, matte.whole) \
        == (1, False, 2714, 151, 89, False)
    assert (stage["frames"].cpu_percent, stage["frames"].ram_mib, stage["frames"].vram_mib) == (15, 1643, 614)
    assert (stage["compose"].cpu_percent, stage["compose"].ram_mib) == (85, 1254)
    row = table["vertical-ad-render"]
    assert row["ramMiB"] == max(s["ramMiB"] for s in row["stages"].values())       # the row is the worst stage
    assert row["cpuPercent"] == max(s["cpuPercent"] for s in row["stages"].values())
    anim = scheduler.resolve_need("animation-render", two, table)
    assert anim.cpu_slots == 2 and anim.gpu and anim.vram_mib == 3482
    voice = scheduler.resolve_need("narration-gpu", two, table)
    assert (voice.cpu_slots, voice.gpu, voice.vram_mib) == (1, True, 9452) and not voice.whole


@pytest.mark.parametrize("bad", [
    {"cpuSlots": 0, "gpu": False, "ramMiB": 1, "vramMiB": 0},
    {"cpuSlots": 1, "gpu": "no", "ramMiB": 1, "vramMiB": 0},
    {"cpuSlots": 1, "gpu": False, "ramMiB": -1, "vramMiB": 0},
    {"cpuSlots": 1, "gpu": False, "ramMiB": 1, "vramMiB": 0, "extra": 1},
    {"cpuSlots": 1, "gpu": False, "ramMiB": 1, "vramMiB": 0, "estimate": {"minutes": 2}},
])
def test_table_rows_are_validated(bad):
    with pytest.raises(scheduler.TableError):
        scheduler.parse_table({"schema": "clipforge.job-resources", "version": 1, "jobs": {"x": bad}})


def test_threads_are_fixed_by_profile_never_by_load():
    table = scheduler.parse_table(_load("profiles.json")["table"])
    assert scheduler.job_threads("all-cpu", scheduler.MachineProfile(cpu_slots=2), 12, table) == 5
    assert scheduler.job_threads("measured-cpu", scheduler.MachineProfile(cpu_slots=2), 12, table) == 6
    assert scheduler.job_threads("measured-cpu", scheduler.MachineProfile(cpu_slots=1), 12, table) == 12
    assert scheduler.estimate_seconds("two-slots", {"frames": 60}, table) == 30
    assert scheduler.estimate_seconds("measured-cpu", {"frames": 60}, table) is None


# --------------------------------------------------------------------------- admission and order

@pytest.mark.parametrize("case", _load("admission.json")["cases"], ids=lambda c: c["name"])
def test_admission_fixture(case):
    profile = _profile(case["profile"], _load("admission.json")["logical"])
    fits, reasons = scheduler.admission(_need(case["need"]), [_need(r) for r in case["running"]],
                                        Usage.from_json(case["usage"]), profile)
    assert fits == case["expect"]["fits"], reasons
    assert len(reasons) == len(case["expect"]["reasonsContain"])
    for got, want in zip(reasons, case["expect"]["reasonsContain"]):
        assert want in got, got


def _job(entry):
    info = {"schema": scheduler.TICKET_SCHEMA, "version": 1, "state": entry["state"], "estimateS": entry["estimateS"],
            "source": entry.get("source", "python")}
    return scheduler.Job(jobqueue.parse_ticket(Path(entry["name"])), info)


@pytest.mark.parametrize("case", _load("order.json")["cases"], ids=lambda c: c["name"])
def test_order_fixture(case):
    jobs = [_job(t) for t in case["tickets"]]
    waiting = [j for j in jobs if j.state != "running"]
    assert [j.name for j in sorted(waiting, key=lambda j: scheduler.machine_key(j, case["fifo"]))] == case["expectOrder"]
    me = next(j for j in jobs if j.name == case["me"])
    assert [j.name for j in scheduler.ahead_waiting(me, jobs, case["fifo"])] == case["expectAhead"]


def test_a_ticket_without_a_readable_sidecar_counts_as_a_waiting_whole_machine_job():
    job = scheduler.Job(jobqueue.parse_ticket(Path(f"{1:020d}-1-long-{1:020d}-0.ticket")), None)
    profile = scheduler.MachineProfile(cpu_slots=3)
    assert job.state == "waiting" and job.estimate_s is None
    need = job.need(profile)
    assert need.whole and need.cpu_slots == 3 and need.gpu


def test_the_starvation_guard_marks_a_pass_and_clears_when_nobody_older_waits(tmp_path):
    def job(sen, state="waiting", prio="long"):
        return scheduler.Job(jobqueue.parse_ticket(Path(f"{sen:020d}-1-{prio}-{sen:020d}-0.ticket")), {"state": state})

    def counts():
        return jobqueue.bypass_count(tmp_path / "queue"), scheduler.beside_count(tmp_path)
    older, me, younger, preview = job(1), job(5), job(9), job(5, prio="short")
    scheduler._note_acquired(tmp_path, preview, [older, preview, younger])
    assert counts() == (1, 0)
    scheduler._note_acquired(tmp_path, me, [older, me, younger])                # by class or by time: the older goes up
    assert counts() == (1, 0)
    scheduler._note_acquired(tmp_path, me, [job(1, "running"), me, younger])    # a running job is not passed
    assert counts() == (0, 0)
    scheduler._note_acquired(tmp_path, me, [me, younger], beside=True)          # it passed a younger preview
    scheduler._note_acquired(tmp_path, younger, [older, younger], beside=True)
    assert counts() == (0, 2)
    scheduler._note_acquired(tmp_path, older, [older, me])                      # the first of the line went
    assert counts() == (0, 0)


BIG_MIB, SMALL = 8000.0, scheduler.Need(1, False, 100.0, 0.0, 5.0)


@pytest.mark.parametrize("changed, passes", [
    ({}, True),
    ({"estimate": None}, False),                        # nobody knows how long it takes
    ({"estimate": scheduler.BESIDE_S + 1}, False),
    ({"guess": True}, False),                           # nor when the time is only a guess
    ({"guess": True, "need": scheduler.Need(0, False, 100.0, 0.0, 0.0)}, True),     # it keeps no slot from anybody
    ({"need": scheduler.Need(1, True, 100.0, 0.0, 5.0)}, False),
    ({"need": scheduler.Need(2, False, 100.0, 0.0, 5.0)}, False),
    ({"front": {"waitReason": None}}, False),           # it has not looked yet: it may start now
    ({"front": {"state": "seat"}}, False),
    ({"front": {"need": SMALL.to_json()}}, False),      # it fits: its turn
    ({"front": None}, True),                            # an unreadable sidecar is a whole-machine job
    ({"used": 12700.0}, False),                         # the small one does not fit either
    ({"front": {"source": "api"}}, False),              # the user waits for this one on the screen
])
def test_a_small_job_starts_beside_only_when_nobody_ahead_can(changed, passes):
    profile = scheduler.MachineProfile(cpu_slots=2)
    ticket = lambda n, prio: jobqueue.parse_ticket(Path(f"{n:020d}-1-{prio}-{n:020d}-0.ticket"))
    info = {"schema": scheduler.TICKET_SCHEMA, "version": 1, "state": "waiting"}
    big = {**info, "waitReason": "RAM", "need": scheduler.Need(1, False, BIG_MIB, 0.0, 5.0).to_json()}
    front = changed.get("front", {})
    ahead = scheduler.Job(ticket(5, "short"), {**big, "waitReason": "x", **front} if front is not None else {"waitReason": "x"})
    running = scheduler.Job(ticket(1, "long"), {**info, "state": "running", "need": scheduler.Need(1, False, 2000.0, 0.0, 30.0).to_json()})
    me = scheduler.Job(ticket(3, "long"), {**info, "estimateS": changed.get("estimate", 30.0), "guess": changed.get("guess", False)})
    usage = Usage(cpu_percent=30.0, ram_used_mib=changed.get("used", 9000.0), ram_total_mib=15000.0)
    assert scheduler.fits_beside(me, changed.get("need", SMALL), [ahead], [running, ahead, me], usage, profile) is passes
    if passes:      # behind the first, a job that fits but never passes anybody (the API, a long one) is no obstacle
        for more, expected in (({"source": "api", "estimateS": 16.0}, True), ({"source": "python", "estimateS": 300.0}, True),
                               ({"source": "python", "estimateS": 16.0}, False)):
            second = scheduler.Job(ticket(2, "long"), {**info, "waitReason": "x", "need": SMALL.to_json(), **more})
            assert scheduler.fits_beside(me, changed.get("need", SMALL), [ahead, second], [running, ahead, second, me],
                                         usage, profile) is expected


def test_the_free_slot_goes_to_the_short_tests_while_a_whole_machine_job_waits_for_the_other():
    """24/12/2026: a suite with 369 s to go, the end-to-end tests waiting for both slots and two tests of 30 s behind them. The
    short ones pass, unless what they declare does not fit: 52% of CPU each, the whole suite's, against the 50% of the first."""
    profile = scheduler.MachineProfile(cpu_slots=2)
    job = lambda n, state, need, **more: scheduler.Job(jobqueue.parse_ticket(Path(f"{n:020d}-{n}-long-{n:020d}-0.ticket")), {
        "schema": scheduler.TICKET_SCHEMA, "version": 1, "state": state, "need": need.to_json(), "waitReason": "x", "source": "python", **more})
    suite = job(1, "running", scheduler.Need(1, False, 1596.0, 181.0, 50.0), remainingS=369.0)
    whole = job(4, "waiting", scheduler.whole_machine(profile, True), remainingS=362.0)
    usage = Usage(cpu_percent=18.0, ram_used_mib=9500.0, ram_total_mib=15462.0, vram_used_mib=2100.0, vram_total_mib=8100.0)

    def passes(cpu):
        need = scheduler.Need(1, False, 1043.0, 181.0, cpu)
        first, second = job(2, "waiting", need, remainingS=30.0), job(3, "waiting", need, remainingS=29.0)
        jobs = [suite, whole, first, second]
        return (scheduler.fits_beside(first, need, [whole], jobs, usage, profile),
                scheduler.fits_beside(second, need, [whole, first], jobs, usage, profile))
    assert passes(20.0) == (True, False)                # one at a time: the second goes when the first has started
    assert passes(52.0) == (False, False)


def test_a_job_without_a_slot_waits_only_for_memory_and_never_joins_a_whole_machine_job(tmp_path):
    """The light test runs: seconds long, one at a time, beside any suite (scripts/testrunner/lanes.py)."""
    profile = scheduler.MachineProfile(cpu_slots=2)
    light = scheduler.Need(0, False, 900.0, 0.0, 0.0)
    suite = scheduler.Need(2, False, 3000.0, 0.0, 90.0)
    usage = lambda used, cpu=99.0: Usage(cpu_percent=cpu, ram_used_mib=used, ram_total_mib=15000.0)
    held, _ = scheduler.try_slots(tmp_path, suite, profile)
    try:
        slots, why = scheduler.try_slots(tmp_path, light, profile)
        assert slots is not None and slots.names == [] and why == ""
    finally:
        held.release()
    assert scheduler.admission(light, [suite], usage(11000.0), profile) == (True, [])
    fits, why = scheduler.admission(light, [suite], usage(12000.0), profile)                # 85% of 15000 is 12750
    assert not fits and len(why) == 1 and why[0].startswith("RAM")
    assert not scheduler.admission(light, [], usage(13000.0), profile)[0]                   # full from outside
    assert not scheduler.admission(light, [scheduler.whole_machine(profile)], usage(1000.0, 1.0), profile)[0]
    # one that asks for the GPU is no light job, and the others still answer for CPU
    assert not scheduler.admission(replace(light, gpu=True, cpu_percent=1.0), [suite], usage(1000.0), profile)[0]
    assert not scheduler.admission(replace(light, cpu_slots=1, cpu_percent=1.0), [suite], usage(1000.0), profile)[0]


# --------------------------------------------------------------------------- measurement and the heavy lock

def test_usage_injection_from_a_file_and_off(tmp_path, monkeypatch):
    path = tmp_path / "usage.json"
    path.write_text(json.dumps({"cpuPercent": 12, "ramUsedMiB": 100, "ramTotalMiB": 1000}), encoding="utf-8")
    monkeypatch.setenv(scheduler.USAGE_ENV, f"file:{path}")
    u = scheduler.usage_reader(scheduler.MachineProfile())()
    assert (u.cpu_percent, u.ram_used_mib, u.ram_total_mib, u.vram_used_mib) == (12, 100, 1000, None)
    monkeypatch.setenv(scheduler.USAGE_ENV, "off")
    assert scheduler.usage_reader(scheduler.MachineProfile())() == Usage()


def test_cpu_busy_and_adapter_choice():
    assert machine_usage.cpu_busy((100, 1000, 500), (150, 1100, 600)) == pytest.approx(75.0)   # (200 - 50) / 200
    assert machine_usage.cpu_busy((0, 0, 0), (0, 0, 0)) is None
    rx = machine_usage.Adapter("AMD Radeon RX 9060 XT", 0x1002, 8048, 0, 0xC20B1F, 0)
    igpu = machine_usage.Adapter("AMD Radeon(TM) Graphics", 0x1002, 486, 0, 0xB7B2F4, 0)
    soft = machine_usage.Adapter("Microsoft Basic Render Driver", 0x1414, 0, 0, 0x16B52, 2)
    assert machine_usage.pick_adapter([igpu, rx, soft], None) is rx
    assert machine_usage.pick_adapter([igpu, rx, soft], "radeon(tm)") is igpu
    assert machine_usage.pick_adapter([soft], None) is None
    assert rx.luid_token == "luid_0x00000000_0x00c20b1f"


@pytest.mark.skipif(os.environ.get("CLIPFORGE_SCHEDULER_REAL_USAGE") != "1",
                    reason="leitura real de CPU, RAM e VRAM só com CLIPFORGE_SCHEDULER_REAL_USAGE=1")
def test_real_usage_reading_on_this_machine():
    u = machine_usage.UsageMonitor(os.environ.get("CLIPFORGE_SCHEDULER_GPU_HINT")).read()
    assert u.cpu_percent is not None and 0 <= u.cpu_percent <= 100
    assert u.ram_total_mib and 0 < u.ram_used_mib < u.ram_total_mib
    if os.name == "nt":
        assert u.vram_total_mib and u.vram_used_mib is not None and 0 <= u.vram_used_mib <= u.vram_total_mib * 1.5


def _iso(epoch):
    return time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime(epoch))


@pytest.fixture
def living():
    """A process of its own (not an ancestor of the tests): the holder of a lock must exist to block."""
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(120)"])
    yield process
    process.kill()
    process.wait()


def test_heavy_measure_lock_blocks_unless_stale_or_ours(tmp_path, monkeypatch, living):
    lock = tmp_path / "heavy-measure.lock"
    monkeypatch.setenv(scheduler.MEASURE_LOCK_ENV, str(lock))
    assert scheduler.measure_lock_holder() is None
    lock.write_text(json.dumps({"owner": "scene3d-f0", "pid": living.pid, "startedAt": _iso(time.time())}))
    assert scheduler.measure_lock_holder()["owner"] == "scene3d-f0"
    lock.write_text(json.dumps({"owner": "x", "pid": 999999, "startedAt": _iso(time.time() - 4 * 3600)}))
    assert scheduler.measure_lock_holder() is None                     # stale: never deleted, no longer blocks
    assert lock.exists()
    lock.write_text(json.dumps({"owner": "me", "pid": os.getpid(), "startedAt": _iso(time.time())}))
    assert scheduler.measure_lock_holder() is None                     # the measurement itself runs jobs
    lock.write_text("{half")
    assert scheduler.measure_lock_holder()["owner"] == "desconhecido"     # a fresh half-written one blocks


def test_the_measure_lock_of_a_process_that_is_gone_does_not_block(tmp_path, monkeypatch, living):
    lock = tmp_path / "heavy-measure.lock"
    monkeypatch.setenv(scheduler.MEASURE_LOCK_ENV, str(lock))

    def hold(pid, started=0.0):
        lock.write_text(json.dumps({"owner": "x", "pid": pid, "startedAt": _iso(time.time() + started)}))

    hold(living.pid)
    assert scheduler.measure_lock_holder()["owner"] == "x"
    hold(living.pid, started=-600)                                    # written before that process existed
    assert scheduler.measure_lock_holder() is None                    # its pid was reused
    living.kill()
    living.wait()
    hold(living.pid)
    assert scheduler.measure_lock_holder() is None
    hold("?")                                                         # nothing to check: the holder stands
    assert scheduler.measure_lock_holder()["owner"] == "x"
    assert lock.exists()


def test_overlaps_in_the_history():
    def run(ticket, kind, start, end, slots):
        return [{"event": "start", "ticket": ticket, "kind": kind, "t": start, "slots": slots},
                {"event": "end", "ticket": ticket, "kind": kind, "t": end}]
    history = (run("a", "vertical-ad-render", 0, 10, ["cpu-0"]) + run("b", "blender-preview", 5, 8, ["cpu-1", "gpu"])
               + run("c", "animation-render", 20, 30, ["cpu-0", "cpu-1", "gpu"]) + run("d", "blender-cycles", 31, 40, ["cpu-0", "gpu"]))
    assert [(a["ticket"], b["ticket"]) for a, b in scheduler.overlaps(history)] == [("a", "b")]
    assert scheduler.overlaps(history, gpu_only=True) == []


def test_status_without_jobs(tmp_path, capsys):
    assert scheduler.status(tmp_path, tmp_path / "render", sample=True) == 0
    out = capsys.readouterr().out
    assert "padrão seguro" in out and "fila vazia" in out and "trava de medição: livre" in out
    assert "uso medido: CPU sem medição" in out


def test_acceptance_round_pairs_ignore_runs_outside_the_window():
    """The window of the acceptance round (test_scheduler_e2e.round_pairs, synthetic history): a pair before
    the round, or a run that started before it, does not count."""
    from test_scheduler_e2e import BUILD, PREVIEW, round_pairs

    def run(ticket, kind, t0, t1):
        return [{"event": "start", "ticket": ticket, "kind": kind, "t": t0}, {"event": "end", "ticket": ticket, "t": t1}]
    old = run("a", BUILD, 10, 50) + run("b", PREVIEW, 20, 30)
    new = run("c", BUILD, 100, 200) + run("d", PREVIEW, 210, 220)            # no overlap in the round
    assert round_pairs(old + new, 100, 300) == []
    assert len(round_pairs(old + new, 0, 300)) == 1
    assert round_pairs(old + run("e", PREVIEW, 40, 120), 100, 300) == []      # started before the round


@pytest.mark.parametrize("script, args", [("scheduler.py", ["--status"]), ("render_lock.py", ["--status"]),
                                          ("whisper_lock.py", ["--status", "--lock-dir", "{tmp}"])])
def test_status_is_utf8_whatever_the_pipe_says(tmp_path, script, args):
    """A Windows pipe is cp1252: --status came out as mojibake in Git Bash and in the agents' logs."""
    queue = tmp_path / "queue"
    queue.mkdir()
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0", "CLIPFORGE_SCHEDULER_DIR": str(tmp_path),
           "CLIPFORGE_RENDER_LOCK_DIR": str(tmp_path / "render"), "CLIPFORGE_SCHEDULER_USAGE": "off"}
    ticket = jobqueue.enqueue(queue, "medição da prévia")
    try:
        out = subprocess.run([sys.executable, str(Path(scheduler.__file__).with_name(script)),
                              *(a.format(tmp=tmp_path) for a in args)], capture_output=True, env=env, timeout=60)
    finally:
        jobqueue.release(queue, *ticket)
    assert out.returncode == 0, out.stderr.decode("utf-8", "replace")
    text = out.stdout.decode("utf-8")               # raises on cp1252 bytes
    assert ("medição" in text) and "�" not in text

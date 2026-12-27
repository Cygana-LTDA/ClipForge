"""testrunner/reserves.py: the lane, the class, the memory and the CPU that a request declares."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from testrunner import builds, commands, common, execution, lanes, rendering, reserves, timing  # noqa: E402
import job_memory  # noqa: E402
import scheduler  # noqa: E402
import suite_map  # noqa: E402
from runner_support import no_switch  # noqa: E402,F401


def lane(plan: dict, quick: bool = False, root: Path = common.ROOT) -> tuple[str, bool]:
    return reserves.lane_of(plan, timing.expected_seconds(plan, quick, root), root)


def test_what_was_asked_for_chooses_the_lane(no_switch):
    light, quick, general = common.LIGHT, common.QUICK, common.GENERAL
    assert lane({"scripts": ["test_run_tests.py"]}) == (light, True)
    assert lane({"api": ["--filter", "FullyQualifiedName~MachineSchedulerFixture"]}) == (light, True)
    assert lane({"library": []}) == (quick, True)
    assert lane({"scene3d": []}) == (quick, False)                      # under two minutes, after the shorter ones
    assert lane({"pixelstudio": []}) == (general, False)
    assert lane({"pixelstudio": []}, quick=True) == (general, True)     # over them, and under five
    assert lane({"api": [], "scripts": []}, quick=True) == (general, True)
    assert lane({"vertical-ad": []}) == (general, False)
    assert lane({"scene3d": ["test_e2e_cancel.py"]}) == (general, True)     # draws for real: never beside another run
    # a few tests by name do not wait for whole suites, even in a file marked `render`; Blender still does
    assert lane({"pixelstudio": ["test_comandos.py", "-k", "medir"]}) == (quick, True)
    assert lane({"pixelstudio": ["test_comandos.py"]})[0] == general == lane({"scene3d": ["test_e2e_cancel.py", "-k", "x"]})[0]
    assert lane({"nova": []}) == (general, False)                       # nobody knows how long it takes
    # one test of a render suite passes ahead of the long runs, the whole suite does not
    assert lane({"animation-integration": ["--test-name-pattern=software"]}) == (general, True)
    assert lane({"animation-golden": []}) == (general, False)


def test_the_lane_follows_what_the_same_request_took_before(no_switch):
    ask = {"scene3d": ["test_plan.py"]}                                 # its suite is too big for the light lane
    assert lane(ask) == (common.QUICK, True)
    reserves.keep_seconds("scene3d", ask["scene3d"], False, 400, 0)
    assert lane(ask) == (common.GENERAL, False)
    reserves.keep_seconds("scene3d", ask["scene3d"], False, 3, 1)      # stopped at the first line: says nothing
    assert timing.known_seconds("scene3d", ask["scene3d"], False) == 400
    reserves.keep_seconds("scene3d", ask["scene3d"], False, 50, 0)
    assert lane(ask) == (common.QUICK, False)
    assert lane({"scene3d": ["test_plan.py", "-q"]}) == (common.QUICK, True)


def test_only_a_small_focused_run_that_renders_nothing_is_light(no_switch, monkeypatch, tmp_path):
    seconds, keep = timing.expected_seconds, reserves.keep_seconds
    light = lambda plan: reserves.light_ram_mib(plan, seconds(plan, False))
    file = {"scripts": ["test_run_tests.py"]}
    assert 0 < light(file) <= lanes.LIGHT_RAM_MIB
    assert light({"scripts": []}) is None                               # a whole suite never is
    keep("scripts", ["test_run_tests.py"], False, 20, 0, 5000, 100)     # what it used, not what it committed
    assert light(file) == 110
    keep("scripts", ["test_other.py"], False, 20, 0, 5000, 3000)
    assert light(file) == 110 and light({"scripts": ["test_new.py"]}) is None   # never seen: the largest of its suite
    keep("scripts", ["test_run_tests.py"], False, lanes.LIGHT_S + 1, 0, 100, 100)
    assert light(file) is None
    # a render mark, unless the run leaves those tests out
    assert light({"pixelstudio": ["test_sons.py"]}) is None
    keep("pixelstudio", ["test_sons.py", "-m", "not render"], False, 20, 0, 900, 700)
    assert light({"pixelstudio": ["test_sons.py", "-m", "not render"]}) == 770
    # .NET: a filter that names a class with render tests, and the compiler when there is something to compile
    named = "FullyQualifiedName~SequenceReviewTests"
    assert light({"api": ["--filter", named]}) is None
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: suite == "api")
    assert light({"api": ["--filter", f"{named}&{commands.NOT_RENDER_DOTNET}"]}) == round(builds.DOTNET_BUILD_MIB["api"] * 1.1)
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: False)
    ask = ["--filter", "FullyQualifiedName~MachineSchedulerFixture"]
    keep("api", ask, False, 20, 0, 985, 850, compiled=True)             # says nothing of a run that does not compile
    assert light({"api": ask}) == round(builds.DOTNET_TEST_MIB * 1.1)
    keep("api", ask, False, 4, 0, 208, 180)
    assert light({"api": ask}) == 198


def test_the_browser_that_compares_its_own_frames_takes_the_card_and_one_slot():
    moved, whole = "test/integration/moved-layer/moved-layer.test.mjs", "test/integration/run.mjs"
    need = reserves.machine_need({"animation-integration": [moved]}, True)["need"]
    assert (need.cpu_slots, need.gpu, need.whole) == (1, True, False)
    for args in ([], [whole], [moved, whole], ["--test-name-pattern=retomado"]):
        assert reserves.machine_need({"animation-integration": args}, True)["need"].whole


def test_the_class_of_a_run_in_the_machine_queue(monkeypatch):
    focused = {"scripts": ["test_x.py"]}
    monkeypatch.setattr(timing, "only_a_guess", lambda plan, quick: True)
    assert reserves.job_class(focused, 30.0, False, False) is None                 # nobody knows that it is short
    assert reserves.job_class(focused, 30.0, False, True) == 4
    monkeypatch.setattr(timing, "only_a_guess", lambda plan, quick: False)
    assert reserves.job_class(focused, 30.0, False, False) == 1
    assert reserves.job_class(focused, 300.0, False, False) is None
    assert reserves.job_class({"scripts": []}, 30.0, False, False) is None
    assert reserves.job_class(focused, 30.0, True, False) is None                  # --changed is a delivery
    assert reserves.job_class(focused, 30.0, False, True) == 4


def test_a_focused_run_declares_the_cpu_it_uses_not_the_whole_suite(no_switch, monkeypatch):
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: False)
    monkeypatch.setattr(rendering, "may_render", lambda plan, *_: "Render" in str(plan))
    monkeypatch.setattr(rendering, "renders_for_real", lambda plan, *_: "Render" in str(plan))
    row = scheduler.resolve_need(common.MACHINE_KIND, scheduler.load_profile(), stage="api").cpu_percent
    cpu = lambda name: need["need"].cpu_percent if "need" in (need := reserves.machine_need({"api": ["--filter", name]}, False)) else row
    keep = lambda name, used: reserves.keep_seconds("api", ["--filter", name], False, 30, 0, 900, 800, cpu_percent=used)
    assert cpu("A") == row                                                      # nothing is known
    keep("Render", 40)
    assert cpu("A") == row and cpu("Render") == 50 and cpu("OtherRender") == row
    keep("B", 16)
    assert cpu("A") == cpu("B") == 20 and cpu("OtherRender") == row             # another render says nothing
    keep("A", 2)
    assert cpu("A") == reserves.CPU_FLOOR
    keep("A", 90)
    assert cpu("A") == row                                                      # never more than the whole suite


def test_one_suite_declares_its_row_and_several_the_largest_peaks(monkeypatch):
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 900, "vramMiB": 90, "cpuPercent": 50,
           "stages": {"core": {"ramMiB": 400, "vramMiB": 0, "cpuPercent": 20},
                      "scripts": {"ramMiB": 200, "vramMiB": 5, "cpuPercent": 9}}}
    monkeypatch.setattr(scheduler, "load_table", lambda: {common.MACHINE_KIND: row})
    monkeypatch.delitem(suite_map.SPLITS, "scripts")                                  # the row is of one process

    def peaks(*suites):
        need = reserves.machine_need({suite: [] for suite in suites}, False)["need"]
        return need.cpu_slots, need.gpu, need.ram_mib, need.vram_mib, need.cpu_percent

    assert reserves.machine_need({"core": []}, False) == {}
    # a focused run declares what such runs have used here
    focused = {"core": ["--filter", "Name~X"]}
    assert reserves.machine_need(focused, False) == {}
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: False)
    reserves.keep_seconds("core", ["--filter", "Name~Y"], False, 9, 0, 500, 200)
    reserves.keep_seconds("core", [], False, 9, 0, 5000, 350)                        # the whole suite says nothing about it
    assert reserves.machine_need(focused, False) == {"declare": {"ramMiB": 220}}
    assert reserves.machine_need({"core": []}, False) == {"declare": {"ramMiB": 385}}
    reserves.keep_seconds("core", ["--filter", "Name~Z"], False, 9, 0, 500, 390)
    assert reserves.machine_need(focused, False) == {"declare": {"ramMiB": 429}}     # above the row, when that is what it takes
    for _ in range(5):
        reserves.keep_seconds("core", [], False, 9, 0, 5000, 5000)
    assert reserves.machine_need({"core": []}, False) == {"declare": {"ramMiB": 600}}      # and never above 1.5 times it
    for _ in range(5):
        reserves.keep_seconds("core", [], False, 9, 0, 500, 100)
    assert peaks("core", "scripts") == (1, False, 200, 5, 20)
    assert peaks("core", "api") == (1, False, 900, 90, 50)
    # --changed leaves the render tests out: it declares what it used the last time, and only then
    quick = lambda *suites: reserves.machine_need({suite: [] for suite in suites}, False, quick=True)
    assert quick("scripts") == {}
    reserves.keep_seconds("scripts", [], True, 9, 0, 500, 100)
    reserves.keep_seconds("core", [], True, 9, 0, 500, 100)
    assert quick("scripts") == {"declare": {"ramMiB": 110}} and reserves.machine_need({"scripts": []}, False) == {}
    assert quick("core") == {"declare": {"ramMiB": 110}} and quick("core", "scripts")["need"].ram_mib == 110
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: suite == "core")     # the compiler may take more than the tests
    assert quick("core") == {"declare": {"ramMiB": round(builds.DOTNET_BUILD_MIB["core"] * 1.1)}}
    assert quick("scripts", "animation")["need"].ram_mib == 900


def test_the_compiler_never_pushes_out_the_largest_of_the_last_five(monkeypatch):
    lane = {"compiles": False}
    monkeypatch.setattr(builds, "compiles", lambda suite, _: lane["compiles"])
    ask = ["--filter", "Name~X"]
    for used in (3900, 2000, 2000, 2000, 2000):
        reserves.keep_peak("api", ask, False, used, whole=True)
    declared = lambda: job_memory.reservation(4000, reserves.declared_peaks("api", ask, False), repeats=True)
    assert declared() == 4290
    lane["compiles"] = True
    assert declared() == 4290
    monkeypatch.setitem(builds.DOTNET_BUILD_MIB, "api", 4500)            # and when it is the larger, it is what counts
    assert declared() == 4950


def test_focused_suites_together_declare_the_largest_of_what_each_would_alone(no_switch, monkeypatch):
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 4000, "vramMiB": 90, "cpuPercent": 50,
           "stages": {"core": {"ramMiB": 400, "vramMiB": 5, "cpuPercent": 20}, "worker": {"ramMiB": 300, "vramMiB": 7, "cpuPercent": 30},
                      "pixelstudio": {"ramMiB": 3000, "vramMiB": 0, "cpuPercent": 9}}}
    monkeypatch.setattr(scheduler, "load_table", lambda: {common.MACHINE_KIND: row})
    monkeypatch.delitem(suite_map.SPLITS, "pixelstudio")                        # the row is of one process
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: False)
    monkeypatch.setattr(rendering, "may_render", lambda plan, *_: "Render" in str(plan))
    monkeypatch.setattr(rendering, "renders_for_real", lambda plan, *_: "Render" in str(plan))
    keep = lambda suite, name, ram, cpu: reserves.keep_seconds(suite, ["--filter", name], False, 30, 0, 9000, ram, cpu_percent=cpu)

    def declared(*asked):
        need = reserves.machine_need({suite: ["--filter", name] for suite, name in asked}, False)["need"]
        return need.ram_mib, need.vram_mib, need.cpu_percent, need.cpu_slots

    keep("core", "A", 100, 8)
    keep("api", "A", 900, 16)
    assert declared(("core", "A"), ("api", "A")) == (990, 90, 20, 1)            # the row of the api is 4,000 MiB and 50%
    assert declared(("core", "New"), ("api", "New")) == (990, 90, 20, 1)        # the most that focused runs of each used
    assert declared(("core", "A"), ("worker", "A")) == (300, 7, 30, 1)          # nothing is known of one: its row
    # one that renders declares its row until the same request went to the end, and what it took then
    assert declared(("core", "A"), ("pixelstudio", "Render"))[0] == 3000
    keep("pixelstudio", "Render", 1000, 4)
    assert declared(("core", "A"), ("pixelstudio", "Render")) == (1100, 5, reserves.CPU_FLOOR, 1)
    assert declared(("core", "A"), ("pixelstudio", "OtherRender"))[0] == 3000


def test_a_record_without_the_memory_in_use_does_not_count_what_was_committed(monkeypatch):
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: False)
    old = timing.times_path("worker", ["test_velho.py"], False)
    old.parent.mkdir(parents=True, exist_ok=True)
    old.write_text(json.dumps({"seconds": 9, "args": ["test_velho.py"], "commitMiB": 2718}), encoding="utf-8")
    assert reserves.focused_ram_mib("worker", ["test_velho.py"], common.QUICK) is None
    reserves.keep_seconds("worker", ["test_novo.py"], False, 9, 0, 900, 70)
    assert reserves.focused_ram_mib("worker", ["test_outro.py"], common.QUICK) == 70
    assert old.is_file()


def test_the_render_mark_without_a_file_renders_for_real(no_switch, monkeypatch):
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: False)
    renders = lambda *args: rendering.renders_for_real({"vertical-ad": list(args)})
    assert renders("-m", "render") and renders("-q", "-m", "render and not slow")
    assert not renders("-m", "not render") and not renders("-k", "render") and not rendering.renders_for_real({"core": ["-m:2"]})
    # what it used says nothing about a request that renders nothing
    reserves.keep_seconds("vertical-ad", ["-m", "render"], False, 90, 0, 5000, 2700)
    assert reserves.focused_ram_mib("vertical-ad", ["-k", "nada"], common.QUICK) is None


def test_two_lanes_of_ordinary_suites_fit_together_in_the_machine():
    """The admission adds what each run declares: rows that never fit two by two would make the second lane useless."""
    table, desktop = scheduler.load_table(), scheduler.MachineProfile(cpu_slots=2)
    ordinary = [s for s in suite_map.SUITES if s not in suite_map.GPU_SUITES]
    assert set(ordinary) <= set(table[common.MACHINE_KIND]["stages"])
    need = {s: scheduler.resolve_need(common.MACHINE_KIND, desktop, table, s) for s in ordinary}
    # the row of a suite in parts is all of them together; beside another suite it opens, and declares, what fits
    need |= {suite: reserves.at_once_need(suite, 1, desktop) for suite in ("api", "scripts")}
    idle = scheduler.Usage(cpu_percent=5, ram_used_mib=7500, ram_total_mib=15500, vram_used_mib=0, vram_total_mib=8000)
    for small in ("scripts", "core", "api", "library"):
        assert scheduler.admission(need[small], [need["vertical-ad"]], idle, desktop)[0], small
        assert scheduler.admission(need[small], [need["animation-golden"]], idle, desktop)[0], small


def test_a_focused_run_of_a_suite_in_parts_never_declares_the_parts_together(no_switch, monkeypatch):
    """The first run of a file declared the memory of three processes to open one."""
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 9000, "vramMiB": 0, "cpuPercent": 90,
           "stages": {"scripts": {"ramMiB": 2900, "vramMiB": 0, "cpuPercent": 40}}}
    monkeypatch.setattr(scheduler, "load_table", lambda: {common.MACHINE_KIND: row})
    monkeypatch.setitem(suite_map.SPLITS, "scripts", suite_map.Split(3, 1000, 15))
    assert reserves.machine_need({"scripts": ["test_new.py"]}, False) == {"declare": {"ramMiB": 900}}
    assert reserves.light_ram_mib({"scripts": ["test_new.py"]}, 20) == 990
    assert reserves.machine_need({"scripts": []}, False) == {}


def test_a_focused_render_declares_one_part_or_what_it_took_before(no_switch, monkeypatch):
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: False)
    row = lambda suite: scheduler.resolve_need(common.MACHINE_KIND, scheduler.load_profile(), stage=suite)
    declared = lambda suite, *args: reserves.machine_need({suite: list(args)}, False).get("need", row(suite)).ram_mib
    split = suite_map.SPLITS["vertical-ad"]
    ask = ["test_scene_mask.py"]
    assert declared("vertical-ad", *ask) == row("vertical-ad").ram_mib - (split.parts - 1) * split.ram_mib
    golden = suite_map.SPLITS["animation-golden"]
    assert declared("animation-golden", "--suite", "a,b") == row("animation-golden").ram_mib - 3 * golden.ram_mib
    assert declared("animation-golden", "--suite", "a,b", "--jobs", "4") == row("animation-golden").ram_mib
    # until this same request went to the end here: one part, or the row of a suite that is one process
    ask, split = ["test_comandos.py"], suite_map.SPLITS["pixelstudio"]
    assert declared("pixelstudio", *ask) == row("pixelstudio").ram_mib - (split.parts - 1) * split.ram_mib
    monkeypatch.delitem(suite_map.SPLITS, "pixelstudio")
    assert declared("pixelstudio", *ask) == row("pixelstudio").ram_mib
    reserves.keep_seconds("pixelstudio", ask, False, 1, 1, 50, 40)             # died at the first line
    reserves.keep_seconds("pixelstudio", ["test_sons.py"], False, 30, 0, 50, 40)
    assert declared("pixelstudio", *ask) == row("pixelstudio").ram_mib
    reserves.keep_seconds("pixelstudio", ask, False, 30, 0, 900, 800)
    assert declared("pixelstudio", *ask) == 880


def test_a_filter_that_names_a_class_that_renders_reserves_a_render(no_switch, monkeypatch):
    monkeypatch.setattr(builds, "compiles", lambda suite, lane: False)
    row = scheduler.resolve_need(common.MACHINE_KIND, scheduler.load_profile(), stage="api").ram_mib
    split = suite_map.SPLITS["api"]
    slot = row - (split.parts - 1) * split.ram_mib
    asked = lambda text: ["--filter", text]
    first_guess = lambda text: reserves.asked_row("api", asked(text), scheduler.load_profile()).ram_mib
    declared = lambda text, quick=False: reserves.suite_need("api", asked(text), quick, scheduler.load_profile()).ram_mib
    assert split.render_mib > slot
    for text in ("Category=Render", "FullyQualifiedName~SequenceGradeRenderTests", "FullyQualifiedName~SequenceReviewTests.A"):
        assert first_guess(text) == declared(text) == split.render_mib, text
    # a word that a render file only mentions, a class left out, and the level that leaves every render out
    for text in ("FullyQualifiedName~MachineScheduler", "FullyQualifiedName!~SequenceGradeRenderTests", "Category!=Render&FullyQualifiedName~SequenceGradeRenderTests"):
        assert first_guess(text) == slot and declared(text) < split.render_mib, text
    assert declared("FullyQualifiedName~SequenceGradeRenderTests", quick=True) < split.render_mib
    reserves.keep_seconds("api", asked("FullyQualifiedName~SequenceGradeRenderTests"), False, 30, 0, 900, 800)
    assert declared("FullyQualifiedName~SequenceGradeRenderTests") == 880          # what this request took, from the first time on


@pytest.fixture
def three_parts(no_switch, monkeypatch):
    """A suite of 3,000 MiB in 3 parts, 1,000 each."""
    row = {"cpuSlots": 1, "gpu": False, "ramMiB": 9000, "vramMiB": 0, "cpuPercent": 60,
           "stages": {"scripts": {"ramMiB": 3000, "vramMiB": 0, "cpuPercent": 45}}}
    monkeypatch.setattr(scheduler, "load_table", lambda: {common.MACHINE_KIND: row})
    monkeypatch.setitem(suite_map.SPLITS, "scripts", suite_map.Split(3, 1000, 15))
    return lambda parts, quick=False: reserves.machine_need({"scripts": []}, False, {"scripts": parts}, quick)["need"].ram_mib


def test_one_part_does_not_teach_the_size_of_three(three_parts, monkeypatch):
    keep = lambda ram, parts, quick=False: reserves.keep_seconds("scripts", [], quick, 30, 0, 5000, ram, parts=parts)
    assert [three_parts(n) for n in (1, 2, 3)] == [1000, 2000, 3000]
    keep(500, 1)
    keep(1500, 3, True)
    assert [three_parts(n) for n in (1, 2, 3)] == [550, 2000, 3000]
    assert [three_parts(n, True) for n in (1, 2, 3)] == [1000, 2000, 1650]      # --changed declares what it took
    keep(4000, 2)
    assert three_parts(2) == 3000                                               # 1.5 times the row of two parts
    monkeypatch.setenv("CLIPFORGE_ANIMATION_E2E", "1")                          # the same words, other tests
    assert three_parts(2) == 2000 and timing.known_seconds("scripts", [], False) == 30


def test_a_run_that_changed_its_slots_only_teaches_that_more_is_needed(three_parts):
    def ran(settled, code=0, **slots):
        peaks = execution.Peaks(private_mib=9000, slots_mib={int(n[1:]): mib for n, mib in slots.items()}, settled=settled)
        reserves.keep_seconds("scripts", [], False, 30, code, 5000, 9000, slots=peaks.by_slots(1))
        return [three_parts(n) for n in (1, 2, 3)]
    assert ran(1, s1=400, s2=500, s3=600) == [1000, 2000, 3000]     # the third opened near the end: it says nothing of three
    assert ran(1, s1=300, s2=2400) == [1000, 2640, 3000]            # but this much was needed
    assert ran(3, 1, s3=600) == [1000, 2640, 3000]                  # it failed
    assert ran(3, s1=100, s2=200, s3=1500) == [1000, 2640, 1650]    # seconds after the start, before any part ended
    assert execution.Peaks(private_mib=70).by_slots(2) == {2: (70, True)}       # one program that divides itself


def test_the_largest_of_the_last_five_and_a_failure_never_lowers_it(three_parts):
    ask, declared = ["test_a.py"], lambda: reserves.machine_need({"scripts": ["test_a.py"]}, False).get("declare")
    keep = lambda ram, code=0: reserves.keep_seconds("scripts", ask, False, 30, code, 5000, ram)
    keep(100, 1)
    assert reserves.request_peaks("scripts", ask, False) == []                 # it failed below the row: says nothing
    keep(600)
    for _ in range(4):
        keep(200)
    keep(50, 1)
    assert declared() == {"ramMiB": 660}
    keep(200)
    assert declared() == {"ramMiB": 220}
    keep(700, 1)                                                                # it failed, but it did take that
    assert declared() == {"ramMiB": 770}


def test_an_older_runner_beside_this_one_changes_nothing_that_was_learnt(three_parts):
    ask = ["test_a.py"]
    record = lambda **fields: (path := timing.times_path("scripts", ask, False)).parent.mkdir(parents=True, exist_ok=True) or \
        path.write_text(json.dumps({"seconds": 9, "args": ask, **fields}), encoding="utf-8")
    record(ramMiB=300, code=0)
    assert reserves.request_peaks("scripts", ask, False) == [300]              # until there is one of this runner
    assert reserves.focused_ram_mib("scripts", ["test_b.py"], common.QUICK) == 300
    reserves.keep_seconds("scripts", ask, False, 9, 0, 900, 400)
    record(ramMiB=50, code=0)
    assert reserves.request_peaks("scripts", ask, False) == [400]
    # a suite in parts: the record does not say of how many it is
    timing.times_path("scripts", [], True).write_text(json.dumps({"seconds": 9, "args": [], "ramMiB": 70, "code": 0}), encoding="utf-8")
    assert reserves.request_peaks("scripts", [], True, 3) == []

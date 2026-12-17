import pytest

import plan


def test_frame_summary_separates_first_frame_overhead():
    summary = plan.frame_summary([6.5, 0.5, 0.4, 0.6])
    assert summary == {"first": 6.5, "steady": 0.5, "firstOverhead": 6.0, "count": 4}


def test_frame_summary_single_frame_has_no_overhead():
    assert plan.frame_summary([2.0])["firstOverhead"] == 0.0


def test_frame_summary_rejects_empty():
    with pytest.raises(ValueError):
        plan.frame_summary([])


def test_launch_costs_split_the_session():
    costs = plan.launch_costs(100.0, 100.5, 101.5, 111.5, 112.0)
    assert costs == {"boot": 0.5, "build": 1.0, "render": 10.0, "quit": 0.5, "total": 12.0}


def test_launch_costs_reject_marks_out_of_order():
    with pytest.raises(ValueError):
        plan.launch_costs(100.0, 99.0, 101.0, 102.0, 103.0)


def test_preview_ladder_frames_for_typical_take():
    levels = {level.level: level for level in plan.preview_ladder()}
    assert levels["N2"].frames == 240 and levels["N5"].frames == 60 and levels["N7"].frames == 240
    assert levels["N1"].profile == "workbench-540" and levels["N4"].profile == "cycles-gpu-1080"


def test_estimate_level_adds_fixed_cost_once():
    level = plan.PreviewLevel("N5", "cycles", 60, "")
    estimate = plan.estimate_level(level, {"cycles": {"fixed": 10.0, "steady": 2.0}})
    assert estimate["total"] == 130.0 and estimate["frames"] == 60


def _ladder():
    return [
        {"samples": 16, "ssim": 0.95, "noise": 3.0},
        {"samples": 64, "ssim": 0.97, "noise": 2.4},
        {"samples": 128, "ssim": 0.98, "noise": 2.1},
        {"samples": 256, "ssim": 0.99, "noise": 2.0},
        {"samples": 4096, "ssim": 1.0, "noise": 2.0, "reference": True},
    ]


def test_pick_samples_takes_smallest_qualifying_rung():
    assert plan.pick_samples(_ladder(), min_ssim=0.975, max_noise_ratio=1.10) == 128
    assert plan.pick_samples(_ladder(), min_ssim=0.985, max_noise_ratio=1.10) == 256


def test_pick_samples_none_when_nothing_qualifies():
    assert plan.pick_samples(_ladder(), min_ssim=0.999, max_noise_ratio=1.0) is None


def test_pick_samples_requires_one_reference():
    with pytest.raises(ValueError):
        plan.pick_samples([{"samples": 16, "ssim": 1, "noise": 1}], 0.9, 1.0)


def test_fit_line_recovers_slope():
    intercept, slope = plan.fit_line([0, 24, 48], [1000, 1384, 1768])
    assert intercept == pytest.approx(1000) and slope == pytest.approx(16)


def test_fit_line_rejects_degenerate_input():
    with pytest.raises(ValueError):
        plan.fit_line([1, 1], [2, 3])
    with pytest.raises(ValueError):
        plan.fit_line([1], [2])


def test_propose_vram_budget_splits_headroom_and_rounds_down():
    budget = plan.propose_vram_budget(card_mib=8192, desktop_mib=1200, limit_share=0.85, render_base_mib=1500,
                                      mib_per_texture_2k=21.3, mib_per_million_triangles=150)
    assert budget["usableMiB"] == round(8192 * 0.85 - 1200)
    headroom = 8192 * 0.85 - 1200 - 1500
    assert budget["max2kTextures"] == int(headroom / 2 // 21.3)
    assert budget["maxMillionTriangles"] <= headroom / 2 / 150


def test_propose_vram_budget_refuses_when_engine_does_not_fit():
    with pytest.raises(ValueError):
        plan.propose_vram_budget(8192, 6000, 0.85, 2000, 20, 100)


def test_should_repeat_only_cheap_or_cpu_bound_runs_under_load():
    assert plan.should_repeat(0.2, 30.0, cpu_bound=False)
    assert not plan.should_repeat(0.2, 600.0, cpu_bound=False)
    assert plan.should_repeat(0.2, 600.0, cpu_bound=True)
    assert not plan.should_repeat(0.05, 30.0, cpu_bound=True)

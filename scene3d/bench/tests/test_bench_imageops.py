import numpy as np
import pytest

import imageops


def test_pixel_hash_depends_on_pixels_and_shape():
    a = np.zeros((4, 6, 3), np.uint8)
    b = a.copy()
    b[0, 0, 0] = 1
    assert imageops.pixel_hash(a) == imageops.pixel_hash(a.copy())
    assert imageops.pixel_hash(a) != imageops.pixel_hash(b)
    assert imageops.pixel_hash(a) != imageops.pixel_hash(a.reshape(6, 4, 3))


def test_psnr_identical_is_infinite_and_drops_with_error():
    a = np.full((8, 8, 3), 100, np.uint8)
    assert imageops.psnr(a, a) == float("inf")
    assert imageops.psnr(a, a + 1) > imageops.psnr(a, a + 10)


def test_ssim_is_one_for_identical_and_lower_with_noise():
    rng = np.random.default_rng(1)
    a = np.repeat(np.linspace(60, 190, 40, dtype=np.uint8)[None, :, None], 40, 0).repeat(3, 2)  # smooth gradient
    noisy = np.clip(a.astype(int) + rng.integers(-40, 40, a.shape), 0, 255).astype(np.uint8)
    assert imageops.ssim(a, a) == pytest.approx(1.0)
    assert imageops.ssim(a, noisy) < 0.9


def test_high_frequency_noise_zero_on_flat_image():
    assert imageops.high_frequency_noise(np.full((20, 20, 3), 128, np.uint8)) == pytest.approx(0.0)


def test_temporal_flicker_flags_a_jump_but_not_a_ramp():
    ramp = [np.full((10, 10, 3), 100 + i, np.uint8) for i in range(6)]
    jump = [f.copy() for f in ramp]
    jump[3] = np.full((10, 10, 3), 130, np.uint8)
    region = (slice(0, 10), slice(0, 10))
    assert imageops.temporal_flicker(ramp, region)["maxMeanJump"] == pytest.approx(0.0, abs=1e-6)
    assert imageops.temporal_flicker(jump, region)["maxMeanJump"] > 20


def test_over_uses_straight_alpha():
    background = np.full((1, 2, 3), 200, np.uint8)
    layer = np.array([[[0, 0, 0, 255], [0, 0, 0, 0]]], np.uint8)
    assert imageops.over(background, layer).tolist() == [[[0, 0, 0], [200, 200, 200]]]


def test_region_stats_grid_shape():
    stats = imageops.region_stats(np.zeros((40, 30, 3), np.uint8), grid=(4, 3))
    assert len(stats) == 4 and all(len(row) == 3 for row in stats)

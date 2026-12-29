import json

import pytest

import bench
import runner


def test_summarize_gpu_names_adapters_and_keeps_peaks(tmp_path):
    samples = tmp_path / "s.jsonl"
    lines = [
        {"t": 1, "dedicated": {"0x00000000_0x00014CE9": 1 * 2**20}, "shared": {}, "engines": {"0x00000000_0x00014CE9|Compute 0": 50.0},
         "adapters": {"0x00000000_0x00014CE9": 3 * 2**20}},
        {"t": 2, "dedicated": {"0x00000000_0x00014CE9": 5 * 2**20, "0x00000000_0x00016ECF": 0}, "shared": {},
         "engines": {"0x00000000_0x00014CE9|Compute 0": 90.0}, "adapters": {}},
    ]
    samples.write_text("﻿" + "\n".join(json.dumps(line) for line in lines), encoding="utf-8")
    adapters = [{"luid": "0x00000000_0x00014CE9", "description": "RX"}, {"luid": "0x00000000_0x00016ECF", "description": "iGPU"}]
    summary = runner.summarize_gpu(samples, adapters)
    assert summary["samples"] == 2
    assert summary["peakDedicatedMiB"] == {"RX": 5.0, "iGPU": 0.0}
    assert summary["enginePeakPercent"] == {"RX": 90.0}
    assert summary["engineSumPercent"] == {"RX": 140.0}


def test_summarize_gpu_without_samples(tmp_path):
    assert runner.summarize_gpu(tmp_path / "missing.jsonl", [])["samples"] == 0


def test_the_cards_come_from_the_queue_with_the_luid_the_sampler_writes(monkeypatch):
    card = runner.machine_usage.Adapter("RX", 4098, 16311.0, -1, 0x14CE9, 0)
    monkeypatch.setattr(runner.machine_usage, "list_adapters", lambda: [card])
    assert runner.dxgi_adapters() == [{"index": 0, "description": "RX", "vendorId": 4098, "dedicatedVideoMemory": 16311 * 2**20,
                                       "luidHigh": -1, "luidLow": 0x14CE9, "flags": 0, "luid": "0xFFFFFFFF_0x00014CE9"}]


@pytest.mark.parametrize("name, engine, device, hiprt, height", [
    ("eevee-540", "EEVEE", None, None, 960),
    ("cycles-gpu-hiprt-1080", "CYCLES", "GPU", True, 1920),
    ("cycles-gpu-nohiprt-540", "CYCLES", "GPU", False, 960),
    ("cycles-cpu-1080", "CYCLES", "CPU", None, 1920),
    ("workbench-540", "WORKBENCH", None, None, 960),
])
def test_profile_job_parses_names(name, engine, device, hiprt, height):
    job, backend = bench.profile_job(name, 128)
    assert backend == "vulkan"
    assert job["engine"] == engine and job["height"] == height and job["width"] == height * 9 // 16
    assert job.get("device") == device
    assert job.get("hiprt") == hiprt


def test_profile_job_rejects_unknown_profile():
    with pytest.raises(ValueError):
        bench.profile_job("luxcore-540", 64)

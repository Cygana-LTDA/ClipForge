"""Runs one Blender benchmark job and measures it from outside (time, RAM, VRAM, adapter, CPU load).

Every Blender call is `blender -b --factory-startup --gpu-backend <b> -t <n> -P job.py -- job.json`:
no UI, no user preferences, no add-ons beyond the bundled defaults (the glTF importer is one), and
an explicit GPU backend so a future default change (5.3 moved Windows to Vulkan) cannot change the
measured path silently.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

import plan
import winmetrics

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BLENDER_VERSION = "5.2.6"
BLENDER = Path.home() / ".cache" / "clipforge" / "blender" / BLENDER_VERSION / "blender.exe"
ASSETS = Path.home() / ".cache" / "clipforge" / "scene3d-assets"
RAW_ROOT = Path.home() / ".cache" / "clipforge" / "scene3d-f0"
JOB_SCRIPT = HERE / "blender" / "job.py"
SAMPLER = HERE / "gpu_sampler.ps1"
DXGI_ADAPTERS = REPO / "animation" / "render" / "tools" / "dxgi-adapters.ps1"
GPU_NAME = "RX 9060 XT"
# Reuse of the shared measurement lock (task rule: reuse, do not reimplement). Same file and JSON as
# animation/scripts/lib/heavy-lock.ts, so the animation renders, the voice benchmarks and this F0
# serialize against each other.
sys.path.insert(0, str(REPO / "skills" / "clipforge-animation-benchmarks" / "scripts" / "voice"))
import measure_lock  # noqa: E402

LOCK_OWNER = "scene3d-f0"


def powershell(script: Path, *args: str) -> str:
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script), *args],
                          capture_output=True, text=True, check=True).stdout


def dxgi_adapters() -> list[dict]:
    """Adapters with their LUID formatted as the performance counters print it (0xHIGH_0xLOW)."""
    adapters = json.loads(powershell(DXGI_ADAPTERS))
    for adapter in adapters:
        adapter["luid"] = f"0x{adapter['luidHigh'] & 0xFFFFFFFF:08X}_0x{adapter['luidLow']:08X}".replace("0X", "0x")
    return adapters


def vulkan_device_id(name_hint: str = GPU_NAME) -> str:
    """Device-ID (`vendor/device/index`, hex) that `--gpu-device` expects for the RX, read on every run:
    the enumeration index can change with drivers or monitors, the name cannot."""
    out = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--gpu-backend", "vulkan", "--gpu-device", "help"],
                         capture_output=True, text=True, timeout=120).stdout
    for line in out.splitlines():
        match = re.match(r"\s*(\d+)\s+([0-9a-f]+/[0-9a-f]+/[0-9a-f]+)\s+(.*\S)", line)
        if match and name_hint in match.group(3):
            return match.group(2)
    raise RuntimeError(f"Vulkan device {name_hint!r} not listed by Blender:\n{out}")


def summarize_gpu(samples_path: Path, adapters: list[dict]) -> dict:
    names = {a["luid"]: a["description"] for a in adapters}
    peak_dedicated: dict[str, float] = {}
    peak_shared: dict[str, float] = {}
    engine_peak: dict[str, float] = {}
    engine_sum: dict[str, float] = {}
    peak_adapter: dict[str, float] = {}
    count = 0
    if samples_path.exists():
        for line in samples_path.read_text(encoding="utf-8-sig").splitlines():
            if not line.strip():
                continue
            sample = json.loads(line)
            count += 1
            for luid, value in (sample.get("dedicated") or {}).items():
                peak_dedicated[luid] = max(peak_dedicated.get(luid, 0.0), value)
            for luid, value in (sample.get("shared") or {}).items():
                peak_shared[luid] = max(peak_shared.get(luid, 0.0), value)
            for luid, value in (sample.get("adapters") or {}).items():
                peak_adapter[luid] = max(peak_adapter.get(luid, 0.0), value)
            for key, value in (sample.get("engines") or {}).items():
                luid = key.split("|")[0]
                engine_peak[luid] = max(engine_peak.get(luid, 0.0), value)
                engine_sum[luid] = engine_sum.get(luid, 0.0) + value

    def named(values: dict[str, float], scale: float = 2**20) -> dict[str, float]:
        return {names.get(k, k): round(v / scale, 1) for k, v in values.items()}

    return {"samples": count, "peakDedicatedMiB": named(peak_dedicated), "peakSharedMiB": named(peak_shared),
            "peakAdapterDedicatedMiB": named(peak_adapter), "enginePeakPercent": named(engine_peak, 1.0),
            "engineSumPercent": named(engine_sum, 1.0)}


def run_job(job: dict, run_dir: Path, backend: str = "vulkan", gpu_device: str | None = None, threads: int = 0,
            adapters: list[dict] | None = None, timeout: float = 3600, sample_gpu: bool = True,
            env: dict | None = None) -> dict:
    """Runs one job; returns the merged measurement record (also written to run_dir/record.json)."""
    run_dir.mkdir(parents=True, exist_ok=True)
    job = {"assets": str(ASSETS), "gpuName": GPU_NAME, **job, "out": str(run_dir)}
    job_path = run_dir / "job.json"
    job_path.write_text(json.dumps(job, indent=1), encoding="utf-8")
    command = [str(BLENDER), "-b", "--factory-startup", "--gpu-backend", backend]
    if gpu_device:
        # Without -no-fallback Blender quietly uses the saved preference when the id does not match.
        command += ["--gpu-device", gpu_device, "--gpu-device-no-fallback"]
    command += ["-t", str(threads), "-P", str(JOB_SCRIPT), "--", str(job_path)]
    stop_flag = run_dir / "sampler.stop"
    stop_flag.unlink(missing_ok=True)
    samples_path = run_dir / "gpu-samples.jsonl"
    samples_path.unlink(missing_ok=True)
    log = (run_dir / "blender.log").open("w", encoding="utf-8")
    spawn = time.time()
    process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT, cwd=str(run_dir),
                               env={**os.environ, **env} if env else None)
    monitor = winmetrics.ProcessMonitor(process.pid)
    sampler = None
    if sample_gpu:
        sampler = subprocess.Popen(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SAMPLER),
                                    "-Out", str(samples_path), "-StopFile", str(stop_flag), "-ProcessId", str(process.pid)],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        monitor.exclude(sampler.pid)
    try:
        code = process.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        process.kill()
        code = process.wait()
    exited = time.time()
    cpu = monitor.stop()
    log.close()
    if sampler:
        stop_flag.write_text("stop", encoding="utf-8")
        try:
            sampler.wait(timeout=10)
        except subprocess.TimeoutExpired:
            sampler.kill()
    result_path = run_dir / "result.json"
    result = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {"ok": False}
    record = {"exitCode": code, "command": command, "spawn": spawn, "exited": exited, "cpu": cpu,
              "ok": bool(result.get("ok")) and code == 0, "result": result}
    if result.get("frames"):
        record["frames"] = plan.frame_summary([f["seconds"] for f in result["frames"]])
        record["launch"] = plan.launch_costs(spawn, result["tScript"], result["tBuilt"], result["tEnd"], exited)
    if sample_gpu:
        record["gpu"] = summarize_gpu(samples_path, adapters or [])
    record["externalLoadFlag"] = cpu["externalCpuShare"] > plan.EXTERNAL_LOAD_LIMIT
    (run_dir / "record.json").write_text(json.dumps(record, indent=1), encoding="utf-8")
    return record


def held_lock(log=print):
    """Context manager holding the shared measurement lock for a whole suite."""
    return measure_lock.MeasurementLock(owner=LOCK_OWNER, log=log, poll_seconds=15.0)


def raw_dir(*parts: str) -> Path:
    path = RAW_ROOT.joinpath(*parts)
    path.mkdir(parents=True, exist_ok=True)
    return path


def env_check() -> None:
    if not BLENDER.exists():
        raise SystemExit(f"Blender {BLENDER_VERSION} não encontrado em {BLENDER}; rode scripts/setup-scene3d.ps1.")
    if not (ASSETS / "polyhaven-f0-manifest.json").exists():
        raise SystemExit(f"Assets da F0 não encontrados em {ASSETS}.")
    os.environ.setdefault("PYTHONUTF8", "1")

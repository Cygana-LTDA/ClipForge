"""Orchestrator of the Cenário 3D F0 measurements (results in skills/clipforge-scene3d/references/benchmarks.md).

    & .venv/Scripts/python.exe scene3d/bench/bench.py <suite> [options]

Suites (each holds the shared measurement lock while it runs and releases it at the end):
  backend      GPU backend and device actually used by EEVEE/Workbench (OpenGL, Vulkan, --gpu-device)
  hipmask      Cycles with and without HIP_VISIBLE_DEVICES=0 (context on the iGPU)
  matrix       time per frame, RAM and VRAM peaks: EEVEE, Cycles GPU with HIP-RT on/off, Cycles CPU
  ladder       Cycles sample ladder with OIDN against a high-sample reference
  speed        reduced light paths and adaptive sampling against the ladder reference
  flicker      60 frames (2 s) of slow dolly at a fixed seed, MP4 with h264_amf, temporal metrics
  flickerref   1024-sample reference of frames 29-31 to separate denoiser flicker from motion
  determinism  same frames twice per profile, pixel hashes; --compare <json> checks a later run
  detdiag      which stage breaks bit-exact repeats (OIDN GPU/CPU, path tracer, EEVEE backend)
  shadow       person card with shadow: layer (shadow-only card) and card, EEVEE and Cycles
  budget       VRAM slope per 2k texture and per million triangles, engine base
  calibrate    EEVEE against Cycles on the same frames
  previews     cost of the preview levels N1-N7 for a typical 8 s take
  startup      bare Blender launch per backend

Raw output (frames, logs, CSV, JSON) goes to %USERPROFILE%\\.cache\\clipforge\\scene3d-f0\\, outside Git.
Nothing here downloads anything or touches user folders (data/, Clips/, videos/, pacotes/, voices/).
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import imageops
import plan
import runner

CSV_FIELDS = ["suite", "run", "profile", "backend", "width", "height", "engine", "device", "hiprt", "samples", "frames",
              "boot", "build", "first", "steady", "firstOverhead", "total", "peakWorkingSetMiB", "peakPrivateMiB",
              "vramRxMiB", "vramIgpuMiB", "sharedRxMiB", "engineRx", "engineIgpu", "externalCpu", "externalFlag", "ok"]
DELIVERY_SAMPLES = 64  # F0 result (benchmarks.md §3): no visible noise or flicker with OIDN on the GPU
KEY_FRAMES = [1, 13, 25, 37, 49]


LIGHT_PATHS = "default"  # Cycles light-path preset of every profile; --light-paths sets it


def profile_job(name: str, samples: int, light_paths: str | None = None) -> tuple[dict, str]:
    """(job fields, backend) of a named profile `<engine>[-gpu|-cpu][-hiprt|-nohiprt]-<540|1080>`."""
    light_paths = light_paths or LIGHT_PATHS
    height = 1920 if name.endswith("1080") else 960
    job = {"width": height * 9 // 16, "height": height}
    if name.startswith("workbench"):
        job.update(engine="WORKBENCH")
    elif name.startswith("eevee"):
        job.update(engine="EEVEE", samples=64)
    elif name.startswith("cycles-cpu"):
        job.update(engine="CYCLES", device="CPU", samples=samples, denoise=True, denoiseGpu=False, lightPaths=light_paths)
    elif name.startswith("cycles-gpu"):
        job.update(engine="CYCLES", device="GPU", hiprt="nohiprt" not in name, samples=samples, denoise=True, denoiseGpu=True,
                   lightPaths=light_paths)
    else:
        raise ValueError(name)
    return job, "vulkan"


class Session:
    def __init__(self, suite: str, args: argparse.Namespace) -> None:
        self.suite = suite
        self.args = args
        self.stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        self.root = runner.raw_dir(suite, self.stamp)
        self.adapters = runner.dxgi_adapters()
        self.vulkan_rx = runner.vulkan_device_id()
        self.luid = {("rx" if runner.GPU_NAME in a["description"] else "igpu" if "Radeon(TM)" in a["description"] else a["description"]): a
                     for a in self.adapters}
        self.records: list[dict] = []
        (self.root / "machine.json").write_text(json.dumps({"adapters": self.adapters, "vulkanRx": self.vulkan_rx}, indent=1), encoding="utf-8")
        print(f"[{suite}] raw output: {self.root}", flush=True)

    def run(self, name: str, job: dict, backend: str = "vulkan", device: str | None = "rx", threads: int = 12,
            repeat_on_load: bool = True, profile: str = "", env: dict | None = None) -> dict:
        gpu_device = None
        if backend == "vulkan" and device == "rx":
            gpu_device = self.vulkan_rx
        elif backend == "vulkan" and device:
            gpu_device = device
        record = runner.run_job(job, self.root / name, backend=backend, gpu_device=gpu_device, threads=threads,
                                adapters=self.adapters, env=env)
        cpu_bound = job.get("device") == "CPU"
        if repeat_on_load and plan.should_repeat(record["cpu"]["externalCpuShare"], record["exited"] - record["spawn"], cpu_bound):
            print(f"  {name}: carga externa {record['cpu']['externalCpuShare']:.0%}; repetindo", flush=True)
            (self.root / name).rename(self.root / f"{name}.load{int(time.time())}")
            self._csv(name + "-descartado-carga", profile, backend, job, record)
            record = runner.run_job(job, self.root / name, backend=backend, gpu_device=gpu_device, threads=threads,
                                    adapters=self.adapters, env=env)
        record["name"] = name
        self.records.append(record)
        self._csv(name, profile, backend, job, record)
        frames = record.get("frames", {})
        vram = record.get("gpu", {}).get("peakDedicatedMiB", {})
        print(f"  {name}: ok={record['ok']} first={frames.get('first')} steady={frames.get('steady')} "
              f"ram={record['cpu']['peakWorkingSetMiB']} vram={vram} ext={record['cpu']['externalCpuShare']}", flush=True)
        if not record["ok"]:
            print((self.root / name / "blender.log").read_text(encoding="utf-8", errors="replace")[-3000:], flush=True)
        return record

    def _csv(self, name: str, profile: str, backend: str, job: dict, record: dict) -> None:
        gpu = record.get("gpu", {})
        rx = self.luid.get("rx", {}).get("description", "")
        igpu = self.luid.get("igpu", {}).get("description", "")
        frames = record.get("frames", {})
        launch = record.get("launch", {})
        row = {"suite": self.suite, "run": name, "profile": profile, "backend": backend, "width": job.get("width"),
               "height": job.get("height"), "engine": job.get("engine"), "device": job.get("device", ""),
               "hiprt": job.get("hiprt", ""), "samples": job.get("samples", ""), "frames": frames.get("count", ""),
               "boot": launch.get("boot", ""), "build": launch.get("build", ""), "first": frames.get("first", ""),
               "steady": frames.get("steady", ""), "firstOverhead": frames.get("firstOverhead", ""), "total": launch.get("total", ""),
               "peakWorkingSetMiB": record["cpu"]["peakWorkingSetMiB"], "peakPrivateMiB": record["cpu"]["peakPrivateMiB"],
               "vramRxMiB": gpu.get("peakDedicatedMiB", {}).get(rx, ""), "vramIgpuMiB": gpu.get("peakDedicatedMiB", {}).get(igpu, ""),
               "sharedRxMiB": gpu.get("peakSharedMiB", {}).get(rx, ""),
               "engineRx": gpu.get("engineSumPercent", {}).get(rx, ""), "engineIgpu": gpu.get("engineSumPercent", {}).get(igpu, ""),
               "externalCpu": record["cpu"]["externalCpuShare"], "externalFlag": record["externalLoadFlag"], "ok": record["ok"]}
        path = runner.RAW_ROOT / "runs.csv"
        new = not path.exists()
        with path.open("a", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, CSV_FIELDS)
            if new:
                writer.writeheader()
            writer.writerow(row)

    def save(self, summary: dict) -> Path:
        path = self.root / "summary.json"
        path.write_text(json.dumps(summary, indent=1, default=str), encoding="utf-8")
        print(f"[{self.suite}] summary: {path}", flush=True)
        return path


def _frames(record: dict) -> list[str]:
    return [f["file"] for f in record["result"].get("frames", [])]


def suite_backend(s: Session) -> dict:
    out = {}
    igpu_id = None
    listing = subprocess.run([str(runner.BLENDER), "-b", "--factory-startup", "--gpu-backend", "vulkan", "--gpu-device", "help"],
                             capture_output=True, text=True, timeout=120).stdout
    for line in listing.splitlines():
        if "Radeon(TM)" in line:
            igpu_id = line.split()[1]
    variants = [("eevee-opengl", "EEVEE", "opengl", None), ("eevee-vulkan-default", "EEVEE", "vulkan", None),
                ("eevee-vulkan-rx", "EEVEE", "vulkan", "rx"), ("eevee-vulkan-igpu", "EEVEE", "vulkan", igpu_id),
                ("workbench-opengl", "WORKBENCH", "opengl", None), ("workbench-vulkan-rx", "WORKBENCH", "vulkan", "rx")]
    for name, engine, backend, device in variants:
        job = {"engine": engine, "width": 540, "height": 960, "samples": 64, "frames": [1, 2, 3]}
        record = s.run(name, job, backend=backend, device=device, profile=f"{engine.lower()}-540")
        out[name] = {"ok": record["ok"], "gpu": record["result"].get("gpu"), "engines": record.get("gpu", {}).get("engineSumPercent"),
                     "vram": record.get("gpu", {}).get("peakDedicatedMiB"), "frames": record.get("frames")}
    out["vulkanListing"] = listing
    return out


def suite_hipmask(s: Session) -> dict:
    """Does hiding the iGPU from the HIP runtime matter? Cycles enumerates every HIP device to build its
    list, and the unticked iGPU still got a context (about 140 MiB of its memory, taken from system RAM).
    HIP_VISIBLE_DEVICES=0 is how the narration worker already keeps PyTorch on the RX."""
    out = {}
    job, _ = profile_job("cycles-gpu-hiprt-540", 64)
    job.update(frames=[1, 2, 3, 4, 5, 6], hiprt=s.args.hiprt)
    for name, env in (("cycles-hip-default", None), ("cycles-hip-visible-0", {"HIP_VISIBLE_DEVICES": "0"})):
        record = s.run(name, job, profile="cycles-gpu-540", env=env)
        out[name] = {"devices": record["result"].get("config", {}).get("devices"), "vram": record.get("gpu", {}).get("peakDedicatedMiB"),
                     "engines": record.get("gpu", {}).get("engineSumPercent"), "frames": record.get("frames"),
                     "ram": record["cpu"]["peakWorkingSetMiB"]}
    return out


def suite_matrix(s: Session) -> dict:
    out = {}
    for height in (960, 1920):
        tag = "1080" if height == 1920 else "540"
        for base in ("eevee", "cycles-gpu-hiprt", "cycles-gpu-nohiprt", "cycles-cpu"):
            profile = f"{base}-{tag}"
            job, backend = profile_job(profile, s.args.samples)
            frames = KEY_FRAMES if base != "cycles-cpu" else ([1, 25, 49] if tag == "540" else [1, 25])
            job.update(frames=frames, camera="dolly")
            record = s.run(profile, job, backend=backend, profile=profile)
            out[profile] = {k: record.get(k) for k in ("ok", "frames", "launch", "cpu", "gpu")}
            out[profile]["devices"] = record["result"].get("config", {}).get("devices")
            out[profile]["hashes"] = [imageops.pixel_hash(imageops.read_image(f)) for f in _frames(record)]
    # Same frame, different device or BVH: how far apart are they? (not expected to be identical)
    for tag in ("540", "1080"):
        a = imageops.read_image(s.root / f"cycles-gpu-hiprt-{tag}" / "f0001.png")
        for other in ("cycles-gpu-nohiprt", "cycles-cpu"):
            b = imageops.read_image(s.root / f"{other}-{tag}" / "f0001.png")
            out[f"compare-hiprt-vs-{other}-{tag}"] = {"psnr": round(imageops.psnr(a, b), 2), "ssim": round(imageops.ssim(a, b), 4)}
    return out


def _crop_strip(paths: list[Path], box: tuple[int, int, int, int], out: Path, scale: int = 1) -> None:
    """Side-by-side crops (x, y, w, h) of several images, for looking at noise with the eye."""
    x, y, w, h = box
    tiles = [imageops.read_image(p)[y:y + h, x:x + w] for p in paths]
    strip = __import__("numpy").concatenate(tiles, axis=1)
    if scale > 1:
        strip = strip.repeat(scale, 0).repeat(scale, 1)
    imageops.write_png(out, strip)


def suite_ladder(s: Session) -> dict:
    rungs = [16, 32, 64, 128, 256, 512, 1024]
    reference = 4096
    job = {"engine": "CYCLES", "device": "GPU", "hiprt": s.args.hiprt, "width": 1080, "height": 1920, "denoise": True,
           "denoiseGpu": True, "samples": 16, "frames": [25], "camera": "dolly", "ladder": rungs + [reference]}
    record = s.run("ladder-denoised", job, profile="cycles-gpu-1080")
    raw = dict(job, denoise=False, ladder=[16, 64, 256, 1024])
    raw_record = s.run("ladder-raw", raw, profile="cycles-gpu-1080")
    ref = imageops.read_image(s.root / "ladder-denoised" / f"s{reference:05d}.png")
    rows = []
    for rung in record["result"]["ladder"]:
        image = imageops.read_image(rung["file"])
        rows.append({"samples": rung["samples"], "seconds": round(rung["seconds"], 2), "psnr": round(imageops.psnr(image, ref), 2),
                     "ssim": round(imageops.ssim(image, ref), 5), "noise": round(imageops.high_frequency_noise(image), 3),
                     "reference": rung["samples"] == reference})
    raw_rows = [{"samples": r["samples"], "seconds": round(r["seconds"], 2),
                 "psnr": round(imageops.psnr(imageops.read_image(r["file"]), ref), 2)} for r in raw_record["result"]["ladder"]]
    paths = [Path(r["file"]) for r in record["result"]["ladder"]]
    # Crops chosen on the 1080x1920 test frame: the dark gap under the desk and the shelf posts
    # (indirect light only: the noisiest area) and the lit back wall.
    _crop_strip(paths, (520, 1150, 260, 260), s.root / "ladder-crop-desk.png")
    _crop_strip(paths, (40, 560, 260, 260), s.root / "ladder-crop-shelves.png")
    choice = {name: plan.pick_samples(rows, min_ssim=thr, max_noise_ratio=noise)
              for name, thr, noise in (("strict", 0.985, 1.10), ("default", 0.975, 1.15), ("loose", 0.96, 1.25))}
    adaptive = dict(job, ladder=None, adaptive=True, samples=choice["default"] or 256, frames=[25])
    adaptive_record = s.run("adaptive", adaptive, profile="cycles-gpu-1080")
    adaptive_image = imageops.read_image(_frames(adaptive_record)[0])
    return {"rows": rows, "raw": raw_rows, "choice": choice, "fixedCost": record.get("launch"),
            "adaptive": {"samples": adaptive["samples"], "seconds": adaptive_record["result"]["frames"][0]["seconds"],
                         "psnr": round(imageops.psnr(adaptive_image, ref), 2), "ssim": round(imageops.ssim(adaptive_image, ref), 5)}}


def _latest(suite: str, relative: str) -> Path:
    candidates = sorted(runner.RAW_ROOT.glob(f"{suite}/*/{relative}"))
    if not candidates:
        raise SystemExit(f"run the {suite} suite first (missing {relative})")
    return candidates[-1]


def suite_speed(s: Session) -> dict:
    """Light-path preset against the default (12 bounces), both judged against the default 4096-sample
    reference of the ladder: SSIM then mixes noise and the bias of cutting bounces, which is what
    the eye sees. A fast 2048-sample reference separates the two."""
    reference_path = _latest("ladder", "ladder-denoised/s04096.png")
    ref = imageops.read_image(reference_path)
    job = {"engine": "CYCLES", "device": "GPU", "hiprt": s.args.hiprt, "width": 1080, "height": 1920, "denoise": True,
           "denoiseGpu": True, "samples": 64, "frames": [25], "camera": "dolly", "lightPaths": "fast",
           "ladder": [32, 64, 128, 256, 2048]}
    record = s.run("fast-ladder", job, profile="cycles-gpu-1080")
    fast_ref = imageops.read_image(s.root / "fast-ladder" / "s02048.png")
    rows = []
    for rung in record["result"]["ladder"]:
        image = imageops.read_image(rung["file"])
        rows.append({"samples": rung["samples"], "seconds": round(rung["seconds"], 2), "ssimVsDefaultRef": round(imageops.ssim(image, ref), 5),
                     "psnrVsDefaultRef": round(imageops.psnr(image, ref), 2), "ssimVsFastRef": round(imageops.ssim(image, fast_ref), 5),
                     "noise": round(imageops.high_frequency_noise(image), 3),
                     "meanLuma": round(float(imageops.luma(image).mean() * 255), 2)})
    adaptive = dict(job, ladder=None, adaptive=True, samples=256)
    adaptive_record = s.run("fast-adaptive-256", adaptive, profile="cycles-gpu-1080")
    image = imageops.read_image(_frames(adaptive_record)[0])
    paths = [Path(r["file"]) for r in record["result"]["ladder"]]
    _crop_strip([reference_path] + paths, (520, 1150, 260, 260), s.root / "fast-crop-desk.png")
    return {"rows": rows, "referenceMeanLuma": round(float(imageops.luma(ref).mean() * 255), 2), "reference": str(reference_path),
            "adaptive": {"seconds": round(adaptive_record["result"]["frames"][0]["seconds"], 2),
                         "ssimVsDefaultRef": round(imageops.ssim(image, ref), 5), "noise": round(imageops.high_frequency_noise(image), 3)}}


def _encode(frames_dir: Path, out: Path, encoder: str = "h264_amf") -> float:
    """MP4 at 30 fps; h264_amf with libx264 as the fallback (docs/index.html#cenario-3d-render)."""
    args = ["-c:v", "h264_amf", "-quality", "quality", "-rc", "vbr_peak", "-b:v", "14M", "-maxrate", "16M", "-bufsize", "32M"] \
        if encoder == "h264_amf" else ["-c:v", "libx264", "-preset", "slow", "-crf", "18"]
    start = time.perf_counter()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "30", "-start_number", "1", "-i", str(frames_dir / "f%04d.png"),
                    *args, "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(out)], check=True)
    return time.perf_counter() - start


def suite_flicker(s: Session) -> dict:
    frames = list(range(1, 61))
    out = {}
    cycles, _ = profile_job("cycles-gpu-hiprt-1080", s.args.samples)
    cycles.update(hiprt=s.args.hiprt, frames=frames, camera="dolly")
    record = s.run("cycles-60f", cycles, profile="cycles-gpu-1080")
    eevee, _ = profile_job("eevee-1080", s.args.samples)
    eevee.update(frames=frames, camera="dolly")
    eevee_record = s.run("eevee-60f", eevee, profile="eevee-1080")
    # Flat back-wall area left of the desk, and the floor in front of it (1080x1920 test frame).
    regions = {"wall": (slice(600, 1000), slice(120, 330)), "floor": (slice(1500, 1800), slice(200, 900))}
    for name, rec in (("cycles", record), ("eevee", eevee_record)):
        images = [imageops.read_image(p) for p in _frames(rec)]
        out[name] = {region: imageops.temporal_flicker(images, box) for region, box in regions.items()}
        mp4 = s.root / f"{name}-60f.mp4"
        out[name]["encodeSeconds"] = round(_encode(s.root / f"{name}-60f", mp4), 2)
        out[name]["mp4"] = str(mp4)
        out[name]["frames"] = rec.get("frames")
        out[name]["launch"] = rec.get("launch")
        out[name]["vram"] = rec.get("gpu", {}).get("peakDedicatedMiB")
        out[name]["ram"] = rec["cpu"]["peakWorkingSetMiB"]
    # Amplified difference of two consecutive Cycles frames, for the eye: x8 around mid-grey.
    np = __import__("numpy")
    a = imageops.read_image(s.root / "cycles-60f" / "f0030.png").astype(np.int16)
    b = imageops.read_image(s.root / "cycles-60f" / "f0031.png").astype(np.int16)
    imageops.write_png(s.root / "cycles-diff-30-31-x8.png", np.clip(128 + (a - b) * 8, 0, 255).astype(np.uint8))
    _crop_strip([s.root / "cycles-60f" / f"f{n:04d}.png" for n in (28, 29, 30, 31, 32)], (520, 1150, 260, 260),
                s.root / "cycles-crop-desk-28-32.png", scale=2)
    return out


def suite_flickerref(s: Session) -> dict:
    """Separates denoiser flicker from camera motion. Frames 29-31 of the flicker dolly are rendered at
    1024 samples as the reference; for every earlier flicker run, the error (frame - reference) is
    computed per frame, and its change between consecutive frames is what the eye reads as crawl.
    Motion cancels because both sequences move identically."""
    frames = [29, 30, 31]
    job, _ = profile_job("cycles-gpu-hiprt-1080", 1024)
    job.update(hiprt=s.args.hiprt, frames=frames, camera="dolly", dollyFrames=60)  # same move as the 60-frame runs
    record = s.run("reference-1024", job, profile="cycles-gpu-1080")
    np = __import__("numpy")
    refs = [imageops.luma(imageops.read_image(p)) * 255 for p in _frames(record)]
    regions = {"wall": (slice(600, 1000), slice(120, 330)), "floor": (slice(1500, 1800), slice(200, 900)),
               "underDesk": (slice(1150, 1400), slice(520, 900)), "full": (slice(None), slice(None))}
    out: dict = {"referenceSteady": record.get("frames", {}).get("steady")}
    for run_dir in sorted(runner.RAW_ROOT.glob("flicker/*/cycles-60f")):
        samples = json.loads((run_dir / "job.json").read_text(encoding="utf-8"))["samples"]
        errors = [imageops.luma(imageops.read_image(run_dir / f"f{n:04d}.png")) * 255 - ref for n, ref in zip(frames, refs)]
        row = {}
        for name, box in regions.items():
            static = float(np.mean([np.abs(e[box]).mean() for e in errors]))
            temporal = float(np.mean([np.abs(a[box] - b[box]).mean() for a, b in zip(errors, errors[1:])]))
            row[name] = {"meanAbsError": round(static, 3), "errorChangePerFrame": round(temporal, 3)}
        out[f"{run_dir.parent.name}-{samples}spp"] = row
    eevee_dirs = sorted(runner.RAW_ROOT.glob("flicker/*/eevee-60f"))
    if eevee_dirs:
        # EEVEE has no sampling noise: its frame-to-frame change against the Cycles reference is bias
        # moving with the camera, a floor for what this metric reports on a noise-free renderer.
        errors = [imageops.luma(imageops.read_image(eevee_dirs[-1] / f"f{n:04d}.png")) * 255 - ref for n, ref in zip(frames, refs)]
        out["eevee"] = {name: {"errorChangePerFrame": round(float(np.mean([np.abs(a[box] - b[box]).mean()
                                                                              for a, b in zip(errors, errors[1:])])), 3)}
                        for name, box in regions.items()}
    return out


def suite_determinism(s: Session) -> dict:
    profiles = ["workbench-540", "eevee-540", "eevee-1080", "cycles-gpu-hiprt-1080", "cycles-gpu-nohiprt-540", "cycles-cpu-540"]
    hashes: dict[str, dict] = {}
    for profile in profiles:
        job, backend = profile_job(profile, s.args.samples if "cpu" not in profile else 64)
        job.update(frames=[1, 30], camera="dolly")
        runs = []
        for attempt in (1, 2):
            record = s.run(f"{profile}-run{attempt}", job, backend=backend, profile=profile)
            runs.append({str(Path(f).name): {"pixels": imageops.pixel_hash(imageops.read_image(f)), "file": imageops.file_hash(f)}
                         for f in _frames(record)})
        hashes[profile] = {"runs": runs, "identical": runs[0] == runs[1], "job": job}
    baseline = {"stamp": s.stamp, "blender": runner.BLENDER_VERSION, "hashes": hashes}
    if s.args.compare:
        earlier = json.loads(Path(s.args.compare).read_text(encoding="utf-8"))
        baseline["comparedWith"] = s.args.compare
        baseline["sameAsBaseline"] = {p: earlier["hashes"].get(p, {}).get("runs", [None])[0] == hashes[p]["runs"][0] for p in hashes}
    (runner.RAW_ROOT / f"determinism-{s.stamp}.json").write_text(json.dumps(baseline, indent=1), encoding="utf-8")
    return baseline


def _label(path: Path, text: str, out: Path) -> None:
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vf",
                    f"drawtext=fontfile='C\\:/Windows/Fonts/segoeui.ttf':text='{text}':x=24:y=24:fontsize=44:fontcolor=white:box=1:boxcolor=black@0.6",
                    str(out)], check=True)


def _compare_runs(a_dir: Path, b_dir: Path) -> dict:
    np = __import__("numpy")
    rows = {}
    for a_path in sorted(a_dir.glob("f*.png")):
        a = imageops.read_image(a_path).astype(np.int16)
        b = imageops.read_image(b_dir / a_path.name).astype(np.int16)
        diff = np.abs(a - b).max(axis=2)
        rows[a_path.name] = {"identical": bool((diff == 0).all()), "maxDiff": int(diff.max()),
                             "pixelsDifferentPercent": round(float((diff > 0).mean() * 100), 4)}
    return rows


def suite_detdiag(s: Session) -> dict:
    """Where does run-to-run variation come from? Each variant renders frame 1 twice; a variant that is
    identical isolates the stage that is not (OIDN on the GPU, the GPU path tracer, EEVEE per backend)."""
    variants = {
        "cycles-gpu-raw": ({"engine": "CYCLES", "device": "GPU", "hiprt": True, "samples": 64, "denoise": False}, "vulkan", 12),
        "cycles-gpu-oidn-cpu": ({"engine": "CYCLES", "device": "GPU", "hiprt": True, "samples": 64, "denoise": True, "denoiseGpu": False}, "vulkan", 12),
        "cycles-cpu-raw": ({"engine": "CYCLES", "device": "CPU", "samples": 64, "denoise": False}, "vulkan", 12),
        "cycles-cpu-oidn-1thread": ({"engine": "CYCLES", "device": "CPU", "samples": 16, "denoise": True, "denoiseGpu": False}, "vulkan", 1),
        "eevee-opengl": ({"engine": "EEVEE", "samples": 64}, "opengl", 12),
    }
    out = {}
    for name, (fields, backend, threads) in variants.items():
        job = {"width": 540, "height": 960, "frames": [1], **fields}
        dirs = []
        for attempt in (1, 2):
            s.run(f"{name}-run{attempt}", job, backend=backend, threads=threads, profile=name)
            dirs.append(s.root / f"{name}-run{attempt}")
        out[name] = _compare_runs(*dirs)
    return out


def suite_shadow(s: Session) -> dict:
    out = {}
    tiles = []
    for mode in ("layer", "card"):
        for engine in ("eevee", "cycles"):
            profile = f"{engine}-1080" if engine == "eevee" else "cycles-gpu-hiprt-1080"
            job, backend = profile_job(profile, s.args.samples)
            job.update(frames=[1], person=mode)
            if engine == "cycles":
                job["hiprt"] = s.args.hiprt
            name = f"{engine}-{mode}"
            record = s.run(name, job, backend=backend, profile=profile)
            frame = Path(_frames(record)[0])
            final = s.root / f"{name}-final.png"
            if mode == "layer":
                person = imageops.read_image(record["result"]["personPass"]["file"], alpha=True)
                imageops.write_png(final, imageops.over(imageops.read_image(frame), person))
            else:
                imageops.write_png(final, imageops.read_image(frame))
            labelled = s.root / f"{name}-label.png"
            _label(final, f"{engine.upper()} {'camada' if mode == 'layer' else 'cartao'}", labelled)
            tiles.append(labelled)
            out[name] = {"frames": record.get("frames"), "vram": record.get("gpu", {}).get("peakDedicatedMiB")}
    grid = s.root / "shadow-grid.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", *sum((["-i", str(t)] for t in tiles), []), "-filter_complex",
                    "[0][1][2][3]xstack=inputs=4:layout=0_0|w0_0|0_h0|w0_h0,scale=1080:-1", str(grid)], check=True)
    _crop_strip([s.root / f"{n}-final.png" for n in ("eevee-layer", "cycles-layer", "eevee-card", "cycles-card")],
                (180, 1000, 560, 720), s.root / "shadow-crop.png")
    out["grid"] = str(grid)
    return out


def suite_budget(s: Session) -> dict:
    variants = [("empty", {"room": False}), ("room", {}), ("tex24", {"stress": {"textures": 24}}),
                ("tex48", {"stress": {"textures": 48}}), ("tri2m", {"stress": {"triangles": 2_000_000}}),
                ("tri6m", {"stress": {"triangles": 6_000_000}})]
    out: dict = {}
    rx = s.luid["rx"]["description"]
    for engine_profile in ("cycles-gpu-hiprt-1080", "eevee-1080"):
        for name, extra in variants:
            if engine_profile.startswith("eevee") and name in ("tex24", "tri2m"):
                continue
            job, backend = profile_job(engine_profile, 16)
            job.update(frames=[1, 2], **extra)
            if engine_profile.startswith("cycles"):
                job["hiprt"] = s.args.hiprt
            record = s.run(f"{engine_profile.split('-')[0]}-{name}", job, backend=backend, profile=engine_profile)
            out[f"{engine_profile}/{name}"] = {"vramMiB": record.get("gpu", {}).get("peakDedicatedMiB", {}).get(rx),
                                               "ramMiB": record["cpu"]["peakWorkingSetMiB"], "privateMiB": record["cpu"]["peakPrivateMiB"],
                                               "triangles": record["result"].get("triangles"), "images": len(record["result"].get("images", [])),
                                               "steady": record.get("frames", {}).get("steady")}
    return out


def suite_calibrate(s: Session) -> dict:
    frames = [1, 30, 60]
    out: dict = {}
    cycles, _ = profile_job("cycles-gpu-hiprt-1080", s.args.samples)
    cycles.update(hiprt=s.args.hiprt, frames=frames, camera="dolly")
    reference = s.run("cycles", cycles, profile="cycles-gpu-1080")
    variants = {"eevee-default": {}, "eevee-no-raytracing": {"raytracing": False}, "eevee-128": {"samples": 128},
                "eevee-fast-gi": {"eeveeGi": "fast"}}
    if s.args.only_variant:
        variants = {k: v for k, v in variants.items() if k in s.args.only_variant}
    for name, extra in variants.items():
        job, _ = profile_job("eevee-1080", s.args.samples)
        job.update(frames=frames, camera="dolly", **extra)
        record = s.run(name, job, profile="eevee-1080")
        rows = []
        for cyc, eev in zip(_frames(reference), _frames(record)):
            a, b = imageops.read_image(cyc), imageops.read_image(eev)
            ra, rb = imageops.region_stats(a), imageops.region_stats(b)
            rows.append({"frame": Path(cyc).name, "psnr": round(imageops.psnr(a, b), 2), "ssim": round(imageops.ssim(a, b), 4),
                         "meanLumaCycles": round(float(imageops.luma(a).mean() * 255), 2),
                         "meanLumaEevee": round(float(imageops.luma(b).mean() * 255), 2),
                         "regionsCycles": ra, "regionsEevee": rb})
        out[name] = {"rows": rows, "steady": record.get("frames", {}).get("steady")}
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", _frames(reference)[0], "-i", _frames(record)[0], "-filter_complex",
                        "hstack,scale=1080:-1", str(s.root / f"sbs-{name}.png")], check=True)
    return out


def suite_previews(s: Session) -> dict:
    take = list(range(1, 241))
    keys = [1, 48, 96, 144, 192, 240]
    runs = {
        "N1": ("workbench-540", keys, {}),
        "N2": ("workbench-540", take, {}),
        "N3": ("eevee-540", keys, {}),
        "N4": ("cycles-gpu-hiprt-1080", [1, 120, 240], {"hiprt": s.args.hiprt}),
        "N6": ("eevee-540", take, {}),
    }
    out: dict = {}
    for level, (profile, frames, extra) in runs.items():
        job, backend = profile_job(profile, s.args.samples)
        job.update(frames=frames, camera="dolly", **extra)
        record = s.run(f"{level}-{profile}", job, backend=backend, profile=profile)
        launch = record.get("launch", {})
        out[level] = {"profile": profile, "frames": len(frames), "wall": launch.get("total"), "launch": launch,
                      "summary": record.get("frames"), "vram": record.get("gpu", {}).get("peakDedicatedMiB"),
                      "ram": record["cpu"]["peakWorkingSetMiB"]}
        if len(frames) == len(take):
            out[level]["encodeSeconds"] = round(_encode(s.root / f"{level}-{profile}", s.root / f"{level}.mp4"), 2)
    return out


def suite_startup(s: Session) -> dict:
    out: dict = {}
    for backend in ("opengl", "vulkan"):
        walls = []
        for _ in range(3):
            start = time.perf_counter()
            subprocess.run([str(runner.BLENDER), "-b", "--factory-startup", "--gpu-backend", backend, "--python-expr", "import bpy"],
                           capture_output=True, check=True, timeout=300)
            walls.append(round(time.perf_counter() - start, 3))
        out[f"bare-{backend}"] = {"walls": walls, "median": statistics.median(walls)}
    # Blender keeps compiled shaders in %LOCALAPPDATA%\Blender Foundation\Blender\Cache (vk-spirv-cache,
    # vk-pipeline-cache, gl-shader-cache) and the AMD driver keeps its own caches. Blender resolves that
    # folder through the Windows known-folder API, not the LOCALAPPDATA variable (checked on 16/12/2026:
    # an empty LOCALAPPDATA still gave warm first frames), so a cold launch cannot be forced without
    # moving the user's cache. These sessions measure the warm cost that every render after the first
    # pays; the first-ever (cold) launch is recorded from the first F0 run in benchmarks.md.
    for engine, profile in (("eevee", "eevee-540"), ("cycles", "cycles-gpu-hiprt-540")):
        job, _ = profile_job(profile, 64)
        job.update(frames=[1, 2, 3])
        if engine == "cycles":
            job["hiprt"] = s.args.hiprt
        for attempt in ("session1", "session2", "session3"):
            record = s.run(f"{engine}-{attempt}", job, profile=profile)
            out[f"{engine}-{attempt}"] = {"launch": record.get("launch"), "frames": record.get("frames")}
    return out


SUITES = {"detdiag": suite_detdiag, "backend": suite_backend, "hipmask": suite_hipmask, "speed": suite_speed, "flickerref": suite_flickerref, "matrix": suite_matrix, "ladder": suite_ladder, "flicker": suite_flicker,
          "determinism": suite_determinism, "shadow": suite_shadow, "budget": suite_budget, "calibrate": suite_calibrate,
          "previews": suite_previews, "startup": suite_startup}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("suites", nargs="+", choices=sorted(SUITES))
    parser.add_argument("--samples", type=int, default=DELIVERY_SAMPLES, help="Cycles samples of the delivery profile")
    parser.add_argument("--no-hiprt", dest="hiprt", action="store_false", help="Cycles GPU without HIP-RT where one profile is used")
    parser.add_argument("--light-paths", choices=["default", "fast"], default="default",
                        help="Cycles light-path preset of the profiles (fast: 4 bounces, no caustics, indirect clamp)")
    parser.add_argument("--only-variant", nargs="*", help="calibrate: run only these EEVEE variants")
    parser.add_argument("--compare", help="determinism: earlier determinism-<stamp>.json to compare with (after a reboot)")
    args = parser.parse_args(argv)
    runner.env_check()
    global LIGHT_PATHS
    LIGHT_PATHS = args.light_paths
    with runner.held_lock(log=lambda event: print(f"[lock] {event}", flush=True)):
        for name in args.suites:
            session = Session(name, args)
            session.save(SUITES[name](session))
    return 0


if __name__ == "__main__":
    sys.exit(main())

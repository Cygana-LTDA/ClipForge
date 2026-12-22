"""Starts the builder in Blender and watches it (docs/index.html#cenario-3d-render and #cenario-3d-memoria).

Command (F0, benchmarks.md sections 1 and 8, decided by the user on 16/12/2026):

    blender -b --factory-startup --gpu-backend vulkan --gpu-device <RX> --gpu-device-no-fallback
            -t <profile threads> -P scene3d/builder/main.py -- --input <render-input.json>

- Vulkan picks the GPU by flag; the id (`vendor/device/index`) is read by name from
  `--gpu-device help` once per process, because the index can change with drivers or monitors.
  Without `--gpu-device-no-fallback` Blender quietly uses the saved preference on a mismatch.
- HIP_VISIBLE_DEVICES=0 hides the Ryzen iGPU from Cycles (it still got a 141 MiB HIP context when
  only unticked) - the same variable the narration worker uses.
- `--factory-startup` ignores the machine's preferences and add-ons.

The process has a timeout (docs/index.html#cenario-3d-memoria): when it expires Blender is killed and the
render fails with render.timeout - never a silent drop of quality. Ctrl+C kills it too. Its stdout
is untrusted: only `SCENE3D {json}` lines are parsed (bounded), and result.json is checked by the
caller against what was asked.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import threading
import time
from pathlib import Path

from .tools import blender_path, gpu_name

BUILDER = Path(__file__).resolve().parents[1] / "builder"
MAIN = "main.py"            # the room builder; `run(script=)` picks another entry point of that folder
EVENT_PREFIX = "SCENE3D "
MAX_EVENT_LINE = 20_000


class BlenderError(RuntimeError):
    def __init__(self, code: str, message: str, log: Path | None = None):
        self.code = code
        self.log = log
        super().__init__(message + (f" (log: {log})" if log else ""))


_device_cache: dict = {}


def vulkan_device_id(executable: Path, name: str) -> str:
    key = (str(executable), name)
    if key not in _device_cache:
        out = subprocess.run([str(executable), "-b", "--factory-startup", "--gpu-backend", "vulkan", "--gpu-device",
                              "help"], capture_output=True, text=True, errors="replace", timeout=120).stdout
        for line in out.splitlines():
            m = re.match(r"\s*(\d+)\s+([0-9a-f]+/[0-9a-f]+/[0-9a-f]+)\s+(.*\S)", line)
            if m and name in m.group(3):
                _device_cache[key] = m.group(2)
                break
        else:
            raise BlenderError("blender.gpu_missing", f"o Blender não lista a GPU Vulkan {name!r}; o render só roda "
                                                      f"no desktop com a RX:\n{out[-800:]}")
    return _device_cache[key]


class Blender:
    """How to start the builder. `prefix` replaces the whole Blender part of the command (tests run
    a fake builder with the same protocol); otherwise the pinned Blender with the F0 flags."""

    def __init__(self, executable: Path | None = None, prefix: list[str] | None = None, gpu: str | None = None):
        self.prefix = prefix
        self.executable = None if prefix else (Path(executable) if executable else blender_path())
        self.gpu = gpu or gpu_name()

    def command(self, input_path: Path, threads: int, script: str = MAIN) -> list[str]:
        if self.prefix:
            return [*self.prefix, "--", "--input", str(input_path)]
        device = vulkan_device_id(self.executable, self.gpu)
        return [str(self.executable), "-b", "--factory-startup", "--gpu-backend", "vulkan", "--gpu-device", device,
                "--gpu-device-no-fallback", "-t", str(threads), "-P", str(BUILDER / script), "--", "--input", str(input_path)]

    def environment(self) -> dict:
        env = dict(os.environ)
        env["HIP_VISIBLE_DEVICES"] = "0"
        env["CLIPFORGE_SCENE3D_GPU_NAME"] = self.gpu
        env.setdefault("PYTHONUTF8", "1")
        return env

    def run(self, input_path: Path, threads: int, timeout: float, log_path: Path, on_event=None,
            script: str = MAIN) -> int:
        """Runs one builder session; returns its exit code. Raises BlenderError on timeout."""
        cmd = self.command(input_path, threads, script)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with open(log_path, "w", encoding="utf-8", errors="replace") as log:
            log.write(" ".join(cmd) + "\n")
            log.flush()
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=self.environment(),
                                    cwd=str(Path(input_path).parent))

            def pump():
                for raw in iter(proc.stdout.readline, b""):
                    line = raw.decode("utf-8", "replace").rstrip("\r\n")
                    log.write(line + "\n")
                    if on_event and line.startswith(EVENT_PREFIX) and len(line) < MAX_EVENT_LINE:
                        try:
                            event = json.loads(line[len(EVENT_PREFIX):])
                        except ValueError:
                            continue
                        if isinstance(event, dict):
                            on_event(event)

            reader = threading.Thread(target=pump, daemon=True)
            reader.start()
            deadline = time.monotonic() + timeout
            try:
                while True:
                    try:
                        code = proc.wait(timeout=max(0.05, min(1.0, deadline - time.monotonic())))
                        break
                    except subprocess.TimeoutExpired:
                        if time.monotonic() >= deadline:
                            proc.kill()
                            proc.wait()
                            reader.join(5)
                            raise BlenderError("render.timeout", f"o Blender passou do tempo-limite de {timeout:.0f} s "
                                                                 "e foi encerrado", log_path) from None
            except BaseException:
                # KeyboardInterrupt (cancel) or the timeout above: never leave Blender running
                if proc.poll() is None:
                    proc.kill()
                    proc.wait()
                raise
            reader.join(10)
        return code

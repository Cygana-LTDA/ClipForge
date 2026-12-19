"""Windows process and system counters for the Cenário 3D F0 benchmarks (ctypes, no new dependency).

- Peak RAM of the Blender process: `GetProcessMemoryInfo` (PeakWorkingSetSize and the peak private
  commit, PeakPagefileUsage). Both are monotonic for the life of the process, so polling them and
  keeping the last good read gives the peak, missing at most the growth of the last poll interval.
- External CPU load: `GetSystemTimes` against the Blender process's own `GetProcessTimes`. Other
  agents may run CPU-heavy tests on this machine; a run whose foreign load is high is flagged and
  repeated (task rule), instead of silently entering the averages.

The same kernel32 calls are the ones the machine scheduler (docs/index.html#agendador-regras) uses, which keeps
these numbers comparable with what it will read.
"""

from __future__ import annotations

import ctypes
import os
import threading
import time
from ctypes import wintypes

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_psapi = ctypes.WinDLL("psapi", use_last_error=True)

PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
PROCESS_VM_READ = 0x0010


class _FILETIME(ctypes.Structure):
    _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]

    def value(self) -> int:
        return (self.high << 32) | self.low  # 100 ns units


class _PMC(ctypes.Structure):
    _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


_k32.OpenProcess.restype = wintypes.HANDLE
_k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(_FILETIME)] * 4
_k32.GetSystemTimes.argtypes = [ctypes.POINTER(_FILETIME)] * 3
_psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PMC), wintypes.DWORD]


def system_times() -> tuple[int, int]:
    """(busy, total) in 100 ns units, summed over all logical processors. Kernel time includes idle."""
    idle, kernel, user = _FILETIME(), _FILETIME(), _FILETIME()
    if not _k32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
        raise OSError(ctypes.get_last_error(), "GetSystemTimes")
    total = kernel.value() + user.value()
    return total - idle.value(), total


def external_load(system_busy: int, system_total: int, process_cpu: int) -> float:
    """Share of the machine's CPU used by everything except the measured process, 0..1."""
    if system_total <= 0:
        return 0.0
    return max(0.0, (system_busy - process_cpu) / system_total)


def _cpu_of(handle) -> int:
    created, exited, kernel, user = _FILETIME(), _FILETIME(), _FILETIME(), _FILETIME()
    if _k32.GetProcessTimes(handle, ctypes.byref(created), ctypes.byref(exited), ctypes.byref(kernel), ctypes.byref(user)):
        return kernel.value() + user.value()
    return 0


class ProcessMonitor:
    """Polls one process until it exits; `.result()` returns peaks and CPU shares."""

    def __init__(self, pid: int, interval: float = 0.25) -> None:
        self.handle = _k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ, False, pid)
        if not self.handle:
            raise OSError(ctypes.get_last_error(), f"OpenProcess({pid})")
        self.interval = interval
        self.peak_working_set = 0
        self.peak_private = 0
        self.cpu_100ns = 0
        self.max_external = 0.0  # worst 1 s window of foreign load
        self.excluded: list[int] = []  # handles of our own helpers (the GPU sampler), not foreign load
        self.excluded_start = 0
        self._stop = threading.Event()
        self._sys_start = system_times()
        self._t0 = time.perf_counter()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def exclude(self, pid: int) -> None:
        """Counts `pid` (a helper we started, e.g. the PowerShell GPU sampler) as ours, not as external load."""
        handle = _k32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
        if handle:
            self.excluded.append(handle)
            self.excluded_start += _cpu_of(handle)

    def excluded_cpu(self) -> int:
        return sum(_cpu_of(handle) for handle in self.excluded) - self.excluded_start

    def _read(self) -> None:
        counters = _PMC()
        counters.cb = ctypes.sizeof(_PMC)
        if _psapi.GetProcessMemoryInfo(self.handle, ctypes.byref(counters), counters.cb):
            self.peak_working_set = max(self.peak_working_set, counters.PeakWorkingSetSize)
            self.peak_private = max(self.peak_private, counters.PeakPagefileUsage)
        created, exited, kernel, user = _FILETIME(), _FILETIME(), _FILETIME(), _FILETIME()
        if _k32.GetProcessTimes(self.handle, ctypes.byref(created), ctypes.byref(exited), ctypes.byref(kernel), ctypes.byref(user)):
            self.cpu_100ns = kernel.value() + user.value()

    def _loop(self) -> None:
        window_sys, window_cpu, window_t = system_times(), self.cpu_100ns + self.excluded_cpu(), time.perf_counter()
        while not self._stop.is_set():
            self._read()
            now = time.perf_counter()
            if now - window_t >= 1.0:
                busy, total = system_times()
                ours = self.cpu_100ns + self.excluded_cpu()
                share = external_load(busy - window_sys[0], total - window_sys[1], ours - window_cpu)
                self.max_external = max(self.max_external, share)
                window_sys, window_cpu, window_t = (busy, total), ours, now
            self._stop.wait(self.interval)

    def stop(self) -> dict:
        self._stop.set()
        self._thread.join()
        self._read()  # works after exit while our handle keeps the process object alive
        busy, total = system_times()
        wall = time.perf_counter() - self._t0
        helpers = self.excluded_cpu()
        _k32.CloseHandle(self.handle)
        for handle in self.excluded:
            _k32.CloseHandle(handle)
        logical = os.cpu_count() or 1
        return {
            "peakWorkingSetMiB": round(self.peak_working_set / 2**20, 1),
            "peakPrivateMiB": round(self.peak_private / 2**20, 1),
            "processCpuSeconds": round(self.cpu_100ns / 1e7, 2),
            "processCpuShare": round(self.cpu_100ns / 1e7 / max(wall, 1e-6) / logical, 3),
            "helperCpuSeconds": round(helpers / 1e7, 2),
            "externalCpuShare": round(external_load(busy - self._sys_start[0], total - self._sys_start[1], self.cpu_100ns + helpers), 3),
            "maxExternalCpuShare1s": round(self.max_external, 3),
        }

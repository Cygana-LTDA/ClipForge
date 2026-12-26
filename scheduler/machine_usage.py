"""CPU, RAM and VRAM in use on this Windows machine, read through ctypes (no new dependency).

Used by the machine scheduler (scheduler.py) before it admits a job (docs/index.html#agendador-regras,
«Medição»). Nothing here opens a PowerShell: gpu-sampler.ps1 of the benchmarks takes ~1 s per sample.

| Resource    | API (Microsoft Learn)                                                       |
|-------------|-----------------------------------------------------------------------------|
| CPU         | kernel32 GetSystemTimes: busy = (dKernel + dUser - dIdle) / (dKernel + dUser), the kernel time includes the idle time |
| RAM         | kernel32 GlobalMemoryStatusEx: ullTotalPhys - ullAvailPhys (dwLength set before the call) |
| VRAM total  | DXGI IDXGIFactory1::EnumAdapters1 + IDXGIAdapter1::GetDesc1, DedicatedVideoMemory of the RX |
| VRAM in use | PDH `\\GPU Adapter Memory(*)\\Dedicated Usage` added with PdhAddEnglishCounterW (the `\\Memory` and other system counters come back translated on a pt-BR Windows; the English call is language-neutral), summed over the instances whose name carries the RX LUID |

- The LUID changes at every boot, so it is read when the monitor starts, never stored.
- VRAM in use counts every process on the card (browser, games, Windows itself): that is the point,
  the scheduler must see what is left.
- `UsageMonitor.read()` returns the highest value of the recent samples (3 within 6 s), so a dip of
  one instant does not admit a job the machine cannot hold.
- Off Windows, or when an API fails, the value is None and the scheduler says «sem medição» instead
  of guessing.
"""
from __future__ import annotations

import os
import struct
import sys
import time
from collections import deque
from dataclasses import dataclass, field

MIB = 1024 * 1024
WINDOW_S = 6.0
SAMPLES = 3
PDH_MORE_DATA = 0x800007D2
PDH_FMT_LARGE = 0x00000400
DXGI_ADAPTER_FLAG_SOFTWARE = 2
VRAM_COUNTER = r"\GPU Adapter Memory(*)\Dedicated Usage"
PROCESS_VRAM_COUNTER = r"\GPU Process Memory(*)\Dedicated Usage"      # bytes, one instance per process and adapter
GPU_TIME_COUNTER = r"\GPU Engine(*)\Running Time"      # 100 ns, one instance per process and engine
# SYSTEM_PROCESS_INFORMATION on a 64-bit Windows: the next entry, threads and private working set at 0; the rest at 32 and 80
_PROCESS_HEAD, _PROCESS_BORN, _PROCESS_IDS = struct.Struct("<IIq"), struct.Struct("<q"), struct.Struct("<QQ")
_table_bytes = 1 << 18


@dataclass(frozen=True)
class Usage:
    """One reading. Every field may be None (not measurable here)."""
    cpu_percent: float | None = None
    ram_used_mib: float | None = None
    ram_total_mib: float | None = None
    vram_used_mib: float | None = None
    vram_total_mib: float | None = None
    gpu_name: str | None = None
    commit_used_mib: float | None = None
    commit_limit_mib: float | None = None

    @staticmethod
    def from_json(data: dict) -> "Usage":
        """The injected reading of the tests (scheduler: $CLIPFORGE_SCHEDULER_USAGE=file:<path>)."""
        def num(key):
            v = data.get(key)
            return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else None
        name = data.get("gpuName")
        return Usage(num("cpuPercent"), num("ramUsedMiB"), num("ramTotalMiB"), num("vramUsedMiB"),
                     num("vramTotalMiB"), name if isinstance(name, str) else None,
                     num("commitUsedMiB"), num("commitLimitMiB"))

    def to_json(self) -> dict:
        return {"cpuPercent": self.cpu_percent, "ramUsedMiB": self.ram_used_mib, "ramTotalMiB": self.ram_total_mib,
                "vramUsedMiB": self.vram_used_mib, "vramTotalMiB": self.vram_total_mib, "gpuName": self.gpu_name,
                "commitUsedMiB": self.commit_used_mib, "commitLimitMiB": self.commit_limit_mib}


@dataclass(frozen=True)
class Adapter:
    description: str
    vendor_id: int
    dedicated_mib: float
    luid_high: int
    luid_low: int
    flags: int

    @property
    def luid_token(self) -> str:
        """How the LUID appears in the GPU performance-counter instance names (gpu-sampler.ps1)."""
        return f"luid_0x{self.luid_high & 0xFFFFFFFF:08x}_0x{self.luid_low & 0xFFFFFFFF:08x}"


def pick_adapter(adapters: list[Adapter], hint: str | None) -> Adapter | None:
    """The RX: the adapter whose name contains the hint (machine.json gpuNameHint), else the
    hardware adapter with the most dedicated memory, which on the desktop is the RX, never the
    Ryzen's integrated GPU (the same rule as Animation:GpuNameHint and Narration:Gpu:DeviceName)."""
    hardware = [a for a in adapters if not a.flags & DXGI_ADAPTER_FLAG_SOFTWARE]
    if hint:
        named = [a for a in hardware if hint.lower() in a.description.lower()]
        if named:
            return named[0]
    return max(hardware, key=lambda a: a.dedicated_mib, default=None)


if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _ntdll = ctypes.WinDLL("ntdll")
    _ntdll.NtQuerySystemInformation.argtypes = [ctypes.c_int, ctypes.c_void_p, wintypes.ULONG, ctypes.POINTER(wintypes.ULONG)]
    _ntdll.NtQuerySystemInformation.restype = ctypes.c_uint32

    class _FileTime(ctypes.Structure):
        _fields_ = [("low", wintypes.DWORD), ("high", wintypes.DWORD)]

        @property
        def ticks(self) -> int:
            return (self.high << 32) | self.low

    class _MemoryStatusEx(ctypes.Structure):
        _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD),
                    ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                    ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                    ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                    ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]

    _k32.GetSystemTimes.argtypes = [ctypes.POINTER(_FileTime)] * 3
    _k32.GetSystemTimes.restype = wintypes.BOOL
    _k32.GlobalMemoryStatusEx.argtypes = [ctypes.POINTER(_MemoryStatusEx)]
    _k32.GlobalMemoryStatusEx.restype = wintypes.BOOL

    def _system_times() -> tuple[int, int, int] | None:
        idle, kernel, user = _FileTime(), _FileTime(), _FileTime()
        if not _k32.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kernel), ctypes.byref(user)):
            return None
        return idle.ticks, kernel.ticks, user.ticks

    def memory() -> tuple[float, float, float, float] | None:
        """(total MiB, in use MiB, commit in use MiB, commit limit MiB) of physical memory."""
        st = _MemoryStatusEx()
        st.dwLength = ctypes.sizeof(_MemoryStatusEx)
        if not _k32.GlobalMemoryStatusEx(ctypes.byref(st)):
            return None
        return (st.ullTotalPhys / MIB, (st.ullTotalPhys - st.ullAvailPhys) / MIB,
                (st.ullTotalPageFile - st.ullAvailPageFile) / MIB, st.ullTotalPageFile / MIB)

    # --- DXGI (COM through the vtable; same calls as animation/render/tools/dxgi-adapters.ps1) ---
    class _Guid(ctypes.Structure):
        _fields_ = [("d1", wintypes.DWORD), ("d2", wintypes.WORD), ("d3", wintypes.WORD), ("d4", ctypes.c_ubyte * 8)]

    _IID_IDXGIFactory1 = _Guid(0x770AAE78, 0xF26F, 0x4DBA, (ctypes.c_ubyte * 8)(0xA8, 0x29, 0x25, 0x3C, 0x83, 0xD1, 0xB3, 0x87))

    class _AdapterDesc1(ctypes.Structure):
        _fields_ = [("Description", ctypes.c_wchar * 128), ("VendorId", ctypes.c_uint), ("DeviceId", ctypes.c_uint),
                    ("SubSysId", ctypes.c_uint), ("Revision", ctypes.c_uint), ("DedicatedVideoMemory", ctypes.c_size_t),
                    ("DedicatedSystemMemory", ctypes.c_size_t), ("SharedSystemMemory", ctypes.c_size_t),
                    ("LuidLowPart", wintypes.DWORD), ("LuidHighPart", wintypes.LONG), ("Flags", ctypes.c_uint)]

    _HRESULT = ctypes.c_long
    # vtable slots: IUnknown 0-2 (Release = 2), IDXGIObject 3-6, IDXGIFactory 7-11, IDXGIFactory1.EnumAdapters1 = 12;
    # IDXGIAdapter 7-9, IDXGIAdapter1.GetDesc1 = 10.
    _RELEASE, _ENUM_ADAPTERS1, _GET_DESC1 = 2, 12, 10

    def _method(obj: ctypes.c_void_p, index: int, *argtypes):
        vtbl = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        return ctypes.WINFUNCTYPE(_HRESULT, ctypes.c_void_p, *argtypes)(vtbl[index])

    def list_adapters() -> list[Adapter]:
        try:
            dxgi = ctypes.WinDLL("dxgi")
        except OSError:
            return []
        dxgi.CreateDXGIFactory1.argtypes = [ctypes.POINTER(_Guid), ctypes.POINTER(ctypes.c_void_p)]
        dxgi.CreateDXGIFactory1.restype = _HRESULT
        factory = ctypes.c_void_p()
        if dxgi.CreateDXGIFactory1(ctypes.byref(_IID_IDXGIFactory1), ctypes.byref(factory)) != 0 or not factory:
            return []
        out = []
        try:
            enum = _method(factory, _ENUM_ADAPTERS1, ctypes.c_uint, ctypes.POINTER(ctypes.c_void_p))
            for i in range(32):
                adapter = ctypes.c_void_p()
                if enum(factory, i, ctypes.byref(adapter)) != 0:      # DXGI_ERROR_NOT_FOUND ends the list
                    break
                try:
                    desc = _AdapterDesc1()
                    if _method(adapter, _GET_DESC1, ctypes.POINTER(_AdapterDesc1))(adapter, ctypes.byref(desc)) == 0:
                        out.append(Adapter(desc.Description, desc.VendorId, desc.DedicatedVideoMemory / MIB,
                                           desc.LuidHighPart, desc.LuidLowPart, desc.Flags))
                finally:
                    _method(adapter, _RELEASE)(adapter)
        finally:
            _method(factory, _RELEASE)(factory)
        return out

    # --- PDH ---
    class _FmtValue(ctypes.Structure):
        class _U(ctypes.Union):
            _fields_ = [("longValue", ctypes.c_long), ("doubleValue", ctypes.c_double),
                        ("largeValue", ctypes.c_longlong), ("str", ctypes.c_void_p)]
        _anonymous_ = ("u",)
        _fields_ = [("CStatus", wintypes.DWORD), ("u", _U)]

    class _FmtItem(ctypes.Structure):
        _fields_ = [("szName", ctypes.c_wchar_p), ("FmtValue", _FmtValue)]

    class RawCounter:
        """A raw PDH counter with instances: one collection gives the value of each one."""

        def __init__(self, path: str):
            self.pdh = ctypes.WinDLL("pdh")
            self.pdh.PdhOpenQueryW.argtypes = [wintypes.LPCWSTR, ctypes.c_size_t, ctypes.POINTER(ctypes.c_void_p)]
            self.pdh.PdhAddEnglishCounterW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR, ctypes.c_size_t,
                                                       ctypes.POINTER(ctypes.c_void_p)]
            self.pdh.PdhCollectQueryData.argtypes = [ctypes.c_void_p]
            self.pdh.PdhGetFormattedCounterArrayW.argtypes = [ctypes.c_void_p, wintypes.DWORD,
                                                              ctypes.POINTER(wintypes.DWORD),
                                                              ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
            self.pdh.PdhCloseQuery.argtypes = [ctypes.c_void_p]
            for f in ("PdhOpenQueryW", "PdhAddEnglishCounterW", "PdhCollectQueryData",
                      "PdhGetFormattedCounterArrayW", "PdhCloseQuery"):
                getattr(self.pdh, f).restype = wintypes.DWORD
            self.query, self.counter = ctypes.c_void_p(), ctypes.c_void_p()
            if self.pdh.PdhOpenQueryW(None, 0, ctypes.byref(self.query)) != 0:
                raise OSError("PdhOpenQueryW falhou")
            if self.pdh.PdhAddEnglishCounterW(self.query, path, 0, ctypes.byref(self.counter)) != 0:
                self.close()
                raise OSError("PdhAddEnglishCounterW falhou")

        def read(self) -> list[tuple[str, int]] | None:
            if self.pdh.PdhCollectQueryData(self.query) != 0:
                return None
            size, count = wintypes.DWORD(0), wintypes.DWORD(0)
            rc = self.pdh.PdhGetFormattedCounterArrayW(self.counter, PDH_FMT_LARGE, ctypes.byref(size),
                                                       ctypes.byref(count), None)
            if rc != PDH_MORE_DATA or size.value == 0:
                return None
            buf = ctypes.create_string_buffer(size.value)
            if self.pdh.PdhGetFormattedCounterArrayW(self.counter, PDH_FMT_LARGE, ctypes.byref(size),
                                                     ctypes.byref(count), buf) != 0:
                return None
            items = ctypes.cast(buf, ctypes.POINTER(_FmtItem))
            return [((items[i].szName or "").lower(), items[i].FmtValue.largeValue) for i in range(count.value)
                    if items[i].FmtValue.CStatus in (0, 1)]                      # PDH_CSTATUS_VALID/NEW_DATA

        def close(self) -> None:
            if self.query:
                self.pdh.PdhCloseQuery(self.query)
                self.query = ctypes.c_void_p()

    class VramCounter(RawCounter):
        """`\\GPU Adapter Memory(*)\\Dedicated Usage` (bytes) summed over the instances of one adapter LUID."""

        def __init__(self, luid_token: str):
            self.token = luid_token.lower()
            super().__init__(VRAM_COUNTER)

        def read_mib(self) -> float | None:
            values = self.read()
            return None if values is None else sum(value for name, value in values if self.token in name) / MIB
else:
    def _system_times():
        try:
            with open("/proc/stat", encoding="ascii") as f:
                parts = [int(x) for x in f.readline().split()[1:]]
            idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
            user = parts[0] + parts[1]
            return idle, sum(parts) - user, user          # like GetSystemTimes: "kernel" includes idle
        except (OSError, ValueError, IndexError):
            return None

    def memory():
        try:
            info = {}
            with open("/proc/meminfo", encoding="ascii") as f:
                for line in f:
                    k, v = line.split(":", 1)
                    info[k] = int(v.split()[0]) / 1024
            return info["MemTotal"], info["MemTotal"] - info["MemAvailable"], None, None
        except (OSError, ValueError, KeyError):
            return None

    def list_adapters() -> list[Adapter]:
        return []

    VramCounter = RawCounter = None


def gpu_seconds() -> dict[int, float]:
    """{pid: seconds its work ran on the engines of any GPU}, since each process started; empty when Windows does
    not say. Two readings tell a job that only uses the card from a stuck one."""
    if RawCounter is None:
        return {}
    try:
        counter = RawCounter(GPU_TIME_COUNTER)
    except OSError:
        return {}
    try:
        out: dict[int, float] = {}
        for name, value in counter.read() or []:
            pid = name.split("_")[1] if name.startswith("pid_") else ""      # pid_1234_luid_0x…_phys_0_eng_0_engtype_3d
            if pid.isdigit():
                out[int(pid)] = out.get(int(pid), 0.0) + value / 1e7
        return out
    finally:
        counter.close()


class ProcessVram:
    """Video memory of some processes on one card. None when Windows does not say; never the whole card instead."""

    def __init__(self, gpu_hint: str | None = None):
        self._adapter = pick_adapter(list_adapters(), gpu_hint)
        self._counter = None
        if self._adapter is not None and RawCounter is not None:
            try:
                self._counter = RawCounter(PROCESS_VRAM_COUNTER)
            except OSError:
                pass

    def read_mib(self, pids) -> float | None:
        values = self._counter.read() if self._counter is not None else None
        return None if values is None else vram_of(values, pids, self._adapter.luid_token)

    def close(self) -> None:
        if self._counter is not None:
            self._counter.close()


def vram_of(values: list[tuple[str, int]], pids, luid_token: str) -> float:
    """MiB of `pids` on one adapter, from instances named pid_1234_luid_0x…_0x…_phys_0."""
    mine = {f"pid_{pid}" for pid in pids}
    return sum(value for name, value in values
               if luid_token.lower() in name and "_".join(name.split("_")[:2]) in mine) / MIB


def cpu_busy(before: tuple[int, int, int], after: tuple[int, int, int]) -> float | None:
    """Busy % between two GetSystemTimes readings (the kernel time includes the idle time)."""
    d_idle, d_kernel, d_user = (b - a for a, b in zip(before, after))
    total = d_kernel + d_user
    if total <= 0:
        return None
    return max(0.0, min(100.0, 100.0 * (total - d_idle) / total))


@dataclass
class UsageMonitor:
    """Real reader of the scheduler. `read()` takes one sample (CPU over the time since the last
    sample, at least `min_interval` s) and returns the highest value of the last SAMPLES samples
    within WINDOW_S seconds."""
    gpu_hint: str | None = None
    min_interval: float = 0.5
    _last_times: tuple | None = None
    _last_at: float = 0.0
    _samples: deque = field(default_factory=lambda: deque(maxlen=SAMPLES))
    _adapter: Adapter | None = None
    _vram: object | None = None
    _gpu_ready: bool = False

    def _gpu(self):
        if not self._gpu_ready:
            self._gpu_ready = True
            try:
                self._adapter = pick_adapter(list_adapters(), self.gpu_hint)
                if self._adapter is not None and VramCounter is not None:
                    self._vram = VramCounter(self._adapter.luid_token)
            except OSError:
                self._vram = None
        return self._adapter, self._vram

    def sample(self) -> Usage:
        times = _system_times()
        if times is not None and self._last_times is None:
            # first reading: CPU use needs two readings, so take a second one min_interval later
            self._last_times, self._last_at = times, time.monotonic()
            time.sleep(self.min_interval)
            times = _system_times()
        now = time.monotonic()
        cpu = cpu_busy(self._last_times, times) if times is not None and self._last_times is not None else None
        if times is not None:
            self._last_times, self._last_at = times, now
        mem = memory()
        adapter, vram = self._gpu()
        vram_used = None
        if vram is not None:
            try:
                vram_used = vram.read_mib()
            except OSError:
                vram_used = None
        return Usage(cpu, mem[1] if mem else None, mem[0] if mem else None, vram_used,
                     adapter.dedicated_mib if adapter else None, adapter.description if adapter else None,
                     mem[2] if mem else None, mem[3] if mem else None)

    def read(self) -> Usage:
        u = self.sample()
        now = time.monotonic()
        self._samples.append((now, u))
        recent = [s for t, s in self._samples if now - t <= WINDOW_S]

        def peak(attr):
            values = [getattr(s, attr) for s in recent if getattr(s, attr) is not None]
            return max(values) if values else None
        return Usage(peak("cpu_percent"), peak("ram_used_mib"), u.ram_total_mib, peak("vram_used_mib"),
                     u.vram_total_mib, u.gpu_name, peak("commit_used_mib"), u.commit_limit_mib)


def processes() -> dict[int, tuple[int, int, float]]:
    """{pid: (parent pid, when it was created, MiB of memory it shares with nobody)} of the whole machine, in one call that
    opens no process (about 1 ms), cheap enough to repeat while a job runs. Windows only; empty elsewhere. The first fields
    are not in Microsoft's page of the call, and have been there since Windows Vista: whoever reads checks its own line."""
    global _table_bytes
    if os.name != "nt":
        return {}
    status = 0
    for _ in range(5):
        buffer, needed = ctypes.create_string_buffer(_table_bytes), wintypes.ULONG()
        status = _ntdll.NtQuerySystemInformation(5, buffer, len(buffer), ctypes.byref(needed))     # SystemProcessInformation
        if status != 0xC0000004:                        # STATUS_INFO_LENGTH_MISMATCH: it grew meanwhile
            break
        _table_bytes = needed.value + (1 << 16)
    if status:
        return {}
    out, at = {}, 0
    while True:
        step, _, private = _PROCESS_HEAD.unpack_from(buffer, at)
        (created,), (pid, parent) = _PROCESS_BORN.unpack_from(buffer, at + 32), _PROCESS_IDS.unpack_from(buffer, at + 80)
        out[pid] = (parent, created, private / MIB)
        if not step:
            return out
        at += step


def process_tree_peak_mib(pid: int) -> float | None:
    """Working set of `pid` and its descendants, in MiB (scheduler.py --measure). Windows only."""
    if os.name != "nt":
        return None
    import jobqueue
    parents = jobqueue._parent_pids()
    tree = {pid}
    changed = True
    while changed:
        changed = False
        for child, parent in parents.items():
            if parent in tree and child not in tree:
                tree.add(child)
                changed = True

    class _Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                    ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                    ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                    ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]

    psapi = ctypes.WinDLL("psapi")
    psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_Counters), wintypes.DWORD]
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    total = 0
    for p in tree:
        h = _k32.OpenProcess(0x1000 | 0x0010, False, p)    # PROCESS_QUERY_LIMITED_INFORMATION | PROCESS_VM_READ
        if not h:
            continue
        try:
            c = _Counters()
            c.cb = ctypes.sizeof(_Counters)
            if psapi.GetProcessMemoryInfo(h, ctypes.byref(c), c.cb):
                total += c.WorkingSetSize
        finally:
            _k32.CloseHandle(h)
    return total / MIB


if __name__ == "__main__":
    m = UsageMonitor(sys.argv[1] if len(sys.argv) > 1 else None)
    for a in list_adapters():
        print(f"adaptador: {a.description} ({a.dedicated_mib:.0f} MiB dedicados, {a.luid_token}, flags {a.flags})")
    for _ in range(3):
        print(m.read().to_json())

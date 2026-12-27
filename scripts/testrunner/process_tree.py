"""The tree of processes of one step, in a Windows Job Object: a ceiling of memory, what the tree used, and nothing left
behind."""
from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path

if os.name == "nt":
    import ctypes
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _ntdll = ctypes.WinDLL("ntdll")
    _psapi = ctypes.WinDLL("psapi", use_last_error=True)

    class _BasicLimit(ctypes.Structure):
        _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                    ("LimitFlags", wintypes.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                    ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wintypes.DWORD),
                    ("Affinity", ctypes.c_size_t), ("PriorityClass", wintypes.DWORD),
                    ("SchedulingClass", wintypes.DWORD)]

    class _ExtendedLimit(ctypes.Structure):
        _fields_ = [("BasicLimitInformation", _BasicLimit), ("IoInfo", ctypes.c_uint64 * 6),
                    ("ProcessMemoryLimit", ctypes.c_size_t), ("JobMemoryLimit", ctypes.c_size_t),
                    ("PeakProcessMemoryUsed", ctypes.c_size_t), ("PeakJobMemoryUsed", ctypes.c_size_t)]

    class _Accounting(ctypes.Structure):
        _fields_ = [("TotalUserTime", ctypes.c_int64), ("TotalKernelTime", ctypes.c_int64),
                    ("ThisPeriodTotalUserTime", ctypes.c_int64), ("ThisPeriodTotalKernelTime", ctypes.c_int64),
                    ("TotalPageFaultCount", wintypes.DWORD), ("TotalProcesses", wintypes.DWORD),
                    ("ActiveProcesses", wintypes.DWORD), ("TotalTerminatedProcesses", wintypes.DWORD)]

    class _CompletionPort(ctypes.Structure):
        _fields_ = [("CompletionKey", ctypes.c_void_p), ("CompletionPort", wintypes.HANDLE)]

    class _MemoryCounters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD)] + [
            (n, ctypes.c_size_t) for n in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage",
                                           "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage",
                                           "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage", "PrivateUsage",
                                                           "PrivateWorkingSetSize", "SharedCommitUsage")]

    _k32.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
    _k32.CreateJobObjectW.restype = wintypes.HANDLE
    _k32.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    _k32.QueryInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD,
                                               ctypes.c_void_p]
    _k32.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    _k32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _k32.CreateIoCompletionPort.argtypes = [wintypes.HANDLE, wintypes.HANDLE, ctypes.c_size_t, wintypes.DWORD]
    _k32.CreateIoCompletionPort.restype = wintypes.HANDLE
    _k32.GetQueuedCompletionStatus.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD),
                                               ctypes.POINTER(ctypes.c_size_t), ctypes.POINTER(ctypes.c_void_p),
                                               wintypes.DWORD]
    _k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    _k32.OpenProcess.restype = wintypes.HANDLE
    _k32.QueryFullProcessImageNameW.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR,
                                                ctypes.POINTER(wintypes.DWORD)]
    _psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(_MemoryCounters), wintypes.DWORD]
    _ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]

    _CREATE_SUSPENDED = 0x4
    _JOB_MEMORY, _KILL_ON_CLOSE = 0x200, 0x2000
    _BASIC_ACCOUNTING, _PID_LIST, _COMPLETION_PORT, _EXTENDED = 1, 3, 7, 9
    _MSG_JOB_MEMORY_LIMIT = 10
    _INVALID_HANDLE = wintypes.HANDLE(-1)


class ProcessTree:
    """One step's process tree. On Windows a Job Object holds it (RAM ceiling, kill on close), so a
    grandchild cannot escape and nothing survives the runner. Elsewhere a process group, without ceiling."""

    def __init__(self, ram_mib: int):
        self.ram_mib = ram_mib
        self.job = self.port = None
        self.proc: subprocess.Popen | None = None
        self._ceiling_hit = False
        if os.name != "nt":
            return
        self.job = _k32.CreateJobObjectW(None, None)
        if not self.job:
            raise ctypes.WinError(ctypes.get_last_error())
        limits = _ExtendedLimit()
        limits.BasicLimitInformation.LimitFlags = _KILL_ON_CLOSE
        if ram_mib:
            limits.BasicLimitInformation.LimitFlags |= _JOB_MEMORY
            limits.JobMemoryLimit = ram_mib * 1024 * 1024
        if not _k32.SetInformationJobObject(self.job, _EXTENDED, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise ctypes.WinError(ctypes.get_last_error())
        # the port only tells whether an allocation was refused by the ceiling
        self.port = _k32.CreateIoCompletionPort(_INVALID_HANDLE, None, 0, 1)
        if self.port:
            info = _CompletionPort(None, self.port)
            _k32.SetInformationJobObject(self.job, _COMPLETION_PORT, ctypes.byref(info), ctypes.sizeof(info))

    def start(self, cmd: list[str], cwd: Path, env: dict[str, str], log=None) -> subprocess.Popen:
        """`log`: an open file for everything the tree prints; None is this terminal."""
        output = {} if log is None else {"stdin": subprocess.DEVNULL, "stdout": log, "stderr": subprocess.STDOUT}
        if os.name != "nt":
            self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, start_new_session=True,
                                         preexec_fn=lambda: os.nice(10), **output)
            return self.proc
        # suspended until it is inside the job: a child started before that would escape it
        flags = subprocess.BELOW_NORMAL_PRIORITY_CLASS | _CREATE_SUSPENDED
        self.proc = subprocess.Popen(cmd, cwd=cwd, env=env, creationflags=flags, **output)
        handle = int(self.proc._handle)  # type: ignore[attr-defined]
        if not _k32.AssignProcessToJobObject(self.job, handle):
            error = ctypes.get_last_error()
            self.proc.kill()
            raise ctypes.WinError(error)
        _ntdll.NtResumeProcess(handle)
        return self.proc

    def pids(self) -> list[int]:
        if os.name != "nt" or not self.job:
            return []
        size = 4096

        class _Pids(ctypes.Structure):
            _fields_ = [("assigned", wintypes.DWORD), ("listed", wintypes.DWORD), ("ids", ctypes.c_size_t * size)]

        info = _Pids()
        if not _k32.QueryInformationJobObject(self.job, _PID_LIST, ctypes.byref(info), ctypes.sizeof(info), None):
            return []
        return [int(info.ids[i]) for i in range(min(info.listed, size))]

    def accounting(self) -> tuple[int, int]:
        """(processes ever in the job, processes alive now)."""
        if os.name != "nt" or not self.job:
            return 0, 0
        info = _Accounting()
        if not _k32.QueryInformationJobObject(self.job, _BASIC_ACCOUNTING, ctypes.byref(info), ctypes.sizeof(info), None):
            return 0, 0
        return info.TotalProcesses, info.ActiveProcesses

    def cpu_seconds(self) -> float:
        """CPU time of every process that was ever in the tree."""
        if os.name != "nt" or not self.job:
            return 0.0
        info = _Accounting()
        if not _k32.QueryInformationJobObject(self.job, _BASIC_ACCOUNTING, ctypes.byref(info), ctypes.sizeof(info), None):
            return 0.0
        return (info.TotalUserTime + info.TotalKernelTime) / 1e7

    def peak_commit_mib(self) -> float | None:
        if os.name != "nt" or not self.job:
            return None
        info = _ExtendedLimit()
        if not _k32.QueryInformationJobObject(self.job, _EXTENDED, ctypes.byref(info), ctypes.sizeof(info), None):
            return None
        return info.PeakJobMemoryUsed / (1024 * 1024)

    def ceiling_hit(self) -> bool:
        if os.name != "nt" or not self.port:
            return False
        code, key, overlapped = wintypes.DWORD(), ctypes.c_size_t(), ctypes.c_void_p()
        while _k32.GetQueuedCompletionStatus(self.port, ctypes.byref(code), ctypes.byref(key),
                                             ctypes.byref(overlapped), 0):
            if code.value == _MSG_JOB_MEMORY_LIMIT:
                self._ceiling_hit = True
        return self._ceiling_hit

    def kill(self, code: int = 1) -> None:
        if os.name == "nt":
            if self.job:
                _k32.TerminateJobObject(self.job, code)
        elif self.proc is not None:
            try:
                os.killpg(self.proc.pid, signal.SIGKILL)
            except (OSError, AttributeError):
                pass

    def close(self) -> None:
        for name in ("job", "port"):
            handle = getattr(self, name)
            if handle:
                setattr(self, name, None)
                _k32.CloseHandle(handle)


def process_info(pid: int) -> tuple[str, float, float] | None:
    """(image name, working set MiB, its part no other process shares) of a live process, None when it cannot be
    read. Windows only; the private part needs Windows 10 22H2 and is the whole working set before it."""
    if os.name != "nt":
        return None
    handle = _k32.OpenProcess(0x1000 | 0x0010, False, pid)     # QUERY_LIMITED_INFORMATION | VM_READ
    if not handle:
        return None
    try:
        buffer = ctypes.create_unicode_buffer(1024)
        length = wintypes.DWORD(len(buffer))
        if not _k32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(length)):
            return None
        counters = _MemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        ok = _psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
        if not ok:
            counters.cb = _MemoryCounters.PrivateUsage.offset
            ok = _psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb)
            counters.PrivateWorkingSetSize = counters.WorkingSetSize
        name, mib = Path(buffer.value).name.lower(), 1024 * 1024
        return (name, counters.WorkingSetSize / mib, counters.PrivateWorkingSetSize / mib) if ok else (name, 0.0, 0.0)
    finally:
        _k32.CloseHandle(handle)

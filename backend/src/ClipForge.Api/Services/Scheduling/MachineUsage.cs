using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Text.Json;

namespace ClipForge.Api.Services.Scheduling;

/// <summary>One reading of the machine (<c>machine_usage.Usage</c>). Every field may be null: not measurable here.</summary>
public sealed record Usage(
    double? CpuPercent = null,
    double? RamUsedMiB = null,
    double? RamTotalMiB = null,
    double? VramUsedMiB = null,
    double? VramTotalMiB = null,
    string? GpuName = null,
    double? CommitUsedMiB = null,
    double? CommitLimitMiB = null)
{
    public static Usage None { get; } = new();

    /// <summary>The injected reading of the tests, with Python's camelCase keys (<c>Usage.from_json</c>).</summary>
    public static Usage FromJson(JsonElement data)
    {
        if (data.ValueKind != JsonValueKind.Object) return None;
        var members = SchedulerFormat.Members(data);
        double? Number(string key) =>
            members.TryGetValue(key, out var value) && value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out var number)
                ? number : null;
        var name = members.TryGetValue("gpuName", out var gpu) && gpu.ValueKind == JsonValueKind.String ? gpu.GetString() : null;
        return new Usage(Number("cpuPercent"), Number("ramUsedMiB"), Number("ramTotalMiB"), Number("vramUsedMiB"),
            Number("vramTotalMiB"), name, Number("commitUsedMiB"), Number("commitLimitMiB"));
    }
}

/// <summary>What the scheduler reads before it admits a job.</summary>
public interface IMachineUsageReader
{
    Usage Read();
}

/// <summary>Picks the reader like <c>scheduler.usage_reader</c>, by <c>CLIPFORGE_SCHEDULER_USAGE</c>.</summary>
public static class MachineUsageReaders
{
    public const string Environment = "CLIPFORGE_SCHEDULER_USAGE";

    /// <summary><c>off</c> = no measurement (the tests); <c>file:&lt;path&gt;</c> = a JSON reading injected into every
    /// process; unset = the real Windows reader (nulls off Windows).</summary>
    public static IMachineUsageReader FromEnvironment(MachineProfile profile, string? mode = null)
    {
        mode = (mode ?? System.Environment.GetEnvironmentVariable(Environment) ?? "").Trim();
        if (IsOff(mode)) return new FixedUsageReader(Usage.None);
        if (mode.StartsWith("file:", StringComparison.OrdinalIgnoreCase)) return new FileUsageReader(mode[5..]);
        return OperatingSystem.IsWindows() ? new WindowsUsageReader(profile.GpuNameHint) : new FixedUsageReader(Usage.None);
    }

    /// <summary>Nothing is measured, the memory of the jobs included.</summary>
    public static bool IsOff(string? mode = null) =>
        (mode ?? System.Environment.GetEnvironmentVariable(Environment) ?? "").Trim().Equals("off", StringComparison.OrdinalIgnoreCase);
}

public sealed class FixedUsageReader(Usage usage) : IMachineUsageReader
{
    public Usage Read() => usage;
}

/// <summary>Reads the JSON file at every call; an unreadable file is "no measurement".</summary>
public sealed class FileUsageReader(string path) : IMachineUsageReader
{
    public Usage Read()
    {
        try
        {
            using var document = JsonDocument.Parse(File.ReadAllText(path, SchedulerFormat.Utf8));
            return Usage.FromJson(document.RootElement);
        }
        catch (Exception error) when (error is IOException or UnauthorizedAccessException or JsonException)
        {
            return Usage.None;
        }
    }
}

/// <summary>
/// CPU, RAM and VRAM in use on this Windows machine through P/Invoke (no PowerShell: gpu-sampler.ps1 takes ~1 s per
/// sample). Same APIs and rules as <c>machine_usage.UsageMonitor</c>:
/// CPU = GetSystemTimes (the kernel time includes the idle time); RAM = GlobalMemoryStatusEx; VRAM total = DXGI
/// GetDesc1 of the RX; VRAM in use = PDH <c>\GPU Adapter Memory(*)\Dedicated Usage</c> added with
/// PdhAddEnglishCounterW (system counters come back translated on a pt-BR Windows) summed over the instances whose
/// name carries the RX LUID. <see cref="Read"/> returns the highest value of the last 3 samples within 6 s, so a dip
/// of one instant does not admit a job the machine cannot hold.
/// </summary>
public sealed class WindowsUsageReader(string? gpuNameHint) : IMachineUsageReader, IDisposable
{
    private const double Mib = 1024 * 1024;
    private const int Samples = 3;
    private static readonly TimeSpan Window = TimeSpan.FromSeconds(6);
    private static readonly TimeSpan MinInterval = TimeSpan.FromMilliseconds(500);
    private readonly object _sync = new();
    private readonly Queue<(long At, Usage Sample)> _samples = new();
    private (long Idle, long Kernel, long User)? _lastTimes;
    private DxgiAdapter? _adapter;
    private VramCounter? _vram;
    private bool _gpuReady;

    public Usage Read()
    {
        lock (_sync)
        {
            var sample = Sample();
            var now = Stopwatch.GetTimestamp();
            _samples.Enqueue((now, sample));
            while (_samples.Count > Samples) _samples.Dequeue();
            var recent = _samples.Where(item => Stopwatch.GetElapsedTime(item.At, now) <= Window).Select(item => item.Sample).ToList();
            double? Peak(Func<Usage, double?> pick) => recent.Select(pick).Where(value => value is not null).Max();
            return new Usage(Peak(u => u.CpuPercent), Peak(u => u.RamUsedMiB), sample.RamTotalMiB, Peak(u => u.VramUsedMiB),
                sample.VramTotalMiB, sample.GpuName, Peak(u => u.CommitUsedMiB), sample.CommitLimitMiB);
        }
    }

    private Usage Sample()
    {
        if (!OperatingSystem.IsWindows()) return Usage.None;
        var times = SystemTimes();
        if (times is not null && _lastTimes is null)
        {
            // CPU use needs two readings: the first call takes a second one MinInterval later.
            _lastTimes = times;
            Thread.Sleep(MinInterval);
            times = SystemTimes();
        }
        double? cpu = null;
        if (times is { } after && _lastTimes is { } before)
        {
            cpu = CpuBusy(before, after);
            _lastTimes = after;
        }
        var memory = Memory();
        var (adapter, vram) = Gpu();
        double? vramUsed = null;
        try { vramUsed = vram?.ReadMiB(); }
        catch (Exception error) when (error is ExternalException or DllNotFoundException or EntryPointNotFoundException) { }
        return new Usage(cpu, memory?.Used, memory?.Total, vramUsed, adapter?.DedicatedMiB, adapter?.Description,
            memory?.CommitUsed, memory?.CommitLimit);
    }

    /// <summary>Busy % between two GetSystemTimes readings (<c>machine_usage.cpu_busy</c>).</summary>
    public static double? CpuBusy((long Idle, long Kernel, long User) before, (long Idle, long Kernel, long User) after)
    {
        var idle = after.Idle - before.Idle;
        var total = after.Kernel - before.Kernel + (after.User - before.User);
        if (total <= 0) return null;
        return Math.Clamp(100.0 * (total - idle) / total, 0, 100);
    }

    private (DxgiAdapter?, VramCounter?) Gpu()
    {
        if (_gpuReady) return (_adapter, _vram);
        _gpuReady = true;
        try
        {
            _adapter = DxgiAdapter.Pick(DxgiAdapter.List(), gpuNameHint);
            if (_adapter is not null) _vram = VramCounter.TryCreate(_adapter.LuidToken);
        }
        catch (Exception error) when (error is ExternalException or DllNotFoundException or EntryPointNotFoundException
            or InvalidCastException or NotSupportedException or PlatformNotSupportedException)
        {
            _vram = null;
        }
        return (_adapter, _vram);
    }

    public void Dispose()
    {
        lock (_sync) _vram?.Dispose();
    }

    private static (long, long, long)? SystemTimes() =>
        GetSystemTimes(out var idle, out var kernel, out var user) ? (idle, kernel, user) : null;

    private static (double Total, double Used, double CommitUsed, double CommitLimit)? Memory()
    {
        var status = new MemoryStatusEx { Length = (uint)Marshal.SizeOf<MemoryStatusEx>() };
        if (!GlobalMemoryStatusEx(ref status)) return null;
        return (status.TotalPhys / Mib, (status.TotalPhys - status.AvailPhys) / Mib,
            (status.TotalPageFile - status.AvailPageFile) / Mib, status.TotalPageFile / Mib);
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct MemoryStatusEx
    {
        public uint Length;
        public uint MemoryLoad;
        public ulong TotalPhys;
        public ulong AvailPhys;
        public ulong TotalPageFile;
        public ulong AvailPageFile;
        public ulong TotalVirtual;
        public ulong AvailVirtual;
        public ulong AvailExtendedVirtual;
    }

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GetSystemTimes(out long idle, out long kernel, out long user);

    [DllImport("kernel32.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool GlobalMemoryStatusEx(ref MemoryStatusEx buffer);
}

/// <summary>A DXGI adapter (<c>machine_usage.Adapter</c>); the COM definitions are the ones of
/// <c>animation/render/tools/dxgi-adapters.ps1</c>.</summary>
public sealed record DxgiAdapter(string Description, uint VendorId, double DedicatedMiB, int LuidHigh, uint LuidLow, uint Flags)
{
    private const uint SoftwareFlag = 2;

    /// <summary>How the LUID appears in the GPU performance-counter instance names. The LUID changes at every boot,
    /// so it is read when the reader starts, never stored.</summary>
    public string LuidToken => $"luid_0x{unchecked((uint)LuidHigh):x8}_0x{LuidLow:x8}";

    /// <summary>The RX: the hardware adapter whose name contains the hint (machine.json gpuNameHint), else the one with
    /// the most dedicated memory, never the Ryzen's integrated GPU (same rule as Animation:GpuNameHint).</summary>
    public static DxgiAdapter? Pick(IReadOnlyList<DxgiAdapter> adapters, string? hint)
    {
        var hardware = adapters.Where(adapter => (adapter.Flags & SoftwareFlag) == 0).ToList();
        if (!string.IsNullOrEmpty(hint))
        {
            var named = hardware.FirstOrDefault(adapter => adapter.Description.Contains(hint, StringComparison.OrdinalIgnoreCase));
            if (named is not null) return named;
        }
        return hardware.OrderByDescending(adapter => adapter.DedicatedMiB).FirstOrDefault();
    }

    public static IReadOnlyList<DxgiAdapter> List()
    {
        if (!OperatingSystem.IsWindows()) return [];
        var iid = typeof(IDXGIFactory1).GUID;
        if (CreateDXGIFactory1(ref iid, out var factory) != 0 || factory is null) return [];
        var adapters = new List<DxgiAdapter>();
        try
        {
            for (uint index = 0; index < 32; index++)
            {
                // DXGI_ERROR_NOT_FOUND ends the enumeration.
                if (factory.EnumAdapters1(index, out var adapter) != 0 || adapter is null) break;
                try
                {
                    if (adapter.GetDesc1(out var desc) == 0)
                        adapters.Add(new DxgiAdapter(desc.Description, desc.VendorId, desc.DedicatedVideoMemory.ToUInt64() / (1024.0 * 1024),
                            desc.LuidHighPart, desc.LuidLowPart, desc.Flags));
                }
                finally { Marshal.ReleaseComObject(adapter); }
            }
        }
        finally { Marshal.ReleaseComObject(factory); }
        return adapters;
    }

    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct DxgiAdapterDesc1
    {
        [MarshalAs(UnmanagedType.ByValTStr, SizeConst = 128)] public string Description;
        public uint VendorId;
        public uint DeviceId;
        public uint SubSysId;
        public uint Revision;
        public UIntPtr DedicatedVideoMemory;
        public UIntPtr DedicatedSystemMemory;
        public UIntPtr SharedSystemMemory;
        public uint LuidLowPart;
        public int LuidHighPart;
        public uint Flags;
    }

    // Vtable order matters: IUnknown(3) + IDXGIObject(4) + IDXGIFactory(5) + IDXGIFactory1(2).
    [ComImport, Guid("770aae78-f26f-4dba-a829-253c83d1b387"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IDXGIFactory1
    {
        void SetPrivateData(); void SetPrivateDataInterface(); void GetPrivateData(); void GetParent();
        void EnumAdapters(); void MakeWindowAssociation(); void GetWindowAssociation(); void CreateSwapChain(); void CreateSoftwareAdapter();
        [PreserveSig] int EnumAdapters1(uint index, out IDXGIAdapter1 adapter);
        [PreserveSig] int IsCurrent();
    }

    // IUnknown(3) + IDXGIObject(4) + IDXGIAdapter(3) + IDXGIAdapter1(1).
    [ComImport, Guid("29038f61-3839-4626-91fd-086879011a05"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    private interface IDXGIAdapter1
    {
        void SetPrivateData(); void SetPrivateDataInterface(); void GetPrivateData(); void GetParent();
        void EnumOutputs(); void GetDesc(); void CheckInterfaceSupport();
        [PreserveSig] int GetDesc1(out DxgiAdapterDesc1 desc);
    }

    [DllImport("dxgi.dll")]
    private static extern int CreateDXGIFactory1([In] ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IDXGIFactory1 factory);
}

/// <summary><c>\GPU Adapter Memory(*)\Dedicated Usage</c> (bytes; a raw counter: one collection gives the value)
/// summed over the instances of one adapter LUID. VRAM in use counts every process on the card (browser, games,
/// Windows): that is the point, the scheduler must see what is left.</summary>
internal sealed class VramCounter : IDisposable
{
    private const uint PdhMoreData = 0x800007D2;
    private const uint PdhFmtLarge = 0x00000400;
    private const string CounterPath = @"\GPU Adapter Memory(*)\Dedicated Usage";
    private readonly string _token;
    private IntPtr _query;
    private readonly IntPtr _counter;

    private VramCounter(string token, IntPtr query, IntPtr counter)
    {
        _token = token.ToLowerInvariant();
        _query = query;
        _counter = counter;
    }

    public static VramCounter? TryCreate(string luidToken)
    {
        if (PdhOpenQueryW(null, IntPtr.Zero, out var query) != 0) return null;
        if (PdhAddEnglishCounterW(query, CounterPath, IntPtr.Zero, out var counter) != 0)
        {
            PdhCloseQuery(query);
            return null;
        }
        return new VramCounter(luidToken, query, counter);
    }

    public double? ReadMiB()
    {
        if (_query == IntPtr.Zero || PdhCollectQueryData(_query) != 0) return null;
        uint size = 0;
        if (PdhGetFormattedCounterArrayW(_counter, PdhFmtLarge, ref size, out _, IntPtr.Zero) != PdhMoreData || size == 0) return null;
        var buffer = Marshal.AllocHGlobal((int)size);
        try
        {
            if (PdhGetFormattedCounterArrayW(_counter, PdhFmtLarge, ref size, out var count, buffer) != 0) return null;
            var itemSize = Marshal.SizeOf<PdhFmtItem>();
            long total = 0;
            for (var index = 0; index < count; index++)
            {
                var item = Marshal.PtrToStructure<PdhFmtItem>(buffer + index * itemSize);
                var name = (Marshal.PtrToStringUni(item.Name) ?? "").ToLowerInvariant();
                if (name.Contains(_token, StringComparison.Ordinal) && item.Value.Status is 0 or 1)   // PDH_CSTATUS_VALID/NEW_DATA
                    total += item.Value.LargeValue;
            }
            return total / (1024.0 * 1024);
        }
        finally { Marshal.FreeHGlobal(buffer); }
    }

    public void Dispose()
    {
        if (_query == IntPtr.Zero) return;
        PdhCloseQuery(_query);
        _query = IntPtr.Zero;
    }

    // PDH_FMT_COUNTERVALUE_ITEM_W { LPWSTR szName; PDH_FMT_COUNTERVALUE FmtValue } with the LONGLONG member of the
    // value union. The nested struct keeps the C layout: FmtValue is 8-byte aligned on x86 and x64 alike.
    [StructLayout(LayoutKind.Sequential)]
    private struct PdhFmtItem
    {
        public IntPtr Name;
        public PdhFmtValue Value;
    }

    [StructLayout(LayoutKind.Sequential)]
    private struct PdhFmtValue
    {
        public uint Status;
        public long LargeValue;
    }

    [DllImport("pdh.dll", CharSet = CharSet.Unicode)]
    private static extern uint PdhOpenQueryW(string? dataSource, IntPtr userData, out IntPtr query);

    [DllImport("pdh.dll", CharSet = CharSet.Unicode)]
    private static extern uint PdhAddEnglishCounterW(IntPtr query, string fullCounterPath, IntPtr userData, out IntPtr counter);

    [DllImport("pdh.dll")]
    private static extern uint PdhCollectQueryData(IntPtr query);

    [DllImport("pdh.dll", CharSet = CharSet.Unicode)]
    private static extern uint PdhGetFormattedCounterArrayW(IntPtr counter, uint format, ref uint bufferSize, out uint itemCount, IntPtr itemBuffer);

    [DllImport("pdh.dll")]
    private static extern uint PdhCloseQuery(IntPtr query);
}

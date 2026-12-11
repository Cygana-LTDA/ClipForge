# Lists the DXGI adapters (name, PCI ids, VRAM and LUID) as JSON on stdout.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File dxgi-adapters.ps1
#
# Read-only: it only calls CreateDXGIFactory1/EnumAdapters1/GetDesc1. The LUID is
# what Chromium's --use-adapter-luid expects (HighPart,LowPart); the same LUID
# appears in the "GPU Engine" performance-counter instance names, which is how
# gpu-sampler.ps1 attributes utilization to the RX instead of the iGPU.
# The C# is compiled in memory by the .NET Framework that ships with Windows;
# nothing is downloaded or installed.
$ErrorActionPreference = 'Stop'

Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;

public static class ClipForgeDxgi {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    public struct DXGI_ADAPTER_DESC1 {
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
    interface IDXGIFactory1 {
        void SetPrivateData(); void SetPrivateDataInterface(); void GetPrivateData(); void GetParent();
        void EnumAdapters(); void MakeWindowAssociation(); void GetWindowAssociation(); void CreateSwapChain(); void CreateSoftwareAdapter();
        [PreserveSig] int EnumAdapters1(uint index, out IDXGIAdapter1 adapter);
        [PreserveSig] bool IsCurrent();
    }

    // IUnknown(3) + IDXGIObject(4) + IDXGIAdapter(3) + IDXGIAdapter1(1).
    [ComImport, Guid("29038f61-3839-4626-91fd-086879011a05"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IDXGIAdapter1 {
        void SetPrivateData(); void SetPrivateDataInterface(); void GetPrivateData(); void GetParent();
        void EnumOutputs(); void GetDesc(); void CheckInterfaceSupport();
        [PreserveSig] int GetDesc1(out DXGI_ADAPTER_DESC1 desc);
    }

    [DllImport("dxgi.dll")]
    static extern int CreateDXGIFactory1([In] ref Guid riid, [MarshalAs(UnmanagedType.Interface)] out IDXGIFactory1 factory);

    public static string ListJson() {
        Guid iid = typeof(IDXGIFactory1).GUID;
        IDXGIFactory1 factory;
        int hr = CreateDXGIFactory1(ref iid, out factory);
        if (hr != 0) throw new Exception("CreateDXGIFactory1 failed: 0x" + hr.ToString("x8"));
        var sb = new System.Text.StringBuilder("[");
        for (uint i = 0; ; i++) {
            IDXGIAdapter1 adapter;
            // DXGI_ERROR_NOT_FOUND ends the enumeration.
            if (factory.EnumAdapters1(i, out adapter) != 0) break;
            DXGI_ADAPTER_DESC1 d;
            if (adapter.GetDesc1(out d) != 0) continue;
            if (i > 0) sb.Append(",");
            sb.AppendFormat(
                "{{\"index\":{0},\"description\":\"{1}\",\"vendorId\":{2},\"deviceId\":{3},\"dedicatedVideoMemory\":{4},\"sharedSystemMemory\":{5},\"luidHigh\":{6},\"luidLow\":{7},\"flags\":{8}}}",
                i, d.Description.Replace("\\", "\\\\").Replace("\"", "\\\""), d.VendorId, d.DeviceId,
                d.DedicatedVideoMemory.ToUInt64(), d.SharedSystemMemory.ToUInt64(), d.LuidHighPart, d.LuidLowPart, d.Flags);
        }
        sb.Append("]");
        return sb.ToString();
    }
}
'@

[ClipForgeDxgi]::ListJson()

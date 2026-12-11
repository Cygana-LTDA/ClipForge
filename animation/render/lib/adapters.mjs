// DXGI adapter list (tools/dxgi-adapters.ps1) -> the value of
// browser.gpu.adapterLuid / expectedAdapter. Pure; the API does the same on
// every render because the LUID changes at each boot (F0 item 1).

// Rejects malformed entries instead of guessing: a wrong LUID silently selects
// another adapter.
export function parseAdapters(text) {
  const parsed = JSON.parse(String(text).trim().replace(/^﻿/, ''));
  const list = Array.isArray(parsed) ? parsed : [parsed];
  return list.map(adapter => {
    for (const key of ['description', 'vendorId', 'deviceId', 'luidHigh', 'luidLow']) {
      if (adapter?.[key] === undefined || adapter[key] === null) throw new Error('Adaptador sem ' + key + ': ' + JSON.stringify(adapter));
    }
    return {
      ...adapter,
      luid: chromiumLuid(adapter.luidHigh, adapter.luidLow),
      // DXGI_ADAPTER_FLAG_SOFTWARE (2) or Microsoft's vendor id (WARP).
      software: ((adapter.flags ?? 0) & 2) === 2 || adapter.vendorId === 0x1414,
    };
  });
}

// Chromium reads --use-adapter-luid as "<HighPart>,<LowPart>" in DECIMAL
// (HighPart a signed LONG, LowPart unsigned). Measured on build 159: "0,85225"
// selects the RX and "0,93903" the iGPU, while the hex form "0x0,0x14ce9" is
// rejected and silently drops the browser to software with WebGL off.
export function chromiumLuid(high, low) {
  return (high | 0) + ',' + (low >>> 0);
}

// The discrete adapter to render on: the non-software adapter whose name
// contains `nameHint` when given, otherwise the one with the most dedicated VRAM.
export function pickDiscrete(adapters, nameHint) {
  const hardware = adapters.filter(adapter => !adapter.software);
  if (nameHint) {
    const hinted = hardware.find(adapter => adapter.description.toLowerCase().includes(nameHint.toLowerCase()));
    if (hinted) return hinted;
  }
  return [...hardware].sort((a, b) => (b.dedicatedVideoMemory ?? 0) - (a.dedicatedVideoMemory ?? 0))[0] ?? null;
}

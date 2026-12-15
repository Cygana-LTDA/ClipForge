// Pure helpers for GPU identification: DXGI adapter JSON, Chromium's
// --use-adapter-luid value, and the "GPU Engine" counter instance names.

// Parses the JSON printed by dxgi-adapters.ps1 and rejects anything malformed
// instead of guessing (a wrong LUID would silently select another adapter).
export function parseAdapters(text) {
  const parsed = JSON.parse(text.trim().replace(/^﻿/, ''));
  const list = Array.isArray(parsed) ? parsed : [parsed];
  return list.map(adapter => {
    for (const key of ['description', 'vendorId', 'deviceId', 'luidHigh', 'luidLow']) {
      if (adapter[key] === undefined || adapter[key] === null) throw new Error('Adaptador sem ' + key + ': ' + JSON.stringify(adapter));
    }
    return {
      ...adapter,
      luid: formatLuid(adapter.luidHigh, adapter.luidLow),
      software: ((adapter.flags ?? 0) & 2) === 2 || adapter.vendorId === 0x1414,
    };
  });
}

// Chromium reads --use-adapter-luid as "<HighPart>,<LowPart>" in DECIMAL
// (HighPart a signed LONG, LowPart unsigned). Measured on build 159 on
// 2026-12-10: "0,85225" selects the RX and "0,93903" the iGPU, while the hex
// form "0x0,0x14ce9" is rejected and silently drops the browser to software
// compositing with WebGL off. See references/render-results.md item 1.
export function chromiumLuidArg(adapter) {
  return '--use-adapter-luid=' + (adapter.luidHigh | 0) + ',' + (adapter.luidLow >>> 0);
}

// The same LUID as it appears in performance counters:
// "pid_123_luid_0x00000000_0x00014CE9_phys_0_eng_0_engtype_3D".
export function formatLuid(high, low) {
  return '0x' + hex8(high) + '_0x' + hex8(low);
}

function hex8(value) {
  return (value >>> 0).toString(16).padStart(8, '0').toUpperCase();
}

export function parseEngineInstance(name) {
  const match = /luid_0x([0-9a-f]{8})_0x([0-9a-f]{8})_phys_\d+_eng_\d+_engtype_(.*)$/i.exec(name);
  if (!match) return null;
  return { luid: '0x' + match[1].toUpperCase() + '_0x' + match[2].toUpperCase(), engine: match[3] };
}

// Picks the discrete adapter the engine must render on: the non-software
// adapter with the most dedicated VRAM. `nameHint` (e.g. "RX 9060") wins when given.
export function pickDiscrete(adapters, nameHint) {
  const hardware = adapters.filter(adapter => !adapter.software);
  if (nameHint) {
    const hinted = hardware.find(adapter => adapter.description.toLowerCase().includes(nameHint.toLowerCase()));
    if (hinted) return hinted;
  }
  return [...hardware].sort((a, b) => (b.dedicatedVideoMemory ?? 0) - (a.dedicatedVideoMemory ?? 0))[0] ?? null;
}

// Classifies the WebGL renderer string Chromium reports through
// WEBGL_debug_renderer_info, e.g.
// "ANGLE (AMD, AMD Radeon RX 9060 XT (0x00007590) Direct3D11 vs_5_0 ps_5_0, D3D11)".
export function classifyRenderer(renderer) {
  const text = String(renderer ?? '');
  const lower = text.toLowerCase();
  let backend = 'unknown';
  if (lower.includes('swiftshader')) backend = 'swiftshader';
  else if (lower.includes('microsoft basic render') || lower.includes('warp')) backend = 'warp';
  else if (lower.includes('d3d11') || lower.includes('direct3d11')) backend = 'd3d11';
  else if (lower.includes('d3d9')) backend = 'd3d9';
  else if (lower.includes('vulkan')) backend = 'vulkan';
  else if (lower.includes('opengl')) backend = 'opengl';
  const device = /\(0x0000([0-9a-f]{4})\)/i.exec(text)?.[1] ?? null;
  return { backend, deviceId: device ? parseInt(device, 16) : null };
}

// Prints the GPU adapter the renderer should use, as JSON:
//   { "description", "adapterLuid": "0,85225", "expectedAdapter", "adapters": [...] }
//
//   node animation/render/tools/gpu-adapter.mjs [nameHint]
//
// Windows only (DXGI). Read-only. The LUID changes at every boot, so callers
// read it right before a render instead of storing it.
import { execFileSync } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { parseAdapters, pickDiscrete } from '../lib/adapters.mjs';

export function readAdapters() {
  const script = path.join(path.dirname(fileURLToPath(import.meta.url)), 'dxgi-adapters.ps1');
  const output = execFileSync('powershell', ['-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', script], { encoding: 'utf8', windowsHide: true });
  return parseAdapters(output);
}

export function selectAdapter(nameHint) {
  const adapters = readAdapters();
  const chosen = pickDiscrete(adapters, nameHint);
  return {
    description: chosen?.description ?? null,
    adapterLuid: chosen?.luid ?? null,
    // Substring of the WebGL renderer string the renderer will require.
    expectedAdapter: chosen?.description ?? null,
    adapters: adapters.map(({ index, description, luid, software, dedicatedVideoMemory }) => ({ index, description, luid, software, dedicatedVideoMemory })),
  };
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  if (process.platform !== 'win32') {
    console.log(JSON.stringify({ description: null, adapterLuid: null, expectedAdapter: null, adapters: [] }));
  } else {
    console.log(JSON.stringify(selectAdapter(process.argv[2]), null, 2));
  }
}

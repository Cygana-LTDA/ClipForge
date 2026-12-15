// GPU identification from WEBGL_debug_renderer_info (F0 item 1). Pure.
//
// Example renderer string on the desktop:
// "ANGLE (AMD, AMD Radeon RX 9060 XT (0x00007590) Direct3D11 vs_5_0 ps_5_0, D3D11)".
// Without the GPU flags (or with a hex LUID) Chromium silently ends up on WARP
// ("Microsoft Basic Render Driver") or SwiftShader, which still renders but on
// the CPU; mode "gpu" must fail instead of quietly getting slower.

export function classifyRenderer(renderer) {
  const lower = String(renderer ?? '').toLowerCase();
  if (!lower) return 'none';
  if (lower.includes('swiftshader')) return 'swiftshader';
  if (lower.includes('microsoft basic render') || lower.includes('warp')) return 'warp';
  if (lower.includes('llvmpipe') || lower.includes('software')) return 'software';
  return 'hardware';
}

// `info` is { webgl: {vendor, renderer} | null, webgl2: ... } as read in the page.
// Returns { ok, renderer, reason }.
export function checkGpu(info, { mode, expectedAdapter }) {
  const renderer = info?.webgl2?.renderer ?? info?.webgl?.renderer ?? null;
  if (mode === 'software') return { ok: true, renderer };
  const kind = classifyRenderer(renderer);
  if (kind !== 'hardware') {
    return { ok: false, renderer, reason: kind === 'none' ? 'WebGL indisponível (GPU desligada; um LUID em hexadecimal causa isso)' : 'renderer de software (' + kind + ') no modo gpu' };
  }
  if (expectedAdapter && !renderer.toLowerCase().includes(expectedAdapter.toLowerCase())) {
    return { ok: false, renderer, reason: 'adaptador diferente do esperado "' + expectedAdapter + '" (confira o LUID lido do DXGI neste boot)' };
  }
  return { ok: true, renderer };
}

// Runs in the page through Runtime.evaluate; uses a throwaway canvas.
export const WEBGL_INFO_EXPRESSION = `(() => {
  const out = {};
  for (const kind of ['webgl', 'webgl2']) {
    const canvas = document.createElement('canvas');
    const gl = canvas.getContext(kind);
    if (!gl) { out[kind] = null; continue; }
    const ext = gl.getExtension('WEBGL_debug_renderer_info');
    out[kind] = {
      vendor: ext ? gl.getParameter(ext.UNMASKED_VENDOR_WEBGL) : gl.getParameter(gl.VENDOR),
      renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER),
    };
    const lose = gl.getExtension('WEBGL_lose_context');
    if (lose) lose.loseContext();
  }
  return out;
})()`;
